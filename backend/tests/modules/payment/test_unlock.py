"""Integration tests for the transactional unlock logic (TASK-9.5).

The highest-risk invariant in the payment module: `payments.status =
'succeeded'` and `facial_analyses.is_unlocked = true` must commit together
or not at all (`ARCHITECTURE.md` §10, `DATABASE.md` §8). Verified here by
forcing a real mid-transaction failure and asserting a full rollback — not
just by code review, per TASK-9.5's acceptance criteria.
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.payment.unlock import unlock_report


def _make_pending_payment_and_completed_analysis(
    db_session: Session,
) -> tuple[Payment, FacialAnalysis]:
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

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=questionnaire_response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        measurements={"a": 1},
        analysis_content={"hair": {"summary": "x"}},
    )
    db_session.add(analysis)
    db_session.flush()

    payment = Payment(
        facial_analysis_id=analysis.id,
        provider="stripe",
        provider_checkout_session_id=f"cs_test_{uuid.uuid4()}",
        amount_cents=1999,
        currency="USD",
    )
    db_session.add(payment)
    db_session.flush()

    return payment, analysis


class TestUnlockReportSuccessPath:
    def test_marks_payment_succeeded_and_unlocks_the_analysis(self, db_session: Session) -> None:
        payment, analysis = _make_pending_payment_and_completed_analysis(db_session)
        confirmed_at = datetime.now(UTC)

        unlock_report(db_session, payment, analysis, confirmed_at)

        assert payment.status == "succeeded"
        assert payment.webhook_confirmed_at == confirmed_at
        assert analysis.is_unlocked is True
        assert analysis.unlocked_at == confirmed_at


class TestUnlockReportMidTransactionFailure:
    def test_a_failure_after_the_payment_write_rolls_back_both_changes(
        self, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Acceptance criterion: a forced exception after the `payments`
        update but before the `facial_analyses` update leaves neither
        change persisted."""
        payment, analysis = _make_pending_payment_and_completed_analysis(db_session)
        payment_id, analysis_id = payment.id, analysis.id
        # Commit the setup into its own savepoint first — otherwise
        # `unlock_report`'s own rollback (below) would roll back all the way
        # to the start of the test's transactional fixture, undoing this
        # setup too, rather than only the writes `unlock_report` itself made.
        db_session.commit()

        call_count = {"n": 0}
        original_flush = db_session.flush

        def flaky_flush(objects: Sequence[Any] | None = None) -> None:
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise RuntimeError("simulated mid-transaction failure")
            original_flush(objects)

        monkeypatch.setattr(db_session, "flush", flaky_flush)

        with pytest.raises(RuntimeError, match="simulated mid-transaction failure"):
            unlock_report(db_session, payment, analysis, datetime.now(UTC))

        # Restore the real flush before re-reading — SQLAlchemy expires all
        # objects on rollback, so these attribute reads issue fresh SELECTs
        # against the database rather than returning in-memory state.
        monkeypatch.setattr(db_session, "flush", original_flush)
        reloaded_payment = db_session.get(Payment, payment_id)
        reloaded_analysis = db_session.get(FacialAnalysis, analysis_id)

        assert reloaded_payment is not None
        assert reloaded_payment.status == "pending"
        assert reloaded_payment.webhook_confirmed_at is None
        assert reloaded_analysis is not None
        assert reloaded_analysis.is_unlocked is False
        assert reloaded_analysis.unlocked_at is None

    def test_a_failure_after_the_analysis_write_rolls_back_both_changes(
        self, db_session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A failure later still — after both fields are set, before commit
        — must roll back the already-flushed payment change too."""
        payment, analysis = _make_pending_payment_and_completed_analysis(db_session)
        payment_id, analysis_id = payment.id, analysis.id
        db_session.commit()

        call_count = {"n": 0}
        original_flush = db_session.flush

        def flaky_flush(objects: Sequence[Any] | None = None) -> None:
            call_count["n"] += 1
            original_flush(objects)
            if call_count["n"] == 2:
                raise RuntimeError("simulated failure before commit")

        monkeypatch.setattr(db_session, "flush", flaky_flush)

        with pytest.raises(RuntimeError, match="simulated failure before commit"):
            unlock_report(db_session, payment, analysis, datetime.now(UTC))

        monkeypatch.setattr(db_session, "flush", original_flush)
        reloaded_payment = db_session.get(Payment, payment_id)
        reloaded_analysis = db_session.get(FacialAnalysis, analysis_id)

        assert reloaded_payment is not None
        assert reloaded_payment.status == "pending"
        assert reloaded_analysis is not None
        assert reloaded_analysis.is_unlocked is False
