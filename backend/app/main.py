"""FastAPI application entrypoint."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Fail fast if the database is unreachable at boot (TASK-2.1).

    A full DB-backed health endpoint is built separately in TASK-3.10;
    this is only a minimal boot-time connectivity check.
    """
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    logger.info("Database connection verified.")
    yield


app = FastAPI(title="AI Facial Analysis Platform API", lifespan=lifespan)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"status": "ok"}
