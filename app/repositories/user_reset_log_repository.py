from sqlalchemy.orm import Session

from app.models.user_reset_log_model import UserResetLogModel


class UserResetLogRepository:

    @staticmethod
    def create(db: Session, log: UserResetLogModel) -> UserResetLogModel:
        db.add(log)
        db.flush()
        return log
