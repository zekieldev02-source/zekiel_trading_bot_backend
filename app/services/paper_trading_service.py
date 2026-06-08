import uuid
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums.close_reason import CloseReason
from app.core.enums.position_status import PositionStatus
from app.core.enums.trading_mode import TradingMode
from app.mappers.paper_position_mapper import PaperPositionMapper
from app.models.paper_position_model import PaperPositionModel
from app.repositories.paper_position_repository import PaperPositionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.internal_schema import InternalBuySignalRequest, InternalSellSignalRequest
from app.schemas.paper_trading_schema import (
    ClosePositionRequest,
    ClosePositionResponse,
    OpenPositionForWorker,
    OpenPositionsResponse,
    SimulateBuyRequest,
    SimulateBuyResponse,
)
from app.services.event_service import EventService
from app.services.notification_service import NotificationPayload, dispatch_sync
from app.services.state.redis_service import RedisService

_logger = __import__("logging").getLogger(__name__)

_DEX_BASE = "https://dexscreener.com/solana"


class PaperTradingService:

    @staticmethod
    def simulate_buy(
        db: Session,
        telegram_id: int,
        request: SimulateBuyRequest,
    ) -> SimulateBuyResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User telegram_id={telegram_id} not found.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trading configuration not found for this user.",
            )

        if not config.bot_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bot is not active. Enable it with /startbot before trading.",
            )

        if config.mode != TradingMode.PAPER:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is not in paper trading mode.",
            )

        if not config.wallet_address:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No tracked wallet configured. Use /setwallet.",
            )

        if not config.trade_amount:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No trade amount configured. Use /setamount.",
            )

        existing = PaperPositionRepository.get_open_by_user_and_token(
            db, user.id, request.token_address
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"An open position already exists for token {request.token_address}. "
                    "Close it before opening a new one."
                ),
            )

        if (
            config.entry_market_cap is not None
            and request.market_cap is not None
            and request.market_cap > config.entry_market_cap
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Signal rejected: token market cap ({request.market_cap}) "
                    f"exceeds the configured entry threshold ({config.entry_market_cap})."
                ),
            )

        trade_amount = Decimal(str(config.trade_amount))
        quantity = (trade_amount / request.entry_price).quantize(Decimal("0.000000000001"))

        tp_multiplier = Decimal(str(config.tp_multiplier)) if config.tp_multiplier else None
        take_profit_price = (
            (request.entry_price * tp_multiplier).quantize(Decimal("0.000000000001"))
            if tp_multiplier
            else None
        )

        sl_multiplier = Decimal(str(config.stop_loss_multiplier)) if config.stop_loss_multiplier else None
        stop_loss_price = (
            (request.entry_price * (Decimal("1") - sl_multiplier)).quantize(Decimal("0.000000000001"))
            if sl_multiplier
            else None
        )

        position = PaperPositionModel(
            user_id=user.id,
            token_address=request.token_address,
            token_symbol=request.token_symbol,
            entry_price=request.entry_price,
            amount=trade_amount,
            quantity=quantity,
            entry_market_cap=request.market_cap,
            take_profit_multiplier=tp_multiplier,
            stop_loss_multiplier=sl_multiplier,
            status=PositionStatus.OPEN,
            opened_at=datetime.now(timezone.utc),
        )

        try:
            PaperPositionRepository.create(db, position)

            EventService.log(
                db,
                user_id=user.id,
                event_type="paper_position_opened",
                payload={
                    "position_id": str(position.id),
                    "token_address": request.token_address,
                    "token_symbol": request.token_symbol,
                    "entry_price": str(request.entry_price),
                    "amount": str(trade_amount),
                    "quantity": str(quantity),
                    "market_cap": str(request.market_cap) if request.market_cap else None,
                },
            )

            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"An open position already exists for token {request.token_address}. "
                    "Close it before opening a new one."
                ),
            )

        db.refresh(position)
        _notify_opened(telegram_id, position, take_profit_price, stop_loss_price)
        return PaperPositionMapper.to_simulate_buy_response(position, take_profit_price)

    @staticmethod
    def _apply_close(
        db: Session,
        position_id: uuid.UUID,
        request: ClosePositionRequest,
    ) -> PaperPositionModel:
        """Applies the close and computes PnL without committing.

        Used by close_position and close_multiple_positions.
        """
        position = PaperPositionRepository.get_by_id(db, position_id)
        if not position:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Paper position id={position_id} not found.",
            )

        if position.status != PositionStatus.OPEN:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Position is already {position.status.value}, cannot close it.",
            )

        pnl_absolute: Decimal | None = None
        pnl_percent: Decimal | None = None

        if position.quantity and position.quantity > 0:
            pnl_absolute = (
                (request.exit_price - position.entry_price) * position.quantity
            ).quantize(Decimal("0.00000001"))

        if position.entry_price > 0:
            pnl_percent = (
                (request.exit_price - position.entry_price)
                / position.entry_price
                * Decimal("100")
            ).quantize(Decimal("0.0001"))

        position.exit_price = request.exit_price
        position.exit_market_cap = request.exit_market_cap
        position.close_reason = request.close_reason.value
        position.closed_at = datetime.now(timezone.utc)
        position.pnl_absolute = pnl_absolute
        position.pnl_percent = pnl_percent
        position.status = PositionStatus.CLOSED

        PaperPositionRepository.update(db, position)

        EventService.log(
            db,
            user_id=position.user_id,
            event_type="paper_position_closed",
            payload={
                "position_id": str(position.id),
                "token_address": position.token_address,
                "token_symbol": position.token_symbol,
                "entry_price": str(position.entry_price),
                "exit_price": str(request.exit_price),
                "pnl_absolute": str(pnl_absolute) if pnl_absolute is not None else None,
                "pnl_percent": str(pnl_percent) if pnl_percent is not None else None,
                "close_reason": request.close_reason.value,
            },
        )

        return position

    @staticmethod
    async def close_position(
        db: Session,
        position_id: uuid.UUID,
        request: ClosePositionRequest,
    ) -> ClosePositionResponse:
        """Close a position. In AUTO mode, executes a real Jupiter sell first."""
        position = PaperPositionRepository.get_by_id(db, position_id)
        if not position:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Paper position id={position_id} not found.",
            )

        if position.status != PositionStatus.OPEN:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Position is already {position.status.value}, cannot close it.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, position.user_id)
        if config and config.mode == TradingMode.AUTO:
            from app.services.live_trading_service import execute_auto_sell, LiveTradingError
            try:
                result = await execute_auto_sell(db, position.user_id, position.token_address)
                if result:
                    return PaperPositionMapper.to_close_position_response(result)
            except LiveTradingError as exc:
                _logger.error(
                    "[MANUAL CLOSE AUTO] position=%s failed: %s", position_id, exc
                )
                user = UserRepository.get_by_id(db, position.user_id)
                if user:
                    from app.services.notification_service import NotificationPayload, dispatch_sync
                    dispatch_sync(NotificationPayload(
                        telegram_id=user.telegram_id,
                        text=(
                            f"⚠️ *Auto sell failed — closing position in DB only*\n\n"
                            f"Reason: {exc}\n\n"
                            "_Your tokens may still be in the wallet. Sell manually on Axiom._"
                        ),
                    ))
            # Fall through to DB-only close if live sell failed

        position = PaperTradingService._apply_close(db, position_id, request)
        db.commit()
        db.refresh(position)
        user = UserRepository.get_by_id(db, position.user_id)
        if user:
            _notify_closed(user.telegram_id, position)
        return PaperPositionMapper.to_close_position_response(position)

    @staticmethod
    async def close_multiple_positions(
        db: Session,
        items: list[tuple[uuid.UUID, ClosePositionRequest]],
    ) -> list[ClosePositionResponse]:
        """Closes multiple positions in a single transaction.

        Positions that are not found (404) or already closed (409) are silently skipped.
        """
        closed: list[PaperPositionModel] = []

        for position_id, request in items:
            try:
                response = await PaperTradingService.close_position(db, position_id, request)
                model = PaperPositionRepository.get_by_id(db, position_id)
                if model:
                    closed.append(model)
            except HTTPException as exc:
                if exc.status_code in (status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT):
                    continue
                raise

        if not closed:
            return []

        return [PaperPositionMapper.to_close_position_response(m) for m in closed]

    @staticmethod
    def get_open_positions_for_worker(db: Session) -> OpenPositionsResponse:
        """Returns all OPEN positions with their evaluation parameters.

        exit_market_cap_target comes from user_trading_configs, not the position.
        Uses 1 position query + 1 batch config query (SQL IN).
        """
        positions = PaperPositionRepository.get_all_open(db)
        if not positions:
            return OpenPositionsResponse(positions=[])

        user_ids = list({pos.user_id for pos in positions})
        configs = UserTradingConfigRepository.get_by_user_ids(db, user_ids)

        items: list[OpenPositionForWorker] = []
        for pos in positions:
            config = configs.get(pos.user_id)
            exit_mc_target: Decimal | None = (
                Decimal(str(config.exit_market_cap))
                if config and config.exit_market_cap is not None
                else None
            )

            items.append(
                OpenPositionForWorker(
                    id=pos.id,
                    user_id=pos.user_id,
                    token_address=pos.token_address,
                    token_symbol=pos.token_symbol,
                    entry_price=Decimal(str(pos.entry_price)),
                    amount=Decimal(str(pos.amount)),
                    quantity=Decimal(str(pos.quantity)) if pos.quantity is not None else None,
                    take_profit_multiplier=(
                        Decimal(str(pos.take_profit_multiplier))
                        if pos.take_profit_multiplier is not None
                        else None
                    ),
                    stop_loss_multiplier=(
                        Decimal(str(pos.stop_loss_multiplier))
                        if pos.stop_loss_multiplier is not None
                        else None
                    ),
                    entry_market_cap=(
                        Decimal(str(pos.entry_market_cap))
                        if pos.entry_market_cap is not None
                        else None
                    ),
                    exit_market_cap_target=exit_mc_target,
                    opened_at=pos.opened_at,
                    status=pos.status,
                )
            )

        return OpenPositionsResponse(positions=items)

    @staticmethod
    async def process_buy_signal(db: Session, request: InternalBuySignalRequest) -> None:
        """Receives a signal from the wallet listener and routes it by trading mode.

        PAPER: sends a Telegram alert with Copy Trade button.
        AUTO:  executes the swap immediately via Jupiter.
        """
        user = UserRepository.get_by_id(db, request.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User user_id={request.user_id} not found.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config or not config.bot_active:
            _logger.info(
                "[SIGNAL] user=%s token=%s — ignoré (bot inactif).",
                request.user_id, request.token_address[:8],
            )
            return

        if config.mode not in (TradingMode.PAPER, TradingMode.AUTO):
            _logger.info(
                "[SIGNAL] user=%s token=%s — ignoré (mode=%s non géré).",
                request.user_id, request.token_address[:8], config.mode,
            )
            return

        if (
            config.entry_market_cap is not None
            and request.market_cap is not None
            and request.market_cap > config.entry_market_cap
        ):
            _logger.info(
                "[SIGNAL] user=%s token=%s — ignoré (MC %s > seuil %s).",
                request.user_id, request.token_address[:8],
                request.market_cap, config.entry_market_cap,
            )
            return

        EventService.log(
            db,
            user_id=request.user_id,
            event_type="wallet_signal_received",
            payload={
                "user_id": str(request.user_id),
                "wallet_address": request.wallet_address,
                "token_address": request.token_address,
                "token_symbol": request.token_symbol,
                "entry_price": str(request.entry_price),
                "market_cap": str(request.market_cap) if request.market_cap else None,
                "source": request.source,
                "timestamp": request.timestamp.isoformat() if request.timestamp else None,
            },
        )
        db.commit()

        if config.mode == TradingMode.AUTO:
            from app.services.live_trading_service import execute_auto_buy, LiveTradingError
            try:
                await execute_auto_buy(db, request)
            except LiveTradingError as exc:
                _logger.error("[LIVE] user=%s token=%s — trade failed: %s",
                              request.user_id, request.token_address[:8], exc)
                token = request.token_symbol or request.token_address[:8]
                dispatch_sync(NotificationPayload(
                    telegram_id=user.telegram_id,
                    text=(
                        f"⚠️ *Auto trade échoué*\n"
                        f"Token: *{token}*\n"
                        f"Adresse: `{request.token_address}`\n\n"
                        f"{exc}"
                    ),
                ))
            return

        signal_id = str(uuid4())[:8]
        RedisService.set_pending_signal(signal_id, {
            "request": request.model_dump(mode="json"),
            "telegram_id": user.telegram_id,
        })

        dispatch_sync(
            NotificationPayload(
                telegram_id=user.telegram_id,
                text=_build_alert_text(request),
                reply_markup=_build_alert_keyboard(signal_id, request.token_address),
            )
        )

    @staticmethod
    async def process_sell_signal(db: Session, request: InternalSellSignalRequest) -> bool:
        """Receives a sell signal and closes the open position for this user+token.

        AUTO:   executes real Jupiter sell.
        PAPER:  closes paper position at current DexScreener price.
        MANUAL: notifies the user that the tracked wallet sold.

        Returns True if a position was found and processed, False otherwise.
        """
        user = UserRepository.get_by_id(db, request.user_id)
        if not user:
            return False

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            return False

        # Always process sell signals to close positions, regardless of bot_active.
        # If the tracked wallet exits, we must follow even if the bot was stopped.

        if config.mode == TradingMode.MANUAL:
            # Notify only — let the user decide
            position = PaperPositionRepository.get_open_by_user_and_token(
                db, request.user_id, request.token_address
            )
            if position:
                token = position.token_symbol or request.token_address[:8]
                dispatch_sync(NotificationPayload(
                    telegram_id=user.telegram_id,
                    text=(
                        f"⚠️ *Tracked wallet sold {token}*\n\n"
                        f"Address: `{request.token_address}`\n"
                        "The smart wallet exited this position.\n"
                        "_Close your position manually if you want to follow._"
                    ),
                    reply_markup={"inline_keyboard": [[
                        {"text": "📈 Positions", "callback_data": "vp"},
                    ]]},
                ))
            return position is not None

        if config.mode == TradingMode.AUTO:
            from app.services.live_trading_service import execute_auto_sell, LiveTradingError
            try:
                position = await execute_auto_sell(db, request.user_id, request.token_address)
                return position is not None
            except LiveTradingError as exc:
                _logger.error(
                    "[LIVE SELL] user=%s token=%s failed: %s",
                    request.user_id, request.token_address[:8], exc,
                )
                dispatch_sync(NotificationPayload(
                    telegram_id=user.telegram_id,
                    text=(
                        f"⚠️ *Auto sell failed*\n"
                        f"Token: `{request.token_address}`\n\n"
                        f"Reason: {exc}\n\n"
                        "_Close manually via /positions if needed._"
                    ),
                ))
                return False

        if config.mode == TradingMode.PAPER:
            position = PaperPositionRepository.get_open_by_user_and_token(
                db, request.user_id, request.token_address
            )
            if not position:
                return False

            # Try to get current price for accurate PnL
            from app.clients.market_data_client import get_token_market_data
            market_data = await get_token_market_data(request.token_address)
            current_price = market_data.price if market_data else None
            exit_price = Decimal(str(current_price)) if current_price else Decimal(str(position.entry_price))

            close_request = ClosePositionRequest(
                exit_price=exit_price,
                exit_market_cap=None,
                close_reason=CloseReason.WALLET_SOLD,
            )
            await PaperTradingService.close_position(db, position.id, close_request)
            return True

        return False

    @staticmethod
    def execute_copy_trade(
        db: Session,
        signal_id: str,
        telegram_id: int,
    ) -> SimulateBuyResponse:
        """Executes a copy trade from a pending signal.

        Called when the user clicks "Copy Trade" in the notification.
        The signal is consumed — provides native double-click protection.
        """
        data = RedisService.get_pending_signal(signal_id)
        if not data:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Signal not found, already used, or expired.",
            )

        if data["telegram_id"] != telegram_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied.",
            )

        RedisService.delete_pending_signal(signal_id)

        pending_request = InternalBuySignalRequest.model_validate(data["request"])
        buy_request = SimulateBuyRequest(
            token_address=pending_request.token_address,
            token_symbol=pending_request.token_symbol,
            entry_price=pending_request.entry_price,
            market_cap=pending_request.market_cap,
        )
        return PaperTradingService.simulate_buy(db, telegram_id, buy_request)

    @staticmethod
    def is_tp_hit(position: PaperPositionModel, current_price: Decimal) -> bool:
        if not position.take_profit_multiplier or not position.entry_price:
            return False
        tp_price = Decimal(str(position.entry_price)) * Decimal(str(position.take_profit_multiplier))
        return current_price >= tp_price

    @staticmethod
    def is_sl_hit(position: PaperPositionModel, current_price: Decimal) -> bool:
        if not position.stop_loss_multiplier or not position.entry_price:
            return False
        # stop_loss_multiplier stored as loss fraction (0.20 = 20% loss).
        # SL triggers when price drops by that fraction from entry.
        sl_price = Decimal(str(position.entry_price)) * (Decimal("1") - Decimal(str(position.stop_loss_multiplier)))
        return current_price <= sl_price

    @staticmethod
    def is_exit_mc_hit(position: PaperPositionModel, current_market_cap: Decimal) -> bool:
        if not position.exit_market_cap:
            return False
        return current_market_cap >= Decimal(str(position.exit_market_cap))


