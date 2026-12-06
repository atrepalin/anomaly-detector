import asyncio
from typing import Any

import pandas as pd
from celery.utils.log import get_task_logger
from sklearn.ensemble import IsolationForest
from sqlalchemy import column, select, table, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.clickhouse.utils import build_select
from app.schemas.fit_request import FitRequest
from config import CLICKHOUSE_URL

from .celery_app import celery_app

logger = get_task_logger(__name__)


async def run_model_training(task_id: str, request: FitRequest) -> dict[str, Any]:
    clickhouse_engine = create_async_engine(CLICKHOUSE_URL, pool_pre_ping=True)

    source = request.source
    pipeline = request.pipeline
    artifacts = request.artifacts
    model = IsolationForest(**request.model.model_dump())

    try:
        async with clickhouse_engine.connect() as connection:
            tbl = table(source.table, schema=source.database)

            # fit preprocessor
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
            model.fit(frame)

            # save
            artifacts.preprocessor.save(pipeline.model_dump())
            artifacts.model.save(model)
    except:
        logger.exception("Model fit failed for '%s' (%s)", request.name, task_id)
        raise
    finally:
        await clickhouse_engine.dispose()


@celery_app.task(bind=True, name="anomaly_detector.fit_model", acks_late=True)
def fit_model_task(self, request: FitRequest) -> dict[str, Any]:
    return asyncio.run(
        run_model_training(
            task_id=str(self.request.id),
            request=request,
        )
    )
