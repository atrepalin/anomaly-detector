import asyncio
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from celery.utils.log import get_task_logger
from sklearn.ensemble import IsolationForest
from sqlalchemy import column, select, table, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.clickhouse.utils import build_select
from app.schemas.fit_request import FitRequest
from app.shared.db import engine, init_database, session_factory
from app.shared.models import FitStatusEnum, ModelFitHistory, ModelRegistry
from config import CLICKHOUSE_URL

from .celery_app import celery_app

logger = get_task_logger(__name__)


async def _update_registry(model_name: str, **values: Any) -> None:
    async with session_factory() as session:
        registry = await session.get(ModelRegistry, model_name)

        if registry is None:
            raise RuntimeError(f"Model '{model_name}' was not found in the registry")

        for key, value in values.items():
            setattr(registry, key, value)

        await session.commit()


async def _update_fit_history(task_id: str, **values: Any) -> None:
    async with session_factory() as session:
        history = await session.get(ModelFitHistory, task_id)

        if history is None:
            raise RuntimeError(f"Fit history record '{task_id}' was not found")

        for key, value in values.items():
            setattr(history, key, value)

        await session.commit()


async def run_model_training(task_id: str, request: FitRequest) -> dict[str, Any]:
    try:
        await init_database()
        clickhouse_engine = create_async_engine(CLICKHOUSE_URL, pool_pre_ping=True)

        source = request.source
        pipeline = request.pipeline
        artifacts = request.artifacts
        model = IsolationForest(**request.model.model_dump())

        async with clickhouse_engine.connect() as connection:
            tbl = table(source.table, schema=source.database)

            # fit preprocessor
            await _update_fit_history(
                task_id,
                status=FitStatusEnum.PREPROCESSING,
                started_at=datetime.now(timezone.utc),
            )

            subquery = build_select(
                select(text("*"))
                .select_from(tbl)
                .order_by(*[column(name).asc() for name in source.fit_order_by]),
                request.limit,
                request.offset,
                request.where,
                request.where_params,
            ).subquery("__fit_sample")

            stmt = select(*pipeline.fit()).select_from(subquery)

            row = (await connection.execute(stmt)).one()
            pipeline.apply_fit(row._mapping)

            # transform
            stmt = build_select(
                select(*pipeline.apply())
                .select_from(tbl)
                .order_by(*[column(name).asc() for name in source.fit_order_by]),
                request.limit,
                request.offset,
                request.where,
                request.where_params,
            )

            frame = await connection.run_sync(
                lambda sync_conn: pd.read_sql(stmt, sync_conn)
            )

            # fit model
            await _update_fit_history(
                task_id,
                status=FitStatusEnum.TRAINING,
                sample_count=len(frame),
            )
            model.fit(frame)

            # save
            await _update_fit_history(
                task_id,
                status=FitStatusEnum.SAVING,
            )
            artifacts.preprocessor.save(pipeline.model_dump())
            artifacts.model.save(model)

            # done
            now = datetime.now(timezone.utc)
            await _update_fit_history(
                task_id,
                status=FitStatusEnum.SUCCESS,
                error=None,
                completed_at=now,
            )
            await _update_registry(
                request.name,
                fitted=True,
                last_fit_task_id=task_id,
                last_fitted_at=now,
            )
    except Exception as exc:
        await _update_fit_history(
            task_id,
            status=FitStatusEnum.FAILURE,
            error=f"{type(exc).__name__}: {exc}"[:8000],
            completed_at=datetime.now(timezone.utc),
        )

        logger.exception("Model fit failed for '%s' (%s)", request.name, task_id)
        raise
    finally:
        await clickhouse_engine.dispose()
        await engine.dispose()


@celery_app.task(bind=True, name="anomaly_detector.fit_model", acks_late=True)
def fit_model_task(self, request: FitRequest):
    return asyncio.run(
        run_model_training(
            task_id=str(self.request.id),
            request=request,
        )
    )
