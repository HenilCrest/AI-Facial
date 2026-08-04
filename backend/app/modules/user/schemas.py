"""Pydantic schemas for the User/Auth module (TASK-5.4, `API_SPEC.md` §8.0.1-8.0.4)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# No source document specifies an exact minimum length (`API_SPEC.md`
# §8.0.1: "minimum length enforced server-side... not a source-document
# requirement") — 8 is a conservative, documented default, tunable here
# without touching call sites.
MIN_PASSWORD_LENGTH = 8


class SignupRequestSchema(BaseModel):
    """`POST /api/v1/auth/signup` request body (§8.0.1)."""

    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class SigninRequestSchema(BaseModel):
    """`POST /api/v1/auth/signin` request body (§8.0.2)."""

    email: EmailStr
    password: str = Field(min_length=1)


class UserResponseSchema(BaseModel):
    """Read-only representation of the authenticated user (§8.0.1/§8.0.4).

    Never includes `password_hash` — enforced by omission from this
    schema's fields, not by convention (`API_SPEC.md` §8.0.4 Business
    Rules).
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    created_at: datetime
