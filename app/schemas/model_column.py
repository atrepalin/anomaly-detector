from pydantic import BaseModel, ConfigDict

from app.preprocessor.pipeline import Column
from app.shared.enums import ColumnTypeEnum


class ApiModelColumn(BaseModel):
    column_name: str
    column_type: ColumnTypeEnum
    definition: Column

    model_config = ConfigDict(from_attributes=True)
