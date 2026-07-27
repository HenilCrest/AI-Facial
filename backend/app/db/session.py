"""SQLAlchemy engine and session factory (TASK-2.1).

Reads DATABASE_URL directly from the environment. A typed, app-wide
settings object is introduced in TASK-3.1 (Phase 3 — Backend
Foundation), which comes after this phase in the build order
(TASKS.md §4), so this module deliberately does not depend on it yet.
"""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

load_dotenv()

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not set. Copy backend/.env.example to backend/.env "
        "and provide a PostgreSQL connection string (ARCHITECTURE.md §9)."
    )

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)
