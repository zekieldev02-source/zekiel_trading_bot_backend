from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.mappers.user_trading_config_mapper import UserTradingConfigMapper
from app.models.user_reset_log_model import UserResetLogModel
from app.repositories.paper_position_repository import PaperPositionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.user_reset_log_repository import UserResetLogRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.services.event_service import EventService


class ResetService:

    @staticmethod
    def reset_user(db: Session, telegram_id: int) -> None:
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

        default_config = UserTradingConfigMapper.to_default_model(user.id)
        config.wallet_address = default_config.wallet_address
        config.trading_wallet_public_key = default_config.trading_wallet_public_key
        config.trade_amount = default_config.trade_amount
        config.tp_multiplier = default_config.tp_multiplier
        config.entry_market_cap = default_config.entry_market_cap
        config.exit_market_cap = default_config.exit_market_cap
        config.mode = default_config.mode
        config.bot_status = default_config.bot_status
        config.bot_active = default_config.bot_active
        UserTradingConfigRepository.update(db, config)

        PaperPositionRepository.delete_all_by_user_id(db, user.id)

        log = UserResetLogModel(
            user_id=user.id,
            reset_type="full_reset",
            details={"telegram_id": telegram_id},
        )
        UserResetLogRepository.create(db, log)

        EventService.log(
            db=db,
            user_id=user.id,
            event_type="user.reset",
            payload={"telegram_id": telegram_id, "reset_type": "full_reset"},
        )

        db.commit()
