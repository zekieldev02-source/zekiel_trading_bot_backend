import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.user_trading_config_model import UserTradingConfigModel


class UserTradingConfigRepository:

    @staticmethod
    def get_by_user_id(db: Session, user_id: uuid.UUID) -> UserTradingConfigModel | None:
        stmt = select(UserTradingConfigModel).where(
            UserTradingConfigModel.user_id == user_id
        )
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def get_by_user_ids(
        db: Session, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, UserTradingConfigModel]:
        """Loads configs for multiple users in a single SQL IN query."""
        if not user_ids:
            return {}
        stmt = select(UserTradingConfigModel).where(
            UserTradingConfigModel.user_id.in_(user_ids)
        )
        return {
            config.user_id: config
            for config in db.execute(stmt).scalars().all()
        }

    @staticmethod
    def get_all_active(db: Session) -> list[UserTradingConfigModel]:
        stmt = (
            select(UserTradingConfigModel)
            .where(UserTradingConfigModel.bot_active == True)  # noqa: E712
            .options(joinedload(UserTradingConfigModel.user))
        )
        return list(db.execute(stmt).scalars().unique().all())

    @staticmethod
    def create(db: Session, config: UserTradingConfigModel) -> UserTradingConfigModel:
        db.add(config)
        db.flush()
        return config

    @staticmethod
    def update(db: Session, config: UserTradingConfigModel) -> UserTradingConfigModel:
        db.flush()
        return config
