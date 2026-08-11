"""Concurrency/race-condition test suite (P2-DB-013, PHASE2_DATABASE.md §17).

Covers the three races the document identifies:
1. Replace a pose while its validation is `VALIDATING` (compare-and-swap).
2. Two concurrent "Start Analysis" requests for the same capture set
   (database-level, tested here with two real parallel connections —
   `db_session`'s single-connection/savepoint fixture cannot exercise
   genuine row-locking, so this test manages its own connections/cleanup).
3. Remove a pose concurrently with freeze (application-level guard).
"""

import threading
import uuid

from sqlalchemy.orm import Session, sessionmaker

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.db.session import engine
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis
from app.modules.capture.pose_mutation_guard import (
    delete_pose_image_if_not_validating,
    finalize_pose_validation_if_still_validating,
    is_capture_set_mutable,
    replace_pose_image_if_not_validating,
)

# ---------------------------------------------------------------------------
# Race 1: replace-during-validation
# ---------------------------------------------------------------------------


def _make_pose_image(
    db_session: Session, status: str, *, storage_reference: str | None = None
) -> PoseImage:
    user = User()
    db_session.add(user)
    db_session.flush()
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()
    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status=status,
        # `status='VALID'` requires a non-null `storage_reference` (CHECK
        # constraint) — callers of the other statuses leave this `None`.
        storage_reference=storage_reference,
    )
    db_session.add(pose_image)
    db_session.flush()
    return pose_image


def test_replace_blocked_while_validating(db_session: Session) -> None:
    pose_image = _make_pose_image(db_session, status="VALIDATING")

    applied = replace_pose_image_if_not_validating(
        db_session,
        pose_image_id=pose_image.id,
        storage_reference="pose-images/retry.jpg",
        mime_type="image/jpeg",
        file_size_bytes=2048,
        capture_source="upload",
    )

    assert applied is False
    db_session.refresh(pose_image)
    assert pose_image.status == "VALIDATING"


def test_replace_succeeds_once_settled(db_session: Session) -> None:
    pose_image = _make_pose_image(db_session, status="REJECTED")

    applied = replace_pose_image_if_not_validating(
        db_session,
        pose_image_id=pose_image.id,
        storage_reference="pose-images/retry.jpg",
        mime_type="image/jpeg",
        file_size_bytes=2048,
        capture_source="upload",
    )

    assert applied is True
    db_session.refresh(pose_image)
    assert pose_image.status == "UPLOADED_CAPTURED"
    assert pose_image.storage_reference == "pose-images/retry.jpg"
    assert pose_image.validation_details is None


def test_delete_blocked_while_validating(db_session: Session) -> None:
    pose_image = _make_pose_image(db_session, status="VALIDATING")

    applied = delete_pose_image_if_not_validating(db_session, pose_image_id=pose_image.id)

    assert applied is False
    db_session.refresh(pose_image)
    assert pose_image.status == "VALIDATING"


def test_delete_succeeds_once_settled(db_session: Session) -> None:
    pose_image = _make_pose_image(db_session, status="VALID", storage_reference="poses/settled.jpg")
    pose_image_id = pose_image.id

    applied = delete_pose_image_if_not_validating(db_session, pose_image_id=pose_image_id)

    assert applied is True
    assert db_session.get(PoseImage, pose_image_id) is None


# ---------------------------------------------------------------------------
# Race 1b: Phase 4's async validation pipeline finalizing after a replace/
# remove already superseded it (P2-VAL-007).
# ---------------------------------------------------------------------------


def test_finalize_validation_applies_when_still_validating(db_session: Session) -> None:
    pose_image = _make_pose_image(db_session, status="VALIDATING", storage_reference="poses/a.jpg")

    applied = finalize_pose_validation_if_still_validating(
        db_session,
        pose_image_id=pose_image.id,
        validation_details={"overall_usable": True},
        validation_version="phase2-validation-v1",
        overall_usable=True,
        rejection_reason=None,
    )

    assert applied is True
    db_session.refresh(pose_image)
    assert pose_image.status == "VALID"
    assert pose_image.validation_details == {"overall_usable": True}
    assert pose_image.validation_version == "phase2-validation-v1"
    assert pose_image.rejection_reason is None
    assert pose_image.validated_at is not None


def test_finalize_validation_records_rejected_status(db_session: Session) -> None:
    pose_image = _make_pose_image(db_session, status="VALIDATING", storage_reference="poses/a.jpg")

    applied = finalize_pose_validation_if_still_validating(
        db_session,
        pose_image_id=pose_image.id,
        validation_details={"overall_usable": False},
        validation_version="phase2-validation-v1",
        overall_usable=False,
        rejection_reason="face_detected, sharpness",
    )

    assert applied is True
    db_session.refresh(pose_image)
    assert pose_image.status == "REJECTED"
    assert pose_image.rejection_reason == "face_detected, sharpness"


