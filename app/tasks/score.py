import asyncio
import json
from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
from celery.utils.log import get_task_logger
from sklearn.ensemble import IsolationForest
from sqlalchemy import MetaData, Table, column, insert, select, table
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.clickhouse.utils import build_select
from app.preprocessor.pipeline import pipelineAdapter
from app.schemas.score_request import ScoreRequest
from app.shared.db import engine, init_database, session_factory
from app.shared.models import ModelScoreHistory, ScoreStatusEnum
from config import CLICKHOUSE_URL

from .celery_app import celery_app

logger = get_task_logger(__name__)


def _python_scalar(value: Any) -> Any:
    """Convert pandas/numpy scalar values into DBAPI-friendly Python values."""
    if pd.isna(value):
        raise ValueError("Primary key columns cannot contain NULL values")
    if hasattr(value, "to_pydatetime"):
        return value.to_pydatetime()
    if hasattr(value, "item"):
        return value.item()
    return value


def json_serial(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()


async def _target_table(
    target_database: str,
    target_table_name: str,
    connection: AsyncConnection,
):
    """Reflect the target ClickHouse table schema dynamically.

    Column types are loaded from the database to ensure correct SQL compilation,
    including DateTime64 and other ClickHouse-specific types.
    """
    metadata = MetaData()

    target = await connection.run_sync(
        lambda sync_conn: Table(
            target_table_name,
            metadata,
            schema=target_database,
            autoload_with=sync_conn,
        )
    )

    return target


def _build_insert_scored_batch_statement(
    target: Table,
    primary_key: list[str],
    key_frame: pd.DataFrame,
    scores: Any,
):
    """Build a ClickHouse INSERT statement for primary keys and anomaly scores.

    Only primary-key values and anomaly scores are inserted.
    """
    if not primary_key:
        raise ValueError("source.primary_key must be configured for anomaly scoring")

    if key_frame.empty:
        raise ValueError("Cannot insert an empty scoring batch")

    if len(key_frame) != len(scores):
        raise ValueError("Primary key count and anomaly score count do not match")

    key_columns = [f"__raw__{name}" for name in primary_key]
    missing = set(key_columns) - set(key_frame.columns)
    if missing:
        raise ValueError(
            f"Missing primary-key columns in scoring frame: {sorted(missing)}"
        )

    rows = [
        {
            **{
                name: _python_scalar(value)
                for name, value in zip(primary_key, key_values, strict=True)
            },
            "anomaly_score": float(score),
        }
        for key_values, score in zip(
            key_frame[key_columns].itertuples(index=False, name=None),
            scores,
            strict=True,
        )
    ]

    return insert(target).values(rows)


async def _update_score_history(task_id: str, **values: Any) -> None:
    async with session_factory() as session:
        history = await session.get(ModelScoreHistory, task_id)

        if history is None:
            raise RuntimeError(f"Fit history record '{task_id}' was not found")

        for key, value in values.items():
            setattr(history, key, value)

        await session.commit()


async def run_model_scoring(task_id: str, request: ScoreRequest) -> dict[str, Any]:
    try:
        await init_database()
        clickhouse_engine = create_async_engine(CLICKHOUSE_URL, pool_pre_ping=True)

        src = request.source
        destination = request.destination
        artifacts = request.artifacts

        pipeline = pipelineAdapter.validate_python(artifacts.preprocessor.load())
        model: IsolationForest = artifacts.model.load()

        await _update_score_history(
            task_id,
            status=ScoreStatusEnum.SCORING,
            started_at=datetime.now(timezone.utc),
        )

        keys = {name: f"__raw__{name}" for name in destination.primary_key}

        async with clickhouse_engine.begin() as connection:
            source = table(src.table, schema=src.database)

            target = await _target_table(
                destination.database,
                destination.table,
                connection,
            )

            base = (
                select(
                    *pipeline.apply(),
                    *[column(name).label(alias) for name, alias in keys.items()],
                )
                .select_from(source)
                .order_by(*[column(name).asc() for name in src.fit_order_by])
            )

            offset = 0
            processed_rows = 0
            batch_size = request.batch_size

            while True:
                # transform
                stmt = build_select(
                    base,
                    request.batch_size,
                    offset,
                    request.where,
                    request.where_params,
                )

                frame = await connection.run_sync(
                    lambda sync_conn: pd.read_sql(stmt, sync_conn)
                )

                key_mask = frame.columns.isin(keys.values())

                preprocessed = frame.loc[:, ~key_mask]
                key_frame = frame.loc[:, key_mask]

                # score
                scores = -model.score_samples(preprocessed)

                # insert
                insert = _build_insert_scored_batch_statement(
                    target,
                    destination.primary_key,
                    key_frame,
                    scores,
                )

                await connection.execute(insert)

                processed_rows += len(frame)
                offset += len(frame)

                await _update_score_history(task_id, processed_rows=processed_rows)

                if len(frame) < batch_size:
                    break

        await _update_score_history(
            task_id,
            status=ScoreStatusEnum.SUCCESS,
            error=None,
            completed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        await _update_score_history(
            task_id,
            status=ScoreStatusEnum.FAILURE,
            error=f"{type(exc).__name__}: {exc}"[:8000],
            completed_at=datetime.now(timezone.utc),
        )

        logger.exception("Model score failed for '%s' (%s)", request.name, task_id)
        raise
    finally:
        await clickhouse_engine.dispose()
        await engine.dispose()


@celery_app.task(bind=True, name="anomaly_detector.score_model", acks_late=True)
def score_model_task(self, request: ScoreRequest):
    return asyncio.run(
        run_model_scoring(
            task_id=str(self.request.id),
            request=request,
        )
    )
