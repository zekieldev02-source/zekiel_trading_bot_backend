import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums.trading_mode import TradingMode


class ActiveUserResponse(BaseModel):
    user_id: uuid.UUID
    telegram_id: int
    wallet_address: str | None
    bot_active: bool
    mode: TradingMode


class ActiveUsersResponse(BaseModel):
    users: list[ActiveUserResponse]


class InternalSellSignalRequest(BaseModel):
    user_id: uuid.UUID
    wallet_address: str | None = Field(None, max_length=64)
    token_address: str = Field(..., max_length=64)
    source: str | None = None
    timestamp: datetime | None = None


class InternalBuySignalRequest(BaseModel):
    user_id: uuid.UUID
    wallet_address: str | None = Field(None, max_length=64)
    token_address: str = Field(..., max_length=64)
    token_symbol: str | None = Field(None, max_length=50)
    entry_price: Decimal = Field(..., gt=0)
    market_cap: Decimal | None = Field(None, gt=0)
    source: str | None = None
    timestamp: datetime | None = None
