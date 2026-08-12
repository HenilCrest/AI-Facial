"""Tests for `BeforeAfterAssetRepository` (P2-BA-003/004/010)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository


def _make_phase2_analysis(db_session: Session) -> tuple[FacialAnalysis, PoseImage]:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status="VALID",
        storage_reference="poses/front.jpg",
    )
    db_session.add(pose_image)
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_image


class TestStartAttempt:
    def test_new_attempt_lands_in_generating(self, db_session: Session) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)

        asset = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)

        assert asset.status == "generating"
        assert asset.feature == "hair"
        assert asset.source_pose_image_id == pose_image.id
        assert asset.completed_at is None

    def test_retry_creates_a_second_row_not_an_update(self, db_session: Session) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)

        first = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        second = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)

        assert first.id != second.id
        count = (
            db_session.query(type(first))
            .filter_by(facial_analysis_id=analysis.id, feature="hair")
            .count()
        )
        assert count == 2


class TestMarkGenerated:
    def test_populates_storage_and_completed_at(self, db_session: Session) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, analysis.user_id, "skin", pose_image.id)

        repo.mark_generated(
            asset,
            storage_reference="generated/skin-1.png",
            provider="stub",
            provider_model_version="v0",
            generation_params={"note": "test"},
        )

        assert asset.status == "generated"
        assert asset.generated_storage_reference == "generated/skin-1.png"
        assert asset.provider == "stub"
        assert asset.completed_at is not None


class TestMarkFailed:
    def test_populates_failure_reason_and_completed_at_without_storage(
        self, db_session: Session
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, analysis.user_id, "jaw", pose_image.id)

        repo.mark_failed(asset, failure_reason="This visualization could not be generated.")

        assert asset.status == "failed"
        assert asset.generated_storage_reference is None
        assert asset.completed_at is not None
        assert asset.failure_reason == "This visualization could not be generated."


class TestGetLatestByFeature:
    def test_returns_none_when_no_attempt_exists(self, db_session: Session) -> None:
        analysis, _pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)

        assert repo.get_latest_by_feature(analysis.id, "hair") is None

    def test_returns_the_most_recent_attempt(self, db_session: Session) -> None:
        # Postgres `now()` (the column's server default) returns the
        # *transaction* start time, so two rows inserted in the same
        # transaction get an identical `requested_at` — an explicit,
        # earlier timestamp makes the DESC ordering under test unambiguous
        # (mirrors `test_report_repository.py`'s identical reasoning).
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)
        first = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        first.requested_at = datetime.now(UTC) - timedelta(minutes=5)
        repo.mark_failed(first, failure_reason="x")
        second = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)

        latest = repo.get_latest_by_feature(analysis.id, "hair")

        assert latest is not None
        assert latest.id == second.id


class TestListLatestByAnalysis:
    def test_empty_when_no_attempts(self, db_session: Session) -> None:
        analysis, _pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)

        assert repo.list_latest_by_analysis(analysis.id) == {}

    def test_only_latest_row_per_feature_is_returned(self, db_session: Session) -> None:
        # See `test_returns_the_most_recent_attempt` above re: Postgres
        # transaction-scoped `now()`.
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)
        hair_first = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        hair_first.requested_at = datetime.now(UTC) - timedelta(minutes=5)
        repo.mark_failed(hair_first, failure_reason="x")
        hair_second = repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)
        repo.start_attempt(analysis.id, analysis.user_id, "jaw", pose_image.id)

        latest = repo.list_latest_by_analysis(analysis.id)

        assert set(latest) == {"hair", "jaw"}
        assert latest["hair"].id == hair_second.id


class TestListAnalysisIdsWithAnyAttempt:
    """P2-DASH-001: batched availability lookup for the dashboard list."""

    def test_empty_input_returns_empty_set(self, db_session: Session) -> None:
        repo = BeforeAfterAssetRepository(db_session)

        assert repo.list_analysis_ids_with_any_attempt([]) == set()

    def test_analysis_with_no_attempts_is_excluded(self, db_session: Session) -> None:
        analysis, _pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)

        assert repo.list_analysis_ids_with_any_attempt([analysis.id]) == set()

    def test_analysis_with_any_attempt_is_included_regardless_of_status(
        self, db_session: Session
    ) -> None:
        analysis, pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)
        repo.start_attempt(analysis.id, analysis.user_id, "hair", pose_image.id)

        assert repo.list_analysis_ids_with_any_attempt([analysis.id]) == {analysis.id}

    def test_only_requested_ids_with_attempts_are_returned(self, db_session: Session) -> None:
        with_attempt, pose_image = _make_phase2_analysis(db_session)
        without_attempt, _pose_image = _make_phase2_analysis(db_session)
        repo = BeforeAfterAssetRepository(db_session)
        repo.start_attempt(with_attempt.id, with_attempt.user_id, "hair", pose_image.id)

        result = repo.list_analysis_ids_with_any_attempt([with_attempt.id, without_attempt.id])

        assert result == {with_attempt.id}
