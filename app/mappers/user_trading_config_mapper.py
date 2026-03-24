import uuid

from app.core.enums.bot_status import BotStatus
from app.core.enums.trading_mode import TradingMode
from app.models.user_trading_config_model import UserTradingConfigModel
from app.schemas.user_trading_config_schema import (
    UserTradingConfigResponse,
    UserTradingConfigUpdateRequest,
)


class UserTradingConfigMapper:

    @staticmethod
    def to_default_model(user_id: uuid.UUID) -> UserTradingConfigModel:
        return UserTradingConfigModel(
            user_id=user_id,
            mode=TradingMode.PAPER,
            bot_status=BotStatus.IDLE,
            bot_active=False,
            wallet_address=None,
            trading_wallet_public_key=None,
            trade_amount=None,
            tp_multiplier=None,
            stop_loss_multiplier=None,
            entry_market_cap=None,
            exit_market_cap=None,
        )

    @staticmethod
    def apply_update(
        model: UserTradingConfigModel,
        request: UserTradingConfigUpdateRequest,
    ) -> UserTradingConfigModel:
        update_data = request.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(model, field, value)
        return model

    @staticmethod
    def to_response(model: UserTradingConfigModel) -> UserTradingConfigResponse:
        return UserTradingConfigResponse.model_validate(model)
