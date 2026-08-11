"""`capture_model` derivation helper (P2-DB-012, PHASE2_DATABASE.md §23).

No `capture_model` database column exists — §23 explicitly says one
isn't required, since the mutual-exclusion check constraint on
`facial_analyses` (P2-DB-009) already makes legacy-vs-Phase-2
unambiguous. This module is the single place that derivation happens,
so no call site re-implements the `if/else` inline.
"""

from app.db.models.facial_analysis import FacialAnalysis

LEGACY = "legacy"
PHASE2 = "phase2"


def derive_capture_model(analysis: FacialAnalysis) -> str:
    """Return `"phase2"` or `"legacy"` for `analysis`.

    Every row satisfies exactly one of the two cases — enforced by
    `ck_facial_analyses_exactly_one_capture_model` (P2-DB-009), so this
    function never returns an ambiguous or third value.
    """
    return PHASE2 if analysis.pose_capture_set_id is not None else LEGACY
