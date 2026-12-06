from functools import partial
from typing import Type

from kombu.utils.json import register_type
from pydantic import BaseModel


def register_pydantic_models(*models: Type[BaseModel]) -> None:
    for model in models:
        full_name = f"{model.__module__}.{model.__qualname__}"
        register_type(
            model,
            full_name,
            encoder=lambda obj: obj.model_dump(mode="json"),
            decoder=partial(lambda cls, data: cls.model_validate(data), model),
        )
