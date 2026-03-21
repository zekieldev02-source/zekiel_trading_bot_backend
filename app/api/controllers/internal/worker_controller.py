from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_internal_auth
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.internal_schema import ActiveUserResponse, ActiveUsersResponse
from app.schemas.paper_trading_schema import OpenPositionsResponse
from app.schemas.response_schema import ApiResponse
from app.services.paper_trading_service import PaperTradingService

router = APIRouter(
    prefix="/internal",
    tags=["Internal — Workers"],
    dependencies=[Depends(require_internal_auth)],
)


@router.get("/users/active", status_code=status.HTTP_200_OK)
def get_active_users(
    db: Session = Depends(get_db),
) -> ApiResponse[ActiveUsersResponse]:
    configs = UserTradingConfigRepository.get_all_active(db)
    users = [
        ActiveUserResponse(
            user_id=cfg.user_id,
            telegram_id=cfg.user.telegram_id,
            wallet_address=cfg.wallet_address,
            bot_active=cfg.bot_active,
            mode=cfg.mode,
        )
        for cfg in configs
        if cfg.user is not None
    ]
    result = ActiveUsersResponse(users=users)
    return ApiResponse.ok(data=result, message=f"{len(users)} active user(s).")


@router.get("/positions/open", status_code=status.HTTP_200_OK)
def get_open_positions(
    db: Session = Depends(get_db),
) -> ApiResponse[OpenPositionsResponse]:
    result = PaperTradingService.get_open_positions_for_worker(db)
    return ApiResponse.ok(
        data=result,
        message=f"{len(result.positions)} open position(s).",
    )
