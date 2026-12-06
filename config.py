import os

from dotenv import load_dotenv

load_dotenv()

PRODUCTION = os.environ.get("PRODUCTION", "false").lower() == "true"

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND", "redis://localhost:6379/1"
)

CLICKHOUSE_URL = os.environ.get(
    "CLICKHOUSE_URL", "clickhousedb+async://admin:admin@localhost:8123/"
)

POSTGRES_URL = os.environ.get(
    "POSTGRES_URL", "postgresql+asyncpg://admin:admin@localhost:5432/postgres"
)

MODEL_CONFIG_DIR = os.environ.get("MODEL_CONFIG_DIR", "./models")
