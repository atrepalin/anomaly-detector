from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.middleware.cors import CORSMiddleware

from app.health.router import health_router
from app.logging.config import configure_logging, get_uvicorn_log_config
from app.middleware.logging import LoggingMiddleware
from app.router import app_lifespan, router
from config import PRODUCTION

configure_logging(PRODUCTION)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with app_lifespan(app):
        yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(LoggingMiddleware)

Instrumentator().instrument(app).expose(app, tags=["system"])

app.include_router(router)
app.include_router(health_router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=not PRODUCTION,
        log_config=get_uvicorn_log_config(PRODUCTION),
    )
