import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums.position_status import PositionStatus
from app.core.enums.trading_mode import TradingMode
from app.mappers.paper_position_mapper import PaperPositionMapper
from app.models.paper_position_model import PaperPositionModel
from app.repositories.paper_position_repository import PaperPositionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.user_trading_config_repository import UserTradingConfigRepository
from app.schemas.paper_trading_schema import (
    ClosePositionRequest,
    ClosePositionResponse,
    OpenPositionForWorker,
    OpenPositionsResponse,
    SimulateBuyRequest,
    SimulateBuyResponse,
)
from app.services.event_service import EventService


class PaperTradingService:

    @staticmethod
    def simulate_buy(
        db: Session,
        telegram_id: int,
        request: SimulateBuyRequest,
    ) -> SimulateBuyResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur telegram_id={telegram_id} introuvable.",
            )

        config = UserTradingConfigRepository.get_by_user_id(db, user.id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Configuration de trading introuvable pour cet utilisateur.",
            )

        if not config.bot_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Le bot n'est pas actif. Activez-le avec /startbot avant de trader.",
            )

        if config.mode != TradingMode.PAPER:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="L'utilisateur n'est pas en mode paper trading.",
            )

        if not config.wallet_address:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Aucun wallet suivi configuré. Utilisez /setwallet.",
            )

        if not config.trade_amount:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Aucun montant de trade configuré. Utilisez /setamount.",
            )

        existing = PaperPositionRepository.get_open_by_user_and_token(
            db, user.id, request.token_address
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Une position ouverte existe déjà pour le token {request.token_address}. "
                    "Fermez-la avant d'en ouvrir une nouvelle."
                ),
            )

        if (
            config.entry_market_cap is not None
            and request.market_cap is not None
            and request.market_cap > config.entry_market_cap
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Signal refusé : market cap du token ({request.market_cap}) "
                    f"dépasse le seuil d'entrée configuré ({config.entry_market_cap})."
                ),
            )

        trade_amount = Decimal(str(config.trade_amount))
        quantity = (trade_amount / request.entry_price).quantize(Decimal("0.000000000001"))

        tp_multiplier = Decimal(str(config.tp_multiplier)) if config.tp_multiplier else None
        take_profit_price = (
            (request.entry_price * tp_multiplier).quantize(Decimal("0.000000000001"))
            if tp_multiplier
            else None
        )

        position = PaperPositionModel(
            user_id=user.id,
            token_address=request.token_address,
            token_symbol=request.token_symbol,
            entry_price=request.entry_price,
            amount=trade_amount,
            quantity=quantity,
            entry_market_cap=request.market_cap,
            take_profit_multiplier=tp_multiplier,
            status=PositionStatus.OPEN,
            opened_at=datetime.now(timezone.utc),
        )

        try:
            PaperPositionRepository.create(db, position)

            EventService.log(
                db,
                user_id=user.id,
                event_type="paper_position_opened",
                payload={
                    "position_id": str(position.id),
                    "token_address": request.token_address,
                    "token_symbol": request.token_symbol,
                    "entry_price": str(request.entry_price),
                    "amount": str(trade_amount),
                    "quantity": str(quantity),
                    "market_cap": str(request.market_cap) if request.market_cap else None,
                },
            )

            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Une position ouverte existe déjà pour le token {request.token_address}. "
                    "Fermez-la avant d'en ouvrir une nouvelle."
                ),
            )

        db.refresh(position)
        return PaperPositionMapper.to_simulate_buy_response(position, take_profit_price)

    @staticmethod
    def _apply_close(
        db: Session,
        position_id: uuid.UUID,
        request: ClosePositionRequest,
    ) -> PaperPositionModel:
        """Applique la fermeture et calcule le PnL sans committer.

        Utilisé par close_position et close_multiple_positions.
        """
        position = PaperPositionRepository.get_by_id(db, position_id)
        if not position:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Position paper id={position_id} introuvable.",
            )

        if position.status != PositionStatus.OPEN:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"La position est déjà {position.status.value}, impossible de la fermer.",
            )

        pnl_absolute: Decimal | None = None
        pnl_percent: Decimal | None = None

        if position.quantity and position.quantity > 0:
            pnl_absolute = (
                (request.exit_price - position.entry_price) * position.quantity
            ).quantize(Decimal("0.00000001"))

        if position.entry_price > 0:
            pnl_percent = (
                (request.exit_price - position.entry_price)
                / position.entry_price
                * Decimal("100")
            ).quantize(Decimal("0.0001"))

        position.exit_price = request.exit_price
        position.exit_market_cap = request.exit_market_cap
        position.close_reason = request.close_reason.value
        position.closed_at = datetime.now(timezone.utc)
        position.pnl_absolute = pnl_absolute
        position.pnl_percent = pnl_percent
        position.status = PositionStatus.CLOSED

        PaperPositionRepository.update(db, position)

        EventService.log(
            db,
            user_id=position.user_id,
            event_type="paper_position_closed",
            payload={
                "position_id": str(position.id),
                "token_address": position.token_address,
                "token_symbol": position.token_symbol,
                "entry_price": str(position.entry_price),
                "exit_price": str(request.exit_price),
                "pnl_absolute": str(pnl_absolute) if pnl_absolute is not None else None,
                "pnl_percent": str(pnl_percent) if pnl_percent is not None else None,
                "close_reason": request.close_reason.value,
            },
        )

        return position

    @staticmethod
    def close_position(
        db: Session,
        position_id: uuid.UUID,
        request: ClosePositionRequest,
    ) -> ClosePositionResponse:
        position = PaperTradingService._apply_close(db, position_id, request)
        db.commit()
        db.refresh(position)
        return PaperPositionMapper.to_close_position_response(position)

    @staticmethod
    def close_multiple_positions(
        db: Session,
        items: list[tuple[uuid.UUID, ClosePositionRequest]],
    ) -> list[ClosePositionResponse]:
        """Ferme plusieurs positions dans une seule transaction.

        Les positions introuvables (404) ou déjà fermées (409) sont ignorées silencieusement.
        """
        closed: list[PaperPositionModel] = []

        for position_id, request in items:
            try:
                model = PaperTradingService._apply_close(db, position_id, request)
                closed.append(model)
            except HTTPException as exc:
                if exc.status_code in (status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT):
                    continue
                raise

        if not closed:
            return []

        db.commit()
        for model in closed:
            db.refresh(model)

        return [PaperPositionMapper.to_close_position_response(m) for m in closed]

    @staticmethod
    def get_open_positions_for_worker(db: Session) -> OpenPositionsResponse:
        """Retourne toutes les positions OPEN avec leurs paramètres d'évaluation.

        exit_market_cap_target provient de user_trading_configs, pas de la position.
        Optimisé : 1 requête positions + 1 requête batch configs (SQL IN).
        """
        positions = PaperPositionRepository.get_all_open(db)
        if not positions:
            return OpenPositionsResponse(positions=[])

        user_ids = list({pos.user_id for pos in positions})
        configs = UserTradingConfigRepository.get_by_user_ids(db, user_ids)

        items: list[OpenPositionForWorker] = []
        for pos in positions:
            config = configs.get(pos.user_id)
            exit_mc_target: Decimal | None = (
                Decimal(str(config.exit_market_cap))
                if config and config.exit_market_cap is not None
                else None
            )

            items.append(
                OpenPositionForWorker(
                    id=pos.id,
                    user_id=pos.user_id,
                    token_address=pos.token_address,
                    token_symbol=pos.token_symbol,
                    entry_price=Decimal(str(pos.entry_price)),
                    amount=Decimal(str(pos.amount)),
                    quantity=Decimal(str(pos.quantity)) if pos.quantity is not None else None,
                    take_profit_multiplier=(
                        Decimal(str(pos.take_profit_multiplier))
                        if pos.take_profit_multiplier is not None
                        else None
                    ),
                    entry_market_cap=(
                        Decimal(str(pos.entry_market_cap))
                        if pos.entry_market_cap is not None
                        else None
                    ),
                    exit_market_cap_target=exit_mc_target,
                    opened_at=pos.opened_at,
                    status=pos.status,
                )
            )

        return OpenPositionsResponse(positions=items)

    @staticmethod
    def is_tp_hit(position: PaperPositionModel, current_price: Decimal) -> bool:
        if not position.take_profit_multiplier or not position.entry_price:
            return False
        tp_price = position.entry_price * Decimal(str(position.take_profit_multiplier))
        return current_price >= tp_price

    @staticmethod
    def is_exit_mc_hit(position: PaperPositionModel, current_market_cap: Decimal) -> bool:
        if not position.exit_market_cap:
            return False
        return current_market_cap >= Decimal(str(position.exit_market_cap))
