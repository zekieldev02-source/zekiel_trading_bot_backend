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
    """Returns open and closed positions with an aggregated PnL summary.

    Open positions sorted by opened_at DESC, closed by closed_at DESC.
    Summary includes: open_count, closed_count, total_pnl_absolute, average_pnl_percent.
    """
    summary = PaperPositionService.get_positions_summary(db, telegram_id)
    return ApiResponse.ok(data=summary, message="Positions retrieved successfully.")


@router.get("/{telegram_id}/positions")
def get_positions(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[list[PaperPositionResponse]]:
    positions = PaperPositionService.get_positions(db, telegram_id)
    return ApiResponse.ok(data=positions)


@router.post("/{telegram_id}/positions", status_code=status.HTTP_201_CREATED)
def create_position(
    telegram_id: int,
    request: PaperPositionCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[PaperPositionResponse]:
    position = PaperPositionService.create_position(db, telegram_id, request)
    return ApiResponse.ok(data=position, message="Paper position opened successfully.")


@router.patch("/{telegram_id}/positions/{position_id}/close")
def close_position(
    telegram_id: int,
    position_id: uuid.UUID,
    request: PaperPositionCloseRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[PaperPositionResponse]:
    position = PaperPositionService.close_position(db, telegram_id, position_id, request)
    return ApiResponse.ok(data=position, message="Paper position closed successfully.")


@router.delete("/{telegram_id}/positions", status_code=status.HTTP_200_OK)
def delete_all_positions(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    PaperPositionService.delete_all_positions(db, telegram_id)
    return ApiResponse.ok(data=None, message="All paper positions deleted.")
