from app.models.user_model import UserModel
from app.schemas.user_schema import UserCreateRequest, UserResponse


class UserMapper:
    """Convertit entre UserModel (SQLAlchemy) et les schemas Pydantic utilisateur."""

    @staticmethod
    def to_model(request: UserCreateRequest) -> UserModel:
        """Construit un UserModel depuis une requête de création."""
        return UserModel(
            telegram_id=request.telegram_id,
            telegram_username=request.telegram_username,
            first_name=request.first_name,
            last_name=request.last_name,
        )

    @staticmethod
    def to_response(model: UserModel) -> UserResponse:
        """Convertit un UserModel en UserResponse."""
        return UserResponse.model_validate(model)
