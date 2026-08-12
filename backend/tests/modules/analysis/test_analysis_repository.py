"""Integration tests for the facial analysis repository (TASK-8.1)."""

import uuid

import pytest
from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.repository import (
    AnalysisAlreadyCompletedError,
    FacialAnalysisRepository,
)


def _make_inputs(db_session: Session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    user = User()
    db_session.add(user)
    db_session.flush()

    questionnaire_response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}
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

    return user.id, questionnaire_response.id, image.id


class TestCreatePending:
    def test_creates_a_pending_row(self, db_session: Session) -> None:
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)

        analysis = repository.create_pending(user_id, response_id, image_id)

        assert analysis.id is not None
        assert analysis.status == "pending"
        assert analysis.measurements is None
        assert analysis.analysis_content is None
        assert analysis.is_unlocked is False

    def test_repeated_calls_create_distinct_rows(self, db_session: Session) -> None:
        """API_SPEC.md §8.6 Business Rules: retries create new rows, never reuse one."""
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)

        first = repository.create_pending(user_id, response_id, image_id)
        second = repository.create_pending(user_id, response_id, image_id)

        assert first.id != second.id


class TestGetById:
    def test_returns_none_for_a_missing_id(self, db_session: Session) -> None:
        repository = FacialAnalysisRepository(db_session)
        missing_id = uuid.UUID("00000000-0000-0000-0000-000000000000")

        assert repository.get_by_id(missing_id) is None


class TestStatusTransitions:
    def test_mark_processing_transitions_from_pending(self, db_session: Session) -> None:
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)

        repository.mark_processing(analysis)

        assert analysis.status == "processing"

    def test_mark_completed_populates_content_and_locks_row(self, db_session: Session) -> None:
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)
        repository.mark_processing(analysis)

        repository.mark_completed(
            analysis,
            measurements={"face_width_to_height_ratio": 0.8},
            analysis_content={"hair": {"summary": "..."}},
            prompt_version="1.0",
        )

        assert analysis.status == "completed"
        assert analysis.measurements == {"face_width_to_height_ratio": 0.8}
        assert analysis.analysis_content == {"hair": {"summary": "..."}}
        assert analysis.prompt_version == "1.0"

    def test_mark_failed_transitions_without_populating_content(self, db_session: Session) -> None:
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)
        repository.mark_processing(analysis)

        repository.mark_failed(analysis)

        assert analysis.status == "failed"
        assert analysis.measurements is None
        assert analysis.analysis_content is None

    def test_mark_phase2_processing_complete_transitions_without_narrative_fields(
        self, db_session: Session
    ) -> None:
        """Unlike `mark_completed`, this never writes `analysis_content`/
        `prompt_version` — the Phase 2 narrative stage isn't wired in yet."""
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)
        repository.mark_processing(analysis)

        repository.mark_phase2_processing_complete(analysis)

        assert analysis.status == "completed"
        assert analysis.analysis_content is None
        assert analysis.prompt_version is None


class TestImmutabilityAfterCompletion:
    """`ARCHITECTURE.md` §5: a completed row is locked — no method may mutate it again."""

    def _completed_analysis(
        self, db_session: Session
    ) -> tuple[FacialAnalysisRepository, FacialAnalysis]:
        user_id, response_id, image_id = _make_inputs(db_session)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)
        repository.mark_processing(analysis)
        repository.mark_completed(
            analysis,
            measurements={"a": 1},
            analysis_content={"hair": {"summary": "x"}},
            prompt_version="1.0",
        )
        return repository, analysis

    def test_mark_processing_raises_on_completed_row(self, db_session: Session) -> None:
        repository, analysis = self._completed_analysis(db_session)

        with pytest.raises(AnalysisAlreadyCompletedError):
            repository.mark_processing(analysis)

    def test_mark_completed_raises_on_already_completed_row(self, db_session: Session) -> None:
        repository, analysis = self._completed_analysis(db_session)

        with pytest.raises(AnalysisAlreadyCompletedError):
            repository.mark_completed(
                analysis,
                measurements={"a": 2},
                analysis_content={"hair": {"summary": "y"}},
                prompt_version="1.0",
            )

        # Original content is untouched.
        assert analysis.measurements == {"a": 1}

    def test_mark_failed_raises_on_completed_row(self, db_session: Session) -> None:
        repository, analysis = self._completed_analysis(db_session)

        with pytest.raises(AnalysisAlreadyCompletedError):
            repository.mark_failed(analysis)

        assert analysis.status == "completed"

    def test_mark_phase2_processing_complete_raises_on_completed_row(
        self, db_session: Session
    ) -> None:
        repository, analysis = self._completed_analysis(db_session)

        with pytest.raises(AnalysisAlreadyCompletedError):
            repository.mark_phase2_processing_complete(analysis)
