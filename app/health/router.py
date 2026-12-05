from datetime import datetime, timezone

from fastapi import APIRouter

from app.health.schemas import ProbeResponse

health_router = APIRouter(tags=["health"])

SERVICE_NAME = "anomaly_detector"
VERSION = "1.0.0"


@health_router.get(
    "/health",
    response_model_exclude_none=True,
    summary="Liveness probe",
)
async def live() -> ProbeResponse:
    return ProbeResponse(
        status="ok",
        timestamp=datetime.now(timezone.utc),
        service=SERVICE_NAME,
        version=VERSION,
    )
