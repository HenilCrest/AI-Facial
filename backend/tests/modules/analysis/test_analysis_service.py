"""Integration tests for the analysis pipeline orchestration service (TASK-8.9).

Exercises the real CV pipeline (against synthetic face fixtures) and the
real retry/validation logic, with only the LLM client faked — this is the
one genuinely non-deterministic external dependency
(`CODING_STANDARDS.md` §15: external calls must be mocked, never live).
"""

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.storage.base import StorageBackend
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import (
    make_blank_image_bytes,
    make_synthetic_face_bytes,
)


class FakeStorage(StorageBackend):
    """In-memory `StorageBackend` returning fixed bytes for any reference."""

    def __init__(self, image_bytes: bytes) -> None:
        self._image_bytes = image_bytes

    def save(self, key: str, data: bytes) -> str:
        raise NotImplementedError

    def read(self, storage_reference: str) -> bytes:
        return self._image_bytes

    def get_url(self, storage_reference: str) -> str:
        raise NotImplementedError

    def delete(self, storage_reference: str) -> None:
        raise NotImplementedError

    def exists(self, storage_reference: str) -> bool:
        return True


class FakeLLMClient:
    """Duck-typed stand-in for `LLMClient` — returns scripted responses in order."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.call_count = 0

    def generate(self, prompt_text: str) -> str:
        self.call_count += 1
        return self._responses.pop(0)


def _valid_llm_response() -> str:
    return json.dumps({key: {"summary": f"Notes on {key}."} for key in REQUIRED_FEATURE_KEYS})


def _make_pending_analysis(db_session: Session) -> tuple[uuid.UUID, FacialAnalysisRepository]:
    user = User()
    db_session.add(user)
    db_session.flush()

    questionnaire_response = QuestionnaireResponse(
        user_id=user.id, responses={"q_goal": "General curiosity"}
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/user/token.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([questionnaire_response, image])
    db_session.flush()

    analysis_repository = FacialAnalysisRepository(db_session)
    analysis = analysis_repository.create_pending(user.id, questionnaire_response.id, image.id)
    return analysis.id, analysis_repository


def _make_service(
    db_session: Session, image_bytes: bytes, llm_responses: list[str]
) -> tuple[AnalysisService, FakeLLMClient]:
    llm_client = FakeLLMClient(llm_responses)
    service = AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=FakeStorage(image_bytes),
        llm_client=llm_client,
        retry_backoff_seconds=0.0,
        retry_sleep=lambda _seconds: None,
    )
    return service, llm_client


class TestRunPipelineFullSuccessPath:
    def test_completes_and_persists_measurements_and_content(self, db_session: Session) -> None:
        analysis_id, repository = _make_pending_analysis(db_session)
        service, _ = _make_service(db_session, make_synthetic_face_bytes(), [_valid_llm_response()])

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "completed"
        assert analysis.measurements is not None
        assert analysis.analysis_content is not None
        assert set(analysis.analysis_content.keys()) >= set(REQUIRED_FEATURE_KEYS)
        assert analysis.prompt_version == "1.3"


class TestRunPipelineCvStageFailure:
    def test_no_face_detected_marks_failed_without_calling_llm(self, db_session: Session) -> None:
        analysis_id, repository = _make_pending_analysis(db_session)
        service, llm_client = _make_service(db_session, make_blank_image_bytes(), [])

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "failed"
        assert analysis.measurements is None
        assert analysis.analysis_content is None
        assert llm_client.call_count == 0


class TestRunPipelineLlmStageFailureThenRetrySuccess:
    def test_recovers_on_the_single_retry(self, db_session: Session) -> None:
        analysis_id, repository = _make_pending_analysis(db_session)
        service, llm_client = _make_service(
            db_session,
            make_synthetic_face_bytes(),
            ["not valid json", _valid_llm_response()],
        )

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "completed"
        assert llm_client.call_count == 2


class _FakeQuestionnaireRepositoryReturningNone:
    """Duck-typed stand-in whose lookup always misses (simulates the
    'referenced questionnaire_response no longer exists' defensive path)."""

    def get_by_id(self, questionnaire_response_id: uuid.UUID) -> None:
        return None


class TestRunPipelineMissingQuestionnaireResponse:
    def test_marks_failed_instead_of_getting_stuck_in_processing(self, db_session: Session) -> None:
        analysis_id, repository = _make_pending_analysis(db_session)
        llm_client = FakeLLMClient([])
        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=_FakeQuestionnaireRepositoryReturningNone(),  # type: ignore[arg-type]
            image_repository=UploadedImageRepository(db_session),
            storage=FakeStorage(make_synthetic_face_bytes()),
            llm_client=llm_client,
            retry_backoff_seconds=0.0,
            retry_sleep=lambda _seconds: None,
        )

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "failed"
        assert llm_client.call_count == 0


class TestRunPipelineLlmStageDoubleFailure:
    def test_marks_failed_after_exhausting_the_retry(self, db_session: Session) -> None:
        analysis_id, repository = _make_pending_analysis(db_session)
        service, llm_client = _make_service(
            db_session,
            make_synthetic_face_bytes(),
            ["not valid json", "still not valid json"],
        )

        service.run_pipeline(analysis_id)

        analysis = repository.get_by_id(analysis_id)
        assert analysis is not None
        assert analysis.status == "failed"
        assert analysis.measurements is None
        assert analysis.analysis_content is None
        assert llm_client.call_count == 2


def _empty_service(db_session: Session) -> AnalysisService:
    """A service with no CV/LLM dependencies wired — only `create_analysis`
    and `get_status` are exercised by the tests using this, neither of
    which reaches the pipeline stages."""
    return AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=FakeStorage(b""),
        llm_client=FakeLLMClient([]),
    )


class TestCreateAnalysis:
    def test_creates_a_pending_row_for_valid_inputs(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id,
            responses={"q_gender": "Female"},
            completed_at=datetime.now(UTC),
        )
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)

        analysis = service.create_analysis(user.id, questionnaire_response.id, image.id)

        assert analysis.status == "pending"

    def test_missing_questionnaire_response_raises_not_found(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add(image)
        db_session.flush()
        service = _empty_service(db_session)

        with pytest.raises(NotFoundError):
            service.create_analysis(user.id, uuid.uuid4(), image.id)

    def test_questionnaire_owned_by_someone_else_raises_not_found(
        self, db_session: Session
    ) -> None:
        """API_SPEC.md §8.6: merged 404 for missing-or-not-owned referenced ids."""
        owner = User()
        other_user = User()
        db_session.add_all([owner, other_user])
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=owner.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        image = UploadedImage(
            user_id=other_user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)

        with pytest.raises(NotFoundError):
            service.create_analysis(other_user.id, questionnaire_response.id, image.id)

    def test_incomplete_questionnaire_raises_conflict(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=None
        )
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)

        with pytest.raises(ConflictError):
            service.create_analysis(user.id, questionnaire_response.id, image.id)

    def test_missing_uploaded_image_raises_not_found(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        db_session.add(questionnaire_response)
        db_session.flush()
        service = _empty_service(db_session)

        with pytest.raises(NotFoundError):
            service.create_analysis(user.id, questionnaire_response.id, uuid.uuid4())

    def test_unvalidated_image_raises_conflict(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="pending",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)

        with pytest.raises(ConflictError):
            service.create_analysis(user.id, questionnaire_response.id, image.id)

    def test_repeated_calls_create_distinct_rows(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)

        first = service.create_analysis(user.id, questionnaire_response.id, image.id)
        second = service.create_analysis(user.id, questionnaire_response.id, image.id)

        assert first.id != second.id


class TestGetStatus:
    def test_owner_can_fetch_status(self, db_session: Session) -> None:
        user = User()
        db_session.add(user)
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        image = UploadedImage(
            user_id=user.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)
        analysis = service.create_analysis(user.id, questionnaire_response.id, image.id)

        fetched = service.get_status(user.id, analysis.id)

        assert fetched.id == analysis.id

    def test_missing_id_raises_not_found(self, db_session: Session) -> None:
        service = _empty_service(db_session)

        with pytest.raises(NotFoundError):
            service.get_status(uuid.uuid4(), uuid.uuid4())

    def test_non_owner_raises_forbidden(self, db_session: Session) -> None:
        owner = User()
        other_user = User()
        db_session.add_all([owner, other_user])
        db_session.flush()
        questionnaire_response = QuestionnaireResponse(
            user_id=owner.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        image = UploadedImage(
            user_id=owner.id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()
        service = _empty_service(db_session)
        analysis = service.create_analysis(owner.id, questionnaire_response.id, image.id)

        with pytest.raises(ForbiddenError):
            service.get_status(other_user.id, analysis.id)
