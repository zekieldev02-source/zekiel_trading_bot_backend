import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.paper_position_schema import (
    PaperPositionCloseRequest,
    PaperPositionCreateRequest,
    PaperPositionResponse,
    PositionsSummaryResponse,
)
from app.schemas.response_schema import ApiResponse
from app.services.paper_position_service import PaperPositionService

router = APIRouter(prefix="/users", tags=["Paper Positions"])


@router.get("/{telegram_id}/positions/summary")
def get_positions_summary(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[PositionsSummaryResponse]:
    """Retourne les positions ouvertes et fermées avec un résumé PnL agrégé.

    - Positions ouvertes triées par opened_at DESC.
    - Positions fermées triées par closed_at DESC.
    - Résumé : open_count, closed_count, total_pnl_absolute, average_pnl_percent.
    """
    summary = PaperPositionService.get_positions_summary(db, telegram_id)
    return ApiResponse.ok(data=summary, message="Positions récupérées avec succès.")


@router.get("/{telegram_id}/positions")
def get_positions(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[list[PaperPositionResponse]]:
    """Récupère toutes les positions paper d'un utilisateur."""
    positions = PaperPositionService.get_positions(db, telegram_id)
    return ApiResponse.ok(data=positions)


@router.post("/{telegram_id}/positions", status_code=status.HTTP_201_CREATED)
def create_position(
    telegram_id: int,
    request: PaperPositionCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[PaperPositionResponse]:
    """Ouvre une nouvelle position paper pour un utilisateur."""
    position = PaperPositionService.create_position(db, telegram_id, request)
    return ApiResponse.ok(data=position, message="Position paper ouverte avec succès.")


@router.patch("/{telegram_id}/positions/{position_id}/close")
def close_position(
    telegram_id: int,
    position_id: uuid.UUID,
    request: PaperPositionCloseRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[PaperPositionResponse]:
    """Ferme une position paper existante et calcule le PnL."""
    position = PaperPositionService.close_position(db, telegram_id, position_id, request)
    return ApiResponse.ok(data=position, message="Position paper fermée avec succès.")


@router.delete("/{telegram_id}/positions", status_code=status.HTTP_200_OK)
def delete_all_positions(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    """Supprime toutes les positions paper d'un utilisateur."""
    PaperPositionService.delete_all_positions(db, telegram_id)
    return ApiResponse.ok(data=None, message="Toutes les positions paper ont été supprimées.")
