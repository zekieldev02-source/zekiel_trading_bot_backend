import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common_schema import OrmBaseSchema


class UserCreateRequest(BaseModel):
    """Payload pour créer un nouvel utilisateur depuis le bot Telegram."""

    telegram_id: int = Field(..., description="Identifiant Telegram unique de l'utilisateur")
    telegram_username: str | None = Field(None, max_length=255)
    first_name: str | None = Field(None, max_length=255)
    last_name: str | None = Field(None, max_length=255)


class UserResponse(OrmBaseSchema):
    """Représentation complète d'un utilisateur retournée par l'API."""

    id: uuid.UUID
    telegram_id: int
    telegram_username: str | None
    first_name: str | None
    last_name: str | None
    created_at: datetime
    updated_at: datetime
