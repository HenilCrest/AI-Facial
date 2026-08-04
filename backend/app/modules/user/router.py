"""Auth API router — `API_SPEC.md` §8.0.1-8.0.4 (TASK-5.5)."""

from typing import Any

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.core.responses import success_response
from app.db.models.user import User
from app.modules.user.dependencies import (
    clear_session_cookie,
    get_current_user,
    get_user_service,
    set_session_cookie,
)
from app.modules.user.schemas import SigninRequestSchema, SignupRequestSchema, UserResponseSchema
from app.modules.user.service import UserService

router = APIRouter(prefix="/auth", tags=["User"])


def _user_data(user: User) -> dict[str, Any]:
    return UserResponseSchema.model_validate(user).model_dump(mode="json")


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequestSchema,
    response: Response,
    service: UserService = Depends(get_user_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """`POST /api/v1/auth/signup` (§8.0.1) — creates an account and starts a session."""
    user = service.sign_up(payload.email, payload.password)
    set_session_cookie(
        response,
        user.id,
        settings.session_secret,
        secure=settings.session_cookie_secure,
    )
    return success_response(_user_data(user), "Account created.")


@router.post("/signin")
def signin(
    payload: SigninRequestSchema,
    response: Response,
    service: UserService = Depends(get_user_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """`POST /api/v1/auth/signin` (§8.0.2) — authenticates and starts a session."""
    user = service.sign_in(payload.email, payload.password)
    set_session_cookie(
        response,
        user.id,
        settings.session_secret,
        secure=settings.session_cookie_secure,
    )
    return success_response(_user_data(user), "Signed in.")


@router.post("/signout")
def signout(
    response: Response,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """`POST /api/v1/auth/signout` (§8.0.3) — invalidates the current session.

    `get_current_user` already rejects a missing/invalid session with
    `401`, so a caller reaches this body only with a real session to
    clear (`API_SPEC.md` §8.0.3 error case). `user` is required only to
    prove that — it is not otherwise used.
    """
    del user
    clear_session_cookie(response, secure=settings.session_cookie_secure)
    return success_response(None, "Signed out.")


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> dict[str, Any]:
    """`GET /api/v1/auth/me` (§8.0.4) — returns the currently authenticated user."""
    return success_response(_user_data(user), "")
