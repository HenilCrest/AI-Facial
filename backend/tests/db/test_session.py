"""Unit tests for the SQLAlchemy engine/session factory (TASK-2.1)."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, engine


def test_session_factory_creates_working_session() -> None:
    session = SessionLocal()
    try:
        assert isinstance(session, Session)
        assert session.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        session.close()


def test_engine_connects_to_configured_database() -> None:
    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1
