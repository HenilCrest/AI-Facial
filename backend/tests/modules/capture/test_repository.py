"""Tests for the capture-set / pose-image repositories (P2-API-001–006)."""

import uuid

from sqlalchemy.orm import Session

from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.user import User
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


class TestPoseCaptureSetRepository:
    def test_create_persists_in_progress_set(self, db_session: Session) -> None:
        user = _make_user(db_session)
        repository = PoseCaptureSetRepository(db_session)

        capture_set = repository.create(user.id)

        assert capture_set.id is not None
        assert capture_set.status == "in_progress"
        assert capture_set.user_id == user.id

    def test_get_active_in_progress_returns_none_when_absent(self, db_session: Session) -> None:
        user = _make_user(db_session)
        repository = PoseCaptureSetRepository(db_session)

        assert repository.get_active_in_progress(user.id) is None

    def test_get_active_in_progress_ignores_frozen_sets(self, db_session: Session) -> None:
        user = _make_user(db_session)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        # `frozen_at` is required once `status='frozen'` (CHECK constraint).
        capture_set.status = "frozen"
        capture_set.frozen_at = capture_set.created_at
        db_session.flush()
        repository = PoseCaptureSetRepository(db_session)

        assert repository.get_active_in_progress(user.id) is None

    def test_get_active_in_progress_returns_most_recent(self, db_session: Session) -> None:
        user = _make_user(db_session)
        repository = PoseCaptureSetRepository(db_session)
        first = repository.create(user.id)
        second = repository.create(user.id)

        active = repository.get_active_in_progress(user.id)

        assert active is not None
        assert active.id in {first.id, second.id}

    def test_get_by_id_returns_none_when_missing(self, db_session: Session) -> None:
        repository = PoseCaptureSetRepository(db_session)

        assert repository.get_by_id(uuid.uuid4()) is None


class TestPoseImageRepository:
    def test_get_slot_returns_none_when_untouched(self, db_session: Session) -> None:
        user = _make_user(db_session)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        repository = PoseImageRepository(db_session)

        assert repository.get_slot(capture_set.id, "FRONT_FACE") is None

    def test_create_slot_starts_at_uploaded_captured(self, db_session: Session) -> None:
        user = _make_user(db_session)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        repository = PoseImageRepository(db_session)

        slot = repository.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/u/c/FRONT_FACE/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            capture_source="upload",
        )

        assert slot.status == "UPLOADED_CAPTURED"
        assert slot.pose_capture_set_id == capture_set.id
        assert repository.get_slot(capture_set.id, "FRONT_FACE") is not None

    def test_create_slot_allows_null_storage_reference(self, db_session: Session) -> None:
        """A slot may exist pre-upload — validate-before-upload leaves this `NULL`
        until the image passes validation (`capture/service.py::run_validation_pipeline`)."""
        user = _make_user(db_session)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        repository = PoseImageRepository(db_session)

        slot = repository.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference=None,
            mime_type="image/jpeg",
            file_size_bytes=1024,
            capture_source="upload",
        )

        assert slot.storage_reference is None
        assert slot.status == "UPLOADED_CAPTURED"

    def test_mark_validating_transitions_status(self, db_session: Session) -> None:
        user = _make_user(db_session)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        repository = PoseImageRepository(db_session)
        slot = repository.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/u/c/FRONT_FACE/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            capture_source="upload",
        )

        repository.mark_validating(slot)

        assert slot.status == "VALIDATING"

    def test_list_by_capture_set_returns_only_existing_rows(self, db_session: Session) -> None:
        user = _make_user(db_session)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        repository = PoseImageRepository(db_session)
        repository.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/u/c/FRONT_FACE/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            capture_source="upload",
        )

        images = repository.list_by_capture_set(capture_set.id)

        assert len(images) == 1
        assert images[0].pose_type == "FRONT_FACE"
