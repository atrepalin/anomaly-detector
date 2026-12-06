from typing import Annotated, Literal, Optional, TypeAlias, Union

from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import Executable, func, literal

from app.clickhouse.functions import quantileTDigest, topK

from .result import FitResult

Number: TypeAlias = int | float


class BaseImputer(BaseModel):
    fill_value: Optional[Number] = Field(default=0)

    def _fit(self, column: Executable) -> Executable:
        raise NotImplementedError()

    def fit(self, column: Executable):
        return [FitResult("fill_value", self._fit(column))]

    def transform(self, column: Executable):
        return func.ifNull(column, literal(self.fill_value))


class MeanImputer(BaseImputer):
    type: Literal["mean"] = "mean"

    def _fit(self, column):
        return func.avg(column)


class MedianImputer(BaseImputer):
    type: Literal["median"] = "median"

    def _fit(self, column):
        return quantileTDigest(0.5)(column)


class MostFrequentImputer(BaseImputer):
    type: Literal["most_frequent"] = "most_frequent"
    fill_value: Optional[Number | str] = Field(default=0)

    def _fit(self, column):
        return func.arrayElement(topK(1)(column), 1)


class ConstantImputer(BaseImputer):
    type: Literal["constant"] = "constant"
    fill_value: Number | str

    def _fit(self, column):
        return literal(self.fill_value)


Imputer: TypeAlias = Annotated[
    Union[MeanImputer, MedianImputer, MostFrequentImputer, ConstantImputer],
    Field(discriminator="type"),
]

CategoricalImputer: TypeAlias = Annotated[
    Union[MostFrequentImputer, ConstantImputer],
    Field(discriminator="type"),
]

imputerAdapter = TypeAdapter(Imputer | list[Imputer])
categoricalimputerAdapter = TypeAdapter(Imputer | list[Imputer])
