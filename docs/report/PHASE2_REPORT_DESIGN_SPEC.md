# PHASE2_REPORT_DESIGN_SPEC.md
### AI Facial Analysis Platform — Phase 2 Enriched Report Design Specification

**Status:** Design specification — visual/structural/UX design only, not an implementation artifact
**Legend:** ✅ Confirmed (from upstream documents) · 🔵 Proposed (design recommendation, not stakeholder-confirmed) · 🔴 TBD / open decision

---

## 0. Document Purpose and Authority

This document defines the **visual, structural, presentation, and UX design** of the Phase 2 enriched facial-analysis report. It answers *"what should the Phase 2 report look like and how should its information be presented?"* — it does not define where data comes from (`PHASE2_REPORT_DATA_MAPPING.md`, not yet created) or exactly what text the LLM generates (`PHASE2_REPORT_TEMPLATE.md`, not yet created).

**Authority order consulted (highest first):**

1. `PHASE2_REQUIREMENTS_ANALYSIS.md` — finalized Phase 2 requirements baseline
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md`
5. `PHASE2_ARCHITECTURE.md`
6. `PHASE2_DATABASE.md`
7. `PHASE2_API_SPEC.md`

**Phase 1 documents consulted for design continuity:** `REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, `REPORT_DATA_MAPPING.md`, `PROJECT_OVERVIEW.md`, `CLAUDE.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`.

The Phase 2 vision/reference material (`PHASE2_VISION_REFERENCE.md`) was not available in the current project context during this design-spec pass and therefore was not used as an authoritative source. Consistent with the task's own framing, any such reference/inspiration material — if and when available — is non-authoritative relative to the finalized `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, and `PHASE2_API_SPEC.md`, and must never override a decision confirmed in those documents.

**This document does not:** implement frontend components, generate PDF/rendering code, modify application code, modify any database/API/architecture/scoring document, modify any Phase 1 report document, create tasks, or invent new Phase 2 product requirements. It produces exactly one artifact: `docs/report/PHASE2_REPORT_DESIGN_SPEC.md`.

---

## 1. Source-of-Truth Review Summary

Every design decision below is traceable to one of the seven Phase 2 documents (§0) or to a Phase 1 design element being carried forward unchanged. Where a design question has no upstream answer, it is marked 🔴 and routed to §26 rather than resolved by invention — consistent with the anti-hallucination posture already established by `PHASE2_SCORING_SPEC.md` §5 and `PHASE2_API_SPEC.md` §41.

Two upstream gaps materially shape this document and are carried forward, not resolved here:

- **Pre-payment visibility of original/derived visual evidence** is explicitly unaddressed by `PHASE2_REQUIREMENTS_ANALYSIS.md` and `PHASE2_PRD.md`, and `PHASE2_API_SPEC.md` §40–§41 resolves it *conservatively* (payment-gated) pending product confirmation. This design spec follows the same conservative posture (§14).
- **Score range/scale (0–100)** and **confidence-level presentation to end users** are both 🔵 recommendations in `PHASE2_SCORING_SPEC.md` §14/§27, not confirmed. This design spec designs *for* the recommended 0–100 scale and *for* confidence being shown, while flagging both as pending confirmation (§26), because designing for "no scale" or "no confidence display" would leave no usable design at all — see §26 for the fallback posture if either is rejected.

---

## 2. Document Purpose (Restated)

This document defines:

- report information architecture and section ordering
- visual hierarchy
- score and confidence presentation
- radar/harmony visualization presentation
- multi-pose image/evidence presentation
- feature-specific report presentation
- Before/After presentation
- branding continuity
- web report layout
- PDF report layout
- locked vs. unlocked presentation
- responsive/mobile considerations
- accessibility considerations
- missing/optional visual handling

It intentionally does **not** define field-level data origins (→ `PHASE2_REPORT_DATA_MAPPING.md`) or exact LLM-generated content/copy (→ `PHASE2_REPORT_TEMPLATE.md`). See §28.

---

## 3. Preserve Phase 1 Design Continuity

Phase 2 is an extension of the existing branded Phase 1 report, not a new visual product. The table below separates what carries forward unchanged from what Phase 2 adds.

### 3.1 Phase 1 Design Elements That Remain Unchanged

| Element | Phase 1 Source | Treatment in Phase 2 |
|---|---|---|
| Design philosophy ("clinical, not clinical-cold," premium minimalism, evidence-first, calm confidence, consistent modularity, print-first, radical readability) | `REPORT_DESIGN_SPEC.md` §2 | ✅ Unchanged — governs every new Phase 2 component below |
| Brand identity, logo placement, brand voice, design consistency rules (one typeface pairing, one corner radius, one icon style) | `REPORT_DESIGN_SPEC.md` §3 | ✅ Unchanged |
| Color system (role-based, not fixed hex; 6-color-per-page ceiling; warm off-white background; muted success/warning/danger) | `REPORT_DESIGN_SPEC.md` §4 | ✅ Unchanged — new Phase 2 elements (score cards, chart, Before/After) reuse existing roles; no new color role is introduced (§19) |
| Typography scale (H1/H2/H3/body/caption/chart-numeral/table/footnote) | `REPORT_DESIGN_SPEC.md` §5 | ✅ Unchanged |
| Grid system, spacing scale, print-safe margins | `REPORT_DESIGN_SPEC.md` §6 | ✅ Unchanged |
| Header/footer specification (logo mark, title, page number, user name, generation date, version, confidentiality notice) | `REPORT_DESIGN_SPEC.md` §8 | ✅ Unchanged; 🔵 this document proposes (not confirmed upstream) that the existing `version` footer field could also carry `scoring_version` as report metadata where scoring is present, kept minimal and non-prominent (§6.1, §19) |
| Component library (Information Card, Metric/Score Card, Analysis Card, Recommendation Card, Summary Card, Alert/Flag Card, Badge, Tag, Divider, Callout, Section Header, Feature Header) | `REPORT_DESIGN_SPEC.md` §9 | ✅ Unchanged, reused as the base vocabulary; Phase 2 adds new components (§24) rather than redefining existing ones |
| Image guidelines (consistent crop ratios, captioning, single annotation-overlay color, no beautifying filters) | `REPORT_DESIGN_SPEC.md` §10 | ✅ Unchanged; extended to seven poses and optional derived crops (§8, §12) |
| Chart conventions (color roles only, legend adjacent, never split across a page break) | `REPORT_DESIGN_SPEC.md` §11 | ✅ Unchanged; radar chart already anticipated in Phase 1 (§7 below) |
| Three-tier recommendation priority system, disclaimer micro-copy placement | `REPORT_DESIGN_SPEC.md` §13 | ✅ Unchanged; Before/After and scoring content must slot into the same tiering, not a new scheme |
| Summary Page's four fixed categories (Key Takeaways, Strengths, Areas for Improvement, Next Steps) | `REPORT_DESIGN_SPEC.md` §14 | ✅ Unchanged structure; content now can draw on scoring for prioritization signal (§16) |
| Accessibility baseline (contrast, non-color-only signaling, alt text, tagged PDF) | `REPORT_DESIGN_SPEC.md` §15 | ✅ Unchanged; extended to chart fallback and locked-state legibility (§20) |
| Print optimization and PDF unbreakable-unit rules | `REPORT_DESIGN_SPEC.md` §16–§17 | ✅ Unchanged; extended to the new components (§18) |
| Disclaimer presentation (Disclaimer Page + inline micro-copy under Priority-tier items) | `REPORT_DESIGN_SPEC.md` §7.2, §13 | ✅ Unchanged; extended to cover AI-generation/simulation labelling (§13 of this document) |
| 11 feature-area page template (icon + name + priority badge, annotated crop, metric card, analysis body, recommendation block) | `REPORT_DESIGN_SPEC.md` §7.6 | ✅ Retained as the base template; Phase 2 extends its content slots (§9), never replaces the template |

Phase 1's own §18 (Future Extensibility) already anticipated exactly the two Phase 2 additions below, which is why they slot into the existing system rather than requiring a redesign:

> *"Comparison/trend content (Phase 2): the chart system already reserves comparison and trend chart types... Visual AI previews (Phase 2): if an 'after' image type is introduced, §10's image guidance already anticipates the framing/normalization rules it would need to follow."* — `REPORT_DESIGN_SPEC.md` §18

### 3.2 Phase 2 Design Elements That Are Added / Extended

| New/extended element | Confirmed by | Section |
|---|---|---|
| Overall score presentation (pre- and post-payment) | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11, `PHASE2_SCORING_SPEC.md` §14 | §6 |
| Feature-level score + confidence presentation, including non-scorable/insufficient-evidence states | `PHASE2_SCORING_SPEC.md` §12, §15, §16 | §10 |
| Radar/harmony chart (locked and unlocked states) | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11, `PHASE2_SCORING_SPEC.md` §20 | §7 |
| Seven-pose evidence overview/gallery | `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 | §8 |
| Derived crop / annotation presentation (optional, P1) | `PHASE2_REQUIREMENTS_ANALYSIS.md` §15, `PHASE2_API_SPEC.md` §19 | §12 |
| Before/After comparison presentation | `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 | §13 |
| Legacy vs. Phase 2 report conditional presentation (`capture_model`) | `PHASE2_API_SPEC.md` §18.1 | §23 |
| Locked-state treatment for score/chart/Before-After (distinct from the fully-locked Phase 1 report state) | `PHASE2_API_SPEC.md` §22.1 | §14 |

