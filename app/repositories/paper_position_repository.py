import uuid

from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from app.core.enums.position_status import PositionStatus
from app.models.paper_position_model import PaperPositionModel


class PaperPositionRepository:

    @staticmethod
    def get_all_by_user_id(db: Session, user_id: uuid.UUID) -> list[PaperPositionModel]:
        stmt = select(PaperPositionModel).where(PaperPositionModel.user_id == user_id)
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_by_id(db: Session, position_id: uuid.UUID) -> PaperPositionModel | None:
        stmt = select(PaperPositionModel).where(PaperPositionModel.id == position_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def create(db: Session, position: PaperPositionModel) -> PaperPositionModel:
        db.add(position)
        db.flush()
        return position

    @staticmethod
    def update(db: Session, position: PaperPositionModel) -> PaperPositionModel:
        db.flush()
        return position

    @staticmethod
    def get_all_open(db: Session) -> list[PaperPositionModel]:
        stmt = select(PaperPositionModel).where(
            PaperPositionModel.status == PositionStatus.OPEN
        )
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_open_by_user_id(db: Session, user_id: uuid.UUID) -> list[PaperPositionModel]:
        stmt = select(PaperPositionModel).where(
            PaperPositionModel.user_id == user_id,
            PaperPositionModel.status == PositionStatus.OPEN,
        )
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_open_sorted(db: Session, user_id: uuid.UUID) -> list[PaperPositionModel]:
        stmt = (
            select(PaperPositionModel)
            .where(
                PaperPositionModel.user_id == user_id,
                PaperPositionModel.status == PositionStatus.OPEN,
            )
            .order_by(desc(PaperPositionModel.opened_at))
        )
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_closed_sorted(db: Session, user_id: uuid.UUID) -> list[PaperPositionModel]:
        stmt = (
            select(PaperPositionModel)
            .where(
                PaperPositionModel.user_id == user_id,
                PaperPositionModel.status == PositionStatus.CLOSED,
            )
            .order_by(desc(PaperPositionModel.closed_at))
        )
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_open_by_user_and_token(
        db: Session, user_id: uuid.UUID, token_address: str
    ) -> PaperPositionModel | None:
        stmt = select(PaperPositionModel).where(
            PaperPositionModel.user_id == user_id,
            PaperPositionModel.token_address == token_address,
            PaperPositionModel.status == PositionStatus.OPEN,
        )
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def delete_all_by_user_id(db: Session, user_id: uuid.UUID) -> None:
        stmt = delete(PaperPositionModel).where(PaperPositionModel.user_id == user_id)
        db.execute(stmt)
        db.flush()
