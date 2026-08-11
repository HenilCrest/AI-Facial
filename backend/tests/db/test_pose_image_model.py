"""Constraint tests for pose_images (P2-DB-002, PHASE2_DATABASE.md §2.3)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import POSE_TYPES, PoseImage
from app.db.models.user import User


def _make_capture_set(db_session: Session) -> PoseCaptureSet:
    user = User()
    db_session.add(user)
    db_session.flush()
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()
    return capture_set


def _valid_kwargs(capture_set_id: object, pose_type: str = "FRONT_FACE") -> dict[str, object]:
    return {
        "pose_capture_set_id": capture_set_id,
        "pose_type": pose_type,
        "capture_source": "upload",
    }


def test_valid_pose_image_persists_with_default_status(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    image = PoseImage(**_valid_kwargs(capture_set.id))
    db_session.add(image)
    db_session.flush()

    assert image.status == "PENDING"
    assert image.storage_reference is None


def test_all_seven_pose_types_accepted_and_distinct(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    assert len(POSE_TYPES) == 7
    for pose_type in POSE_TYPES:
        db_session.add(PoseImage(**_valid_kwargs(capture_set.id, pose_type)))
    db_session.flush()

    count = (
        db_session.query(PoseImage).filter(PoseImage.pose_capture_set_id == capture_set.id).count()
    )
    assert count == 7


def test_duplicate_pose_type_for_same_capture_set_rejected(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    db_session.add(PoseImage(**_valid_kwargs(capture_set.id, "FRONT_FACE")))
    db_session.flush()

    db_session.add(PoseImage(**_valid_kwargs(capture_set.id, "FRONT_FACE")))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_pose_type_rejected(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    db_session.add(PoseImage(**_valid_kwargs(capture_set.id, "EIGHTH_POSE")))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_capture_source_rejected(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    kwargs = _valid_kwargs(capture_set.id)
    kwargs["capture_source"] = "fax"
    db_session.add(PoseImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_zero_file_size_rejected(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    kwargs = _valid_kwargs(capture_set.id)
    kwargs["file_size_bytes"] = 0
    db_session.add(PoseImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_null_file_size_allowed(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    image = PoseImage(**_valid_kwargs(capture_set.id))
    db_session.add(image)
    db_session.flush()

    assert image.file_size_bytes is None


def test_valid_status_without_storage_reference_rejected(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    kwargs = _valid_kwargs(capture_set.id)
    kwargs["status"] = "VALID"
    db_session.add(PoseImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_valid_status_with_storage_reference_persists(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    kwargs = _valid_kwargs(capture_set.id)
    kwargs["status"] = "VALID"
    kwargs["storage_reference"] = "pose-images/front-face.jpg"
    image = PoseImage(**kwargs)
    db_session.add(image)
    db_session.flush()

    assert image.status == "VALID"


def test_invalid_status_rejected(db_session: Session) -> None:
    capture_set = _make_capture_set(db_session)
    kwargs = _valid_kwargs(capture_set.id)
    kwargs["status"] = "NOT_A_REAL_STATUS"
    db_session.add(PoseImage(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()
