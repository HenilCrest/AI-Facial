"""Capture-set freeze transaction (P2-DB-004, PHASE2_DATABASE.md §5.1-5.3).

The single transaction that flips `pose_capture_sets.status` to
`frozen` and creates the corresponding `facial_analyses` row
atomically, guarding the "two Start Analysis requests" race (§17) at
the database level via an affected-row-count check on the `UPDATE`.

This is the *only* place a `pose_capture_sets` row transitions to
`frozen` — no database trigger backstops pose-mutation-after-freeze
(§5.2); enforcement that no further pose upload/replace/remove is
accepted once frozen is the seven-pose backend API's responsibility
(`PHASE2_TASKS.md` Phase 2, out of scope here).
"""

import uuid
from typing import Any, cast

from sqlalchemy import update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet


def freeze_capture_set_and_create_analysis(
    db: Session,
    *,
    pose_capture_set_id: uuid.UUID,
    user_id: uuid.UUID,
    questionnaire_response_id: uuid.UUID,
    schema_version: str,
) -> FacialAnalysis | None:
    """Freeze `pose_capture_set_id` and insert its `facial_analyses` row.

    Both statements execute against the same session/transaction; the
    caller commits (or the ambient transaction commits), so the freeze
    and the insert land together or not at all.

    Returns:
        The newly created `FacialAnalysis`, or `None` if the capture set
        was not `in_progress` (already frozen by a concurrent request, or
        nonexistent) — the affected-row-count guard on the `UPDATE`
        closes the "two Start Analysis requests" race without a
        distributed lock (§17). A `None` result is the documented
        no-op/idempotent path a caller (the Phase 2 Start Analysis
        endpoint, P2-API-007) uses to fall back to looking up the
        already-created analysis via `pose_capture_set_id`'s UNIQUE
        constraint, rather than treating it as an error.
    """
    result = cast(
        "CursorResult[Any]",
        db.execute(
            update(PoseCaptureSet)
            .where(
                PoseCaptureSet.id == pose_capture_set_id,
                PoseCaptureSet.status == "in_progress",
            )
            .values(status="frozen", frozen_at=func.now())
        ),
    )
    if result.rowcount == 0:
        return None

    analysis = FacialAnalysis(
        user_id=user_id,
        questionnaire_response_id=questionnaire_response_id,
        pose_capture_set_id=pose_capture_set_id,
        schema_version=schema_version,
    )
    db.add(analysis)
    db.flush()
    db.commit()
    return analysis
