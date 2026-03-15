import uuid

from sqlalchemy.orm import Session

from app.models.user_event_model import UserEventModel
from app.repositories.user_event_repository import UserEventRepository


class EventService:
    """Gère l'enregistrement des événements métier utilisateur."""

    @staticmethod
    def log(
        db: Session,
        user_id: uuid.UUID,
        event_type: str,
        payload: dict | None = None,
    ) -> UserEventModel:
        """Crée et persiste un événement utilisateur."""
        event = UserEventModel(
            user_id=user_id,
            event_type=event_type,
            payload=payload,
        )
        return UserEventRepository.create(db, event)
