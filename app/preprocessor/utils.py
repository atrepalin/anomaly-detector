from sqlalchemy import Executable, Function, func, literal, null


def numeric_raw_expr(source_column: Executable) -> Function:
    raw = func.toFloat64(source_column)
    finite = func.ifNull(func.isFinite(raw), literal(0))
    return getattr(func, "if")(finite, raw, null())
