import logging
import sys
from typing import Any

import structlog

REQUEST_ID_HEADER = "X-Request-ID"

UVICORN_LIFECYCLE_PREFIXES = (
    "Started server process",
    "Waiting for application startup",
    "Application startup complete",
    "Shutting down",
    "Finished server process",
)


def shared_processors() -> list[Any]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", key="time"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]


class UvicornLifecycleFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno >= logging.ERROR:
            return True
        message = record.getMessage()
        return any(message.startswith(prefix) for prefix in UVICORN_LIFECYCLE_PREFIXES)


class StructlogProcessorFormatter(structlog.stdlib.ProcessorFormatter):
    def __init__(self, production: bool = False, **kwargs: Any) -> None:
        renderer = (
            structlog.processors.JSONRenderer()
            if production
            else structlog.dev.ConsoleRenderer()
        )
        super().__init__(
            foreign_pre_chain=shared_processors(),
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                renderer,
            ],
            **kwargs,
        )


def _configure_structlog() -> None:
    structlog.configure(
        processors=shared_processors()
        + [structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def _configure_app_logger(production: bool) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructlogProcessorFormatter(production=production))

    app_logger = logging.getLogger("app")
    app_logger.handlers.clear()
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO if production else logging.DEBUG)
    app_logger.propagate = False


def _configure_uvicorn_error_logger(production: bool) -> None:
    error_logger = logging.getLogger("uvicorn.error")
    error_logger.handlers.clear()

    handler = logging.StreamHandler(sys.stderr)
    if production:
        handler.setFormatter(StructlogProcessorFormatter(production=True))
        handler.addFilter(UvicornLifecycleFilter())
    else:
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(name)s | %(levelprefix)s %(message)s",
            )
        )
        try:
            from uvicorn.logging import DefaultFormatter

            handler.setFormatter(
                DefaultFormatter(
                    fmt="%(asctime)s | %(name)s | %(levelprefix)s %(message)s",
                    use_colors=None,
                )
            )
        except ImportError:
            pass

    error_logger.addHandler(handler)
    error_logger.setLevel(logging.INFO)
    error_logger.propagate = False


def configure_logging(production: bool) -> None:
    _configure_structlog()
    _configure_app_logger(production)
    _configure_uvicorn_error_logger(production)


def get_uvicorn_log_config(production: bool) -> dict[str, Any]:
    if production:
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "loggers": {
                "uvicorn": {"handlers": [], "level": "INFO", "propagate": False},
                "uvicorn.access": {"handlers": [], "level": "INFO", "propagate": False},
            },
        }

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "access": {
                "()": "uvicorn.logging.AccessFormatter",
                "fmt": '%(asctime)s | %(name)s | %(levelprefix)s %(client_addr)s - "%(request_line)s" %(status_code)s',
            },
        },
        "handlers": {
            "uvicorn_access": {
                "formatter": "access",
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
            },
        },
        "loggers": {
            "uvicorn": {"handlers": [], "level": "INFO", "propagate": False},
            "uvicorn.access": {
                "handlers": ["uvicorn_access"],
                "level": "INFO",
                "propagate": False,
            },
        },
    }
