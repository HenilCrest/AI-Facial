"""Tests for the capture_model derivation helper (P2-DB-012)."""

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.capture.capture_model import LEGACY, PHASE2, derive_capture_model


def test_legacy_row_derives_legacy(db_session: Session) -> None:
    user = User()
    db_session.add(user)
    db_session.flush()
    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/x.jpg",
        mime_type="image/jpeg",
        file_size_bytes=10,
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

    assert derive_capture_model(analysis) == LEGACY


def test_phase2_row_derives_phase2(db_session: Session) -> None:
    user = User()
    db_session.add(user)
    db_session.flush()
    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
    )
    db_session.add(analysis)
    db_session.flush()

    assert derive_capture_model(analysis) == PHASE2


def test_all_existing_facial_analyses_resolve_unambiguously(db_session: Session) -> None:
    """Runs the derivation helper against every currently-existing row —
    every Phase 1 legacy row must resolve to LEGACY, with no ambiguous case,
    and no backfill is required for any of them (§23)."""
    rows = db_session.query(FacialAnalysis).all()
    assert len(rows) > 0, "expected at least the pre-existing Phase 1 rows to be present"
    for row in rows:
        model = derive_capture_model(row)
        assert model in (LEGACY, PHASE2)
        if row.pose_capture_set_id is None:
            assert model == LEGACY
        else:
            assert model == PHASE2
