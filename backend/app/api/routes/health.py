"""健康检查。"""

import time

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()
_START = time.time()


@router.get("/health")
def health() -> dict:
    uptime = int(time.time() - _START)
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": "0.1.0",
        "uptime_seconds": uptime,
    }
