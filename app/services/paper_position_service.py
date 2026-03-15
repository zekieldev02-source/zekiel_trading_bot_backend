import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.mappers.paper_position_mapper import PaperPositionMapper
from app.repositories.paper_position_repository import PaperPositionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.paper_position_schema import (
    PaperPositionCloseRequest,
    PaperPositionCreateRequest,
    PaperPositionResponse,
    PositionsSummary,
    PositionsSummaryResponse,
)


class PaperPositionService:

    @staticmethod
    def get_positions_summary(db: Session, telegram_id: int) -> PositionsSummaryResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )

        open_models = PaperPositionRepository.get_open_sorted(db, user.id)
        closed_models = PaperPositionRepository.get_closed_sorted(db, user.id)

        open_responses = [PaperPositionMapper.to_response(p) for p in open_models]
        closed_responses = [PaperPositionMapper.to_response(p) for p in closed_models]

        pnl_absolutes = [p.pnl_absolute for p in closed_responses if p.pnl_absolute is not None]
        pnl_percents = [p.pnl_percent for p in closed_responses if p.pnl_percent is not None]

        total_pnl_absolute = sum(pnl_absolutes, Decimal("0"))
        average_pnl_percent = (
            sum(pnl_percents, Decimal("0")) / len(pnl_percents)
            if pnl_percents
            else Decimal("0")
        )

        return PositionsSummaryResponse(
            open_positions=open_responses,
            closed_positions=closed_responses,
            summary=PositionsSummary(
                open_count=len(open_responses),
                closed_count=len(closed_responses),
                total_pnl_absolute=total_pnl_absolute.quantize(Decimal("0.00000001")),
                average_pnl_percent=average_pnl_percent.quantize(Decimal("0.0001")),
            ),
        )

    @staticmethod
    def get_positions(db: Session, telegram_id: int) -> list[PaperPositionResponse]:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )
        positions = PaperPositionRepository.get_all_by_user_id(db, user.id)
        return [PaperPositionMapper.to_response(p) for p in positions]

    @staticmethod
    def create_position(
        db: Session,
        telegram_id: int,
        request: PaperPositionCreateRequest,
    ) -> PaperPositionResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )

        position = PaperPositionMapper.to_model(request, user.id)
        PaperPositionRepository.create(db, position)
        db.commit()
        db.refresh(position)
        return PaperPositionMapper.to_response(position)

    @staticmethod
    def close_position(
        db: Session,
        telegram_id: int,
        position_id: uuid.UUID,
        request: PaperPositionCloseRequest,
    ) -> PaperPositionResponse:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )

        position = PaperPositionRepository.get_by_id(db, position_id)
        if not position or position.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Position paper id={position_id} introuvable.",
            )

        if position.status.value != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"La position est déjà {position.status.value}, impossible de la fermer.",
            )

        position = PaperPositionMapper.apply_close(position, request)

        if position.quantity and position.quantity > 0:
            position.pnl_absolute = (
                (request.exit_price - position.entry_price) * position.quantity
            ).quantize(Decimal("0.00000001"))
        if position.entry_price > 0:
            position.pnl_percent = (
                (request.exit_price - position.entry_price) / position.entry_price * Decimal("100")
            ).quantize(Decimal("0.0001"))

        PaperPositionRepository.update(db, position)
        db.commit()
        db.refresh(position)
        return PaperPositionMapper.to_response(position)

    @staticmethod
    def delete_all_positions(db: Session, telegram_id: int) -> None:
        user = UserRepository.get_by_telegram_id(db, telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur avec telegram_id={telegram_id} introuvable.",
            )
        PaperPositionRepository.delete_all_by_user_id(db, user.id)
        db.commit()
