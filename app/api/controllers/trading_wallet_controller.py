import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.response_schema import ApiResponse
from app.services.security.key_manager_service import KeyDecryptionError, KeyManagerService

router = APIRouter(prefix="/users", tags=["Trading Wallet"])


class TradingWalletResponse(BaseModel):
    public_key: str


class ExportWalletResponse(BaseModel):
    public_key: str
    private_key_bytes: str  # JSON array string, Phantom-compatible format


class ImportWalletRequest(BaseModel):
    private_key: str  # JSON int array "[1,2,...,64]" from Phantom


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


@router.post("/{telegram_id}/trading-wallet/import")
def import_trading_wallet(
    telegram_id: int,
    body: ImportWalletRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[TradingWalletResponse]:
    """Import an existing Solana wallet as the trading wallet.

    Overwrites any previously generated or imported wallet.
    Accepts JSON byte array format from Phantom: [1,2,...,64]
    """
    user = UserRepository.get_by_telegram_id(db, telegram_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    config = UserTradingConfigRepository.get_by_user_id(db, user.id)
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trading config not found.")

    try:
        public_key, encrypted_private_key = KeyManagerService.import_wallet(body.private_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    config.trading_wallet_public_key = public_key
    config.encrypted_private_key = encrypted_private_key
    UserTradingConfigRepository.update(db, config)
    db.commit()

    return ApiResponse.ok(
        data=TradingWalletResponse(public_key=public_key),
        message="Wallet imported successfully.",
    )


@router.get("/{telegram_id}/trading-wallet/export")
def export_trading_wallet(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[ExportWalletResponse]:
    """Export the trading wallet private key in Phantom-compatible format.

    Returns the full 64-byte keypair as a JSON array of integers.
    The caller must handle this data with extreme care and never store it in plain text.
    """
    user = UserRepository.get_by_telegram_id(db, telegram_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    config = UserTradingConfigRepository.get_by_user_id(db, user.id)
    if not config or not config.encrypted_private_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No trading wallet found. Use /generatewallet first.",
        )

    try:
        keypair = KeyManagerService.get_keypair(config.encrypted_private_key)
    except KeyDecryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to decrypt wallet: {exc}",
        )

    # Full 64-byte keypair as JSON int array (Phantom import format)
    private_key_bytes = json.dumps(list(bytes(keypair)))

    return ApiResponse.ok(
        data=ExportWalletResponse(
            public_key=config.trading_wallet_public_key,
            private_key_bytes=private_key_bytes,
        ),
        message="Handle with extreme care. Delete after use.",
    )
