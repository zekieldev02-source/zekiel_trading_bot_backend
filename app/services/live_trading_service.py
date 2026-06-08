"""Live trading service — AUTO mode execution engine.

Orchestrates the full buy flow for AUTO mode users:
  1. Validate user config (wallet, amount, active)
  2. Get Jupiter quote (SOL → token)
  3. Build swap transaction
  4. Decrypt keypair and sign
  5. Submit to Solana RPC
  6. Record position in DB
  7. Notify user via Telegram
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.enums.position_status import PositionStatus
from app.models.paper_position_model import PaperPositionModel
from app.repositories.paper_position_repository import PaperPositionRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.internal_schema import InternalBuySignalRequest
from app.services.event_service import EventService
from app.services.notification_service import NotificationPayload, dispatch_sync
from app.services.security.key_manager_service import KeyDecryptionError, KeyManagerService
from app.services.trading.jupiter_client import JupiterError, build_swap_tx, get_quote, get_quote_sell
from app.services.trading.transaction_service import TransactionError, get_sol_balance, sign_and_send

_logger = logging.getLogger(__name__)

_DEX_BASE = "https://dexscreener.com/solana"


class LiveTradingError(Exception):
    pass


async def execute_auto_buy(
    db: Session,
    request: InternalBuySignalRequest,
) -> PaperPositionModel:
    """Execute a live swap for an AUTO mode user.

    Validates config, runs Jupiter swap, records position, notifies user.

    Raises:
        LiveTradingError: If any step fails (config missing, Jupiter error,
                          RPC error, decryption error).
    """
    config = UserTradingConfigRepository.get_by_user_id(db, request.user_id)
    if not config:
        raise LiveTradingError(f"No trading config for user_id={request.user_id}")

    if not config.trading_wallet_public_key or not config.encrypted_private_key:
        raise LiveTradingError(
            f"User {request.user_id} has no trading wallet — call /generatewallet first."
        )

    if not config.trade_amount or config.trade_amount <= 0:
        raise LiveTradingError(f"User {request.user_id} has no trade amount configured.")

    existing = PaperPositionRepository.get_open_by_user_and_token(
        db, request.user_id, request.token_address
    )
    if existing:
        _logger.info(
            "[LIVE] user=%s token=%s — position already open, skipping.",
            request.user_id, request.token_address[:8],
        )
        return existing

    amount_sol = Decimal(str(config.trade_amount))
    tp_multiplier = Decimal(str(config.tp_multiplier)) if config.tp_multiplier else None
    sl_multiplier = Decimal(str(config.stop_loss_multiplier)) if config.stop_loss_multiplier else None

    _ESTIMATED_FEE_SOL = 0.005
    try:
        balance = await get_sol_balance(config.trading_wallet_public_key)
    except TransactionError as exc:
        raise LiveTradingError(f"Impossible de vérifier le solde du wallet: {exc}") from exc

    required = float(amount_sol) + _ESTIMATED_FEE_SOL
    if balance < required:
        raise LiveTradingError(
            f"Solde insuffisant — wallet: {balance:.4f} SOL, "
            f"requis: {required:.4f} SOL ({amount_sol} trade + ~{_ESTIMATED_FEE_SOL} frais).\n"
            f"Adresse: `{config.trading_wallet_public_key}`"
        )

    try:
        quote = await get_quote(
            output_mint=request.token_address,
            amount_sol=amount_sol,
        )
    except JupiterError as exc:
        raise LiveTradingError(f"Jupiter quote failed: {exc}") from exc

    try:
        tx_b64 = await build_swap_tx(
            quote_response=quote,
            user_public_key=config.trading_wallet_public_key,
        )
    except JupiterError as exc:
        raise LiveTradingError(f"Jupiter build tx failed: {exc}") from exc

    try:
        keypair = KeyManagerService.get_keypair(config.encrypted_private_key)
    except KeyDecryptionError as exc:
        raise LiveTradingError(f"Key decryption failed: {exc}") from exc

    try:
        txid = await sign_and_send(tx_b64, keypair)
    except TransactionError as exc:
        raise LiveTradingError(f"Transaction submission failed: {exc}") from exc

    quantity = (
        Decimal(str(quote.get("outAmount", 0))) / Decimal("1_000_000")
    )

    position = PaperPositionModel(
        user_id=request.user_id,
        token_address=request.token_address,
        token_symbol=request.token_symbol,
        entry_price=request.entry_price,
        amount=amount_sol,
        quantity=quantity,
        entry_market_cap=request.market_cap,
        take_profit_multiplier=tp_multiplier,
        stop_loss_multiplier=sl_multiplier,
        status=PositionStatus.OPEN,
        opened_at=datetime.now(timezone.utc),
        txid=txid,
    )

    PaperPositionRepository.create(db, position)

    EventService.log(
        db,
        user_id=request.user_id,
        event_type="live_position_opened",
        payload={
            "position_id": str(position.id),
            "token_address": request.token_address,
            "token_symbol": request.token_symbol,
            "entry_price": str(request.entry_price),
            "amount": str(amount_sol),
            "txid": txid,
        },
    )

    db.commit()
    db.refresh(position)

    _logger.info(
        "[LIVE] user=%s token=%s txid=%s — position opened.",
        request.user_id, request.token_address[:8], txid[:16],
    )

    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(db, request.user_id)
    if user:
        _notify_live_opened(user.telegram_id, request, txid, tp_multiplier, sl_multiplier)
    return position


async def execute_auto_sell(
    db: Session,
    user_id,
    token_address: str,
) -> PaperPositionModel | None:
    """Execute a live sell for an AUTO mode user when the tracked wallet sells.

    Finds the open position, queries the real on-chain balance, sells via Jupiter,
    and closes the position in DB.

    Returns the closed position, or None if no open position found.
    Raises LiveTradingError on execution failure.
    """
    position = PaperPositionRepository.get_open_by_user_and_token(db, user_id, token_address)
    if not position:
        _logger.info(
            "[LIVE SELL] user=%s token=%s — no open position, skipping.",
            user_id, token_address[:8],
        )
        return None

    config = UserTradingConfigRepository.get_by_user_id(db, user_id)
    if not config or not config.trading_wallet_public_key or not config.encrypted_private_key:
        raise LiveTradingError(f"User {user_id} has no trading wallet for sell.")

    if not position.quantity or position.quantity <= 0:
        _logger.warning(
            "[LIVE SELL] user=%s token=%s — quantity not stored, closing in DB only.",
            user_id, token_address[:8],
        )
        _close_position_db(db, position, exit_price=float(position.entry_price), txid=None)
        return position

    # Pump.fun tokens have 6 decimals — quantity * 1_000_000 = raw units
    raw_balance = int(Decimal(str(position.quantity)) * Decimal("1_000_000"))

    try:
        quote = await get_quote_sell(input_mint=token_address, raw_amount=raw_balance)
    except JupiterError as exc:
        raise LiveTradingError(f"Jupiter sell quote failed: {exc}") from exc

    try:
        tx_b64 = await build_swap_tx(quote_response=quote, user_public_key=config.trading_wallet_public_key)
    except JupiterError as exc:
        raise LiveTradingError(f"Jupiter build sell tx failed: {exc}") from exc

    try:
        keypair = KeyManagerService.get_keypair(config.encrypted_private_key)
    except KeyDecryptionError as exc:
        raise LiveTradingError(f"Key decryption failed: {exc}") from exc

    try:
        txid = await sign_and_send(tx_b64, keypair)
    except TransactionError as exc:
        raise LiveTradingError(f"Sell transaction failed: {exc}") from exc

    # exit_price = SOL received / tokens sold
    sol_received = Decimal(str(quote.get("outAmount", 0))) / Decimal("1_000_000_000")
    exit_price = float(sol_received / Decimal(str(position.quantity))) if position.quantity else float(position.entry_price)

    _close_position_db(db, position, exit_price=exit_price, txid=txid)

    _logger.info(
        "[LIVE SELL] user=%s token=%s txid=%s exit_price=%.10f",
        user_id, token_address[:8], txid[:16], exit_price,
    )

    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_id(db, user_id)
    if user:
        _notify_live_closed(user.telegram_id, token_address, position, exit_price, txid)

    return position


def _close_position_db(
    db: Session,
    position: PaperPositionModel,
    exit_price: float,
    txid: str | None,
) -> None:
    from app.core.enums.close_reason import CloseReason
    position.exit_price = exit_price
    position.close_reason = CloseReason.WALLET_SOLD.value
    position.status = PositionStatus.CLOSED
    position.closed_at = datetime.now(timezone.utc)
    if txid:
        position.txid = txid
    db.commit()
    db.refresh(position)


def _notify_live_closed(
    telegram_id: int,
    token_address: str,
    position: PaperPositionModel,
    exit_price: float,
    txid: str,
) -> None:
    token = position.token_symbol or token_address[:8]
    entry = float(position.entry_price)
    pnl_pct = ((exit_price - entry) / entry * 100) if entry > 0 else 0
    pnl_sign = "+" if pnl_pct >= 0 else ""

    lines = [
        "🔴 *Live position closed*",
        f"Token: *{token}*",
        f"Entry: `{entry:.10f}` SOL",
        f"Exit:  `{exit_price:.10f}` SOL",
        f"PnL:   *{pnl_sign}{pnl_pct:.1f}%*",
        f"Tx: `{txid}`",
    ]

    keyboard = {
        "inline_keyboard": [[
            {"text": "🔗 Solscan", "url": f"https://solscan.io/tx/{txid}"},
            {"text": "📈 Positions", "callback_data": "vp"},
        ]]
    }

    dispatch_sync(NotificationPayload(
        telegram_id=telegram_id,
        text="\n".join(lines),
        reply_markup=keyboard,
    ))


def _notify_live_opened(
    telegram_id: int,
    request: InternalBuySignalRequest,
    txid: str,
    tp_multiplier: Decimal | None,
    sl_multiplier: Decimal | None,
) -> None:
    token = request.token_symbol or request.token_address[:8]

    def _fmt(v: Decimal) -> str:
        return f"{float(v):.10f}".rstrip("0").rstrip(".")

    lines = [
        "🟢 *Live position opened*",
        f"Token: *{token}*",
        f"Address: `{request.token_address}`",
        f"Entry price: `{_fmt(request.entry_price)} SOL`",
    ]
    if tp_multiplier:
        lines.append(f"Take Profit: ×{tp_multiplier:.2f}")
    if sl_multiplier:
        lines.append(f"Stop-Loss: -{float(sl_multiplier) * 100:.0f}%")
    lines.append(f"Tx: `{txid}`")

    keyboard = {
        "inline_keyboard": [[
            {"text": "🔗 Explorer", "url": f"https://solscan.io/tx/{txid}"},
            {"text": "📊 Positions", "callback_data": "vp"},
        ]]
    }

    dispatch_sync(NotificationPayload(
        telegram_id=telegram_id,
        text="\n".join(lines),
        reply_markup=keyboard,
    ))
