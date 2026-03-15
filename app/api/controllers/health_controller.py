from fastapi import APIRouter

from app.schemas.response_schema import ApiResponse

router = APIRouter()


@router.get("/health", tags=["Health"])
def health_check() -> ApiResponse[dict]:
    """Vérifie que le serveur est opérationnel."""
    return ApiResponse.ok(data={"status": "ok"})
