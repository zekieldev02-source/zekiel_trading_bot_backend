from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.response_schema import ApiResponse
from app.services.security.key_manager_service import KeyManagerService

router = APIRouter(prefix="/users", tags=["Trading Wallet"])


class TradingWalletResponse(BaseModel):
    public_key: str


@router.post(
    "/{telegram_id}/trading-wallet",
    status_code=status.HTTP_201_CREATED,
)
def generate_trading_wallet(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[TradingWalletResponse]:
    """Generate a dedicated trading wallet for auto mode.

    If a wallet already exists for this user, returns it without regenerating.
    """
    user = UserRepository.get_by_telegram_id(db, telegram_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User telegram_id={telegram_id} not found.",
        )

    config = UserTradingConfigRepository.get_by_user_id(db, user.id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trading config not found for this user.",
        )

    if config.trading_wallet_public_key:
        return ApiResponse.ok(
            data=TradingWalletResponse(public_key=config.trading_wallet_public_key),
            message="Wallet already exists.",
        )

    public_key, encrypted_private_key = KeyManagerService.generate_wallet()
    config.trading_wallet_public_key = public_key
    config.encrypted_private_key = encrypted_private_key
    UserTradingConfigRepository.update(db, config)
    db.commit()

    return ApiResponse.ok(
        data=TradingWalletResponse(public_key=public_key),
        message="Trading wallet generated successfully.",
    )
