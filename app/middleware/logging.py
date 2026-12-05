import time
from contextvars import ContextVar
from uuid import uuid4

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.logging.config import REQUEST_ID_HEADER

LoggerKey = "request_logger"
_request_logger: ContextVar[structlog.stdlib.BoundLogger | None] = ContextVar(
    LoggerKey,
    default=None,
)

_COMPONENT_NAME = "middleware/logger"


def get_request_logger() -> structlog.stdlib.BoundLogger:
    logger = _request_logger.get()
    if logger is not None:
        return logger
    return structlog.get_logger("app")


def _get_header(scope: Scope, name: str) -> str:
    name_bytes = name.lower().encode("latin-1")
    for header_name, header_value in scope.get("headers", []):
        if header_name.lower() == name_bytes:
            return header_value.decode("latin-1")
    return ""


def _client_addr(scope: Scope) -> str:
    client = scope.get("client")
    if client is None:
        return "unknown"
    host, port = client
    return f"{host}:{port}"


class LoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._component_logger: structlog.stdlib.BoundLogger = structlog.get_logger(
            "app"
        ).bind(component=_COMPONENT_NAME)
        self._component_logger.info("Logger middleware enabled")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        await self._handle_http(scope, receive, send)

    async def _handle_http(self, scope: Scope, receive: Receive, send: Send) -> None:
        start = time.perf_counter()
        request_id = _get_header(scope, REQUEST_ID_HEADER) or str(uuid4())
        method = scope.get("method", "")
        path = scope.get("path", "")
        remote_addr = _client_addr(scope)
        user_agent = _get_header(scope, "User-Agent")

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=method,
            path=path,
            remote_addr=remote_addr,
            user_agent=user_agent,
        )

        entry = self._component_logger.bind(
            method=method,
            path=path,
            remote_addr=remote_addr,
            user_agent=user_agent,
            request_id=request_id,
        )
        token = _request_logger.set(entry)

        status_code = 500
        response_bytes = 0

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, response_bytes
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = list(message.get("headers", []))
                headers.append(
                    (
                        REQUEST_ID_HEADER.lower().encode("latin-1"),
                        request_id.encode("latin-1"),
                    )
                )
                message = {**message, "headers": headers}
            elif message["type"] == "http.response.body":
                response_bytes += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000

            entry.info(
                msg="request completed",
                status=status_code,
                bytes=response_bytes,
                duration=f"{duration_ms:.2f}ms",
            )

            _request_logger.reset(token)
            structlog.contextvars.clear_contextvars()
