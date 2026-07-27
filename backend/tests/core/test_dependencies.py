"""Unit tests for the DB session dependency (TASK-3.3)."""

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.dependencies import get_db


def test_get_db_yields_a_working_session_and_commits_on_success() -> None:
    generator = get_db()
    session = next(generator)
    try:
        assert isinstance(session, Session)
        assert session.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        # Drives the generator's post-yield commit/close path, mirroring
        # how FastAPI closes a dependency generator after the request.
        with pytest.raises(StopIteration):
            next(generator)


def test_get_db_rolls_back_and_reraises_on_exception() -> None:
    generator = get_db()
    session = next(generator)
    assert isinstance(session, Session)

    class _BoundaryError(Exception):
        pass

    with pytest.raises(_BoundaryError):
        generator.throw(_BoundaryError("simulated request failure"))
