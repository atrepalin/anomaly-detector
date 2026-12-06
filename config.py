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
