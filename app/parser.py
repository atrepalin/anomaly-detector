import json
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.preprocessor.pipeline import Column
from app.schemas.model_definition import ModelDefinition, modelAdapter
from app.shared.db import session_factory
from app.shared.models import ModelColumn, ModelRegistry
from config import MODEL_CONFIG_DIR


def load_model_definitions(
    directory: str | Path | None = None,
):
    config_dir = Path(directory or MODEL_CONFIG_DIR)

    paths = list(config_dir.glob("*.json"))
    count = len(paths)

    definitions: list[ModelDefinition] = [None] * count
    errors: list[str | None] = [None] * count

    for i, path in enumerate(sorted(paths)):
        try:
            with open(path, "r") as file:
                payload = json.load(file)

            definitions[i] = modelAdapter.validate_python(payload)
        except Exception as exc:
            errors[i] = f"{type(exc).__name__}: {exc}"[:8000]

    return definitions, errors


def _add_columns(model_name: str, columns: list[Column], session: AsyncSession):
    for column in columns:
        session.add(
            ModelColumn(
                model_name=model_name,
                column_name=column.name,
                column_type=column.type,
                definition=column,
            )
        )


async def sync_model_registry(
    definitions: list[ModelDefinition], errors: list[str | None]
):
    async with session_factory() as session:
        for definition, error in zip(definitions, errors):
            result = await session.execute(
                select(ModelRegistry).where(ModelRegistry.name == definition.name)
            )

            registry = result.scalar_one_or_none()

            if registry is None:
                registry = ModelRegistry(
                    name=definition.name,
                    version=definition.version,
                    fitted=definition.fitted,
                    config=definition.config,
                    source=definition.source,
                    destination=definition.destination,
                    model=definition.model,
                    artifacts=definition.artifacts,
                    error=error,
                )

                session.add(registry)
                await session.commit()

                _add_columns(definition.name, definition.config.columns, session)
                await session.commit()
            else:
                if registry.version != definition.version:
                    registry.fitted = definition.fitted

                    await session.execute(
                        delete(ModelColumn).where(
                            ModelColumn.model_name == definition.name
                        )
                    )
                    await session.flush()
                    await _add_columns(
                        definition.name, definition.config.columns, session
                    )

                registry.version = definition.version
                registry.fitted = definition.fitted
                registry.config = definition.config
                registry.source = definition.source
                registry.destination = definition.destination
                registry.model = definition.model
                registry.artifacts = definition.artifacts
                registry.error = error

                await session.commit()
