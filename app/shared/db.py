from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from config import POSTGRES_URL

from .models import *

engine = create_async_engine(POSTGRES_URL, pool_pre_ping=True)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def init_database() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
