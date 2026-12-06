from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.preprocessor.pipeline import Pipeline

from .artifact import Artifacts
from .fit_request import ModelConfig
from .tables import DestinationTable, SourceTable


class ModelResponse(BaseModel):
    name: str
    fitted: bool
    config: Pipeline
    model: ModelConfig
    artifacts: Artifacts
    source: SourceTable
    destination: DestinationTable
    error: Optional[str]
    last_fit_task_id: Optional[str]
    last_fitted_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)
