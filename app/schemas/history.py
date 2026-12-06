from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict

from app.preprocessor.pipeline import Column
from app.shared.enums import FitStatusEnum, ScoreStatusEnum


class BaseHistory(BaseModel):
    task_id: str

    where_sql: Optional[str]
    where_params: dict[str, Any] | None

    error: Optional[str]
    updated_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class FitHistory(BaseHistory):
    sample_count: Optional[int]

    status: FitStatusEnum


class ScoreHistory(BaseHistory):
    batch_size: int
    processed_rows: int

    status: ScoreStatusEnum
