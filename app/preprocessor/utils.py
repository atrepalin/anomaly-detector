from typing import overload

from sqlalchemy import Executable, Function, func, literal, null


def numeric_raw_expr(source_column: Executable) -> Function:
    raw = func.toFloat64(source_column)
    finite = func.ifNull(func.isFinite(raw), literal(0))
    return getattr(func, "if")(finite, raw, null())


@overload
def fit_alias(suffix: str) -> str: ...


@overload
def fit_alias(suffix: str, column_name: str) -> str: ...


def fit_alias(suffix: str, column_name: str | None = None) -> str:
    if column_name is not None:
        return f"__fit__{column_name}__{suffix}"

    return f"__fit__{suffix}"
