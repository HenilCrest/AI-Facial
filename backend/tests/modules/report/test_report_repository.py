"""Unit/integration tests for `ReportFileRepository` (TASK-10.1)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.report.repository import ReportFileRepository


def _make_analysis(db_session: Session) -> FacialAnalysis:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/abc123.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
    )
    db_session.add_all([response, image])
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


class TestCreatePending:
    def test_creates_a_pending_row(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)

        report_file = repository.create_pending(analysis.id, "1.0")

        assert report_file.status == "pending"
        assert report_file.storage_reference is None
        assert report_file.facial_analysis_id == analysis.id

    def test_repeated_calls_create_distinct_rows(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)

        first = repository.create_pending(analysis.id, "1.0")
        second = repository.create_pending(analysis.id, "1.0")

        assert first.id != second.id


class TestMarkGenerated:
    def test_transitions_to_generated_with_storage_reference(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)
        report_file = repository.create_pending(analysis.id, "1.0")

        repository.mark_generated(report_file, "reports/abc.pdf", 12345)

        assert report_file.status == "generated"
        assert report_file.storage_reference == "reports/abc.pdf"
        assert report_file.file_size_bytes == 12345
        assert report_file.generated_at is not None


class TestMarkFailed:
    def test_transitions_to_failed(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)
        report_file = repository.create_pending(analysis.id, "1.0")

        repository.mark_failed(report_file)

        assert report_file.status == "failed"
        assert report_file.storage_reference is None


class TestGetLatestGenerated:
    def test_returns_none_when_nothing_generated(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)
        repository.create_pending(analysis.id, "1.0")

        assert repository.get_latest_generated(analysis.id) is None

    def test_ignores_failed_rows(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)
        failed = repository.create_pending(analysis.id, "1.0")
        repository.mark_failed(failed)

        assert repository.get_latest_generated(analysis.id) is None

    def test_returns_the_most_recently_generated_row(self, db_session: Session) -> None:
        # Postgres `now()` (the column's server default) returns the
        # *transaction* start time, so two rows inserted in the same
        # transaction get an identical `created_at` — explicit, distinct
        # timestamps make the DESC ordering under test unambiguous.
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)
        older = repository.create_pending(analysis.id, "1.0")
        older.created_at = datetime.now(UTC) - timedelta(minutes=5)
        repository.mark_generated(older, "reports/older.pdf", 100)
        newer = repository.create_pending(analysis.id, "1.0")
        repository.mark_generated(newer, "reports/newer.pdf", 200)

        latest = repository.get_latest_generated(analysis.id)

        assert latest is not None
        assert latest.id == newer.id


class TestGetLatest:
    def test_returns_none_when_no_rows_exist(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)

        assert repository.get_latest(analysis.id) is None

    def test_returns_the_most_recent_row_regardless_of_status(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        repository = ReportFileRepository(db_session)
        older = repository.create_pending(analysis.id, "1.0")
        older.created_at = datetime.now(UTC) - timedelta(minutes=5)
        db_session.flush()
        newest_pending = repository.create_pending(analysis.id, "1.0")

        latest = repository.get_latest(analysis.id)

        assert latest is not None
        assert latest.id == newest_pending.id
