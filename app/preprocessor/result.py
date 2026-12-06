from typing import NamedTuple

from sqlalchemy import Function


class FitResult(NamedTuple):
    label: str
    expression: Function


class TransformResult(NamedTuple):
    label: str
    expression: Function
