from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.preprocessor.pipeline import Pipeline
from app.schemas.artifact import Artifacts
from app.schemas.fit_request import ModelConfig


class ModelResponse(BaseModel):
    name: str
    fitted: bool
    config: Pipeline
    model: ModelConfig
    artifacts: Artifacts
    error: Optional[str]
    last_fit_task_id: Optional[str]
    last_fitted_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)
