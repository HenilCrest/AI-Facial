"""SQLAlchemy declarative base (DATABASE.md).

Every ORM model in app/db/models registers against this single Base so
Alembic's autogenerate can discover the full schema from one metadata
object (see app/db/models/__init__.py, which imports every model).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
