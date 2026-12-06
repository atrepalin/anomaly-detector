from enum import Enum


class ColumnTypeEnum(Enum):
    NUMERICAL = "numerical"
    CATEGORICAL = "categorical"
    DATETIME = "datetime"


class FitStatusEnum(Enum):
    PENDING = "pending"
    PREPROCESSING = "preprocessing"
    TRAINING = "training"
    SAVING = "saving"
    SUCCESS = "success"
    FAILURE = "failure"


class ScoreStatusEnum(Enum):
    PENDING = "pending"
    SCORING = "scoring"
    SUCCESS = "success"
    FAILURE = "failure"
