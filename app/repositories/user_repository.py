import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user_model import UserModel


class UserRepository:
    """Accès base de données pour la table users."""

    @staticmethod
    def get_by_telegram_id(db: Session, telegram_id: int) -> UserModel | None:
        """Récupère un utilisateur par son telegram_id."""
        stmt = select(UserModel).where(UserModel.telegram_id == telegram_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def get_by_id(db: Session, user_id: uuid.UUID) -> UserModel | None:
        """Récupère un utilisateur par son UUID interne."""
        stmt = select(UserModel).where(UserModel.id == user_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def create(db: Session, user: UserModel) -> UserModel:
        """Persiste un nouvel utilisateur en base."""
        db.add(user)
        db.flush()
        return user

    @staticmethod
    def delete(db: Session, user: UserModel) -> None:
        """Supprime un utilisateur et ses données liées (cascade définie sur le model)."""
        db.delete(user)
        db.flush()