No Phase 1 visual language is discarded. Every Phase 2 addition is designed as a new instance of an existing component pattern (a new Score/Chart Component variant, a new Image type, a new Card) wherever possible, per Phase 1's own modularity principle (`REPORT_DESIGN_SPEC.md` §2).

---

## 4. Phase 2 Report Information Architecture

### 4.1 Recommended Section Order

🔵 **Proposed structure**, evaluated against Phase 1's existing page sequence (`REPORT_DESIGN_SPEC.md` §7) and the confirmed Phase 2 content additions:

1. Report Cover / Hero (§5)
2. Disclaimer Page *(unchanged from Phase 1 — `REPORT_DESIGN_SPEC.md` §7.2)*
3. Introduction Page *(unchanged — now also references the seven-pose capture as the analysis basis)*
4. Table of Contents *(unchanged mechanism, now reflects Phase 2 section additions)*
5. Overview / Summary-of-Findings — overall score, confidence, radar/harmony chart, top highlights (§6, §7, §16)
6. Multi-Pose Evidence Overview — the seven validated originals as a contact-sheet-style gallery (§8)
7. Eleven Feature Analysis Sections, each including score state, evidence, optional derived visuals, analysis, recommendations, and selective Before/After (§9–§13)
8. Closing Summary Page *(unchanged structure — `REPORT_DESIGN_SPEC.md` §14 — now cross-references score-derived priority where available, §16)*
9. Disclaimer / AI-generated-content notice reinforcement *(the standing Phase 1 disclaimer already covers this; Before/After introduces additional inline labelling, §13)*
10. Closing Page + Appendix *(unchanged — `REPORT_DESIGN_SPEC.md` §7.8–§7.9)*
11. Report metadata / footer *(unchanged mechanism, extended field list — §19)*

### 4.2 Rationale

This follows the reading flow the task instructions describe — **summary → scoring → evidence → detailed analysis → recommendations → disclaimer** — with two adaptations grounded in upstream documents rather than assumed:

- **Scoring appears inside the Overview page, not as its own separate page**, because `PHASE2_REQUIREMENTS_ANALYSIS.md` §11 confirms the overall score is a *pre-payment preview* concept, and Phase 1's Overview/Summary-of-Findings page (`REPORT_DESIGN_SPEC.md` §7.5) is already defined as "chart-forward" with "an overall score or synthesis statement" as an anticipated component — the radar chart and overall score are a natural fit for a page template that already expects them, not a new page type.
- **The seven-pose evidence overview sits after the Overview page and before the feature sections**, not intermixed within each feature section, because the evidence set is common across all eleven features (per-feature sections instead show *only the poses relevant to that feature*, §9) — presenting the full seven-image set once, up front, establishes "this is the evidence base" before the reader sees feature-specific subsets of it, avoiding the seven images being repeated in full within every one of the eleven sections.
- **The written analysis, all eleven features, is never gated by scoring or evidence completeness.** Every feature section renders regardless of `scoring_status` or the presence/absence of `visual_evidence.derived`, consistent with `PHASE2_API_SPEC.md` §19.1's hard rule that missing derived evidence must never block section rendering.

Not blindly adopted from the task's illustrative list: a separate numbered "Analysis Overview" page distinct from "Overall Facial Analysis Score" page is collapsed into one Overview page, because Phase 1's existing single Overview/Summary-of-Findings template already anticipates both a synthesis statement and a chart on the same page (`REPORT_DESIGN_SPEC.md` §7.5) — splitting them into two pages would fragment a Phase 1 template that was designed as one unit, without a confirmed requirement forcing the split.

---

## 5. Report Cover / Hero

Phase 1's Cover Page branding, typography, spacing, hierarchy, and premium restraint (`REPORT_DESIGN_SPEC.md` §7.1) remain fully preserved and govern the Phase 2 cover — same title > user name > date/metadata hierarchy, same "premium frontispiece, not a debug screen" intent. Phase 1's original Cover Page template itself included no charts or photos.

🔵 **Phase 2 deliberately extends this cover**, rather than inheriting it unchanged, by optionally introducing the validated Front Face pose as a hero image — something Phase 1's cover could not offer because Phase 1's evidence model was a single, later-captured upload rather than a validated pose set available at report-assembly time. This addition is a **Phase 2-specific design extension**, not a Phase 1 carryover, and is marked 🔵 accordingly: it is not confirmed by any upstream requirements/BRD/PRD/scoring/API document, and remains an implementation-flexible recommendation (see §26).

🔵 **Phase 2 cover additions, evaluated:**

| Candidate element | Include? | Reasoning |
|---|---|---|
| Logo, report title, user name, generation date | ✅ Include | Unchanged Phase 1 baseline (`REPORT_DESIGN_SPEC.md` §7.1) |
| Report/analysis identifier (short, user-facing form) | 🔵 Include, de-emphasized | Useful for support/reference; must never look like a raw database UUID — present as a short, human-scannable reference code if shown at all, never the internal `facial_analyses.id` |
| Primary frontal image (Front Face pose) | 🔵 Optionally include — Phase 2 extension, not inherited from Phase 1 | Not part of Phase 1's original no-photo cover; proposed here as a premium enhancement enabled by the seven-pose evidence model. Not confirmed by any upstream document — if this extension is rejected, the cover simply reverts to Phase 1's original photo-free treatment with no other design impact |
| Overall score | ❌ Do not include on the cover | Overall score presentation has a confirmed home on the Overview page (§6), consistent with Phase 1's existing "chart-forward Overview page" pattern (`REPORT_DESIGN_SPEC.md` §7.5); the score stays there unless an authoritative upstream document explicitly requires otherwise, which none currently does |
| Confidence label | ❌ Do not include on the cover | Same reasoning; confidence is never shown standalone without its paired score (§15 of `PHASE2_SCORING_SPEC.md`) |
| Short report summary / synthesis sentence | ❌ Do not include on the cover | Belongs to the Overview page's synthesis statement (§4); duplicating it on the cover fragments the "Key Takeaways" concept (`REPORT_DESIGN_SPEC.md` §14) into two places |

**Do not expose:** internal database IDs, R2/storage keys, CV model names, internal scoring signals (raw measurements, signal names), or any infrastructure detail — consistent with `PHASE2_API_SPEC.md` §19.2's "no R2 key is ever returned" principle applied at the design layer, and with `PHASE2_SCORING_SPEC.md` §18's LLM-boundary framing (internal traceability fields like `signals`/`measurements_used` are explicitly not client-facing, §15.2).

The cover should read as a **premium report frontispiece**, not a debug/status screen — directly extending Phase 1's stated goal that the cover "establishes premium credibility before any content is read" (`REPORT_DESIGN_SPEC.md` §7.1).

---

## 6. Overall Score Presentation

Authority: `PHASE2_SCORING_SPEC.md` §4, §11, §14–§15; payment visibility per `PHASE2_REQUIREMENTS_ANALYSIS.md` §11 and `PHASE2_API_SPEC.md` §13/§22.1.

### 6.1 What Is Shown

- **Overall score** — a single numeric value, 🔵 proposed on a 0–100 scale pending product confirmation (`PHASE2_SCORING_SPEC.md` §14). Presented as a large, evidence-first numeral consistent with Phase 1's "every claim paired with a visual measure" philosophy (`REPORT_DESIGN_SPEC.md` §2), using the existing Score/Chart Component pattern.
- **Overall confidence** — ✅ the `overall_confidence` value is confirmed to be exposed pre-payment alongside the overall score (`PHASE2_API_SPEC.md` §13). 🔵 This document recommends presenting it as a separate, clearly distinct element from the score, using a qualitative label (e.g., a small secondary badge), never merged into the score number and never expressed as a percentage suffix on the score itself — but the exact display treatment, and whether qualitative confidence levels are shown to users at all in this form, remains an open product decision (`PHASE2_SCORING_SPEC.md` §27 item 3; see §26). Whatever display form is ultimately chosen must still satisfy the hard separation required by `PHASE2_SCORING_SPEC.md` §15: *"A feature can have a moderate score with high confidence... or a moderate score with low confidence — these are materially different situations and must be presented as such, not collapsed into a single number."*
- **Interpretation text** — a short, plain-language synthesis sentence explaining what the score reflects (harmony, symmetry, proportions, feature balance — `PHASE2_SCORING_SPEC.md` §4), generated by the LLM narrative layer (content itself is `PHASE2_REPORT_TEMPLATE.md`'s concern, not this document's).
- **Scoring version** — `scoring_version` is important report metadata for reproducibility and traceability (`PHASE2_SCORING_SPEC.md` §24), but no upstream document requires it to be prominently user-visible, and it must not be — the main score presentation and the report generally should stay user-focused, not expose technical/infrastructure metadata (§5). 🔵 **Proposed, not confirmed upstream:** if surfaced to the user at all, `scoring_version` could reuse the same discreet footer `version` field already used for `schema_version` (`REPORT_DESIGN_SPEC.md` §8), so a re-downloaded report remains explainable against the methodology that produced it, without cluttering the primary reading experience. This placement is a recommendation only; `scoring_version` remains available as internal report metadata (e.g., for support/debugging) regardless of whether this footer treatment is adopted.

