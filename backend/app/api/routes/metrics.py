"""指标接口。"""

from fastapi import APIRouter

from app.core.metrics import metrics

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
def get_metrics() -> dict:
    return {"code": 200, "data": metrics.snapshot()}
