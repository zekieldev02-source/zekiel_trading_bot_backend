import asyncio
import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal

from app.clients.market_data_client import TokenMarketData, get_multiple_tokens_market_data
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.enums.close_reason import CloseReason
from app.models.paper_position_model import PaperPositionModel
from app.models.user_trading_config_model import UserTradingConfigModel
from app.repositories.paper_position_repository import PaperPositionRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.paper_trading_schema import ClosePositionRequest, ClosePositionResponse
from app.services.paper_trading_service import PaperTradingService

logger = logging.getLogger(__name__)


@dataclass
class _CloseCandidate:
    position_id: uuid.UUID
    token_symbol: str | None
    close_reason: CloseReason
    exit_price: Decimal
    exit_market_cap: Decimal | None


async def run() -> None:
    logger.info(
        "Paper trading worker started (interval: %ss).",
        settings.WORKER_INTERVAL_SECONDS,
    )
    while True:
        try:
            await _tick()
        except Exception:
            logger.exception("Unexpected error in worker — cycle skipped.")
        await asyncio.sleep(settings.WORKER_INTERVAL_SECONDS)


async def _tick() -> None:
    with SessionLocal() as db:
        open_positions = PaperPositionRepository.get_all_open(db)
        if not open_positions:
            return

        user_ids = list({pos.user_id for pos in open_positions})
        configs = UserTradingConfigRepository.get_by_user_ids(db, user_ids)

        unique_tokens = list({pos.token_address for pos in open_positions})
        market_data_map = await get_multiple_tokens_market_data(unique_tokens)

        if not market_data_map:
            logger.debug(
                "No market data available (%d tokens) — cycle skipped.",
                len(unique_tokens),
            )
            return

        candidates: list[_CloseCandidate] = []

        for position in open_positions:
            market_data = market_data_map.get(position.token_address)
            if market_data is None:
                logger.debug(
                    "Price unavailable for %s (%s) — position skipped.",
                    position.token_symbol or position.token_address,
                    position.id,
                )
                continue

            config = configs.get(position.user_id)
            if config is None:
                logger.warning(
                    "Config not found for user_id=%s (position %s) — skipped.",
                    position.user_id,
                    position.id,
                )
                continue

            candidate = _evaluate(position, market_data, config)
            if candidate is not None:
                candidates.append(candidate)

        if not candidates:
            return

        items = [
            (
                c.position_id,
                ClosePositionRequest(
                    exit_price=c.exit_price,
                    exit_market_cap=c.exit_market_cap,
                    close_reason=c.close_reason,
                ),
            )
            for c in candidates
        ]

        try:
            responses = await PaperTradingService.close_multiple_positions(db, items)
        except Exception:
            logger.exception(
                "Error during batch close (%d positions) — tick skipped.",
                len(candidates),
            )
            return

        for response in responses:
            logger.info(
                "Position %s (%s) auto-closed — %s | PnL: %s SOL (%s%%)",
                response.position_id,
                response.token_symbol or response.token_address,
                response.close_reason.value,
                response.pnl_absolute,
                response.pnl_percent,
            )
            _on_position_closed(response)


def _evaluate(
    position: PaperPositionModel,
    market_data: TokenMarketData,
    config: UserTradingConfigModel,
) -> _CloseCandidate | None:
    current_price = market_data.price
    current_mc = market_data.market_cap

    close_reason: CloseReason | None = None

    if PaperTradingService.is_tp_hit(position, current_price):
        close_reason = CloseReason.TP_HIT
    elif PaperTradingService.is_sl_hit(position, current_price):
        close_reason = CloseReason.STOP_LOSS_HIT
    elif (
        config.exit_market_cap is not None
        and current_mc is not None
        and current_mc >= Decimal(str(config.exit_market_cap))
    ):
        close_reason = CloseReason.EXIT_MC_HIT

    if close_reason is None:
        return None

    return _CloseCandidate(
        position_id=position.id,
        token_symbol=position.token_symbol,
        close_reason=close_reason,
        exit_price=current_price,
        exit_market_cap=current_mc,
    )


def _on_position_closed(response: ClosePositionResponse) -> None:
    pass


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    asyncio.run(run())
