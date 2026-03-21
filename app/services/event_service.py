import uuid

from sqlalchemy.orm import Session

from app.models.user_event_model import UserEventModel
from app.repositories.user_event_repository import UserEventRepository


class EventService:

    @staticmethod
    def log(
        db: Session,
        user_id: uuid.UUID,
        event_type: str,
        payload: dict | None = None,
    ) -> UserEventModel:
        event = UserEventModel(
            user_id=user_id,
            event_type=event_type,
            payload=payload,
        )
        return UserEventRepository.create(db, event)
