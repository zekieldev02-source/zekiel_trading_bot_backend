from sqlalchemy.orm import Session

from app.models.user_event_model import UserEventModel


class UserEventRepository:

    @staticmethod
    def create(db: Session, event: UserEventModel) -> UserEventModel:
        db.add(event)
        db.flush()
        return event
