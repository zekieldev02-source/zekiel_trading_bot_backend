from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.mappers.user_mapper import UserMapper
from app.mappers.user_trading_config_mapper import UserTradingConfigMapper
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.user_schema import UserCreateRequest, UserResponse


class UserService:

    @staticmethod
    def create_user(db: Session, request: UserCreateRequest) -> UserResponse:
        """Creates a user if they don't exist yet, along with their default trading config.

        Raises 409 if the telegram_id is already registered.
        """
        existing = UserRepository.get_by_telegram_id(db, request.telegram_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A user with telegram_id={request.telegram_id} already exists.",
            )

        user = UserMapper.to_model(request)
        UserRepository.create(db, user)

        config = UserTradingConfigMapper.to_default_model(user.id)
        UserTradingConfigRepository.create(db, config)

        db.commit()
        db.refresh(user)
        return UserMapper.to_response(user)

    @staticmethod
    def get_user_by_telegram_id(db: Session, telegram_id: int) -> UserResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with telegram_id={telegram_id} not found.",
            )
        return UserMapper.to_response(user)

    @staticmethod
    def delete_user(db: Session, telegram_id: int) -> None:
        """Deletes a user and all related data (cascade handled by SQLAlchemy relationships).

        Raises 404 if the user does not exist.
        """
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with telegram_id={telegram_id} not found.",
            )
        UserRepository.delete(db, user)
        db.commit()
