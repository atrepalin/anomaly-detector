from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.preprocessor.pipeline import Pipeline

from .artifact import JoblibArtifact, JsonArtifact
from .tables import SourceTable


class ModelConfig(BaseModel):
    n_estimators: int = Field(default=500)
    contamination: float | Literal["auto"] = Field(default="auto")
    random_state: int = Field(default=42)
    n_jobs: int = Field(default=-1)
    max_samples: int | float | Literal["auto"] = Field(default="auto")


class Artifacts(BaseModel):
    preprocessor: JsonArtifact
    model: JoblibArtifact


class FitRequest(BaseModel):
    name: str
    source: SourceTable

    limit: Optional[int] = Field(default=None)
    offset: Optional[int] = Field(default=None)
    where: Optional[str] = Field(default=None)
    where_params: Optional[dict[str, Any]] = Field(default=None)

    pipeline: Pipeline

    artifacts: Artifacts
    model: ModelConfig
