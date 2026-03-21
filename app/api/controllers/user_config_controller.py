from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.response_schema import ApiResponse
from app.schemas.user_trading_config_schema import (
    UserTradingConfigResponse,
    UserTradingConfigUpdateRequest,
)
from app.services.reset_service import ResetService
from app.services.user_trading_config_service import UserTradingConfigService

router = APIRouter(prefix="/users", tags=["User Config"])


@router.get("/{telegram_id}/config")
def get_config(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[UserTradingConfigResponse]:
    config = UserTradingConfigService.get_config(db, telegram_id)
    return ApiResponse.ok(data=config)


@router.put("/{telegram_id}/config")
async def update_config(
    telegram_id: int,
    request: UserTradingConfigUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[UserTradingConfigResponse]:
    """Updates a user's trading configuration.

    Validates the Solana wallet via RPC if `wallet_address` is provided.
    Returns HTTP 400 if the wallet is syntactically invalid, does not exist,
    or has no transaction history on-chain.
    """
    config, warning = await UserTradingConfigService.update_config(db, telegram_id, request)
    return ApiResponse.ok(data=config, message=warning)


@router.post("/{telegram_id}/reset", status_code=status.HTTP_200_OK)
def reset_user(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    """Resets the user's configuration to defaults, deletes all paper positions, and logs the operation.

    The user account itself is preserved.
    """
    ResetService.reset_user(db, telegram_id)
    return ApiResponse.ok(data=None, message="User reset successfully.")
