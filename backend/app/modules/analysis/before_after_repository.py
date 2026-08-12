"""`before_after_assets` repository (P2-BA-003/004/010, `PHASE2_DATABASE.md` §12.1).

The only code path that touches the `before_after_assets` table directly,
mirroring the established `AnalysisDerivedAssetRepository`/
`ReportFileRepository` pattern. Every write here is an insert-then-update
against a single row, implementing the confirmed
`pending -> generating -> generated|failed` lifecycle (P2-BA-003) — never a
second row for the same attempt; a *retry* is a new row (P2-BA-010),
matching `report_files`' own proven "new attempt = new row" convention
(`PHASE2_DATABASE.md` §12.2).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.before_after_asset import BeforeAfterAsset


class BeforeAfterAssetRepository:
    """Data access for the `before_after_assets` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def start_attempt(
        self,
        facial_analysis_id: uuid.UUID,
        user_id: uuid.UUID,
        feature: str,
        source_pose_image_id: uuid.UUID,
    ) -> BeforeAfterAsset:
        """Create a new attempt and immediately advance it to `generating`
        (P2-BA-003's `pending -> generating` transition).

        Always an insert — one row per attempt, retries included
        (P2-BA-010, `PHASE2_DATABASE.md` §12.2).
        """
        asset = BeforeAfterAsset(
            facial_analysis_id=facial_analysis_id,
            user_id=user_id,
            feature=feature,
            source_pose_image_id=source_pose_image_id,
            status="pending",
        )
        self._db.add(asset)
        self._db.flush()
        asset.status = "generating"
        self._db.flush()
        return asset

    def mark_generated(
        self,
        asset: BeforeAfterAsset,
        *,
        storage_reference: str,
        provider: str | None,
        provider_model_version: str | None,
        generation_params: dict[str, Any] | None,
    ) -> BeforeAfterAsset:
        """Transition `generating -> generated` (P2-BA-003/005).

        `generated_storage_reference` is populated only here, on success —
        never for a `failed`/`pending`/`generating` row (P2-BA-005
        acceptance criteria, enforced additionally by the DB check
        constraint).
        """
        asset.generated_storage_reference = storage_reference
        asset.provider = provider
        asset.provider_model_version = provider_model_version
        asset.generation_params = generation_params
        asset.status = "generated"
        asset.completed_at = datetime.now(UTC)
        self._db.flush()
        return asset

    def mark_failed(self, asset: BeforeAfterAsset, *, failure_reason: str) -> BeforeAfterAsset:
        """Transition `generating -> failed` (P2-BA-003/009).

        Never touches `facial_analyses` — a failed attempt is independently
        retryable without affecting the base analysis/report
        (`PHASE2_DATABASE.md` §12.3).
        """
        asset.failure_reason = failure_reason
        asset.status = "failed"
        asset.completed_at = datetime.now(UTC)
        self._db.flush()
        return asset

    def get_by_id(self, asset_id: uuid.UUID) -> BeforeAfterAsset | None:
        """Return the `before_after_assets` row with `asset_id`, or `None`."""
        return self._db.get(BeforeAfterAsset, asset_id)

    def get_latest_by_feature(
        self, facial_analysis_id: uuid.UUID, feature: str
    ) -> BeforeAfterAsset | None:
        """Return the most recent attempt for `(facial_analysis_id, feature)`, if any.

        Uses the `(facial_analysis_id, feature, requested_at DESC)`
        composite index — the "latest attempt is authoritative" pattern
        `report_files` already established (`PHASE2_DATABASE.md` §12.1,
        §12.2).
        """
        return (
            self._db.query(BeforeAfterAsset)
            .filter(
                BeforeAfterAsset.facial_analysis_id == facial_analysis_id,
                BeforeAfterAsset.feature == feature,
            )
            .order_by(BeforeAfterAsset.requested_at.desc())
            .first()
        )

    def list_analysis_ids_with_any_attempt(
        self, facial_analysis_ids: list[uuid.UUID]
    ) -> set[uuid.UUID]:
        """Return the subset of `facial_analysis_ids` that have at least one
        Before/After attempt of any status (P2-DASH-001, `PHASE2_API_SPEC.md`
        §24.1's `before_after_available` list-summary field).

        A single batched query so the dashboard's report list stays one
        round-trip regardless of page size, rather than one query per row.
        """
        if not facial_analysis_ids:
            return set()
        rows = (
            self._db.query(BeforeAfterAsset.facial_analysis_id)
            .filter(BeforeAfterAsset.facial_analysis_id.in_(facial_analysis_ids))
            .distinct()
            .all()
        )
        return {row[0] for row in rows}

    def list_latest_by_analysis(self, facial_analysis_id: uuid.UUID) -> dict[str, BeforeAfterAsset]:
        """Return the latest attempt per feature for `facial_analysis_id`.

        Only features with at least one attempt appear — a feature never
        attempted (ineligible, per P2-BA-001) has no entry, matching
        `GET /reports/{id}/before-after`'s "absent, not `not_applicable`"
        contract (`PHASE2_API_SPEC.md` §20.2).
        """
        rows = (
            self._db.query(BeforeAfterAsset)
            .filter(BeforeAfterAsset.facial_analysis_id == facial_analysis_id)
            .order_by(BeforeAfterAsset.requested_at.desc())
            .all()
        )
        latest_by_feature: dict[str, BeforeAfterAsset] = {}
        for row in rows:
            latest_by_feature.setdefault(row.feature, row)
        return latest_by_feature
