"""`analysis_derived_assets` repository (P2-DERIV-003/004, `PHASE2_DATABASE.md` §4.3).

The only code path that touches the `analysis_derived_assets` table
directly, mirroring the established `PoseImageRepository`/
`FacialAnalysisRepository` pattern (`capture/repository.py`,
`analysis/repository.py`).
"""

import uuid

from sqlalchemy.orm import Session

from app.db.models.analysis_derived_asset import AnalysisDerivedAsset


class AnalysisDerivedAssetRepository:
    """Data access for the `analysis_derived_assets` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_generated(
        self,
        facial_analysis_id: uuid.UUID,
        feature: str,
        source_pose_image_id: uuid.UUID,
        asset_type: str,
        storage_reference: str,
    ) -> AnalysisDerivedAsset:
        """Persist a successfully-generated derived asset (P2-DERIV-001 acceptance)."""
        asset = AnalysisDerivedAsset(
            facial_analysis_id=facial_analysis_id,
            feature=feature,
            source_pose_image_id=source_pose_image_id,
            asset_type=asset_type,
            storage_reference=storage_reference,
            status="generated",
        )
        self._db.add(asset)
        self._db.flush()
        return asset

    def create_failed(
        self,
        facial_analysis_id: uuid.UUID,
        feature: str,
        source_pose_image_id: uuid.UUID,
        asset_type: str,
    ) -> AnalysisDerivedAsset:
        """Persist a failed generation attempt — never blocks the base report
        (P2-DERIV-001 acceptance criteria)."""
        asset = AnalysisDerivedAsset(
            facial_analysis_id=facial_analysis_id,
            feature=feature,
            source_pose_image_id=source_pose_image_id,
            asset_type=asset_type,
            status="failed",
        )
        self._db.add(asset)
        self._db.flush()
        return asset

    def list_generated_by_analysis(
        self, facial_analysis_id: uuid.UUID
    ) -> list[AnalysisDerivedAsset]:
        """Return every successfully-generated derived asset for `facial_analysis_id`.

        Only `status = 'generated'` rows are ever surfaced to the API
        (P2-DERIV-004) — a `'failed'`/`'pending'` row is an internal
        generation-lifecycle record, not visual evidence a client can render.
        """
        return (
            self._db.query(AnalysisDerivedAsset)
            .filter(
                AnalysisDerivedAsset.facial_analysis_id == facial_analysis_id,
                AnalysisDerivedAsset.status == "generated",
            )
            .order_by(AnalysisDerivedAsset.created_at)
            .all()
        )
