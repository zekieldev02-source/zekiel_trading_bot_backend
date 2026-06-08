import uuid

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.paper_trading_schema import (
    ClosePositionRequest,
    ClosePositionResponse,
    SimulateBuyRequest,
    SimulateBuyResponse,
)
from app.schemas.response_schema import ApiResponse
from app.services.paper_trading_service import PaperTradingService

router = APIRouter(prefix="/paper-trading", tags=["Paper Trading"])


@router.post("/users/{telegram_id}/simulate-buy", status_code=status.HTTP_201_CREATED)
def simulate_buy(
    telegram_id: int,
    request: SimulateBuyRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[SimulateBuyResponse]:
    result = PaperTradingService.simulate_buy(db, telegram_id, request)
    return ApiResponse.ok(data=result, message="Paper position opened successfully.")


@router.patch("/positions/{position_id}/close", status_code=status.HTTP_200_OK)
async def close_position(
    position_id: uuid.UUID,
    request: ClosePositionRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ClosePositionResponse]:
    result = await PaperTradingService.close_position(db, position_id, request)
    return ApiResponse.ok(data=result, message="Paper position closed successfully.")


@router.post("/signals/{signal_id}/execute", status_code=status.HTTP_201_CREATED)
def execute_copy_trade(
    signal_id: str,
    telegram_id: int = Body(..., embed=True),
    db: Session = Depends(get_db),
) -> ApiResponse[SimulateBuyResponse]:
    result = PaperTradingService.execute_copy_trade(db, signal_id, telegram_id)
    return ApiResponse.ok(data=result, message="Copy trade executed — paper position opened.")