def _fmt(value: Decimal) -> str:
    return f"{float(value):.10f}".rstrip("0").rstrip(".")


def _fmt_mc(market_cap: Decimal) -> str:
    mc = float(market_cap)
    if mc >= 1_000_000:
        return f"${mc / 1_000_000:.2f}M"
    if mc >= 1_000:
        return f"${mc / 1_000:.1f}K"
    return f"${mc:.0f}"


def _short_wallet(address: str) -> str:
    if len(address) <= 10:
        return address
    return f"{address[:6]}...{address[-4:]}"


def _build_alert_keyboard(signal_id: str, token_address: str) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "🟢 Copy Trade", "callback_data": f"ct:{signal_id}"},
                {"text": "🔗 DexScreener", "url": f"{_DEX_BASE}/{token_address}"},
            ],
            [
                {"text": "📊 View positions", "callback_data": "vp"},
            ],
        ]
    }


def _build_position_keyboard(token_address: str) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "🔗 DexScreener", "url": f"{_DEX_BASE}/{token_address}"},
                {"text": "📊 Positions", "callback_data": "vp"},
            ]
        ]
    }



def _build_alert_text(request: InternalBuySignalRequest) -> str:
    token = request.token_symbol or "Unknown"
    price = _fmt(request.entry_price) + " SOL"
    mc = _fmt_mc(request.market_cap) if request.market_cap else "N/A"
    wallet = _short_wallet(request.wallet_address) if request.wallet_address else "Unknown"
    time_str = datetime.now(timezone.utc).strftime("%H:%M:%S")

    return (
        "🚀 *SMART WALLET BUY*\n\n"
        f"Wallet: `{wallet}`\n"
        f"Token: *{token}*\n"
        f"Address: `{request.token_address}`\n"
        f"Price: `{price}`\n"
        f"Market Cap: {mc}\n"
        f"Source: Wallet tracking\n"
        f"Time: {time_str} UTC"
    )


