"""Transactional report-unlock logic (TASK-9.5).

The single, isolated piece of logic permitted to set
`facial_analyses.is_unlocked = true` anywhere in the system
(`ARCHITECTURE.md` §10, `API_SPEC.md` §8.9, `DATABASE.md` §8) — deliberately
its own module so this exact invariant can be reviewed and tested in
complete isolation, given how load-bearing it is for the whole product.

Operates on a raw `Session` rather than through `PaymentRepository`/
`FacialAnalysisRepository` (which only ever `flush`, never `commit`) because
this function owns its own explicit transaction boundary: both writes must
commit together or not at all, which requires calling `commit`/`rollback`
here directly rather than deferring to the request-scoped `get_db` dependency.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment


def unlock_report(
    db: Session,
    payment: Payment,
    analysis: FacialAnalysis,
    confirmed_at: datetime,
) -> None:
    """Atomically mark `payment` succeeded and unlock `analysis`.

    Sets `payment.status = "succeeded"` and `payment.webhook_confirmed_at`,
    and `analysis.is_unlocked = True` and `analysis.unlocked_at`, then
    commits once. If anything fails after the first write but before the
    commit, the whole transaction is rolled back — neither change is ever
    persisted without the other, preventing a report from ever appearing
    unlocked without a corresponding `succeeded` payment record.

    No code path outside this function may set `is_unlocked = True`.

    Raises:
        Exception: Whatever the underlying flush/commit raised, re-raised
            after rolling back. The caller (the webhook handler) lets this
            propagate; Stripe retries webhook delivery on a non-2xx
            response, so a subsequent delivery gets another chance to
            apply the unlock cleanly.
    """
    try:
        payment.status = "succeeded"
        payment.webhook_confirmed_at = confirmed_at
        db.flush()

        analysis.is_unlocked = True
        analysis.unlocked_at = confirmed_at
        db.flush()

        db.commit()
    except Exception:
        db.rollback()
        raise
