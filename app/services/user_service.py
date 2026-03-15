from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.mappers.user_mapper import UserMapper
from app.mappers.user_trading_config_mapper import UserTradingConfigMapper
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.user_schema import UserCreateRequest, UserResponse


class UserService:
    """Logique métier liée aux utilisateurs."""

    @staticmethod
    def create_user(db: Session, request: UserCreateRequest) -> UserResponse:
        """
        Crée un utilisateur s'il n'existe pas encore.
        Crée automatiquement sa configuration par défaut dans la même transaction.
        Lève une 409 si le telegram_id est déjà enregistré.
        """
        existing = UserRepository.get_by_telegram_id(db, request.telegram_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Un utilisateur avec telegram_id={request.telegram_id} existe déjà.",
            )

        user = UserMapper.to_model(request)
        UserRepository.create(db, user)

        # Création automatique de la config par défaut
        config = UserTradingConfigMapper.to_default_model(user.id)
        UserTradingConfigRepository.create(db, config)

        db.commit()
        db.refresh(user)
        return UserMapper.to_response(user)

    @staticmethod
    def get_user_by_telegram_id(db: Session, telegram_id: int) -> UserResponse:
        """
        Récupère un utilisateur par son telegram_id.
        Lève une 404 s'il n'existe pas.
        """
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )
        return UserMapper.to_response(user)

    @staticmethod
    def delete_user(db: Session, telegram_id: int) -> None:
        """
        Supprime un utilisateur et toutes ses données liées.
        La cascade est gérée par les relations SQLAlchemy.
        Lève une 404 s'il n'existe pas.
        """
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )
        UserRepository.delete(db, user)
        db.commit()
