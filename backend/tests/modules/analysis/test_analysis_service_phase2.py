"""Tests for `AnalysisService.create_phase2_analysis` (P2-API-007)."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.storage.base import StorageBackend
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.upload.repository import UploadedImageRepository


class _UnusedStorage(StorageBackend):
    """No CV/LLM work happens in these tests — every method is unreachable."""

    def save(self, key: str, data: bytes) -> str:
        raise NotImplementedError

    def read(self, storage_reference: str) -> bytes:
        raise NotImplementedError

    def get_url(self, storage_reference: str) -> str:
        raise NotImplementedError

    def delete(self, storage_reference: str) -> None:
        raise NotImplementedError

    def exists(self, storage_reference: str) -> bool:
        raise NotImplementedError


class _UnusedLLMClient:
    def generate(self, prompt_text: str) -> str:
        raise NotImplementedError


def _make_service(db_session: Session) -> AnalysisService:
    return AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=_UnusedStorage(),
        llm_client=_UnusedLLMClient(),
        db=db_session,
        capture_set_repository=PoseCaptureSetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
    )


def _make_ready_capture_set(
    db_session: Session, user: User, *, all_valid: bool = True
) -> PoseCaptureSet:
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()
    image_repo = PoseImageRepository(db_session)
    pose_types = (
        "FRONT_FACE",
        "LEFT_PROFILE",
        "RIGHT_PROFILE",
        "LEFT_45",
        "RIGHT_45",
        "SMILE",
        "TOP_OF_HEAD",
    )
    for index, pose_type in enumerate(pose_types):
        slot = image_repo.create_slot(
            capture_set.id,
            pose_type,
            storage_reference=f"poses/{pose_type}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID" if (all_valid or index < 6) else "REJECTED"
    db_session.flush()
    return capture_set


def _make_completed_questionnaire(db_session: Session, user: User) -> QuestionnaireResponse:
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(response)
    db_session.flush()
    return response


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


class TestCreatePhase2Analysis:
    def test_all_seven_valid_freezes_and_creates_analysis(self, db_session: Session) -> None:
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user)
        service = _make_service(db_session)

        analysis, created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )

        assert created is True
        assert analysis.pose_capture_set_id == capture_set.id
        assert analysis.uploaded_image_id is None
        db_session.refresh(capture_set)
        assert capture_set.status == "frozen"

    def test_not_all_seven_valid_raises_capture_not_ready(self, db_session: Session) -> None:
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user, all_valid=False)
        service = _make_service(db_session)

        with pytest.raises(ConflictError) as exc_info:
            service.create_phase2_analysis(user.id, questionnaire.id, capture_set.id)
        assert exc_info.value.errors[0]["code"] == "CAPTURE_NOT_READY"

    def test_repeat_call_for_already_frozen_set_returns_existing_analysis(
        self, db_session: Session
    ) -> None:
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user)
        service = _make_service(db_session)
        first, first_created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )

        second_questionnaire = _make_completed_questionnaire(db_session, user)
        second, second_created = service.create_phase2_analysis(
            user.id, second_questionnaire.id, capture_set.id
        )

        assert first_created is True
        assert second_created is False
        assert second.id == first.id

    def test_missing_capture_set_raises_not_found(self, db_session: Session) -> None:
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        service = _make_service(db_session)

        with pytest.raises(NotFoundError):
            service.create_phase2_analysis(user.id, questionnaire.id, uuid.uuid4())

    def test_capture_set_owned_by_someone_else_raises_not_found(self, db_session: Session) -> None:
        owner = _make_user(db_session)
        other = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, other)
        capture_set = _make_ready_capture_set(db_session, owner)
        service = _make_service(db_session)

        with pytest.raises(NotFoundError):
            service.create_phase2_analysis(other.id, questionnaire.id, capture_set.id)

    def test_incomplete_questionnaire_raises_conflict(self, db_session: Session) -> None:
        user = _make_user(db_session)
        questionnaire = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=None
        )
        db_session.add(questionnaire)
        db_session.flush()
        capture_set = _make_ready_capture_set(db_session, user)
        service = _make_service(db_session)

        with pytest.raises(ConflictError):
            service.create_phase2_analysis(user.id, questionnaire.id, capture_set.id)


class TestEligibilityAgreesWithStartAnalysisGate:
    """P2-VAL-009: `can_start_analysis` and the server-side gate must never disagree."""

    def test_six_of_seven_valid_agrees_not_ready(self, db_session: Session) -> None:
        from app.modules.capture.service import CaptureService
        from app.modules.capture.storage import PoseImageStorage

        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user, all_valid=False)
        capture_service = CaptureService(
            db_session,
            PoseCaptureSetRepository(db_session),
            PoseImageRepository(db_session),
            PoseImageStorage(_UnusedStorage()),
        )
        analysis_service = _make_service(db_session)

        progress = capture_service.build_progress_view(capture_set)

        assert progress.can_start_analysis is False
        with pytest.raises(ConflictError) as exc_info:
            analysis_service.create_phase2_analysis(user.id, questionnaire.id, capture_set.id)
        assert exc_info.value.errors[0]["code"] == "CAPTURE_NOT_READY"

    def test_all_seven_valid_agrees_ready(self, db_session: Session) -> None:
        from app.modules.capture.service import CaptureService
        from app.modules.capture.storage import PoseImageStorage

        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user, all_valid=True)
        capture_service = CaptureService(
            db_session,
            PoseCaptureSetRepository(db_session),
            PoseImageRepository(db_session),
            PoseImageStorage(_UnusedStorage()),
        )
        analysis_service = _make_service(db_session)

        progress = capture_service.build_progress_view(capture_set)

        assert progress.can_start_analysis is True
        analysis, created = analysis_service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )
        assert created is True
