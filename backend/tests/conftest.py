"""Shared pytest fixtures for backend tests.

`db_session` runs each test inside a transaction against the real
configured PostgreSQL database (app/db/session.py) and rolls it back
afterward, so tests can exercise real constraints/indexes/defaults
(DATABASE.md) without leaving data behind or needing a mocked DB.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy.orm import Session

from app.db.session import engine


@pytest.fixture()
def db_session() -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    # create_savepoint lets a test trigger and recover from its own
    # IntegrityError (via session.flush()/rollback()) without losing the
    # outer transaction that this fixture rolls back at teardown.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
