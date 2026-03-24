from fastapi import APIRouter

from app.api.controllers import (
    health_controller,
    paper_position_controller,
    paper_trading_controller,
    trading_wallet_controller,
    user_config_controller,
    user_controller,
)
from app.api.controllers.internal import signal_controller, worker_controller

api_router = APIRouter()

api_router.include_router(health_controller.router)
api_router.include_router(user_controller.router)
api_router.include_router(user_config_controller.router)
api_router.include_router(paper_position_controller.router)
api_router.include_router(paper_trading_controller.router)
api_router.include_router(trading_wallet_controller.router)
api_router.include_router(worker_controller.router)
api_router.include_router(signal_controller.router)
