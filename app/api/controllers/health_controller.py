from fastapi import APIRouter

from app.schemas.response_schema import ApiResponse

router = APIRouter()


@router.get("/health", tags=["Health"])
def health_check() -> ApiResponse[dict]:
    """Checks that the server is operational."""
    return ApiResponse.ok(data={"status": "ok"})
