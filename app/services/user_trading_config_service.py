from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.mappers.user_trading_config_mapper import UserTradingConfigMapper
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.user_trading_config_schema import (
    UserTradingConfigResponse,
    UserTradingConfigUpdateRequest,
)
from app.services import wallet_validation_service


class UserTradingConfigService:

    @staticmethod
    def get_config(db: Session, telegram_id: int) -> UserTradingConfigResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with telegram_id={telegram_id} not found.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trading configuration not found for this user.",
            )

        return UserTradingConfigMapper.to_response(config)

    @staticmethod
    async def update_config(
        db: Session,
        telegram_id: int,
        request: UserTradingConfigUpdateRequest,
    ) -> tuple[UserTradingConfigResponse, str | None]:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with telegram_id={telegram_id} not found.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trading configuration not found for this user.",
            )

        warning: str | None = None
        if request.wallet_address is not None:
            is_valid, error_msg, warning = await wallet_validation_service.validate_wallet(
                request.wallet_address
            )
            if not is_valid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=error_msg,
                )

        updated_config = UserTradingConfigMapper.apply_update(config, request)
        UserTradingConfigRepository.update(db, updated_config)
        db.commit()
        db.refresh(updated_config)
        return UserTradingConfigMapper.to_response(updated_config), warning
