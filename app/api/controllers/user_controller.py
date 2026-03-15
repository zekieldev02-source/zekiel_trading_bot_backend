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
    """Crée un nouvel utilisateur et initialise sa configuration par défaut."""
    user = UserService.create_user(db, request)
    return ApiResponse.ok(data=user, message="Utilisateur créé avec succès.")


@router.get("/{telegram_id}")
def get_user(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[UserResponse]:
    """Récupère les informations d'un utilisateur par son telegram_id."""
    user = UserService.get_user_by_telegram_id(db, telegram_id)
    return ApiResponse.ok(data=user)


@router.delete("/{telegram_id}", status_code=status.HTTP_200_OK)
def delete_user(
    telegram_id: int,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    """Supprime un utilisateur et toutes ses données liées."""
    UserService.delete_user(db, telegram_id)
    return ApiResponse.ok(data=None, message="Utilisateur supprimé avec succès.")
