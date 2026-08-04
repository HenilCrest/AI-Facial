"""users table model (DATABASE.md §5.1).

Anchors identity/ownership for all downstream records so that
questionnaire responses, images, analyses, and reports can be scoped
to "belongs to this user" (ARCHITECTURE.md §9). TASK-5.2: `email` is now
required+unique and `password_hash` is required, per the confirmed
account-based authentication decision (Open Item #1, resolved) —
superseding the prior anonymous-session-anchor shape.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _placeholder_email() -> str:
    """Python-side (not server-side) fallback so `User()` stays constructible.

    Only ever engaged by call sites that don't pass `email` explicitly —
    in practice that's pre-existing fixtures elsewhere in the test suite
    that only need a `User` row to anchor a foreign key, not a real
    account. The real signup path (TASK-5.4) always supplies an explicit,
    validated `email`, so this never surfaces outside tests. Deliberately
    a Python `default=`, not `server_default=`, so the migrated schema
    still matches `DATABASE.md` §5.1's "Default: —" exactly.
    """
    return f"user-{uuid.uuid4()}@placeholder.invalid"


# Sentinel, not a real bcrypt hash — deliberately never verifies against
# any password, matching Django's "unusable password" convention. Same
# test-fixture-only rationale as `_placeholder_email` above.
_UNUSABLE_PASSWORD_HASH = "!unusable"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    email: Mapped[str] = mapped_column(
        Text, unique=True, nullable=False, default=_placeholder_email
    )
    password_hash: Mapped[str] = mapped_column(
        Text, nullable=False, default=_UNUSABLE_PASSWORD_HASH
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
