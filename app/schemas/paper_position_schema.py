import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums.position_status import PositionStatus
from app.schemas.common_schema import OrmBaseSchema


class PositionsSummary(BaseModel):
    """Aggregated metrics across all of a user's positions."""

    open_count: int
    closed_count: int
    total_pnl_absolute: Decimal   # Sum of PnL for closed positions (in SOL)
    average_pnl_percent: Decimal  # Average PnL % for closed positions


class PositionsSummaryResponse(BaseModel):
    """Full /positions response: separate lists + global summary."""

    open_positions: list["PaperPositionResponse"]
    closed_positions: list["PaperPositionResponse"]
    summary: PositionsSummary


class PaperPositionCreateRequest(BaseModel):
    """Payload to open a new paper position."""

    token_address: str = Field(..., max_length=64)
    token_symbol: str | None = Field(None, max_length=50)
    entry_price: Decimal = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0)
    quantity: Decimal | None = Field(None, gt=0)
    entry_market_cap: Decimal | None = Field(None, gt=0)
    take_profit_multiplier: Decimal | None = Field(None, ge=Decimal("1.01"))
    opened_at: datetime | None = None


class PaperPositionCloseRequest(BaseModel):
    """Payload to close an existing paper position."""

    exit_price: Decimal = Field(..., gt=0)
    exit_market_cap: Decimal | None = Field(None, gt=0)
    closed_at: datetime | None = None
    close_reason: str | None = Field(None, max_length=50)


class PaperPositionResponse(OrmBaseSchema):
    """Full representation of a paper position returned by the API."""

    id: uuid.UUID
    user_id: uuid.UUID
    token_address: str
    token_symbol: str | None
    entry_price: Decimal
    exit_price: Decimal | None
    amount: Decimal
    quantity: Decimal | None
    entry_market_cap: Decimal | None
    exit_market_cap: Decimal | None
    take_profit_multiplier: Decimal | None
    status: PositionStatus
    opened_at: datetime
    closed_at: datetime | None
    close_reason: str | None
    pnl_absolute: Decimal | None
    pnl_percent: Decimal | None
    created_at: datetime
    updated_at: datetime
