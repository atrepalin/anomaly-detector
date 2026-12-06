from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException
from sqlalchemy import select

from app.parser import load_model_definitions, sync_model_registry
from app.schemas.model_response import ModelResponse
from app.shared.db import engine, init_database, session_factory
from app.shared.models import ModelRegistry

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
async def get_model(model_name: str) -> dict:
    async with session_factory() as session:
        model = await session.get(ModelRegistry, model_name)
        if model is None:
            raise HTTPException(
                status_code=404, detail=f"Model '{model_name}' not found"
            )

    return model
