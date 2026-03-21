from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.response_schema import ApiResponse
from app.schemas.user_schema import UserCreateRequest, UserResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    request: UserCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[UserResponse]:
    user = UserService.create_user(db, request)
    return ApiResponse.ok(data=user, message="User created successfully.")


@router.get("/{telegram_id}")
def get_user(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[UserResponse]:
    user = UserService.get_user_by_telegram_id(db, telegram_id)
    return ApiResponse.ok(data=user)


@router.delete("/{telegram_id}", status_code=status.HTTP_200_OK)
def delete_user(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    UserService.delete_user(db, telegram_id)
    return ApiResponse.ok(data=None, message="User deleted successfully.")
