"""Questionnaire API router — `API_SPEC.md` §8.1-8.3 (TASK-6.2, 6.6, 6.7)."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.core.responses import success_response
from app.db.models.user import User
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.questionnaire.schemas import (
    QuestionnaireDefinitionSchema,
    QuestionnaireResponseCreatedSchema,
    QuestionnaireResponseCreateSchema,
    QuestionnaireResponseDetailSchema,
)
from app.modules.questionnaire.service import QuestionnaireService
from app.modules.user.dependencies import get_current_user

router = APIRouter(prefix="/questionnaire", tags=["Questionnaire"])


def get_questionnaire_service(db: Session = Depends(get_db)) -> QuestionnaireService:
    """Provide a `QuestionnaireService` bound to the request-scoped DB session."""
    return QuestionnaireService(QuestionnaireRepository(db))


@router.get("")
def get_questionnaire_definition(
    service: QuestionnaireService = Depends(get_questionnaire_service),
) -> dict[str, Any]:
    """`GET /api/v1/questionnaire` (§8.1) — no authentication required.

    Static, non-user-specific content, per `API_SPEC.md` §4/§8.1.
    """
    definition = service.get_definition()
    data = QuestionnaireDefinitionSchema.model_validate(definition).model_dump(mode="json")
    return success_response(data, "")


@router.post("/responses", status_code=status.HTTP_201_CREATED)
def submit_questionnaire_response(
    payload: QuestionnaireResponseCreateSchema,
    user: User = Depends(get_current_user),
    service: QuestionnaireService = Depends(get_questionnaire_service),
) -> dict[str, Any]:
    """`POST /api/v1/questionnaire/responses` (§8.2) — guest-compatible.

    `get_current_user` transparently bootstraps an anonymous identity when
    none exists yet (`API_SPEC.md` §4), so this endpoint works without a
    pre-existing account.
    """
    response = service.submit_response(user.id, payload.responses, payload.completed)
    data = QuestionnaireResponseCreatedSchema.model_validate(response).model_dump(mode="json")
    return success_response(data, "Questionnaire response saved.")


@router.get("/responses/{response_id}")
def get_questionnaire_response(
    response_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: QuestionnaireService = Depends(get_questionnaire_service),
) -> dict[str, Any]:
    """`GET /api/v1/questionnaire/responses/{id}` (§8.3) — ownership-scoped."""
    response = service.get_response(user.id, response_id)
    data = QuestionnaireResponseDetailSchema.model_validate(response).model_dump(mode="json")
    return success_response(data, "")
