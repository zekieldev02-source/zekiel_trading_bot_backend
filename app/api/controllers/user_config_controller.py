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
    """Récupère la configuration de trading d'un utilisateur."""
    config = UserTradingConfigService.get_config(db, telegram_id)
    return ApiResponse.ok(data=config)


@router.put("/{telegram_id}/config")
def update_config(
    telegram_id: int,
    request: UserTradingConfigUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[UserTradingConfigResponse]:
    """Met à jour la configuration de trading d'un utilisateur."""
    config = UserTradingConfigService.update_config(db, telegram_id, request)
    return ApiResponse.ok(data=config, message="Configuration mise à jour avec succès.")


@router.post("/{telegram_id}/reset", status_code=status.HTTP_200_OK)
def reset_user(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    """
    Remet la configuration utilisateur à ses valeurs par défaut,
    supprime toutes les positions paper et enregistre l'opération.
    L'utilisateur lui-même est conservé.
    """
    ResetService.reset_user(db, telegram_id)
    return ApiResponse.ok(data=None, message="Utilisateur réinitialisé avec succès.")
