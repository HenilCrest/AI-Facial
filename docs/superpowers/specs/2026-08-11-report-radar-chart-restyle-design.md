# Design: Report Radar Chart Restyle + Annotation Legend

**Date:** 2026-08-11
**Status:** Approved by client, pending implementation
**Touches:** Phase 2 report UI (web) and PDF generation — restyle only, no new data/features

## 1. Background

The client shared a reference screenshot from a different product's facial-analysis report and asked for several changes to our own report's first page. After clarifying scope with the client (multiple rounds — see §2), the confirmed ask narrowed to:

1. Stop showing radar-chart axes for features we have no scoring formula for (Hair, Neck, Lips, Chin, etc.) instead of showing them as a hollow "not scorable" marker.
2. Change the radar chart's data line/fill/dot color from brown (`#c1683f`) to a dark neutral color.
3. Remove "the arrow" — turned out to refer to the per-feature "Annotation" evidence images (circle + line overlay marking measurement points), which the client had not understood the meaning of.
4. Ensure the report reads as well-aligned/well-formatted.

Explicitly **not** in scope (ruled out during clarification): a Before/Potential photo-comparison card, a Facial Age gauge, per-feature sub-metric breakdowns (e.g. width/length ratios), or any other structural redesign resembling the reference screenshot. This is a restyle of existing report elements, not a rebuild.

## 2. Key clarifications from the client (recorded for future reference)

- The reference screenshot is **not** a snapshot of our app; it's an external reference. Confirmed scope is "style/polish the existing radar chart + score card," not a layout rebuild.
- **Non-scorable axes on the radar chart:** our design doc (`PHASE2_REPORT_DESIGN_SPEC.md` §7.4/§10) currently mandates that every one of the 11 feature areas always appears on the chart, with non-scorable ones getting a distinct hollow/dashed marker — specifically so the report never looks like it's hiding or fabricating data (tied to the still-open BLK-17 register item on presentation wording). The client was made aware of this existing rule and explicitly chose to override it: **drop non-scorable axes from the radar chart entirely.** This is a direct client decision on an open design question, not an inference — see §5 for how the design doc gets updated to reflect it.
- **"White line instead of brown"**: literal white would be invisible against the light card background. Client confirmed intent is "not brown" — landed on a dark neutral (`--color-ink`, `#22323a`), already used elsewhere in the report for score text, over introducing a new color.
- **"Remove the arrow"**: no arrow icon exists anywhere in the app (frontend, PDF generator) — confirmed by exhaustive search. Client clarified they meant the "Annotation" evidence image overlay (a cyan circle-and-line marker showing measurement points/spans on a feature crop), which already deliberately has no arrowhead by design (`derived_evidence.py` docstring: "a plain line, no directional arrowhead, so it reads only as 'measurement span,' never as a 'pointer'/'correction' gesture"). Client's actual ask, once the overlay was explained, was to **add a caption explaining what the circle and line mean** — not to change the overlay itself.
- **PDF scope**: PDF report (`pdf_generator.py`) has its own separate radar-chart implementation (same 11-axis pattern, same brown accent color). Client confirmed changes should apply to **both** the web report and the downloadable PDF, for visual consistency.

## 3. Design

### 3.1 Radar chart axis filtering (web + PDF)

**Web** (`frontend/src/components/report/RadarChart.tsx`): currently iterates all 11 `FEATURE_AREAS` for spoke lines, axis dots, and labels, rendering a hollow/dashed marker for any feature where `scoring_status !== "scorable_with_score"` or `score === null`.

**Change:** iterate only over features where `scoring_status === "scorable_with_score" && score !== null`, computed per-render from that analysis's actual `featureScores` — not a hardcoded category list. If a feature becomes scorable for a future analysis (e.g. Skin), it appears automatically; no code change required. The hollow/dashed marker branch is removed as dead code once nothing renders it.

The accessible text-equivalent table (`<table className="sr-only">`) is filtered the same way, so screen-reader users and sighted users see the same set of features — no inconsistency between the two presentations.

**PDF** (`backend/app/modules/report/pdf_generator.py`, the radar-chart-building function around line ~890-1000): same filtering change — `keys` currently includes every feature present in `feature_scores` regardless of scorability; change to only include keys where `scoring_status == "scorable_with_score" and score is not None`. The non-scorable hollow-circle-and-label branch becomes dead code and is removed.

