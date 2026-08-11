"""The eleven fixed report feature areas (PHASE2_REQUIREMENTS_ANALYSIS.md,
PHASE2_SCORING_SPEC.md §12), shared by the scoring contract
(`app.modules.analysis.feature_scores`) and every model that scopes a
row to one feature (`analysis_derived_assets`, `before_after_assets`).
Centralized here so the fixed set is defined exactly once.
"""

REPORT_FEATURES = (
    "hair",
    "brows",
    "eyes",
    "nose",
    "cheeks",
    "jaw",
    "lips",
    "chin",
    "skin",
    "neck",
    "ears",
)
