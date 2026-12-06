from typing import Any, Optional

from pydantic import BaseModel, Field

from app.shared.enums import ScoreStatusEnum

from .artifact import Artifacts
from .tables import DestinationTable, SourceTable


class ScoreRequest(BaseModel):
    name: str

    batch_size: int = Field(default=10_000, ge=1, le=50_000)
    where: Optional[str] = Field(default=None)
    where_params: Optional[dict[str, Any]] = Field(default=None)

    source: SourceTable
    destination: DestinationTable

    artifacts: Artifacts


class ApiScoreRequest(BaseModel):
    name: str

    batch_size: int = Field(default=10_000, ge=1, le=50_000)
    where: Optional[str] = Field(default=None)
    where_params: Optional[dict[str, Any]] = Field(default=None)


class ScoreAccepted(BaseModel):
    task_id: str
    status: ScoreStatusEnum = ScoreStatusEnum.PENDING
