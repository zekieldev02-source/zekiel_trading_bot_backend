from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_internal_auth
from app.schemas.internal_schema import InternalBuySignalRequest, InternalSellSignalRequest
from app.schemas.response_schema import ApiResponse
from app.services.paper_trading_service import PaperTradingService

router = APIRouter(
    prefix="/internal",
    tags=["Internal — Workers"],
    dependencies=[Depends(require_internal_auth)],
)


@router.post("/signals/buy", status_code=status.HTTP_202_ACCEPTED)
async def process_buy_signal(
    request: InternalBuySignalRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    await PaperTradingService.process_buy_signal(db, request)
    return ApiResponse.ok(data=None, message="Signal received — alert sent to user.")


@router.post("/signals/sell", status_code=status.HTTP_202_ACCEPTED)
async def process_sell_signal(
    request: InternalSellSignalRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    found = await PaperTradingService.process_sell_signal(db, request)
    if not found:
        from fastapi import HTTPException
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No open position found.")
    return ApiResponse.ok(data=None, message="Sell signal processed.")
