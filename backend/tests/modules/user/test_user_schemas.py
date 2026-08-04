"""Tests for the User/Auth Pydantic schemas (TASK-5.4)."""

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.modules.user.repository import UserRepository
from app.modules.user.schemas import SigninRequestSchema, SignupRequestSchema, UserResponseSchema


def test_user_response_schema_builds_from_a_user_model_instance(db_session: Session) -> None:
    user = UserRepository(db_session).create(email="jane@example.com", password_hash="hashed-value")

    schema = UserResponseSchema.model_validate(user)

    assert schema.id == user.id
    assert schema.email == "jane@example.com"
    assert schema.created_at == user.created_at
    assert not hasattr(schema, "password_hash")


def test_signup_request_schema_accepts_a_valid_payload() -> None:
    schema = SignupRequestSchema(email="jane@example.com", password="correct-horse-battery")

    assert schema.email == "jane@example.com"


def test_signup_request_schema_rejects_an_invalid_email() -> None:
    with pytest.raises(ValidationError):
        SignupRequestSchema(email="not-an-email", password="correct-horse-battery")


def test_signup_request_schema_rejects_a_too_short_password() -> None:
    with pytest.raises(ValidationError):
        SignupRequestSchema(email="jane@example.com", password="short")


def test_signin_request_schema_accepts_a_valid_payload() -> None:
    schema = SigninRequestSchema(email="jane@example.com", password="anything")

    assert schema.email == "jane@example.com"
