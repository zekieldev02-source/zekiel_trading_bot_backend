import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.paper_trading_schema import (
    ClosePositionRequest,
    ClosePositionResponse,
    OpenPositionsResponse,
    SimulateBuyRequest,
    SimulateBuyResponse,
)
from app.schemas.response_schema import ApiResponse
from app.services.paper_trading_service import PaperTradingService

router = APIRouter(prefix="/paper-trading", tags=["Paper Trading"])


@router.get("/positions/open", status_code=status.HTTP_200_OK)
def get_open_positions(
    db: Session = Depends(get_db),
) -> ApiResponse[OpenPositionsResponse]:
    result = PaperTradingService.get_open_positions_for_worker(db)
    return ApiResponse.ok(
        data=result,
        message=f"{len(result.positions)} position(s) ouverte(s).",
    )


@router.post("/users/{telegram_id}/simulate-buy", status_code=status.HTTP_201_CREATED)
def simulate_buy(
    telegram_id: int,
    request: SimulateBuyRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulateBuyResponse]:
    result = PaperTradingService.simulate_buy(db, telegram_id, request)
    return ApiResponse.ok(data=result, message="Position paper ouverte avec succès.")


@router.patch("/positions/{position_id}/close", status_code=status.HTTP_200_OK)
def close_position(
    position_id: uuid.UUID,
    request: ClosePositionRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ClosePositionResponse]:
    result = PaperTradingService.close_position(db, position_id, request)
    return ApiResponse.ok(data=result, message="Position paper fermée avec succès.")
