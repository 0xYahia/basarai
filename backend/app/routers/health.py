from datetime import datetime, timezone
from fastapi import APIRouter

from app.config import settings

router = APIRouter()


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_test_mode": settings.IMAGE_TEST_MODE,
        "cloudflare_enabled": settings.cloudflare_enabled,
    }
