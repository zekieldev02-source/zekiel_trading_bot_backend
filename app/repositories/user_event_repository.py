from sqlalchemy.orm import Session

from app.models.user_event_model import UserEventModel


class UserEventRepository:
    """Accès base de données pour la table user_events."""

    @staticmethod
    def create(db: Session, event: UserEventModel) -> UserEventModel:
        """Persiste un nouvel événement utilisateur en base."""
        db.add(event)
        db.flush()
        return event