### 6.2 Critical Presentation Rules

- **Score ≠ confidence, always.** No layout may position the two numbers/labels such that a reader could plausibly read "74 / 85%" as two dimensions of the same score. Confidence uses a qualitative badge (High/Medium/Low or equivalent — exact wording is 🔴 open, `PHASE2_SCORING_SPEC.md` §27 item 3), never a second numeral adjacent to the score numeral.
- **Never implied as an attractiveness/beauty score.** No visual treatment (star ratings, "beauty" iconography, superlative badge copy) may imply the score is an attractiveness judgment. This directly enforces `PHASE2_REQUIREMENTS_ANALYSIS.md` §11's confirmed exclusion of Beauty/Attractiveness/Golden-Ratio/Medical/Health Score framing.
- **No judgmental language in the surrounding chrome.** Terms like "ugly," "bad face," "poor attractiveness" are prohibited not only in generated copy (a `REPORT_TEMPLATE.md` concern) but in any static design-level label, icon, or badge copy this document specifies (e.g., a low-score badge must use neutral language such as "Notable" or "Developing," consistent with Phase 1's existing calm, non-alarmist tone, `REPORT_DESIGN_SPEC.md` §2).
- **Unavailable-score state:** if, for a legacy Phase 1 analysis or an edge case, no overall score exists, the Overview page must not render a blank score card — it omits the score element entirely and the synthesis statement stands alone (mirrors the legacy-report handling in §23; the score element is additive, not structural, to the page).

### 6.3 Payment Visibility

✅ **Confirmed:** the overall score and overall confidence are shown **pre-payment**, as part of the preview experience (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11; `PHASE2_API_SPEC.md` §13, §22.1). This is the one piece of Phase 2 scoring content visible before unlock. See §14 for the full locked/unlocked treatment of the page this sits on.

---

## 7. Radar / Harmony Chart Design

Authority: `PHASE2_REQUIREMENTS_ANALYSIS.md` §11; `PHASE2_SCORING_SPEC.md` §20; `PHASE2_API_SPEC.md` §17. Base chart conventions: `REPORT_DESIGN_SPEC.md` §11 (radar chart already anticipated as the Overview page's headline visual).

### 7.1 Purpose

The chart is a **presentation layer over the already-computed `feature_scores` object** — it consumes scores, it never calculates or normalizes them. This mirrors `PHASE2_ARCHITECTURE.md`'s framing (cited in `PHASE2_API_SPEC.md` §17.1): *"the chart is a pure consumer of scoring-engine output — it never computes a score itself."* This is a structural design constraint, not a UI preference.

### 7.2 Which Features Appear

**Governing correctness rules (non-negotiable, precede any layout preference below):**

- ✅ The chart consumes **only authoritative scoring-engine output** — `scoring.feature_scores` as returned by the API (`PHASE2_SCORING_SPEC.md` §20; `PHASE2_API_SPEC.md` §17.1). It never computes, estimates, or infers a value itself.
- ✅ A feature with `score: null` is **never** plotted as `0` (§7.4).
- ✅ **No synthetic or placeholder score may be created merely to preserve a complete chart shape.** If a feature is `structurally_non_scorable` or has `scoring_status: scorable_insufficient_evidence` for a given analysis, the chart must represent that state honestly (§7.4) rather than fabricating a value to keep the polygon looking "complete."
- 🔴 **The final axis policy — which features get an axis at all, and under what conditions — must follow `PHASE2_SCORING_SPEC.md`** once the scorable-feature set is finalized (per RV-15/RV-16, `PHASE2_SCORING_SPEC.md` §26). This document does not pre-decide which of the eleven features will ultimately be numerically scorable.

**Layout preference (secondary to the rules above, genuinely open):**

🔴 **Open, per `PHASE2_SCORING_SPEC.md` §20:** whether the chart always shows a fixed set of axes (with non-scorable/insufficient-evidence axes rendered in a clearly non-numeric "unavailable" state) or dynamically renders only the currently-applicable axes is not settled upstream, and is not resolved here. 🔵 **One candidate direction, offered as a starting point rather than a strong recommendation:** a stable, consistent axis identity across reports has UX value for pattern recognition (`REPORT_DESIGN_SPEC.md` §7.6's "same template every time" principle) — but this preference for stable feature identity **must never override scoring correctness**. If the finalized scoring methodology determines that a fixed axis set would misrepresent which features are genuinely evaluated, the fixed-axis approach must yield to whatever chart shape correctly reflects `PHASE2_SCORING_SPEC.md`'s eventual determination. This remains an open design choice (§26), not a settled decision.

✅ **2026-08-11 client direction — operative answer to the above, for this chart only:** the client reviewed this open question directly and chose the dynamic-axes direction: the radar chart (web and PDF) now renders **only** the axes where `scoring_status == "scorable_with_score"` for that specific analysis, computed per-render (not a hardcoded feature list) — a non-scorable or insufficient-evidence feature is omitted from the chart entirely rather than shown with the §7.4 hollow-marker treatment. See `docs/superpowers/specs/2026-08-11-report-radar-chart-restyle-design.md` for the full record of this decision. This narrows §7.4 below (chart-rendering scope only) and does **not**:
- resolve `PHASE2_SCORING_SPEC.md` §26/§20's upstream open question at the requirements-spec level (a future scoring-methodology decision could still revisit this for the underlying finalized feature set);
- resolve BLK-17 (`PHASE2_TASKS.md` §25 — non-scorable/insufficient-evidence presentation *wording*), which is a separate, still-open item and is untouched by this change;
- change how a non-scorable feature is presented anywhere else in the report — feature **sections** (§10, per-feature narrative content) still render every one of the eleven features with its existing non-numeric state (`FeatureScoreSlot.tsx` / `_score_status_text`) exactly as this document already specifies. Only the radar chart's own axis inclusion changed.

### 7.3 Score and Label Representation

- Axis labels use full feature-area names (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears), never abbreviations — unchanged Phase 1 rule (`REPORT_DESIGN_SPEC.md` §11).
- Numeric values are shown adjacent to each axis point (never left for the reader to infer from polygon shape alone), consistent with the Phase 1 progress-indicator rule against "make the reader infer a number from fill length alone" (§11).
- Chart uses the existing color-role system only — primary ink + accent + neutrals (§4 of Phase 1 spec) — no chart-only color is introduced.

### 7.4 Non-Scorable and Insufficient-Evidence Handling

**Hard rule, directly enforcing `PHASE2_SCORING_SPEC.md` §16 and §20:** a feature with `score: null` must never render as a `0` vertex on the polygon, and no synthetic or estimated value may be substituted to fill that axis — not even a "neutral midpoint" value — since any plotted number would misrepresent an absence of evidence as a measurement. This still holds without exception.

✅ **2026-08-11 client direction (radar chart only — see §7.2):** rather than the dashed/hollow-marker treatment described below, a feature with no numeric score for this analysis is omitted from the chart's axes entirely. The dashed/hollow marker treatment below is retained here as design history / the prior default, and still governs how a non-scorable feature is presented in feature **sections** (§10) elsewhere in the report — it no longer applies to the radar chart itself.

🔵 **Design treatment (superseded for the radar chart, still applicable to §10 feature sections):** an axis/section with no numeric score is shown as a visually distinct, explicitly non-numeric marker — e.g., a dashed/hollow point paired with a small non-numeric label ("Analysis only" for structurally non-scorable, "Insufficient evidence" for per-instance — exact copy 🔴 open per §26) — never plotted at the chart's origin (which would visually read as the worst possible score) and never plotted at any other numeric-looking position.

### 7.5 Tooltip / Legend / PDF / Mobile Behavior

| Surface | Behavior |
|---|---|
| **Web (interactive)** | Hovering/tapping an axis point surfaces the feature name, score, and confidence label in a small tooltip; unavailable axes show their non-numeric state and a short explanatory microcopy on interaction |
| **PDF (static)** | No interactivity; every plotted axis's value is shown as a permanent adjacent label, since there is no hover affordance in print — kept together with its legend per the unbreakable-unit rule (`REPORT_DESIGN_SPEC.md` §17, item 2). Per the 2026-08-11 direction (§7.2/§7.4), only scorable axes are plotted, so there is no unavailable-state label to show here anymore |
| **Mobile** | Chart scales down; axis label text must remain legible at the accessible minimum size (§15 of Phase 1 spec) — if labels become too dense at narrow widths, 🔵 recommend a compact label style (short feature icon + name on tap) rather than truncating names, since truncation was never a pattern used elsewhere in this system |
| **Accessibility fallback** | A text/tabular equivalent of the chart's data (feature name → score → confidence) is always available alongside the visual, per Phase 1's existing accessibility requirement that "every chart requires an accessible text-equivalent summary of its data" (`REPORT_DESIGN_SPEC.md` §15). Per the 2026-08-11 direction, this mirrors the same scorable-only set the visual chart now shows — never a superset, so a screen-reader user and a sighted user get the same information |

### 7.6 Explicit Non-Scoring Statement

**The chart is a presentation of existing scores. It is not a second scoring engine.** No design element described here computes, re-derives, normalizes, or fills in a value; every value plotted must trace back to `scoring.feature_scores` as returned by the API (`PHASE2_API_SPEC.md` §15.2, §17.1).

### 7.7 Payment Visibility

✅ **Confirmed:** pre-payment, the chart is shown only as a **locked/blurred preview** — no underlying feature-level data is exposed even partially. Post-payment, the complete chart renders from the full `feature_scores` data. See §14.

---

## 8. Multi-Pose Evidence Overview

Authority: `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 (seven mandatory poses).

### 8.1 Purpose

Establishes, once, that the enriched analysis is grounded in seven validated original images — before the reader encounters feature-specific subsets of that evidence.

### 8.2 Presentation

- 🔵 **Contact-sheet-style gallery**: seven images in a consistent grid (e.g., a 2-row layout on web/PDF — Front Face given visual primacy as the largest/first tile, the remaining six poses in a uniform grid), each with a caption naming the pose (Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head).
- Each image uses the same crop/aspect-ratio discipline as Phase 1's existing Image Guidelines (`REPORT_DESIGN_SPEC.md` §10) — consistent ratio *per pose type*, not necessarily identical across all seven pose types (a profile crop and a top-of-head crop are naturally different aspect ratios), but consistent for that pose type across every user's report.
- **Original-evidence indicator:** each tile carries a small, consistent label/badge — 🔵 proposed wording "Original Photo" (exact copy is a `REPORT_TEMPLATE.md`-level decision; the *presence* of a distinguishing label at this tier is the design requirement) — establishing the visual vocabulary that is then reused and contrasted against in §11 (derived) and §13 (AI-generated).

### 8.3 Responsive / PDF Behavior

| Surface | Behavior |
|---|---|
| **Desktop web** | Full 7-tile grid, 2–3 columns |
| **Mobile web** | Stacks to 1–2 columns; Front Face retains visual primacy |
| **PDF** | Fixed grid on a single page where possible; if seven images plus captions cannot fit print-safe margins on one page at legible size, 🔵 recommend splitting across two adjacent pages rather than shrinking images below the print-legibility floor (`REPORT_DESIGN_SPEC.md` §10 "high enough resolution to survive print") |

### 8.4 Distinctness From Derived / Generated Imagery

This gallery contains **only** original validated pose images — no crops, no annotations, no AI-generated content. This is a hard boundary (§11) that keeps the "evidence" concept unambiguous before the reader reaches feature sections where derived/generated content may appear.

### 8.5 Not Forced Into Every Feature Section

This overview does not imply that every one of the eleven feature sections must display all seven images — §9 defines the feature-appropriate subset per section, per the confirmed pose-to-feature traceability (`PHASE2_REQUIREMENTS_ANALYSIS.md` §8).

---

## 9. Feature Section Design

Authority: `PHASE2_REQUIREMENTS_ANALYSIS.md` §8 (pose-to-feature traceability), §10 (enriched report requirements).

### 9.1 Reusable Structure

Extends, not replaces, Phase 1's Feature-Area Page template (`REPORT_DESIGN_SPEC.md` §7.6: feature header → relevant image → metric card → analysis text → recommendations). The Phase 2 structure per feature section:

1. **Feature Header** — icon + feature name + optional priority badge *(unchanged component, `REPORT_DESIGN_SPEC.md` §9)*
2. **Feature Score / Status Card** — score + confidence, or the appropriate non-scorable/insufficient-evidence state (§10)
3. **Concise feature summary** — one-line "in short" synthesis *(unchanged pattern, `REPORT_DESIGN_SPEC.md` §14)*
4. **Detailed observations / findings** — the Analysis Card body *(unchanged component)*
5. **Relevant pose evidence** — only the poses traceable to this feature (§9.2), reusing the Original Photo tile pattern from §8
6. **Optional derived crop(s) / annotation(s)** — only where present for this analysis (§12)
7. **Multi-angle observations** — narrative content noting what different angles revealed, where relevant *(content-layer concern; this document defines only that such content has a place in the Analysis Card, not its wording)*
8. **General/cosmetic recommendations** — Recommendation Card(s), unchanged tiering (§15; `REPORT_DESIGN_SPEC.md` §13)
9. **Selective Before/After visualization** — only for eligible features (§13)

### 9.2 Feature-Appropriate Evidence, Not Uniform Evidence

✅ **This table reproduces the confirmed pose-to-feature traceability baseline in `PHASE2_REQUIREMENTS_ANALYSIS.md` §8 verbatim in mapping, unchanged, unnarrowed, and unexpanded** — it governs which pose images this document recommends *displaying* in each feature section. It is a **report-presentation guidance table only**. It does **not** define, determine, or constrain CV algorithms, measurement routing, multi-view fusion logic, or required model inputs — those remain entirely governed by `PHASE2_ARCHITECTURE.md`, `PHASE2_SCORING_SPEC.md`, and future technical design, which may route measurements differently than the presentation grouping below without requiring any change to this table.

| Feature | Relevant pose(s) — per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8 |
|---|---|
| Hair | Front Face + Top of Head |
| Brows | Front Face + Left/Right 45° (where useful) |
| Eyes | Front Face + Left/Right 45° + Smile (where useful) |
| Nose | Front Face + Left Profile + Right Profile + 45° views (where useful) |
| Cheeks | Front Face + Left/Right 45° |
| Jaw | Front Face + Left/Right Profiles + Left/Right 45° |
| Lips | Front Face + Smile + Profile views (where relevant) |
| Chin | Front Face + Left/Right Profiles |
| Skin | Multiple usable facial views |
| Neck | Front Face + Left/Right Profiles |
| Ears | Left Profile + Right Profile |

This table restates `PHASE2_REQUIREMENTS_ANALYSIS.md` §8 at the presentation layer only; it is not a new measurement plan and does not invent, narrow, or expand any CV capability. Where the source table uses a generic phrase ("Multiple usable facial views" for Skin) rather than a fixed pose list, this document's presentation layer follows the same generic guidance — the feature section's evidence sub-gallery for Skin shows whichever usable views are actually available for that analysis, rather than a hard-coded pose subset. If a given pose image is unavailable or excluded for a specific analysis (per confidence/quality handling in `PHASE2_SCORING_SPEC.md` §15–§16), that image is simply omitted from the section's evidence sub-gallery — it does not block the section from rendering (§22).

### 9.3 Not Identical Visual Assets Per Section

Sections are **not required to have identical asset counts or types.** A section with no derived crop/annotation and no Before/After eligibility is still a complete, valid feature section — consistent with `PHASE2_API_SPEC.md` §19.1's rule that a feature's written content and score are "fully independent of whether that feature has any `derived` visual evidence."

---

## 10. Feature Score States

Authority: `PHASE2_SCORING_SPEC.md` §12 (intro), §15, §16, §20; `PHASE2_API_SPEC.md` §15.2, §16.

### 10.1 The Three States

| State (`scoring_status`) | Meaning | Presentation |
|---|---|---|
| **Scorable with score** | A numeric score and confidence exist for this feature in this analysis | Score numeral + confidence badge, e.g. conceptually "Jaw — 80 / 100 — Confidence: High" (illustrative values, not approved copy) |
| **Structurally non-scorable** | This feature has no validated scoring methodology at all (a per-feature, not per-analysis, determination — e.g. currently flagged as likely for Hair and Ears per `PHASE2_SCORING_SPEC.md` §26 RV-15, not finalized) | A clearly labeled non-numeric state, e.g. conceptually "Numeric scoring not applicable" — never a blank space, never a `0` |
| **Scorable, insufficient evidence** | This feature has a validated methodology, but this analysis's evidence was insufficient to responsibly compute a score this time | A clearly labeled non-numeric state distinct in wording from the structural case, e.g. conceptually "Score unavailable — insufficient reliable evidence" |

Exact copy for both non-numeric states is 🔴 open (`PHASE2_SCORING_SPEC.md` §27 item 4 — the *whether/how* to communicate structural non-scorability is itself an open product decision) and belongs to `PHASE2_REPORT_TEMPLATE.md`; this document specifies only that the two states must be **visually and textually distinguishable from each other**, and both distinguishable from a scored state.

### 10.2 Hard Rules

- **Never render a missing score as `0`.** No progress bar, dial, or badge may visually collapse to its empty/zero state as a stand-in for "no score" — the component must switch to the distinct non-numeric treatment above, not just display an empty numeral.
- **Never hide a feature section for lacking a score.** All eleven feature sections render in every Phase 2 report regardless of `scoring_status`, per `PHASE2_API_SPEC.md` §18.1's "all eleven feature keys are always present in `analysis_content`."
- **Confidence only appears alongside an actual score.** A `structurally_non_scorable` or `insufficient_evidence` feature has no confidence value to show (`confidence: null` per `PHASE2_API_SPEC.md` §15.2) — the design must not display a placeholder confidence badge in that case.

### 10.3 Example Conceptual Layouts (Illustrative Only)

```
Jaw                          Hair                           Skin
80 / 100                     Numeric scoring                Score unavailable
Confidence: High             not applicable                 Insufficient reliable evidence
```

These are illustrative concepts, not approved user-facing copy (mirroring `PHASE2_SCORING_SPEC.md` §15's own illustrative-only framing).

---

## 11. Visual Evidence Design

Three categories must remain visually distinguishable throughout the report, on web, and in the PDF. This is the single most load-bearing rule in this document, because it is the mechanism that prevents a user from mistaking a generated image for evidence.

### 11.1 The Three Categories

| Category | Source | Proposed label | Visual treatment |
|---|---|---|---|
| **A. Original Evidence** | The seven validated user pose images (`visual_evidence.poses`) | "Original Photo" | Standard photography card treatment per `REPORT_DESIGN_SPEC.md` §10; no overlay |
| **B. Derived Evidence** | Optional crops/annotations from originals (`visual_evidence.derived`) | "Analysis Crop" / "Analysis Annotation" | Crop: same photography treatment, framed as a sub-region of an original, always captioned with its source pose. Annotation: uses Phase 1's existing single consistent overlay color (`REPORT_DESIGN_SPEC.md` §3.8, §10) so it reads as "measurement," never "correction" |
| **C. AI-Generated Visualization** | Before/After "After" images | "AI-Generated Simulation" | Distinct visual treatment (§13) — a persistent, unmissable badge/border treatment that never appears on category A or B assets |

Exact label copy is 🔵 proposed, not finalized per the task's own instruction ("Do not finalize exact copy unless supported by existing design terminology") — the requirement fixed here is that the three categories are **never** visually interchangeable, and a badge/label always distinguishes them at a glance, never relying on caption text alone to carry that distinction.

### 11.2 The Core Rule

**The user must never reasonably mistake an AI-generated visualization for the original uploaded evidence.** This is a direct, non-negotiable implementation of `PHASE2_REQUIREMENTS_ANALYSIS.md` §12's confirmed constraint that "Before and After must be clearly, visibly distinguishable to the user" and "the report must be able to clearly distinguish original visual evidence from generated visualization." Concretely:

- Category C assets always carry a persistent on-image or immediately-adjacent label — never a caption-only distinction that could be cropped out of a screenshot or missed in print.
- Category A and B assets never use the Category C badge treatment, even decoratively.
- The three categories are never merged into a single "image gallery" component without differentiation — mirrors the API's own structural separation (`PHASE2_API_SPEC.md` §19.2: "original vs. derived vs. generated stay structurally distinct... never merged into one polymorphic asset list").

---

## 12. Derived Crops / Annotations

Authority: `PHASE2_API_SPEC.md` §19.1 (`visual_evidence.derived` is optional/P1).

### 12.1 Graceful Support for All Combinations

The design must render correctly for every combination:

- no derived evidence at all
- crop only
- annotation only
- both crop and annotation
- different derived assets present for different features within the same report

### 12.2 Hard Rule

**Missing derived evidence must never produce:** a blank placeholder card, a "missing image" error state, broken layout/spacing, or a failed-looking section. 🔵 **Design treatment:** when no derived asset exists for a feature, that feature section's evidence sub-gallery simply contains only the relevant original pose(s) from §9.2 — the layout adapts to a smaller evidence set rather than reserving empty space for an asset that doesn't exist. This directly implements `PHASE2_API_SPEC.md` §19.1: "its absence or emptiness... must never fail the analysis, fail report generation, invalidate a feature's report section... A client should render each feature section from `analysis_content`... regardless of whether matching derived entries exist."

### 12.3 Never Blocking

Derived-asset absence must never block report generation, PDF generation, payment unlock, or feature-section rendering — this is an API-level guarantee (§19.1 above) that this design must not accidentally violate by, for example, designing a layout that assumes a fixed number of evidence tiles per section.

### 12.4 Annotation Legend Caption

✅ **2026-08-11 client direction:** the annotation overlay (`cv/derived_evidence.py`'s single-accent-color circle-and-line marker, §3.8/§10) had no explanation anywhere in the report of what its marks meant. An annotation-type asset (never a crop-type asset) now carries one additional caption line beneath its existing category badge/source-pose caption: "The circle marks a measurement point; the line marks the measurement span between two points." — same wording on web (`DerivedEvidence.tsx`) and PDF (`pdf_generator.py`'s `_ANNOTATION_LEGEND_TEXT`), and kept in the same unbreakable layout unit as its image (§17 item 2). This is caption copy, not a change to the overlay image itself or to the overlay's deliberate no-arrowhead design (§3.8's "reads only as 'measurement span,' never as a 'pointer'/'correction' gesture" still holds).

---

## 13. Before/After Visualization Design

Authority: `PHASE2_REQUIREMENTS_ANALYSIS.md` §12; `PHASE2_API_SPEC.md` §20–§21.

### 13.1 Selectivity

🔵 Before/After is **not** shown for all eleven features. It appears only for features present in `before_after_available_features` (`PHASE2_API_SPEC.md` §18.1) — features with no eligible cosmetic recommendation simply have no Before/After block in their section at all, not a "not applicable" placeholder (per the confirmed asymmetry in `PHASE2_API_SPEC.md` §20.2: "features with no eligible cosmetic recommendation are simply absent, not shown as `not_applicable`"). The full written analysis and score for that feature remain fully present regardless.

### 13.2 Presentation

- **Before** — the same Original Photo evidence already shown for that feature (§8, §11-A), reused rather than re-fetched as a separate asset, so the reader recognizes it as the same evidence already established.
- **After** — the AI-generated simulation, always carrying the persistent "AI-Generated Simulation" (or equivalent, 🔵 proposed copy) label (§11), and a short explanatory caption reinforcing that it is illustrative and non-guaranteed.
- **Layout:**
  - **Desktop web:** side-by-side, equal-sized frames, a clear "Before / After" divider or labels above each frame.
  - **Mobile web:** stacked vertically (Before above After), same labeling, per the task's explicit guidance to avoid a cramped side-by-side at narrow widths.
  - **PDF:** side-by-side image pair kept together as one unbreakable unit across a page break, extending Phase 1's existing "keep images with their captions" rule (`REPORT_DESIGN_SPEC.md` §17 item 4) to the Before/After pair specifically.

### 13.3 Labels and Captions

- The "After" label is always present, in every state where an After image is shown — never omitted, per `PHASE2_API_SPEC.md` §20.2's "`after.label` is always present... never omitted, per the hard labelling requirement."
- Caption language communicates: AI-generated, simulated, illustrative, not a guaranteed real-world outcome — consistent with `PHASE2_REQUIREMENTS_ANALYSIS.md` §12's confirmed constraint list. Exact copy belongs to `PHASE2_REPORT_TEMPLATE.md`.
- No medical/surgical framing in any surrounding chrome — no "treatment outcome," "procedure result," or similarly clinical captioning language at the design/label level (this is also a content-layer rule, restated here because label copy is partly a design decision).

### 13.4 Generation States

| State | Presentation |
|---|---|
| `pending` / `generating` | A lightweight in-progress indicator within the feature section (not a full-page loading state) — the rest of the section (score, analysis, recommendations) remains fully visible and unaffected |
| `generated` | Full Before/After comparison per §13.2 |
| `failed` | The Before/After block for that feature shows a short, isolated "this visualization could not be generated" treatment — never any language implying the analysis itself failed, directly implementing `PHASE2_API_SPEC.md` §21's "a `failed` status never says 'Analysis failed.'" The rest of the section is entirely unaffected |

**Critical containment rule:** a Before/After failure for one feature must never visually suggest the overall report has a problem — no banner, warning icon, or styling change propagates outside that single feature's Before/After block. This directly implements `PHASE2_REQUIREMENTS_ANALYSIS.md` §12's "a failed generation attempt must not corrupt the original analysis or report."

### 13.5 Payment Visibility

✅ **Confirmed:** pre-payment, Before/After is shown only as a locked/blurred preview signal (`available: true` / `is_locked: true`, no images, no detailed status per `PHASE2_API_SPEC.md` §20.2) — never the actual generated content. See §14.

---

## 14. Payment / Locked Report Presentation

Authority: `PHASE2_API_SPEC.md` §22.1 (payment gating table); `PHASE2_REQUIREMENTS_ANALYSIS.md` §11–§12, §14.

### 14.1 Pre-/Post-Payment Content Table

| Content | Pre-payment | Post-payment |
|---|---|---|
| Overall score / confidence | ✅ Visible | ✅ Visible |
| Feature-level scores | 🔒 Locked | ✅ Full |
| Radar/harmony chart | 🔒 Locked/blurred preview only | ✅ Full |
| Detailed written analysis (all 11 features) | 🔒 Locked | ✅ Full |
| Before/After | 🔒 Locked preview signal only (no images) | ✅ Full, per-feature generation status + images |
| Original/derived visual evidence (poses, crops) | 🔴 **Not resolved upstream** — this design follows the API's conservative default: treated as locked/unavailable pre-payment, pending product confirmation (§26) | ✅ Full |
| PDF download | 🔒 Locked | ✅ Available |

This table is a direct visual restatement of `PHASE2_API_SPEC.md` §22.1; this document does not resolve the one open row (visual evidence) any more permissively than the API contract already does, per the task's explicit instruction not to resolve remaining open questions beyond what an authoritative upstream document has already settled.

### 14.2 Locked-State Visual Treatment

🔵 **Design recommendation**, without requiring the API to leak internal generation state (consistent with `PHASE2_API_SPEC.md` §17.1's point that the frontend "renders its own locked/blurred chart placeholder from the *presence* of a locked report, not from partial chart data leaking through the API"):

- **Locked chart:** a blurred/obscured version of the chart shape (a generic, non-data-bearing polygon, never an actual blurred rendering of the real values) with a clear unlock call-to-action overlay.
- **Locked Before/After:** a blurred "After" frame paired with a visible, unblurred "Before" reference is *not* used, since Before is itself gated per §14.1 pending the visual-evidence resolution — 🔵 recommend both frames obscured with a single unlock prompt spanning the pair, until the open question in §26 is resolved.
- **Locked feature scores:** the Feature Score/Status Card (§10) shows a locked-state variant — a blurred numeral or a lock icon in place of the score, never a fabricated placeholder number.
- **Locked written analysis:** unchanged from Phase 1 — the existing locked-report treatment (`analysis_content: null` behavior) already covers this; this document does not redesign it.
- Locked states must be understandable **without relying only on blur** — every locked element also carries a text/icon lock indicator, per §20's accessibility requirement against color/blur-only signaling.

### 14.3 Non-Leakage Principle

No locked-state design may partially expose real data (e.g., a "teaser" blurred chart that is actually a low-opacity rendering of the true polygon shape, from which a determined reader could approximate real values). Locked visuals use **generic, non-data-bearing placeholder shapes**, not obscured real data — this is a design-level reinforcement of the API's own non-leakage posture (`PHASE2_API_SPEC.md` §17.1: "no 'chart preview' field is returned pre-payment").

---

## 15. General / Cosmetic Recommendation Presentation

Authority: `PHASE2_REQUIREMENTS_ANALYSIS.md` §13.

### 15.1 Allowed Presentation Areas

Recommendations remain presented using Phase 1's existing Recommendation Card and three-tier priority system (`REPORT_DESIGN_SPEC.md` §13) — no new tiering scheme is introduced. Content areas: grooming, hairstyle, eyebrow styling, facial-hair styling, general skincare presentation, clothing/style considerations where relevant, and other non-clinical cosmetic guidance already supported upstream.

### 15.2 Hard Boundaries

The design must not, through layout, iconography, or badge styling, frame recommendations as:

- medical diagnosis or clinical assessment (no clipboard/stethoscope-style iconography, no "diagnosis" section headers)
- surgical planning (no before/after framing that implies a procedure — Before/After per §13 is explicitly cosmetic/simulated, not procedural)
- disease detection
- guaranteed treatment outcomes (no "results" language in card titles; Phase 1's existing confidence-indicator rule already avoids implying false precision — `REPORT_DESIGN_SPEC.md` §13)

This directly extends the Alert/Flag Card's already-strict, rarely-used treatment (`REPORT_DESIGN_SPEC.md` §9) — that component remains reserved for "raise this with a professional" framing only, never repurposed for cosmetic recommendation emphasis.

### 15.3 No Clinical/Treatment-Protocol Style

Consistent with `PHASE2_REQUIREMENTS_ANALYSIS.md` §16's explicit non-goal, the design does not introduce a phased/staged "treatment protocol" structure (e.g., "Stage 1 / Stage 2" clinical journey framing) unless separately confirmed. Recommendations remain flat, tiered by priority only (Consider / Recommended / Priority — unchanged from Phase 1), never sequenced as a clinical program.

---

## 16. Report Summary / Priority Presentation

Authority: `PHASE2_REQUIREMENTS_ANALYSIS.md` §10; Phase 1 Summary Page structure (`REPORT_DESIGN_SPEC.md` §14).

### 16.1 Evaluation

🔵 The existing four fixed Summary Page categories (Key Takeaways, Strengths, Areas for Improvement, Next Steps/Action Items) remain unchanged and are sufficient for Phase 2 — no new visually distinct "priority" system is introduced beyond what Phase 1 already defines.

- **Key strengths/highlights** — already covered by the existing "Strengths" category; where scoring data exists, higher-scoring features are natural (but not exclusive) candidates for this section, decided by content logic (`REPORT_TEMPLATE.md`), not a new scoring methodology invented here.
- **Priority observations** — already covered by "Areas for Improvement," phrased descriptively per Phase 1's existing rule ("not judgmentally," §14 of `REPORT_DESIGN_SPEC.md`).
- **Recommended focus areas** — already covered by "Next Steps / Action Items," cross-referenced to Priority/Recommended-tier recommendation cards (unchanged Phase 1 mechanism).

### 16.2 Hard Rule

**No new scoring methodology is created here to decide priorities.** Any use of scoring data to inform which items surface in the Summary Page draws only from the already-computed `overall_score_contributing_features` / `feature_scores` data (`PHASE2_SCORING_SPEC.md` §25); this document does not define a ranking formula.

**No "Top 3 weaknesses" or similarly negative framing** is introduced — the existing "Areas for Improvement" framing (descriptive, not deficit-focused) already satisfies the task's caution against negative framing, consistent with Phase 1's "calm confidence" philosophy (`REPORT_DESIGN_SPEC.md` §2).

---

## 17. Web Report Design

### 17.1 Layout

- **Maximum content width:** 🔵 a single centered content column consistent with Phase 1's existing "never more than 2 content columns" grid rule (`REPORT_DESIGN_SPEC.md` §6), reflowed for screen rather than print.
- **Section navigation:** 🔵 recommend a sticky section-jump navigation (Overview / Evidence / Feature Areas / Summary) given the report's now-longer length with seven pose images plus eleven feature sections — this extends, not replaces, the existing Table of Contents concept (`REPORT_DESIGN_SPEC.md` §7.4) into an always-available web affordance.
- **Card/section structure:** reuses the existing component library (§3.1) — no new card *shape* language, only new card *content* per §9–§13.

### 17.2 Behavior

| Element | Behavior |
|---|---|
| Image gallery (evidence overview, §8) | Grid on desktop, stacked/scrollable on mobile |
| Radar chart | Interactive on web (hover/tap for per-axis detail, §7.5); static in PDF |
| Before/After | Side-by-side on desktop, stacked on mobile (§13.2) |
| Locked states | Rendered inline within their normal page position (not a separate "upgrade" page) — the reader sees the report's real shape and length, with locked content clearly marked, consistent with the existing pre-payment preview concept |
| Missing optional assets (no derived crop, no Before/After eligibility) | Section renders with only what exists — no reserved empty space (§12.2) |
| Loading states | Where content is still generating (e.g., analysis in progress before the report is ready), 🔵 recommend a simple, calm progress indicator consistent with the "calm confidence" philosophy — not defined further here, as this is a general app-state concern bordering on frontend implementation |

No React/Next.js code is specified — this section defines behavior, not markup.

---

## 18. PDF Report Design

Authority: Phase 1 PDF rules (`REPORT_DESIGN_SPEC.md` §16–§17), extended to new Phase 2 components.

### 18.1 Format and Continuity

- Same page format (A4/Letter-compatible, per Phase 1's existing default) — unchanged.
- Same cover, header/footer, disclaimer, and closing page treatment — unchanged (§3.1).
- Same page-numbering, branding, and metadata conventions — unchanged; 🔵 proposed (not confirmed upstream) that `scoring_version` could be added to the existing `version` footer field where applicable, per the recommendation in §6.1.

### 18.2 New Section Pagination

| Section | Pagination rule |
|---|---|
| Overview page (score + chart) | Chart and its legend/caption never split across a page break — extends existing rule (`REPORT_DESIGN_SPEC.md` §17 item 2) directly to the radar chart |
| Multi-pose evidence overview | Kept on one page where the seven images fit at legible size; otherwise split across two adjacent pages, never mid-row (§8.3) |
| Feature sections | Existing unbreakable-unit rules apply without modification: never split a Recommendation Card, never orphan a Feature Header from its Score/Status Card, keep images with captions (`REPORT_DESIGN_SPEC.md` §17) |
| Before/After pairs | Treated as one unbreakable unit, same rule class as an image+caption pair (§13.2) |
| Score/Status Card (non-scorable / insufficient-evidence states) | Never split from its Feature Header, same rule as a normal Metric/Score Card |

### 18.3 Avoiding Orphaned Headings and Split Components

Unchanged Phase 1 rules apply without modification to all new Phase 2 components: no heading appears alone at the bottom of a page, no card/chart/image+caption pair is split, body text never orphans/widows (`REPORT_DESIGN_SPEC.md` §17).

### 18.4 Disclaimer, Metadata, Generation Date

Unchanged from Phase 1 — the standing Disclaimer Page (§7.2) already covers the AI-generated, non-diagnostic nature of the report; Before/After's additional AI-generated labelling (§13.3) is a per-image reinforcement, not a replacement disclaimer page.

No PDF-generation library or implementation technology is specified here, per the task's explicit instruction.

---

## 19. Branding

Carries forward Phase 1's branding system unchanged (`REPORT_DESIGN_SPEC.md` §3–§4) — this section documents only what Phase 2 content must conform to, not new tokens.

| Element | Phase 2 treatment |
|---|---|
| Logo placement | Unchanged (§3.1) |
| Primary brand treatment (ink, accent, off-white) | Unchanged; the accent color's scarcity principle (§4 of Phase 1 spec — "if it appears everywhere it stops signaling importance") applies to the overall score's emphasis treatment, keeping it as one of the few accent-colored elements per page, not introducing a second competing emphasis color for scoring |
| Typography hierarchy | Unchanged; score numerals use the existing tabular-numeral/monospace-accent treatment already defined for "numbers on charts, axis labels" (`REPORT_DESIGN_SPEC.md` §5) |
| Section-heading style | Unchanged |
| Score-card style | New instance of the existing Metric/Score Card component (§9 of Phase 1 spec), not a new component type |
| Image borders/containers | Unchanged photography card treatment (§10 of Phase 1 spec), extended uniformly to all seven pose types and to Before/After frames |
| Callout style | Unchanged; used for methodology/context asides only, never for primary score/finding content (existing rule, §9 of Phase 1 spec) |
| Footer | Unchanged structure; 🔵 proposed (not confirmed upstream) that `scoring_version` could be added where applicable, kept minimal per §6.1, §18.1 |
| Disclaimer style | Unchanged visual treatment; Before/After introduces additional inline AI-generation labelling (§13.3) using the existing caption/microcopy typographic tier, not a new disclaimer style |

No new brand palette, typeface, or icon style is introduced. Where an exact token is not already defined in Phase 1 (e.g., the specific locked-state blur treatment, §14.2), this document describes the design intent rather than inventing arbitrary hex values or pixel measurements, per the task's explicit instruction.

---

## 20. Accessibility

Extends Phase 1's accessibility baseline (`REPORT_DESIGN_SPEC.md` §15) to Phase 2's new content types.

- **Contrast:** all new components (score cards, chart, locked-state overlays, Before/After labels) meet the same WCAG AA contrast requirement already governing the rest of the report.
- **Score not communicated through color alone:** a high/medium/low confidence badge, and any score-quality visual cue, always pairs a text label with any color coding — never color-only signaling, extending Phase 1's existing rule against color-only priority-tier signaling (§15).
- **Chart text/tabular fallback:** required for the radar chart, per §7.5 above.
- **Image labels / alt text:** every image (original, derived, generated) requires descriptive alt text derived from its caption, including its category label (Original Photo / Analysis Crop / Analysis Annotation / AI-Generated Simulation) so a screen-reader user receives the same category distinction a sighted reader gets visually (§11).
- **Locked state understandable without relying only on blur:** every locked element also carries a non-visual (text/icon) lock indicator (§14.2).
- **AI-generated labels readable:** the "AI-Generated Simulation" label and Before/After captions meet the same contrast and minimum-size rules as any other caption text — never rendered in a decorative, low-contrast treatment that would undermine its disclosure purpose.
- **Responsive text sizing:** score numerals and chart labels scale using the same type-scale headroom already reserved for a future large-print variant (`REPORT_DESIGN_SPEC.md` §15).
- **Keyboard-accessible web interactions:** chart tooltips, section navigation, and Before/After toggles (if any interactive toggle is used on web) must be operable via keyboard, not mouse/touch-only.

**Do not rely solely on green/red (or similar) color pairs** to communicate good/bad results anywhere in the new Phase 2 content — confidence levels, score-state badges, and priority tiers all pair color with text/label, consistent with the existing rule.

---

## 21. Responsive Design

| Surface | Behavior |
|---|---|
| **Desktop** | Multi-column evidence/image layouts (up to Phase 1's existing 2-column ceiling) are appropriate for the pose gallery (§8) and Before/After (§13); chart is large and fully interactive |
| **Tablet** | Evidence gallery reflows to 2 columns; Before/After remains side-by-side where width allows, stacking below a defined breakpoint (breakpoint value is an implementation detail, not fixed here) |
| **Mobile** | Images stack vertically (§8.3); radar-chart labels avoid becoming illegibly small — prefer the compact interaction pattern in §7.5 over shrinking text below the accessible minimum; Before/After stacks vertically (§13.2) |
| **PDF** | Static, predictable page composition per §18 — no responsive behavior, fixed page size |

No exact CSS breakpoints, grid implementations, or pixel values are defined here, per the task's explicit instruction — this section defines behavioral intent only.

---

## 22. Empty / Unavailable / Failure States

A consolidated reference; each state is also addressed in its own section above.

| State | Design behavior | Section |
|---|---|---|
| Feature score unavailable (either cause) | Distinct non-numeric card state, never `0`, section still renders fully | §10 |
| Structurally non-scorable feature | Distinct label from insufficient-evidence; section still renders fully | §10 |
| Insufficient evidence for a feature | Distinct label from structural non-scorability; section still renders fully | §10 |
| No derived crop | Evidence sub-gallery simply omits it; no placeholder | §12 |
| No annotation | Same as above | §12 |
| Feature not eligible for Before/After | Before/After block absent entirely for that feature, not shown as "not applicable" | §13.1 |
| Before/After generation pending | Lightweight in-section indicator; rest of section fully visible | §13.4 |
| Before/After generation failed | Isolated, non-alarming failure message scoped to that block only; never implies report/analysis failure | §13.4 |
| Signed asset URL refresh/loading | 🔵 Recommend a brief inline loading state on the affected image tile only, with automatic retry via re-fetching the parent report (`PHASE2_API_SPEC.md` §19.3) — not a full-page reload |
| Legacy Phase 1 report without Phase 2 scoring | No scoring/chart/pose-gallery/Before-After elements render at all; report renders exactly as the Phase 1 design specifies | §23 |

**Governing principle:** the report must remain coherent — never broken-looking, never appearing to have failed — when any optional Phase 2 content is missing. This is the same principle already established for derived evidence (§12) and Before/After (§13.4), generalized across every optional Phase 2 element.

---

## 23. Legacy Phase 1 Compatibility

Authority: `PHASE2_API_SPEC.md` §18.1 (`capture_model` discriminator).

### 23.1 Discriminator

The report UI conditions its rendering on the API's `capture_model: "legacy" | "phase2"` field (or the authoritative equivalent defined in `PHASE2_API_SPEC.md`). This is the single switch that determines which design (this document, or the unmodified `REPORT_DESIGN_SPEC.md`) governs a given report instance.

### 23.2 Legacy Report Rules

For `capture_model: "legacy"`, the report renders exactly per the existing, unmodified `REPORT_DESIGN_SPEC.md` — this document does not alter that rendering in any way. Specifically, a legacy report must **never** show:

- a fake/fabricated score (overall or feature-level) — legacy analyses never had scoring computed (`PHASE2_API_SPEC.md` §13: "a legacy Phase 1 analysis... `overall_score`/`overall_confidence`/`scoring_version` are simply omitted... not `null` placeholders")
- an empty radar chart — the chart element does not render at all for a legacy report, rather than rendering with all-unavailable axes
- seven-pose placeholders — the Multi-Pose Evidence Overview (§8) does not render for a legacy report; the original single-photo presentation (`REPORT_DESIGN_SPEC.md` §10) is used instead
- Before/After placeholders — the Before/After block does not render at all for a legacy report

### 23.3 Activation Rule

Phase 2 presentation (score cards, chart, pose gallery, Before/After) activates **only** for `capture_model: "phase2"` reports. There is no partial/hybrid state — a report is rendered entirely per one design system or the other, based on this single field.

---

## 24. Report Design Component Inventory

Conceptual components only — no React components, filenames, or implementation tasks are created here. Components not listed below are unchanged from Phase 1's existing inventory (`REPORT_DESIGN_SPEC.md` §9).

| Component | Presentation responsibility |
|---|---|
| **ReportCover** | *(Extended, not new)* Cover page hierarchy, now sourcing its hero image from the seven-pose set where applicable (§5) |
| **OverallScoreCard** | Presents the overall score as a large evidence-first numeral with its interpretation text (§6) |
| **ConfidenceIndicator** | A small, distinct badge/label communicating a qualitative confidence level, always paired with — never merged into — a score display (§6.2, §10) |
| **HarmonyChart** | Renders the radar/harmony visualization from `feature_scores`; handles unavailable-axis states; provides an accessible text/tabular fallback (§7) |
| **PoseEvidenceGallery** | Displays the seven-pose contact-sheet overview with pose labels and Original Photo indicators (§8) |
| **FeatureSection** | The reusable per-feature container assembling header, score/status card, analysis, evidence, optional derived visuals, recommendations, and optional Before/After (§9) |
| **FeatureScoreCard** | Presents one feature's score/confidence, or its non-scorable/insufficient-evidence state, distinctly (§10) |
| **EvidenceGallery** | The feature-scoped subset of pose images relevant to that feature, per the traceability table (§9.2) |
| **DerivedEvidenceCard** | Presents an optional crop or annotation, gracefully absent when none exists (§12) |
| **BeforeAfterComparison** | Presents the Before/After pair with mandatory AI-generation labelling and per-state (pending/generated/failed) handling (§13) |
| **RecommendationCard** | *(Extended, not new)* Unchanged Phase 1 component, reused for Phase 2 recommendation content within the same tiering (§15) |
| **LockedContent** | The generic locked/blurred-preview treatment applied to gated Phase 2 elements (score details, chart, Before/After, evidence pending §26) without leaking underlying data (§14) |
| **DisclaimerSection** | *(Extended, not new)* Unchanged Phase 1 component; Before/After introduces additional inline labelling reusing this typographic tier (§13.3) |
| **ReportFooter** | *(Extended, not new)* Unchanged Phase 1 component; 🔵 proposed (not confirmed upstream) that `scoring_version` could be added to its existing version field where applicable, kept minimal per §6.1 |

---

## 25. Design Traceability Matrix

| Design Element | Source Requirement | Priority | Locked/Unlocked | Optional? | Notes |
|---|---|---|---|---|---|
| Overall score | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11 | P0 | Visible pre-payment | No | Meaning fixed; scale (0–100) is 🔵/🔴 pending confirmation (§26) |
| Confidence | `PHASE2_SCORING_SPEC.md` §15 | P0 | Visible pre-payment (overall only) | No | Whether shown to users at all is 🔴 open (§26) |
| Feature scores | `PHASE2_SCORING_SPEC.md` §12 | P0 | Locked pre-payment | No (state always present; numeric value may be absent) | Non-scorable/insufficient-evidence distinction is mandatory |
| Radar chart | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11 | P1 (visualization form) | Locked/blurred pre-payment | Yes (P1 per upstream) | Exact chart design not fixed upstream; visual design proposed here |
| 7-pose overview | `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 | P0 | 🔴 Pre-payment visibility unresolved (§14.1, §26) | No | All 7 mandatory and validated before analysis begins |
| 11 feature sections | `PHASE2_REQUIREMENTS_ANALYSIS.md` §3, §10 | P0 | Locked pre-payment (content); always structurally present | No | Never added/removed per analysis |
| Original evidence | `PHASE2_API_SPEC.md` §19.1 | P0 | 🔴 Pre-payment visibility unresolved (§14.1) | No (always populated post-analysis) | Always distinct from derived/generated |
| Derived crops | `PHASE2_REQUIREMENTS_ANALYSIS.md` §15 | P1 | Locked pre-payment | Yes | Never blocks rendering when absent |
| Annotations | `PHASE2_REQUIREMENTS_ANALYSIS.md` §15 | P1 | Locked pre-payment | Yes | Same overlay-color rule as Phase 1 |
| Before/After | `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 | P0 (capability) | Locked preview pre-payment | Yes (selective per feature) | Failure isolated; never fails base report |
| Recommendations | `PHASE2_REQUIREMENTS_ANALYSIS.md` §13 | P0 | Locked pre-payment | No | Non-clinical boundary strictly enforced |
| PDF | `PHASE2_REQUIREMENTS_ANALYSIS.md` §10 | P0 | Locked pre-payment | No | Same branded output mechanism as Phase 1 |
| Disclaimer | `PHASE2_REQUIREMENTS_ANALYSIS.md` §13 | P0 | Always visible | No | Unchanged from Phase 1; extended labelling for Before/After |

---

## 26. Open Design Questions

### 🔴 Product Decisions (require client/stakeholder confirmation)

1. **Score range/scale.** A 0–100 scale is designed for throughout this document, but remains only a recommendation per `PHASE2_SCORING_SPEC.md` §14/§27 item 1. If a different scale is confirmed, the score/confidence card layouts (§6, §10) and chart axis labeling (§7) need proportional adjustment, not a redesign.
2. **Confidence display to end users.** ✅ The `overall_confidence` value is confirmed to be returned to the client pre-payment (`PHASE2_API_SPEC.md` §13). 🔴 What remains open is the *display treatment* — whether/how a qualitative confidence level (High/Medium/Low or equivalent) is shown to users at all, per `PHASE2_SCORING_SPEC.md` §27 item 3. This document designs for confidence being shown as a qualitative badge (§6, §10, §24's `ConfidenceIndicator`) as the recommended default. If product decides confidence should not be user-facing, `ConfidenceIndicator` is removed from the score presentation without affecting any other component.
3. **Structurally non-scorable feature communication.** Whether/how to explicitly label a feature as "analysis only, no numeric score" (vs. a subtler treatment) is open per `PHASE2_SCORING_SPEC.md` §27 item 4. §10 designs for an explicit label; this is the recommended default, not a confirmed one.
4. **Insufficient-evidence presentation behavior.** Whether a per-instance insufficient-evidence feature shows a labelled state (as designed in §10) or an alternative treatment is open per `PHASE2_SCORING_SPEC.md` §16/§27 item 2.
5. **Pre-payment visibility of original/derived visual evidence.** Carried forward unresolved from `PHASE2_API_SPEC.md` §40–§41. This document follows the API's conservative default (locked, §14.1) but flags that a more permissive pre-payment thumbnail treatment is possible if product confirms it — in which case §8 and §14 would need a "locked full evidence, visible thumbnail" intermediate state not currently designed.

### 🔵 Design Recommendations / Implementation-Flexible Items

6. Fixed axis set (with unavailable-state axes) vs. a dynamically-sized chart (§7.2) — offered as one candidate direction for UX stability, not a strong recommendation; must ultimately yield to whatever axis policy `PHASE2_SCORING_SPEC.md` settles once the scorable-feature set (RV-15/RV-16) is finalized.
7. Exact category-label copy ("Original Photo" / "Analysis Crop" / "Analysis Annotation" / "AI-Generated Simulation") — presence of distinct labels is required; exact wording belongs to `PHASE2_REPORT_TEMPLATE.md`.
8. Sticky section navigation for the web report (§17.1) — a UX enhancement recommendation, not a confirmed requirement.
9. Report/analysis identifier display on the cover (§5) — recommended as a de-emphasized, human-readable reference only; could be omitted entirely without affecting any other design element.
10. Compact mobile radar-chart label pattern (§7.5) — one reasonable approach among several; not the only valid mobile treatment.
11. Front Face hero image on the cover (§5) — a Phase 2-specific design extension over Phase 1's original photo-free cover; not confirmed by any upstream document. If rejected, the cover reverts to Phase 1's original treatment with no other design impact.

None of the above reopen any already-✅-confirmed decision (the eleven feature areas, the seven poses, score meaning, payment-visibility boundaries for score/chart/Before-After, or the non-clinical recommendation boundary all remain fixed per §0–§1).

---

## 27. Non-Goals

This document does **not** define:

- database schema
- API endpoint implementation
- scoring formulas
- CV algorithms
- pose validation thresholds
- LLM prompts
- exact report field paths
- JSON data mapping
- image-generation provider
- PDF-generation library
- frontend implementation (React/Next.js code, CSS)
- `TASKS.md` entries
- `TESTING_PLAN.md` entries

---

## 28. Future Document Relationship

```
PHASE2_REPORT_DESIGN_SPEC.md   (this document)
        ↓
PHASE2_REPORT_TEMPLATE.md       (content structure — what each section contains)
        ↓
PHASE2_REPORT_DATA_MAPPING.md   (data contract — where every displayed value comes from)
        ↓
TESTING_PLAN.md updates
        ↓
TASKS.md updates
        ↓
Implementation
```

- **This document (`PHASE2_REPORT_DESIGN_SPEC.md`)** = what the report looks like and how information is visually presented.
- **`PHASE2_REPORT_TEMPLATE.md`** (future) = what content each report section contains and its content structure — including exact label/badge copy left open here (§26 items 7, and elsewhere marked "content-layer concern").
- **`PHASE2_REPORT_DATA_MAPPING.md`** (future) = where every displayed value comes from — the field-path wiring from `PHASE2_API_SPEC.md`'s response shapes (§15.2, §18.1, §19.1, §20.2) into the components this document defines (§24).

---

## 29. Document Status

**Legend (consistent with Phase 2 documentation conventions):** ✅ Confirmed · 🔵 Proposed / design recommendation · 🔴 TBD / open decision.

No design/visual recommendation in this document is labelled ✅ Confirmed unless it is directly supported by an authoritative upstream document (`PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, or an unmodified Phase 1 design element being carried forward). Every visual-design choice not directly traceable to one of these is marked 🔵, and every genuinely unresolved product/design question is marked 🔴 and listed in §26.

---

## 30. Final Consistency Check

- [x] All 11 feature areas remain present (§3.1, §9, §10, §23).
- [x] All 7 required poses remain unchanged (§8, §9.2).
- [x] Overall score meaning matches `PHASE2_SCORING_SPEC.md` (§6).
- [x] Score and confidence remain separate throughout (§6.2, §10, §24).
- [x] Missing score is never displayed as zero (§7.4, §10.2).
- [x] Radar chart does not calculate scores — presentation only (§7.1, §7.6).
- [x] Non-scorable features are handled gracefully, distinctly labeled (§10).
- [x] Insufficient-evidence scores are handled gracefully, distinctly labeled (§10).
- [x] Original images are visually distinct from derived images (§11).
- [x] AI-generated images are visually distinct from originals (§11, §13).
- [x] Derived crops/annotations remain optional P1 (§12).
- [x] Before/After remains selective (§13.1).
- [x] Before/After failure does not fail the report (§13.4).
- [x] Recommendations remain general/cosmetic (§15).
- [x] No clinical/treatment-protocol framing is introduced (§15.3).
- [x] Payment gating matches `PHASE2_API_SPEC.md` (§14.1).
- [x] Raw R2/storage references are never shown (§5, §11.2).
- [x] Phase 1 reports remain compatible (§23).
- [x] PDF remains branded (§18, §19).
- [x] No implementation/code has been created in this document.

---

*This document is a design/specification artifact only. It does not implement frontend components, generate PDF/rendering code, modify application code, or modify any database, API, architecture, scoring, or Phase 1 report document. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, and `PHASE2_API_SPEC.md`.*