def _notify_opened(
    telegram_id: int,
    position: PaperPositionModel,
    take_profit_price: Decimal | None,
    stop_loss_price: Decimal | None,
) -> None:
    token = position.token_symbol or position.token_address[:8]
    lines = [
        "🟢 *Paper position opened*",
        f"Token: *{token}*",
        f"Address: `{position.token_address}`",
        f"Entry price: `{_fmt(Decimal(str(position.entry_price)))} SOL`",
        f"Amount: `{_fmt(Decimal(str(position.amount)))} SOL`",
    ]
    if take_profit_price and position.take_profit_multiplier:
        lines.append(
            f"Take Profit: `{_fmt(take_profit_price)} SOL`"
            f" (×{_fmt(Decimal(str(position.take_profit_multiplier)))})"
        )
    if stop_loss_price and position.stop_loss_multiplier:
        lines.append(
            f"Stop-Loss: `{_fmt(stop_loss_price)} SOL`"
            f" (-{_fmt(Decimal(str(position.stop_loss_multiplier)) * Decimal('100'))}%)"
        )
    dispatch_sync(
        NotificationPayload(
            telegram_id=telegram_id,
            text="\n".join(lines),
            reply_markup=_build_position_keyboard(position.token_address),
        )
    )


def _notify_closed(telegram_id: int, position: PaperPositionModel) -> None:
    token = position.token_symbol or position.token_address[:8]
    lines = [
        "🔴 *Paper position closed*",
        f"Token: *{token}*",
        f"Address: `{position.token_address}`",
    ]
    if position.pnl_percent is not None and position.pnl_absolute is not None:
        sign = "+" if position.pnl_percent >= 0 else ""
        pct = _fmt(Decimal(str(position.pnl_percent)))
        abs_val = _fmt(Decimal(str(position.pnl_absolute)))
        lines.append(f"PnL: `{sign}{pct}%` (`{sign}{abs_val} SOL`)")
    reason = _fmt_close_reason_en(position.close_reason)
    lines.append(f"Reason: {reason}")
    dispatch_sync(
        NotificationPayload(
            telegram_id=telegram_id,
            text="\n".join(lines),
            reply_markup=_build_position_keyboard(position.token_address),
        )
    )


def _fmt_close_reason_en(reason: str | None) -> str:
    mapping = {
        "tp_hit": "TP hit",
        "stop_loss_hit": "Stop-loss hit",
        "exit_mc_hit": "Exit MC hit",
        "manual_close": "manual close",
        "bot_stop": "bot stopped",
        "cancelled": "cancelled",
        "wallet_sold": "tracked wallet sold",
    }
    return mapping.get(reason or "", (reason or "closed").replace("_", " "))
