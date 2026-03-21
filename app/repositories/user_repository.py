import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user_model import UserModel


class UserRepository:

    @staticmethod
    def get_by_telegram_id(db: Session, telegram_id: int) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.telegram_id == telegram_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def get_by_id(db: Session, user_id: uuid.UUID) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.id == user_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def create(db: Session, user: UserModel) -> UserModel:
        db.add(user)
        db.flush()
        return user

    @staticmethod
    def delete(db: Session, user: UserModel) -> None:
        """Deletes a user and cascades to all related data (cascade defined on the model)."""
        db.delete(user)
        db.flush()