### 3.2 Color change (web + PDF)

**Web:** In `RadarChart.tsx`, replace all `var(--color-bloom)` usages (polygon fill/stroke, scorable-point dot fill) with `var(--color-ink)`.

**PDF:** In the same radar-chart-building function, replace `_ACCENT` (`#9C6B30`) usage **local to this function only** with `_INK` (`#2B2A28`) — an existing dark-ink color role already defined and used elsewhere in `pdf_generator.py` for headings/body text, mirroring the web's reuse of `--color-ink`. No new color constant introduced. `_ACCENT` is reused elsewhere in `pdf_generator.py` (headers, score-table highlighting, etc.) — those usages are untouched; only the radar-chart-specific calls change.

### 3.3 Annotation legend caption (web + PDF)

**Web** (`frontend/src/components/report/DerivedEvidence.tsx`): each "Annotation" asset's `<figcaption>` currently shows only the `EvidenceBadge` (category label) and source pose. Add a short explanatory line beneath annotation-type assets only (not crops), exact copy: **"The circle marks a measurement point; the line marks the measurement span between two points."**. This copy is a small polish detail, not a new open decision — no BLK register entry needed since this doesn't touch scoring wording, only overlay-legend wording.

**PDF**: the equivalent evidence-card rendering for `"annotation"`-type derived assets gets the same caption text ("The circle marks a measurement point; the line marks the measurement span between two points.") added beneath the image, consistent with the "chart and its legend/caption never split across a page break" convention already used for the radar chart (`PHASE2_REPORT_DESIGN_SPEC.md` §17 item 2) — the annotation image and its new caption stay in the same unbreakable layout unit.

### 3.4 Layout/alignment polish

Review the score-card + radar-chart grid row in `ReportView.tsx` (`grid grid-cols-2 max-lg:grid-cols-1 gap-lg mb-lg items-start`) and the `Card` component's internal padding for visual balance now that the radar chart may render with fewer axes (a smaller/more asymmetric polygon than before). This is a spacing/alignment check, not a structural change — e.g. verifying the two cards in the row stay height-balanced and consistently padded. No new components.

### 3.5 Documentation updates

`docs/report/PHASE2_REPORT_DESIGN_SPEC.md` §7.4/§10: the existing rule ("a feature with `score: null` is never plotted as `0`... the chart must represent that state honestly rather than fabricating a value") is **not reversed** — we still never fabricate or plot a fake value. What changes is narrower: the rule that non-scorable axes must still *appear* on the chart (via a hollow marker) is amended, for the radar chart specifically, to instead omit those axes entirely. The spec update will:
- Note this as an explicit client-directed decision (dated, referencing this design doc), not a general reinterpretation.
- Clarify this applies **only** to the radar chart's visual rendering — feature *sections* (the narrative content further down the report for each of the 11 features) are unaffected and continue to show every feature with its existing non-numeric state when not scorable.
- Note this does **not** resolve the still-open BLK-17 register item (`PHASE2_TASKS.md` §25), which is about presentation *wording* for non-scorable/insufficient-evidence states elsewhere in the report, not about the radar chart's axis inclusion.

## 4. Out of scope

- Before/Potential photo comparison card
- Facial Age gauge
- Per-feature sub-metric breakdowns (e.g. width/length ratios)
- Any change to feature-section (non-radar-chart) non-scorable presentation
- Resolving BLK-17

## 5. Testing

- `RadarChart.tsx` and its existing tests: update/add cases confirming a feature with `scoring_status !== "scorable_with_score"` does not appear as an axis at all (spoke, label, or table row), and that a fully-non-scorable `featureScores` renders an appropriately empty/graceful chart (no crash, no zero-axis divide-by-zero in `pointAt`).
- PDF radar-chart function: same coverage — a feature set with some/all non-scorable entries produces a chart with only the scorable axes, still returns a valid `Drawing` (or `None` gracefully, matching existing failure posture) rather than raising.
- `DerivedEvidence.tsx` and PDF evidence-card tests: confirm the new caption renders for `"annotation"` assets and not for `"crop"` assets.
