"""Tests for `UserResponseSchema` (TASK-5.2)."""

from sqlalchemy.orm import Session

from app.db.models.user import User
from app.modules.user.repository import UserRepository
from app.modules.user.schemas import UserResponseSchema


def test_builds_from_a_user_model_instance(db_session: Session) -> None:
    user: User = UserRepository(db_session).create()

    schema = UserResponseSchema.model_validate(user)

    assert schema.id == user.id
    assert schema.email is None
    assert schema.created_at == user.created_at
    assert schema.last_seen_at is None
