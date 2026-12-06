from datetime import datetime
from enum import Enum
from typing import Any, Generic, TypeVar

from pydantic import TypeAdapter
from sqlalchemy import (
    Boolean,
    DateTime,
    Dialect,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    func,
)
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.preprocessor.pipeline import Column, Pipeline
from app.schemas.artifact import Artifacts
from app.schemas.fit_request import ModelConfig
from app.schemas.tables import DestinationTable, SourceTable

T = TypeVar("T")


class PydanticJSONB(TypeDecorator, Generic[T]):
    impl = JSONB
    cache_ok = True

    def __init__(self, pydantic_type: Any) -> None:
        super().__init__()
        self.adapter = TypeAdapter(pydantic_type)

    def process_bind_param(self, value: T | None, dialect: Dialect) -> Any:
        if value is None:
            return None

        return self.adapter.dump_python(value, mode="json")

    def process_result_value(self, value: Any, dialect: Dialect) -> T | None:
        if value is None:
            return None
        return self.adapter.validate_python(value)


class Base(DeclarativeBase):
    pass


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    name: Mapped[str] = mapped_column(String(128), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    fitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config: Mapped[Pipeline] = mapped_column(PydanticJSONB(Pipeline), nullable=False)
    source: Mapped[SourceTable] = mapped_column(
        PydanticJSONB(SourceTable), nullable=False
    )
    destination: Mapped[DestinationTable] = mapped_column(
        PydanticJSONB(DestinationTable), nullable=False
    )
    model: Mapped[ModelConfig] = mapped_column(
        PydanticJSONB(ModelConfig), nullable=False
    )
    artifacts: Mapped[Artifacts] = mapped_column(
        PydanticJSONB(Artifacts), nullable=False
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_fit_task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_fitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ColumnType(Enum):
    NUMERICAL = "numerical"
    CATEGORICAL = "categorical"
    DATETIME = "datetime"


class ModelColumn(Base):
    __tablename__ = "model_columns"

    model_name: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("model_registry.name", ondelete="CASCADE"),
        primary_key=True,
    )
    column_name: Mapped[str] = mapped_column(String(256), primary_key=True)
    column_type: Mapped[ColumnType] = mapped_column(
        ENUM(
            ColumnType,
            name="column_type_enum",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
    )
    definition: Mapped[Column] = mapped_column(PydanticJSONB(Column), nullable=False)


class FitStatusEnum(Enum):
    PENDING = "pending"
    PREPROCESSING = "preprocessing"
    TRAINING = "training"
    SAVING = "saving"
    SUCCESS = "success"
    FAILURE = "failure"


class ModelFitHistory(Base):
    __tablename__ = "model_fit_history"

    task_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    model_name: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("model_registry.name", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[FitStatusEnum] = mapped_column(
        ENUM(
            FitStatusEnum,
            name="fit_status_enum",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        index=True,
    )
    sample_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    where_sql: Mapped[str | None] = mapped_column(Text, nullable=True)
    where_params: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ScoreStatusEnum(Enum):
    PENDING = "pending"
    PREPROCESSING = "preprocessing"
    SCORING = "scoring"
    SUCCESS = "success"
    FAILURE = "failure"


class ModelScoreHistory(Base):
    __tablename__ = "model_score_history"

    task_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    model_name: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("model_registry.name", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[ScoreStatusEnum] = mapped_column(
        ENUM(
            ScoreStatusEnum,
            name="score_status_enum",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        index=True,
    )
    where_sql: Mapped[str | None] = mapped_column(Text, nullable=True)
    where_params: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    batch_size: Mapped[int] = mapped_column(Integer, nullable=True)
    processed_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
