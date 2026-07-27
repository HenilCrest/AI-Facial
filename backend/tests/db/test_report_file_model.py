"""Constraint tests for report_files (TASK-2.8, DATABASE.md §5.6)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.report_file import ReportFile
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User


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
        schema_version="v1",
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


def test_valid_pending_report_file_defaults(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    report_file = ReportFile(facial_analysis_id=analysis.id, template_version="v1")
    db_session.add(report_file)
    db_session.flush()

    assert report_file.status == "pending"
    assert report_file.storage_reference is None


def test_generated_without_storage_reference_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    report_file = ReportFile(
        facial_analysis_id=analysis.id, template_version="v1", status="generated"
    )
    db_session.add(report_file)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_generated_with_storage_reference_allowed(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    report_file = ReportFile(
        facial_analysis_id=analysis.id,
        template_version="v1",
        status="generated",
        storage_reference="reports/abc.pdf",
    )
    db_session.add(report_file)
    db_session.flush()  # must not raise


def test_multiple_rows_per_analysis_allowed(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    db_session.add(ReportFile(facial_analysis_id=analysis.id, template_version="v1"))
    db_session.add(ReportFile(facial_analysis_id=analysis.id, template_version="v2"))
    db_session.flush()  # must not raise — retries/re-renders are expected


def test_empty_template_version_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    db_session.add(ReportFile(facial_analysis_id=analysis.id, template_version=""))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_status_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    db_session.add(
        ReportFile(facial_analysis_id=analysis.id, template_version="v1", status="bogus")
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
