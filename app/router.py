from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.parser import load_model_definitions, sync_model_registry
from app.schemas.fit_request import ApiFitRequest, FitAccepted, FitRequest
from app.schemas.history import FitHistory, ScoreHistory
from app.schemas.model_column import ApiModelColumn
from app.schemas.model_response import ModelResponse
from app.schemas.score_request import ApiScoreRequest, ScoreAccepted, ScoreRequest
from app.shared.db import engine, init_database, session_factory
from app.shared.enums import FitStatusEnum, ScoreStatusEnum
from app.shared.models import (
    ModelColumn,
    ModelFitHistory,
    ModelRegistry,
    ModelScoreHistory,
)
from app.tasks.fit import fit_model_task
from app.tasks.score import score_model_task

router = APIRouter()


@asynccontextmanager
async def app_lifespan(app: FastAPI):
    await init_database()

    definitions, errors = load_model_definitions()
    await sync_model_registry(definitions, errors)

    yield

    await engine.dispose()


@router.get("/models", response_model=list[ModelResponse], tags=["model"])
async def list_models():
    async with session_factory() as session:
        result = await session.execute(
            select(ModelRegistry).order_by(ModelRegistry.name)
        )
        models = result.scalars().all()

    return models


@router.get("/models/{model_name}", response_model=ModelResponse, tags=["model"])
async def get_model(model_name: str):
    async with session_factory() as session:
        model = await session.get(ModelRegistry, model_name)
        if model is None:
            raise HTTPException(
                status_code=404, detail=f"Model '{model_name}' not found"
            )

    return model


@router.get(
    "/models/{model_name}/columns", response_model=list[ApiModelColumn], tags=["model"]
)
async def list_columns(model_name: str):
    async with session_factory() as session:
        result = await session.execute(
            select(ModelColumn).where(ModelColumn.model_name == model_name)
        )
        columns = result.scalars().all()

    return columns


async def _check_in_process(model_name: str, session: AsyncSession):
    active_fit = await session.execute(
        select(ModelFitHistory.task_id)
        .where(ModelFitHistory.model_name == model_name)
        .where(
            ModelFitHistory.status.not_in(
                [FitStatusEnum.SUCCESS, FitStatusEnum.FAILURE]
            )
        )
        .limit(1)
    )
    if active_fit.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409, detail="A fit task is running for this model"
        )

    active_score = await session.execute(
        select(ModelScoreHistory.task_id)
        .where(ModelScoreHistory.model_name == model_name)
        .where(
            ModelScoreHistory.status.not_in(
                [ScoreStatusEnum.SUCCESS, ScoreStatusEnum.FAILURE]
            )
        )
        .limit(1)
    )
    if active_score.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409, detail="A score task is running for this model"
        )


@router.post(
    "/models/fit",
    response_model=FitAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["fit"],
)
async def fit_model(request: ApiFitRequest):
    task_id = str(uuid4())
    model_name = request.name

    async with session_factory() as session:
        model = await session.get(ModelRegistry, model_name, with_for_update=True)

        if model is None:
            raise HTTPException(
                status_code=404, detail=f"Model '{model_name}' not found"
            )

        if model.error is not None:
            raise HTTPException(
                status_code=409, detail=f"Model configuration is invalid: {model.error}"
            )

        await _check_in_process(model_name, session)

        history = ModelFitHistory(
            task_id=task_id,
            model_name=model_name,
            status=FitStatusEnum.PENDING,
            where_sql=request.where,
            where_params=request.where_params,
        )

        session.add(history)
        await session.commit()

    fit_request = FitRequest(
        name=model_name,
        source=model.source,
        limit=request.limit,
        offset=request.offset,
        where=request.where,
        where_params=request.where_params,
        pipeline=model.config,
        artifacts=model.artifacts,
        model=model.model,
    )

    try:
        fit_model_task.apply_async(
            kwargs={"request": fit_request},
            task_id=task_id,
        )
    except Exception as exc:
        async with session_factory() as session:
            if history is not None:
                history.status = FitStatusEnum.FAILURE
                history.error = f"Celery enqueue failed: {exc}"[:8000]
                history.completed_at = datetime.now(timezone.utc)

            await session.commit()
        raise HTTPException(
            status_code=503, detail=f"Could not enqueue fit task: {exc}"
        ) from exc

    return FitAccepted(task_id=task_id, status=FitStatusEnum.PENDING)


@router.post(
    "/models/score",
    response_model=ScoreAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["score"],
)
async def score_model(request: ApiScoreRequest):
    task_id = str(uuid4())
    model_name = request.name

    async with session_factory() as session:
        model = await session.get(ModelRegistry, model_name, with_for_update=True)

        if model is None:
            raise HTTPException(
                status_code=404, detail=f"Model '{model_name}' not found"
            )

        if model.error is not None:
            raise HTTPException(
                status_code=409, detail=f"Model configuration is invalid: {model.error}"
            )

        if not model.fitted:
            raise HTTPException(status_code=409, detail=f"Model was not fitted")

        await _check_in_process(model_name, session)

        history = ModelScoreHistory(
            task_id=task_id,
            model_name=model_name,
            status=ScoreStatusEnum.PENDING,
            batch_size=request.batch_size,
            where_sql=request.where,
            where_params=request.where_params,
        )

        session.add(history)
        await session.commit()

    score_request = ScoreRequest(
        name=model_name,
        batch_size=request.batch_size,
        source=model.source,
        destination=model.destination,
        where=request.where,
        where_params=request.where_params,
        artifacts=model.artifacts,
    )

    try:
        score_model_task.apply_async(
            kwargs={"request": score_request},
            task_id=task_id,
        )
    except Exception as exc:
        async with session_factory() as session:
            if history is not None:
                history.status = ScoreStatusEnum.FAILURE
                history.error = f"Celery enqueue failed: {exc}"[:8000]
                history.completed_at = datetime.now(timezone.utc)

            await session.commit()
        raise HTTPException(
            status_code=503, detail=f"Could not enqueue fit task: {exc}"
        ) from exc

    return ScoreAccepted(task_id=task_id, status=ScoreStatusEnum.PENDING)


@router.get(
    "/fit/{task_id}",
    response_model=FitHistory,
    tags=["history"],
)
async def get_fit_history(task_id: str):
    async with session_factory() as session:
        history = await session.get(ModelFitHistory, task_id)
        if history is None:
            raise HTTPException(
                status_code=404, detail=f"History item '{task_id}' not found"
            )

    return history


@router.get(
    "/score/{task_id}",
    response_model=ScoreHistory,
    tags=["history"],
)
async def get_score_history(task_id: str):
    async with session_factory() as session:
        history = await session.get(ModelScoreHistory, task_id)
        if history is None:
            raise HTTPException(
                status_code=404, detail=f"History item '{task_id}' not found"
            )

    return history


@router.get(
    "/fit/{model_name}/history", response_model=list[FitHistory], tags=["history"]
)
async def get_columns(model_name: str):
    async with session_factory() as session:
        result = await session.execute(
            select(ModelFitHistory).where(ModelFitHistory.model_name == model_name)
        )
        history = result.scalars().all()

    return history


@router.get(
    "/score/{model_name}/history", response_model=list[ScoreHistory], tags=["history"]
)
async def get_columns(model_name: str):
    async with session_factory() as session:
        result = await session.execute(
            select(ModelScoreHistory).where(ModelScoreHistory.model_name == model_name)
        )
        history = result.scalars().all()

    return history
