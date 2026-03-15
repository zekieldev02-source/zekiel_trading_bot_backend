import uuid
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.paper_position_model import PaperPositionModel
    from app.models.user_event_model import UserEventModel
    from app.models.user_reset_log_model import UserResetLogModel
    from app.models.user_trading_config_model import UserTradingConfigModel


class UserModel(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        unique=True,
        nullable=False,
    )
    telegram_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relations
    trading_config: Mapped["UserTradingConfigModel"] = relationship(
        "UserTradingConfigModel",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    paper_positions: Mapped[list["PaperPositionModel"]] = relationship(
        "PaperPositionModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    reset_logs: Mapped[list["UserResetLogModel"]] = relationship(
        "UserResetLogModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    events: Mapped[list["UserEventModel"]] = relationship(
        "UserEventModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<UserModel id={self.id} telegram_id={self.telegram_id}>"
