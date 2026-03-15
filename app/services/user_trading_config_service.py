from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.mappers.user_trading_config_mapper import UserTradingConfigMapper
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.user_trading_config_schema import (
    UserTradingConfigResponse,
    UserTradingConfigUpdateRequest,
)


class UserTradingConfigService:

    @staticmethod
    def get_config(db: Session, telegram_id: int) -> UserTradingConfigResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Configuration de trading introuvable pour cet utilisateur.",
            )

        return UserTradingConfigMapper.to_response(config)

    @staticmethod
    def update_config(
        db: Session,
        telegram_id: int,
        request: UserTradingConfigUpdateRequest,
    ) -> UserTradingConfigResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Configuration de trading introuvable pour cet utilisateur.",
            )

        updated_config = UserTradingConfigMapper.apply_update(config, request)
        UserTradingConfigRepository.update(db, updated_config)
        db.commit()
        db.refresh(updated_config)
        return UserTradingConfigMapper.to_response(updated_config)
