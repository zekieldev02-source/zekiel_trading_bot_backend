import uuid
from datetime import datetime, timezone
from decimal import Decimal

from app.core.enums.close_reason import CloseReason
from app.core.enums.position_status import PositionStatus
from app.models.paper_position_model import PaperPositionModel
from app.schemas.paper_position_schema import (
    PaperPositionCloseRequest,
    PaperPositionCreateRequest,
    PaperPositionResponse,
)
from app.schemas.paper_trading_schema import ClosePositionResponse, SimulateBuyResponse


class PaperPositionMapper:

    @staticmethod
    def to_model(request: PaperPositionCreateRequest, user_id: uuid.UUID) -> PaperPositionModel:
        return PaperPositionModel(
            user_id=user_id,
            token_address=request.token_address,
            token_symbol=request.token_symbol,
            entry_price=request.entry_price,
            amount=request.amount,
            quantity=request.quantity,
            entry_market_cap=request.entry_market_cap,
            take_profit_multiplier=request.take_profit_multiplier,
            opened_at=request.opened_at or datetime.now(timezone.utc),
            status=PositionStatus.OPEN,
        )

    @staticmethod
    def apply_close(
        model: PaperPositionModel,
        request: PaperPositionCloseRequest,
    ) -> PaperPositionModel:
        model.exit_price = request.exit_price
        model.exit_market_cap = request.exit_market_cap
        model.closed_at = request.closed_at or datetime.now(timezone.utc)
        model.close_reason = request.close_reason
        model.status = PositionStatus.CLOSED
        return model

    @staticmethod
    def to_response(model: PaperPositionModel) -> PaperPositionResponse:
        return PaperPositionResponse.model_validate(model)

    @staticmethod
    def to_simulate_buy_response(
        model: PaperPositionModel,
        take_profit_price: Decimal | None,
    ) -> SimulateBuyResponse:
        return SimulateBuyResponse(
            position_id=model.id,
            token_address=model.token_address,
            token_symbol=model.token_symbol,
            entry_price=model.entry_price,
            amount=model.amount,
            quantity=model.quantity,
            take_profit_price=take_profit_price,
            entry_market_cap=model.entry_market_cap,
            opened_at=model.opened_at,
            status=model.status,
        )

    @staticmethod
    def to_close_position_response(model: PaperPositionModel) -> ClosePositionResponse:
        return ClosePositionResponse(
            position_id=model.id,
            token_address=model.token_address,
            token_symbol=model.token_symbol,
            entry_price=model.entry_price,
            exit_price=model.exit_price,
            amount=model.amount,
            quantity=model.quantity,
            pnl_absolute=model.pnl_absolute,
            pnl_percent=model.pnl_percent,
            close_reason=CloseReason(model.close_reason),
            opened_at=model.opened_at,
            closed_at=model.closed_at,
            status=model.status,
        )
