from typing import Annotated, Literal, Optional, TypeAlias, Union

from pydantic import BaseModel, Field, TypeAdapter

from .datetime_encoding import DateTimeEncoding
from .encoding import Encoding
from .imputer import CategoricalImputer, Imputer
from .scaler import Scaler
from .transform import Transform


class BaseColumn(BaseModel):
    name: str


class NumericalColumn(BaseColumn):
    type: Literal["numerical"] = "numerical"

    transform: Optional[Transform] = Field(default=None)
    imputer: Optional[Imputer] = Field(default=None)
    scaler: Optional[Scaler] = Field(default=None)


class CategoricalColumn(BaseColumn):
    type: Literal["categorical"] = "categorical"

    imputer: Optional[CategoricalImputer] = Field(default=None)
    encoding: Encoding


class DateTimeColumn(BaseColumn):
    type: Literal["datetime"] = "datetime"

    encoding: DateTimeEncoding


Column: TypeAlias = Annotated[
    Union[NumericalColumn, CategoricalColumn, DateTimeColumn],
    Field(discriminator="type"),
]


class Pipeline(BaseModel):
    columns: list[Column]


pipelineAdapter = TypeAdapter(Pipeline)
