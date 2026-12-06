from typing import Any

from sqlalchemy import Select, text


def build_where_expression(where: str, where_params: dict[str, Any] | None = None):
    """Build a SQLAlchemy text predicate with separately bound values.

    The predicate structure is trusted SQL supplied by the API caller; values
    should be passed through ``where_params`` (for example ``:start``) rather
    than interpolated into the SQL string.
    """
    params = where_params or {}
    return text(where).bindparams(**params)


def build_select(
    stmt: Select,
    limit: int | None = None,
    offset: int | None = None,
    where: str | None = None,
    where_params: dict[str, Any] | None = None,
):
    if (limit := limit) is not None:
        stmt = stmt.limit(limit)

    if (offset := offset) is not None:
        stmt = stmt.offset(offset)

    if (where := where) is not None:
        stmt = stmt.where(build_where_expression(where, where_params))

    return stmt
