from typing import Optional

from pydantic import BaseModel, Field, TypeAdapter

from app.preprocessor.pipeline import Pipeline

from .artifact import Artifacts
from .fit_request import ModelConfig
from .tables import DestinationTable, SourceTable


class ModelDefinition(BaseModel):
    name: str
    version: int
    fitted: Optional[bool] = Field(default=False)
    config: Pipeline
    source: SourceTable
    destination: DestinationTable
    model: ModelConfig
    artifacts: Artifacts


modelAdapter = TypeAdapter(ModelDefinition)