def test_finalize_validation_blocked_once_superseded(db_session: Session) -> None:
    # Simulates a replace landing before the background pipeline finishes:
    # the row is no longer VALIDATING by the time finalize runs.
    pose_image = _make_pose_image(db_session, status="REJECTED", storage_reference="poses/old.jpg")

    applied = finalize_pose_validation_if_still_validating(
        db_session,
        pose_image_id=pose_image.id,
        validation_details={"overall_usable": True},
        validation_version="phase2-validation-v1",
        overall_usable=True,
        rejection_reason=None,
    )

    assert applied is False
    db_session.refresh(pose_image)
    assert pose_image.status == "REJECTED"  # untouched — stale result discarded


# ---------------------------------------------------------------------------
# Race 2: two concurrent Start Analysis requests for the same capture set —
# exercised with two genuinely parallel connections/threads against the real
# database, per the task's testing note to prefer transaction-isolation
# testing over mocking. Explicit cleanup since this bypasses the
# rollback-per-test fixture.
# ---------------------------------------------------------------------------


def test_concurrent_freeze_only_one_succeeds() -> None:
    SessionLocal = sessionmaker(bind=engine)
    setup_session = SessionLocal()
    user_id: uuid.UUID
    capture_set_id: uuid.UUID
    response_a_id: uuid.UUID
    response_b_id: uuid.UUID
    try:
        user = User()
        setup_session.add(user)
        setup_session.flush()
        response_a = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
        response_b = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "dry"})
        capture_set = PoseCaptureSet(user_id=user.id)
        setup_session.add_all([response_a, response_b, capture_set])
        setup_session.flush()
        setup_session.commit()
        user_id = user.id
        capture_set_id = capture_set.id
        response_a_id = response_a.id
        response_b_id = response_b.id

        barrier = threading.Barrier(2)
        results: list[FacialAnalysis | None] = [None, None]
        errors: list[BaseException] = []

        def attempt(index: int, questionnaire_response_id: uuid.UUID) -> None:
            session = SessionLocal()
            try:
                barrier.wait(timeout=5)
                results[index] = freeze_capture_set_and_create_analysis(
                    session,
                    pose_capture_set_id=capture_set_id,
                    user_id=user_id,
                    questionnaire_response_id=questionnaire_response_id,
                    schema_version="phase2-v1",
                )
            except BaseException as exc:  # noqa: BLE001 — surfaced via `errors` below
                errors.append(exc)
            finally:
                session.close()

        thread_a = threading.Thread(target=attempt, args=(0, response_a_id))
        thread_b = threading.Thread(target=attempt, args=(1, response_b_id))
        thread_a.start()
        thread_b.start()
        thread_a.join(timeout=10)
        thread_b.join(timeout=10)

        assert not errors, f"unexpected errors during concurrent freeze: {errors}"
        succeeded = [r for r in results if r is not None]
        blocked = [r for r in results if r is None]
        assert len(succeeded) == 1, "exactly one concurrent freeze attempt must succeed"
        assert len(blocked) == 1, "the other attempt must observe the already-frozen state"

        verify_session = SessionLocal()
        try:
            count = (
                verify_session.query(FacialAnalysis)
                .filter(FacialAnalysis.pose_capture_set_id == capture_set_id)
                .count()
            )
            assert count == 1, "exactly one facial_analyses row must exist for the capture set"
        finally:
            verify_session.close()
    finally:
        # Explicit cleanup — this test commits real rows outside the
        # rollback-per-test `db_session` fixture, since verifying genuine
        # row-level locking requires separate, independently-committing
        # connections.
        cleanup_session = SessionLocal()
        try:
            cleanup_session.query(FacialAnalysis).filter(
                FacialAnalysis.pose_capture_set_id == capture_set_id
            ).delete()
            cleanup_session.query(PoseCaptureSet).filter(
                PoseCaptureSet.id == capture_set_id
            ).delete()
            cleanup_session.query(QuestionnaireResponse).filter(
                QuestionnaireResponse.user_id == user_id
            ).delete()
            cleanup_session.query(User).filter(User.id == user_id).delete()
            cleanup_session.commit()
        finally:
            cleanup_session.close()
        setup_session.close()


# ---------------------------------------------------------------------------
# Race 3: remove-during-freeze — application-level guard
# ---------------------------------------------------------------------------


def test_capture_set_mutable_while_in_progress(db_session: Session) -> None:
    user = User()
    db_session.add(user)
    db_session.flush()
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()

    assert is_capture_set_mutable(capture_set) is True


def test_capture_set_not_mutable_once_frozen(db_session: Session) -> None:
    user = User()
    db_session.add(user)
    db_session.flush()
    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    analysis = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=response.id,
        schema_version="phase2-v1",
    )
    assert analysis is not None

    db_session.refresh(capture_set)
    assert is_capture_set_mutable(capture_set) is False
