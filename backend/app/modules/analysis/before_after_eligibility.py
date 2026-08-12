"""Before/After feature eligibility determination (P2-BA-001,
`PHASE2_TASKS.md` §16).

`PHASE2_REQUIREMENTS_ANALYSIS.md` §12 confirms Before/After is generated
only where a feature has "a meaningful cosmetic/appearance recommendation
[that] can reasonably be visualized... within the non-clinical boundaries
in §13" — never forced for a feature merely because the feature exists in
the report. §12/§13's confirmed allowed-transformation categories
(hairstyle/grooming, eyebrow styling, facial-hair styling, skin-presentation
improvements) map onto a fixed, conservative subset of the eleven report
features; nose reshaping, eye/cheek/neck/ear alteration and similar
"broad... reshaping" changes are explicitly excluded (§12). No source
document fixes this feature-level mapping explicitly, so it is the
narrowest reasonable reading of §12/§13's category list, applied here as a
flagged assumption rather than an invented requirement.
"""

from __future__ import annotations

from typing import Any

from app.core.report_features import REPORT_FEATURES

# Conservative mapping from PHASE2_REQUIREMENTS_ANALYSIS.md §12's allowed
# transformation categories onto report features: hairstyle/grooming ->
# hair; eyebrow styling -> brows; facial-hair styling -> jaw/chin (the
# beard-bearing region); skin-presentation -> skin. This is deliberately a
# strict subset of the eleven features (never all eleven by default, per
# P2-BA-001's acceptance criteria) and excludes nose/eyes/cheeks/neck/ears,
# where any visualizable change would tend toward the excluded "broad
# facial reshaping" territory §12 rules out.
ELIGIBLE_TRANSFORMATION_FEATURES: frozenset[str] = frozenset(
    {"hair", "brows", "jaw", "chin", "skin"}
)

assert ELIGIBLE_TRANSFORMATION_FEATURES <= set(REPORT_FEATURES)
assert ELIGIBLE_TRANSFORMATION_FEATURES != set(REPORT_FEATURES)


def _feature_has_recommendation(area: Any) -> bool:
    """True when `area` (one `analysis_content[feature]` entry) carries at
    least one non-empty recommendation string.

    Mirrors `report/enrichment.py`'s persisted shape: `recommendations` is
    a list of short suggestion strings when present. Absent/empty is a
    valid, common outcome (`PHASE2_REPORT_TEMPLATE.md` §19.5's
    "no fabricated filler recommendations" rule) — not an error.
    """
    if not isinstance(area, dict):
        return False
    recommendations = area.get("recommendations")
    if isinstance(recommendations, str):
        return bool(recommendations.strip())
    if isinstance(recommendations, list):
        return any(isinstance(item, str) and item.strip() for item in recommendations)
    return False


def determine_eligible_features(analysis_content: dict[str, Any] | None) -> list[str]:
    """P2-BA-001: the eligible-feature list for one analysis.

    Never all eleven by default — only the intersection of
    `ELIGIBLE_TRANSFORMATION_FEATURES` (conservative, visualizable, always
    a strict subset) and whichever of those features actually carries a
    genuine recommendation in `analysis_content`. A feature absent from
    the returned list gets no `before_after_assets` row at all (the
    caller's responsibility per P2-BA-001's acceptance criteria — this
    function only decides eligibility, it never persists anything).
    """
    if not analysis_content:
        return []
    return [
        feature
        for feature in REPORT_FEATURES
        if feature in ELIGIBLE_TRANSFORMATION_FEATURES
        and _feature_has_recommendation(analysis_content.get(feature))
    ]
