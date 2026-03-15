import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums.position_status import PositionStatus
from app.schemas.common_schema import OrmBaseSchema


class PositionsSummary(BaseModel):
    """Métriques agrégées sur l'ensemble des positions d'un utilisateur."""

    open_count: int
    closed_count: int
    total_pnl_absolute: Decimal   # Somme des PnL des positions fermées (en SOL)
    average_pnl_percent: Decimal  # Moyenne des PnL % des positions fermées


class PositionsSummaryResponse(BaseModel):
    """Réponse complète /positions : listes séparées + résumé global."""

    open_positions: list["PaperPositionResponse"]
    closed_positions: list["PaperPositionResponse"]
    summary: PositionsSummary


# ------------------------------------------------------------------ #
#  CRUD positions
# ------------------------------------------------------------------ #


class PaperPositionCreateRequest(BaseModel):
    """Payload pour ouvrir une nouvelle position paper."""

    token_address: str = Field(..., max_length=64)
    token_symbol: str | None = Field(None, max_length=50)
    entry_price: Decimal = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0)
    quantity: Decimal | None = Field(None, gt=0)
    entry_market_cap: Decimal | None = Field(None, gt=0)
    take_profit_multiplier: Decimal | None = Field(None, ge=Decimal("1.01"))
    opened_at: datetime | None = None


class PaperPositionCloseRequest(BaseModel):
    """Payload pour fermer une position paper existante."""

    exit_price: Decimal = Field(..., gt=0)
    exit_market_cap: Decimal | None = Field(None, gt=0)
    closed_at: datetime | None = None
    close_reason: str | None = Field(None, max_length=50)


class PaperPositionResponse(OrmBaseSchema):
    """Représentation complète d'une position paper retournée par l'API."""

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
