import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum as SAEnum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums.bot_status import BotStatus
from app.core.enums.trading_mode import TradingMode
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user_model import UserModel


class UserTradingConfigModel(Base, TimestampMixin):
    __tablename__ = "user_trading_configs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    wallet_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trading_wallet_public_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    encrypted_private_key: Mapped[str | None] = mapped_column(String(256), nullable=True)

    trade_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    tp_multiplier: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    stop_loss_multiplier: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    entry_market_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    exit_market_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)

    mode: Mapped[TradingMode] = mapped_column(
        SAEnum(TradingMode, name="trading_mode", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=TradingMode.PAPER,
    )
    bot_status: Mapped[BotStatus] = mapped_column(
        SAEnum(BotStatus, name="bot_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=BotStatus.IDLE,
    )
    bot_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    user: Mapped["UserModel"] = relationship(
        "UserModel",
        back_populates="trading_config",
    )

    def __repr__(self) -> str:
        return f"<UserTradingConfigModel user_id={self.user_id} mode={self.mode} status={self.bot_status}>"
