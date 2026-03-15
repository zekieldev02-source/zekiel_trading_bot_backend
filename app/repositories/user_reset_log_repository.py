from sqlalchemy.orm import Session

from app.models.user_reset_log_model import UserResetLogModel


class UserResetLogRepository:
    """Accès base de données pour la table user_reset_logs."""

    @staticmethod
    def create(db: Session, log: UserResetLogModel) -> UserResetLogModel:
        """Persiste un nouveau log de reset en base."""
        db.add(log)
        db.flush()
        return log
