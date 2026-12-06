from pydantic import BaseModel


class Table(BaseModel):
    database: str
    table: str


class SourceTable(Table):
    fit_order_by: list[str]


class DestinationTable(Table):
    primary_key: list[str]
