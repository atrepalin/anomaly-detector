from pydantic import BaseModel
from sqlalchemy import Executable, Function, func, literal

from .result import TransformResult

_tau = literal(2 * 3.141592653589793)


_periods = {
    "month": 12,
    "day": 31,
    "day_of_week": 7,
    "day_of_year": 366,
    "hour": 24,
    "minute": 60,
    "second": 60,
    "quarter": 4,
}


def _components(column: Executable) -> dict[str, Function]:
    return {
        "year": func.toYear(column),
        "month": func.toMonth(column),
        "day": func.toDayOfMonth(column),
        "day_of_week": func.toDayOfWeek(column) - literal(1),
        "day_of_year": func.toDayOfYear(column),
        "hour": func.toHour(column),
        "minute": func.toMinute(column),
        "second": func.toSecond(column),
        "quarter": func.toQuarter(column),
        "is_weekend": func.toUInt8(func.toDayOfWeek(column).in_([6, 7])),
    }


class DateTimeEncoding(BaseModel):
    components: list[str]
    cyclic: list[str]

    def transform(self, column: Executable):
        items: list[TransformResult] = []

        components = _components(column)

        for component in self.components:
            expr = components[component]

            if component in self.cyclic:
                period = _periods[component]

                angle = _tau * expr / literal(period)

                items.extend(
                    [
                        TransformResult(f".{component}.sin", func.sin(angle)),
                        TransformResult(f".{component}.cos", func.cos(angle)),
                    ]
                )
            else:
                items.append(TransformResult(f".{component}", expr))

        return items
