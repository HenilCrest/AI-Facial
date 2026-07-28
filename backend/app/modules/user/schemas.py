"""Pydantic schemas for the (currently minimal) user resource (TASK-5.2).

`API_SPEC.md` §7 defines no standalone `/users` endpoint, so this schema is
not yet wired to a router — it exists so other modules (e.g. a future
dashboard response embedding the owning user) have a single, spec-matching
shape to reuse rather than inventing an ad hoc one, per the DRY principle
in `CLAUDE.md` §5.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserResponseSchema(BaseModel):
    """Read-only representation of the identity/session anchor row."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str | None
    created_at: datetime
    last_seen_at: datetime | None
