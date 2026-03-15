import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums.bot_status import BotStatus
from app.core.enums.trading_mode import TradingMode
from app.schemas.common_schema import OrmBaseSchema


class UserTradingConfigUpdateRequest(BaseModel):
    """
    Payload pour mettre à jour la configuration de trading.
    Tous les champs sont optionnels : on ne met à jour que ce qui est fourni.
    """

    wallet_address: str | None = Field(None, max_length=64)
    trading_wallet_public_key: str | None = Field(None, max_length=64)
    trade_amount: Decimal | None = Field(None, gt=0)
    tp_multiplier: Decimal | None = Field(None, ge=Decimal("1.01"))
    entry_market_cap: Decimal | None = Field(None, gt=0)
    exit_market_cap: Decimal | None = Field(None, gt=0)
    mode: TradingMode | None = None
    bot_status: BotStatus | None = None
    bot_active: bool | None = None


class UserTradingConfigResponse(OrmBaseSchema):
    """Représentation complète de la configuration de trading d'un utilisateur."""

    id: uuid.UUID
    user_id: uuid.UUID
    wallet_address: str | None
    trading_wallet_public_key: str | None
    trade_amount: Decimal | None
    tp_multiplier: Decimal | None
    entry_market_cap: Decimal | None
    exit_market_cap: Decimal | None
    mode: TradingMode
    bot_status: BotStatus
    bot_active: bool
    created_at: datetime
    updated_at: datetime
