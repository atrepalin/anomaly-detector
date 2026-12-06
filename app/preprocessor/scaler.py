from typing import Annotated, Literal, Optional, TypeAlias, Union

from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import Executable, func, literal

from app.clickhouse.functions import quantilesTDigest

from .result import FitResult

Number: TypeAlias = int | float


class BaseScaler(BaseModel):
    center: Optional[Number] = Field(default=0)
    scale: Optional[Number] = Field(default=1)

    def _fit(self, column: Executable) -> tuple[Executable, Executable]:
        raise NotImplementedError()

    def fit(self, column: Executable):
        center, scale = self._fit(column)
        scale = func.coalesce(func.nullIf(scale, literal(0)), literal(1))

        return [
            FitResult("center", center),
            FitResult("scale", scale),
        ]

    def transform(self, column: Executable):
        return (column - literal(self.center)) / literal(self.scale)


class StandardScaler(BaseScaler):
    type: Literal["standard"] = "standard"

    def _fit(self, column):
        return func.avg(column), func.stddevPop(column)


class MinMaxScaler(BaseScaler):
    type: Literal["minmax"] = "minmax"

    def _fit(self, column):
        minimum = func.min(column)
        maximum = func.max(column)

        return minimum, (maximum - minimum)


class RobustScaler(BaseScaler):
    type: Literal["robust"] = "robust"

    def _fit(self, column):
        quantiles = quantilesTDigest(0.25, 0.5, 0.75)(column)

        q25 = func.arrayElement(quantiles, 1)
        q50 = func.arrayElement(quantiles, 2)
        q75 = func.arrayElement(quantiles, 3)

        return q50, (q75 - q25)


class MaxAbsScaler(BaseScaler):
    type: Literal["maxabs"] = "maxabs"

    def _fit(self, column):
        minimum = func.min(column)
        maximum = func.max(column)

        scale = func.greatest(func.abs(minimum), func.abs(maximum))

        return literal(0), scale


Scaler: TypeAlias = Annotated[
    Union[StandardScaler, MinMaxScaler, RobustScaler, MaxAbsScaler],
    Field(discriminator="type"),
]

scalerAdapter = TypeAdapter(Scaler | list[Scaler])
