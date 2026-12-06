from typing import Annotated, Literal, Optional, TypeAlias, Union

from clickhouse_connect.cc_sqlalchemy import Lambda, types
from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import Executable
from sqlalchemy import column as sa_column
from sqlalchemy import func, literal

from .result import FitResult, TransformResult


class BaseEncoding(BaseModel):
    categories: list[str]
    frequencies: Optional[list[float]] = Field(default=[])

    def fit(self, column: Executable):
        categories = literal(self.categories, type_=types.Array(types.String))

        row_counts = func.arrayMap(
            Lambda("x", func.toUInt64(func.ifNull(column == sa_column("x"), 0))),
            categories,
        )

        total = func.count()
        counts = func.sumForEach(row_counts)

        return [FitResult("frequencies", counts.op("/")(total))]

    def transform(self, column: Executable) -> list[TransformResult]:
        raise NotImplementedError()


class OneHotEncoding(BaseEncoding):
    type: Literal["onehot"] = "onehot"

    def transform(self, column):
        return [
            TransformResult(
                f".{category}",
                func.toUInt8(func.ifNull(column == literal(category), literal(0))),
            )
            for category in self.categories
        ]


class OrdinalEncoding(BaseEncoding):
    type: Literal["ordinal"] = "ordinal"

    def transform(self, column):
        branches = []

        for index, category in enumerate(self.categories):
            branches.extend([column == literal(category), literal(index)])

        branches.append(literal(index + 1))

        return [TransformResult("", func.toInt32(func.multiIf(*branches)))]


class FrequencyEncoding(BaseEncoding):
    type: Literal["frequency"] = "frequency"

    def transform(self, column):
        branches = []

        for category, frequency in zip(self.categories, self.frequencies):
            branches.extend([column == literal(category), literal(frequency)])

        branches.append(literal(0.0))

        return [TransformResult("", func.toFloat64(func.multiIf(*branches)))]


Encoding: TypeAlias = Annotated[
    Union[OneHotEncoding, OrdinalEncoding, FrequencyEncoding],
    Field(discriminator="type"),
]

encodingAdapter = TypeAdapter(Encoding | list[Encoding])
