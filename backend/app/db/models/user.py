"""users table model (DATABASE.md §5.1).

Anchors identity/ownership for all downstream records so that
questionnaire responses, images, analyses, and reports can be scoped
to "belongs to this user" (ARCHITECTURE.md §9). Deliberately minimal —
no authentication columns are added here; Open Item #1 (auth
mechanism) is resolved at TASK-5.1, not here.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    email: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
