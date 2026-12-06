from typing import Annotated, Literal, Optional, TypeAlias, Union

from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import Executable, Function, text

from .datetime_encoding import DateTimeEncoding
from .encoding import Encoding
from .imputer import CategoricalImputer, Imputer
from .result import FitResult, TransformResult
from .scaler import Scaler
from .transform import Transform
from .utils import numeric_raw_expr


def _set_nested_attr(obj, path: str, value):
    parts = path.split(".")

    for part in parts[:-1]:
        obj = getattr(obj, part)

    setattr(obj, parts[-1], value)


class BaseColumn(BaseModel):
    name: str

    def fit(self, column: Executable) -> list[FitResult]:
        raise NotImplementedError()

    def apply(self, column: Executable) -> list[TransformResult]:
        raise NotImplementedError()


class NumericalColumn(BaseColumn):
    type: Literal["numerical"] = "numerical"

    transform: Optional[Transform] = Field(default=None)
    imputer: Optional[Imputer] = Field(default=None)
    scaler: Optional[Scaler] = Field(default=None)

    def fit(self, column) -> list[FitResult]:
        results = []

        if self.imputer is not None:
            results.extend(
                FitResult(f"{self.name}.imputer.{r.label}", r.expression)
                for r in self.imputer.fit(column)
            )

        if self.scaler is not None:
            results.extend(
                FitResult(f"{self.name}.scaler.{r.label}", r.expression)
                for r in self.scaler.fit(column)
            )

        return results

    def apply(self, column):
        if self.imputer is not None:
            column = self.imputer.transform(column)

        if self.transform is not None:
            column = self.transform.transform(column)

        if self.scaler is not None:
            column = self.scaler.transform(column)

        return [FitResult(self.name, column)]


class CategoricalColumn(BaseColumn):
    type: Literal["categorical"] = "categorical"

    imputer: Optional[CategoricalImputer] = Field(default=None)
    encoding: Encoding

    def fit(self, column) -> list[FitResult]:
        results = []

        if self.imputer is not None:
            results.extend(
                FitResult(f"{self.name}.imputer.{r.label}", r.expression)
                for r in self.imputer.fit(column)
            )

        if self.encoding is not None:
            results.extend(
                FitResult(f"{self.name}.encoding.{r.label}", r.expression)
                for r in self.encoding.fit(column)
            )

        return results

    def apply(self, column):
        if self.imputer is not None:
            column = self.imputer.transform(column)

        return [
            FitResult(f"{self.name}{r.label}", r.expression)
            for r in self.encoding.transform(column)
        ]


class DateTimeColumn(BaseColumn):
    type: Literal["datetime"] = "datetime"

    encoding: DateTimeEncoding

    def fit(self, column) -> list[FitResult]:
        return []

    def apply(self, column):
        return [
            FitResult(f"{self.name}{r.label}", r.expression)
            for r in self.encoding.transform(column)
        ]


Column: TypeAlias = Annotated[
    Union[NumericalColumn, CategoricalColumn, DateTimeColumn],
    Field(discriminator="type"),
]


class Pipeline(BaseModel):
    columns: list[Column]

    def fit(self) -> list[Function]:
        results: list[FitResult] = []

        for col in self.columns:
            column = text(col.name)

            if col.type == "numerical":
                column = numeric_raw_expr(column)

            results.extend(col.fit(column))

        return [result.expression.label(result.label) for result in results]

    def apply_fit(self, values: dict[str, object]):
        columns = {column.name: column for column in self.columns}

        for label, value in values.items():
            column_name, *path = label.split(".")

            column = columns[column_name]

            _set_nested_attr(column, ".".join(path), value)

    def apply(self) -> list[Function]:
        results: list[FitResult] = []

        for col in self.columns:
            column = text(col.name)

            if col.type == "numerical":
                column = numeric_raw_expr(column)

            results.extend(col.apply(column))

        return [result.expression.label(result.label) for result in results]


pipelineAdapter = TypeAdapter(Pipeline)
