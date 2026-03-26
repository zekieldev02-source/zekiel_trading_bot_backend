import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums.position_status import PositionStatus
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user_model import UserModel


class PaperPositionModel(Base, TimestampMixin):
    __tablename__ = "paper_positions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    token_address: Mapped[str] = mapped_column(String(64), nullable=False)
    token_symbol: Mapped[str | None] = mapped_column(String(50), nullable=True)

    entry_price: Mapped[Decimal] = mapped_column(Numeric(28, 12), nullable=False)
    exit_price: Mapped[Decimal | None] = mapped_column(Numeric(28, 12), nullable=True)

    amount: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(28, 12), nullable=True)

    entry_market_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    exit_market_cap: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    take_profit_multiplier: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    stop_loss_multiplier: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)

    status: Mapped[PositionStatus] = mapped_column(
        SAEnum(PositionStatus, name="position_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=PositionStatus.OPEN,
    )

    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    close_reason: Mapped[str | None] = mapped_column(String(50), nullable=True)

    pnl_absolute: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    pnl_percent: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)

    txid: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user: Mapped["UserModel"] = relationship(
        "UserModel",
        back_populates="paper_positions",
    )

    def __repr__(self) -> str:
        return f"<PaperPositionModel id={self.id} token={self.token_symbol} status={self.status}>"
