from celery import Celery

from app.schemas.fit_request import FitRequest
from app.schemas.score_request import ScoreRequest
from config import CELERY_BROKER_URL, CELERY_RESULT_BACKEND

from .types import register_pydantic_models

celery_app = Celery(
    "anomaly_detector",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=60 * 60 * 24,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    timezone="UTC",
    enable_utc=True,
)

register_pydantic_models(FitRequest, ScoreRequest)
