import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.user_model import UserModel


class UserResetLogModel(Base):
    """
    Trace chaque opération de reset effectuée sur un utilisateur.
    Pas de updated_at : un log ne se modifie jamais.
    """

    __tablename__ = "user_reset_logs"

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

    reset_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relation
    user: Mapped["UserModel"] = relationship(
        "UserModel",
        back_populates="reset_logs",
    )

    def __repr__(self) -> str:
        return f"<UserResetLogModel id={self.id} user_id={self.user_id} type={self.reset_type}>"
