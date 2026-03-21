import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common_schema import OrmBaseSchema


class UserCreateRequest(BaseModel):
    """Payload to create a new user from the Telegram bot."""

    telegram_id: int = Field(..., description="Unique Telegram identifier for the user")
    telegram_username: str | None = Field(None, max_length=255)
    first_name: str | None = Field(None, max_length=255)
    last_name: str | None = Field(None, max_length=255)


class UserResponse(OrmBaseSchema):
    """Full representation of a user returned by the API."""

    id: uuid.UUID
    telegram_id: int
    telegram_username: str | None
    first_name: str | None
    last_name: str | None
    created_at: datetime
    updated_at: datetime
