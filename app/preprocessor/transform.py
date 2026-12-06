from typing import Annotated, Literal, TypeAlias, Union

from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import Executable, func


class BaseTransform(BaseModel):
    def transform(self, column: Executable):
        raise NotImplementedError()


class Log1pTransform(BaseTransform):
    type: Literal["log1p"] = "log1p"

    def transform(self, column):
        return func.log1p(column)


class SqrtTransform(BaseTransform):
    type: Literal["sqrt"] = "sqrt"

    def transform(self, column):
        return func.sqrt(column)


Transform: TypeAlias = Annotated[
    Union[Log1pTransform, SqrtTransform],
    Field(discriminator="type"),
]

transformAdapter = TypeAdapter(Transform | list[Transform])
