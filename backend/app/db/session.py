"""SQLAlchemy engine and session factory (TASK-2.1).

Reads DATABASE_URL directly from the environment. A typed, app-wide
settings object is introduced in TASK-3.1 (Phase 3 — Backend
Foundation), which comes after this phase in the build order
(TASKS.md §4), so this module deliberately does not depend on it yet.
"""

import os
from io import StringIO
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def _load_env_file() -> None:
    """Load `.env` with an encoding fallback (Windows cp1252 vs UTF-8)."""
    if not _ENV_PATH.exists():
        load_dotenv()
        return
    raw = _ENV_PATH.read_bytes()
    text: str | None = None
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        load_dotenv()
        return
    load_dotenv(stream=StringIO(text), override=False)


_load_env_file()

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not set. Copy backend/.env.example to backend/.env "
        "and provide a PostgreSQL connection string (ARCHITECTURE.md §9)."
    )

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)
