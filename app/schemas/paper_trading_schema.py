import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums.close_reason import CloseReason
from app.core.enums.position_status import PositionStatus


class SimulateBuyRequest(BaseModel):
    token_address: str = Field(..., max_length=64)
    token_symbol: str | None = Field(None, max_length=50)
    entry_price: Decimal = Field(..., gt=0)
    market_cap: Decimal | None = Field(None, gt=0)


class SimulateBuyResponse(BaseModel):
    position_id: uuid.UUID
    token_address: str
    token_symbol: str | None
    entry_price: Decimal
    amount: Decimal
    quantity: Decimal
    take_profit_price: Decimal | None
    entry_market_cap: Decimal | None
    opened_at: datetime
    status: PositionStatus


class ClosePositionRequest(BaseModel):
    exit_price: Decimal = Field(..., gt=0)
    exit_market_cap: Decimal | None = Field(None, gt=0)
    close_reason: CloseReason = Field(CloseReason.MANUAL_CLOSE)


class OpenPositionForWorker(BaseModel):
    """OPEN position enriched for external workers.

    exit_market_cap_target comes from user_trading_configs.exit_market_cap,
    not from position.exit_market_cap which holds the actual value at close.
    """

    id: uuid.UUID
    user_id: uuid.UUID
    token_address: str
    token_symbol: str | None
    entry_price: Decimal
    amount: Decimal
    quantity: Decimal | None
    take_profit_multiplier: Decimal | None
    stop_loss_multiplier: Decimal | None
    entry_market_cap: Decimal | None
    exit_market_cap_target: Decimal | None
    opened_at: datetime
    status: PositionStatus


class OpenPositionsResponse(BaseModel):
    positions: list[OpenPositionForWorker]


class ClosePositionResponse(BaseModel):
    position_id: uuid.UUID
    token_address: str
    token_symbol: str | None
    entry_price: Decimal
    exit_price: Decimal
    amount: Decimal
    quantity: Decimal | None
    pnl_absolute: Decimal | None
    pnl_percent: Decimal | None
    close_reason: CloseReason
    opened_at: datetime
    closed_at: datetime
    status: PositionStatus
