"""Shared FastAPI dependencies (DB session, etc.).

`get_db` (TASK-3.3) provides a request-scoped SQLAlchemy session with
commit/rollback lifecycle management, used by every module's repository
layer via `Depends(get_db)`.
"""

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.db.session import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Yield a request-scoped session; commit on success, roll back on error.

    Never leaves partial/inconsistent state visible per `DATABASE.md` §8 —
    a raised exception rolls back whatever the request had written before
    propagating, rather than committing a partial write.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
