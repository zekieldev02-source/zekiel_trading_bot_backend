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
from app.services.trading.jupiter_client import JupiterError, get_quote, build_swap_tx
from app.services.trading.transaction_service import TransactionError, sign_and_send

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
        lines.append(f"Stop-Loss: ×{sl_multiplier:.2f}")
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
