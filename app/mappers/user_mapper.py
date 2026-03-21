from app.models.user_model import UserModel
from app.schemas.user_schema import UserCreateRequest, UserResponse


class UserMapper:

    @staticmethod
    def to_model(request: UserCreateRequest) -> UserModel:
        return UserModel(
            telegram_id=request.telegram_id,
            telegram_username=request.telegram_username,
            first_name=request.first_name,
            last_name=request.last_name,
        )

    @staticmethod
    def to_response(model: UserModel) -> UserResponse:
        return UserResponse.model_validate(model)
