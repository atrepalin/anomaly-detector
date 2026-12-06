import re
from typing import Any, Sequence

from sqlalchemy import literal
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.types import Float, NullType


def _is_scalar(val):
    return isinstance(val, (int, float, complex, bool, str, bytes, type(None)))


class ParameterizedAggregate(FunctionElement):
    """ClickHouse parametric aggregate, e.g. quantileTDigest(0.5)(value).

    SQLAlchemy's generic ``func`` namespace models ordinary function calls. A
    ClickHouse parametric aggregate has a second pair of parentheses, therefore
    it needs a tiny custom FunctionElement to preserve the expression tree while
    compiling to ClickHouse syntax.
    """

    inherit_cache = False
    type = Float()

    def __init__(
        self, function_name: str, parameters: Sequence[Any] | Any, expression: Any
    ):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", function_name):
            raise ValueError(f"Invalid ClickHouse function name: {function_name!r}")

        self.function_name = function_name

        if _is_scalar(parameters):
            self.parameters = (parameters,)
        else:
            self.parameters = tuple(parameters)

        super().__init__(expression)


@compiles(ParameterizedAggregate)
def _compile_parameterized_aggregate(
    element: ParameterizedAggregate, compiler: SQLCompiler, **kw
):
    params = ", ".join(
        compiler.process(literal(value), **kw) for value in element.parameters
    )

    expression = compiler.process(list(element.clauses)[0], **kw)
    return f"{element.function_name}({params})({expression})"


class QuantileTDigest(ParameterizedAggregate):
    def __init__(self, quantile: float, expression: Any):
        super().__init__("quantileTDigest", quantile, expression)


def quantileTDigest(quantile: float):
    def apply(expression: Any) -> QuantileTDigest:
        return QuantileTDigest(quantile, expression)

    return apply


class QuantilesTDigest(ParameterizedAggregate):
    def __init__(self, quantiles: Sequence[float], expression: Any):
        # quantilesTDigest returns Array(Float64), not Float64.
        # Giving this expression Float() makes SQLAlchemy run float(value) on the complete
        # Python list returned by ClickHouse, raising:
        #   TypeError: float() argument must be a string or a real number, not 'list'
        # Use NullType for array aggregates so the dialect leaves the native Python list untouched.
        self.type = NullType()

        super().__init__("quantilesTDigest", quantiles, expression)


def quantilesTDigest(*quantiles: float):
    def apply(expression: Any) -> QuantilesTDigest:
        return QuantilesTDigest(quantiles, expression)

    return apply


class TopK(ParameterizedAggregate):
    def __init__(self, k: int, expression: Any):
        # Same as QuantilesTDigest.
        self.type = NullType()
        super().__init__("topK", k, expression)


def topK(k: int):
    def apply(expression: Any) -> TopK:
        return TopK(k, expression)

    return apply


class Histogram(ParameterizedAggregate):
    def __init__(self, bins: int, expression: Any):
        # Same as QuantilesTDigest.
        self.type = NullType()
        super().__init__("histogram", bins, expression)


def histogram(bins: int):
    def apply(expression: Any) -> TopK:
        return Histogram(bins, expression)

    return apply
