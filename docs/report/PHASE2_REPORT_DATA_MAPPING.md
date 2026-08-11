# PHASE2_REPORT_DATA_MAPPING.md
### AI Facial Analysis Platform — Phase 2 Report Data Mapping Specification

**Status:** Phase 2 report data-mapping baseline — ready to inform implementation planning. Genuine 🔴 GAP/TBD items remain (see §26) and are not resolved by this document; it is not itself an implementation-ready artifact.
**Legend:** ✅ Confirmed (from upstream documents) · 🔵 Proposed (mapping-design recommendation, not client-specified) · 🔴 GAP/TBD (open, not resolved by this document)

---

## 0. Document Purpose and Authority

This document answers one question: **for every piece of content defined in `PHASE2_REPORT_TEMPLATE.md`, and every visual/report element defined in `PHASE2_REPORT_DESIGN_SPEC.md`, what authoritative data supplies that content?**

It is the bridge layer:

```
PHASE2_DATABASE.md
PHASE2_API_SPEC.md
PHASE2_SCORING_SPEC.md
questionnaire / analysis data
        ↓
PHASE2_REPORT_DATA_MAPPING.md   (this document)
        ↓
PHASE2_REPORT_TEMPLATE.md
PHASE2_REPORT_DESIGN_SPEC.md
```

This document defines **data mapping only**. It does not define report design, report narrative structure, database schema, API schema, scoring methodology, CV algorithms, LLM prompts, implementation architecture, frontend components, or PDF implementation. It does not modify application code, database schema, API implementation, scoring implementation, frontend/report components, PDF generation, or any existing Phase 1 or Phase 2 document. It does not invent database fields, API fields, scoring fields, questionnaire fields, CV measurements, or AI-generated content fields, and it does not resolve any open product decision that upstream documents have left open.

**Authority order consulted (highest first), matching every other Phase 2 document's stated hierarchy:**

1. `PHASE2_REQUIREMENTS_ANALYSIS.md`
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md`
5. `PHASE2_ARCHITECTURE.md`
6. `PHASE2_DATABASE.md`
7. `PHASE2_API_SPEC.md`
8. `PHASE2_REPORT_DESIGN_SPEC.md` — authoritative for WHERE/HOW content is presented
9. `PHASE2_REPORT_TEMPLATE.md` — authoritative for WHAT content needs data

**Phase 1 continuity documents reviewed:** `REPORT_DATA_MAPPING.md` (direct predecessor — this document follows its terminology, table conventions, and section shape), `REPORT_TEMPLATE.md`, `REPORT_DESIGN_SPEC.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `PROJECT_OVERVIEW.md`, `CLAUDE.md`.

This document does not duplicate or contradict any of the above. Where a value, field name, or rule is already defined upstream, this document references it rather than restating or re-deriving it. Where the report needs something upstream documents do not yet provide, this document marks it 🔴 GAP/TBD rather than inventing it.

It produces exactly one artifact: `docs/report/PHASE2_REPORT_DATA_MAPPING.md`.

---

## 1. Phase 1 Continuity

Per `PHASE2_DATABASE.md` §23, a `facial_analyses` row is unambiguously either a **legacy** (Phase 1, single-photo) row or a **Phase 2** (seven-pose) row, distinguished by which of `uploaded_image_id` / `pose_capture_set_id` is populated, and surfaced at the API layer as `capture_model: "legacy" | "phase2"` (`PHASE2_API_SPEC.md` §18.1). This document's scope is governed by that discriminator:

| Category | Treatment |
|---|---|
| **A. Phase 1 mappings that remain unchanged** | Every mapping in `REPORT_DATA_MAPPING.md` continues to govern a `capture_model: "legacy"` report, verbatim, unmodified. This document does not restate those mappings. |
| **B. Phase 1 mappings that are extended** | None of Phase 1's existing field mappings are structurally altered — Phase 2 adds new sibling data (scoring, seven-pose evidence, derived/generated assets) rather than changing how any Phase 1 field is sourced. Where a Phase 1 concept (e.g., the Feature Section template, the three-tier recommendation system, the Closing Summary) is reused by Phase 2 with additional fields layered on, that is documented in §7–§14 below as a Phase 2 mapping that *reuses* the Phase 1 field's mapping for its unchanged portion. |
| **C. New Phase 2 mappings** | Everything §4 onward in this document — scoring, seven-pose evidence, derived/generated assets, Before/After — is new, with no Phase 1 precedent. |
| **D. Mappings that apply only when `capture_model = legacy`** | See §21 — a dedicated compatibility section. No Phase 2 field mapping in this document ever applies to a legacy row. |

**Activation rule (restated from `PHASE2_REPORT_TEMPLATE.md` §27.3, not redefined here):** a report is mapped entirely under one system or the other, based on `capture_model`. There is no hybrid/partial mapping — this document does not define one, consistent with `PHASE2_REPORT_TEMPLATE.md` §27.3's explicit statement that none exists.

---

## 2. Mapping Terminology

| Term | Definition |
|---|---|
| **Source** | The authoritative persisted, computed, or input data that supplies a piece of report content — a database column/JSONB path (`PHASE2_DATABASE.md`), an API response field (`PHASE2_API_SPEC.md`), a questionnaire field (`ONBOARDING_QUESTIONNAIRE_SPEC.md`), or a system/config value. |
| **Transformation** | The allowed deterministic or narrative transformation applied between Source and Destination — e.g., "none / display formatting only," "LLM narrative synthesis," "derivation via existing business logic." |
| **Destination** | The report content slot the value ultimately fills, referenced by its `PHASE2_REPORT_TEMPLATE.md` section/field name. |
| **LLM Allowed?** | Whether the report-generation LLM may read this Source and/or produce this Destination, per the boundary in `PHASE2_SCORING_SPEC.md` §18 and `PHASE2_REPORT_TEMPLATE.md` §24. |
| **Required/Optional** | Whether the Destination must always be populated for a `capture_model: "phase2"` report, or may legitimately be absent. |
| **Missing-Data Behavior** | What the report does when the Source is absent, null, or not yet computed — never fabrication, per the governing principle carried from `REPORT_TEMPLATE.md` §12: *"Missing evidence should reduce specificity, not increase speculation."* |

**Illustrative examples (conceptual only, using only field names already confirmed upstream):**

```
Source:          facial_analyses.overall_score (via GET /api/v1/reports/{id}.scoring.overall_score)
Transformation:   none — display formatting only (numeral rendering, per PHASE2_SCORING_SPEC.md §14's proposed 0–100 scale)
Destination:      Overview → Overall Score
LLM Allowed?:     Read-only, for explanation (§8.3 of PHASE2_REPORT_TEMPLATE.md) — never write/recompute
```

```
Source:           facial_analyses.feature_scores.<feature>.explanation_inputs + relevant pose evidence (visual_evidence.poses)
Transformation:    LLM narrative synthesis (bounded per PHASE2_SCORING_SPEC.md §18 "LLM MAY")
Destination:       Feature Section → Detailed Findings
LLM Allowed?:      Yes — this is the LLM's core narrative responsibility
```

No exact field name is used anywhere in this document unless it already appears in an authoritative upstream document (`PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, `PHASE2_SCORING_SPEC.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, or their Phase 1 equivalents).

## 3. Source Categories

For each category: authoritative source document, persistence source (if defined), API source (if exposed), whether the LLM may use it, whether it is user-facing directly, and whether transformation is permitted.

### 3.1 User / Account Data

| Aspect | Definition |
|---|---|
| **Authoritative source** | `users` table (unchanged, `PHASE2_DATABASE.md` §1.A) |
| **Persistence source** | `users.id`, display-name field (Phase 1, unchanged) |
| **API source** | `GET /api/v1/auth/me` (unchanged, `PHASE2_API_SPEC.md` §1.A) |
| **LLM use?** | No — never a narrative input |
| **User-facing?** | Yes — Cover page identity (§8) |
| **Transformation?** | None — display as-is |

### 3.2 Analysis Metadata

| Aspect | Definition |
|---|---|
| **Authoritative source** | `facial_analyses` — `id`, `created_at`, `status`, `is_unlocked`, `schema_version`, `capture_model` (API-derived discriminator, `PHASE2_API_SPEC.md` §18.1) |
| **Persistence source** | `PHASE2_DATABASE.md` §21.1 |
| **API source** | `GET /api/v1/reports/{id}` envelope fields (`PHASE2_API_SPEC.md` §18.1) |
| **LLM use?** | No |
| **User-facing?** | Partially — generation date yes; internal IDs, `schema_version`, `status` no (never user-facing per `PHASE2_REPORT_TEMPLATE.md` §7.3's infrastructure-detail exclusion) |
| **Transformation?** | Date formatting only |

### 3.3 Questionnaire Responses / Context

| Aspect | Definition |
|---|---|
| **Authoritative source** | `questionnaire_responses.responses` (JSONB) — unchanged Phase 1 table (`PHASE2_DATABASE.md` §1.A; the 23-question set itself is unchanged per P2-09) |
| **Persistence source** | `ONBOARDING_QUESTIONNAIRE_SPEC.md` §3 field list (`q_gender`, `q_concern_areas`, `q_concern_detail_1/2/3`, `q_skin_type`, etc.) |
| **API source** | Unchanged Phase 1 questionnaire endpoints (`PHASE2_API_SPEC.md` §1.A) |
| **LLM use?** | Yes — narrative/personalization input only, never a measurement substitute (`PHASE2_SCORING_SPEC.md` §17) |
| **User-facing?** | Never verbatim/raw — synthesized only (`PHASE2_REPORT_TEMPLATE.md` §7.3, §7.4) |
| **Transformation?** | LLM synthesis by theme, never a question-by-question dump |

### 3.4 Original Seven-Pose Images

| Aspect | Definition |
|---|---|
| **Authoritative source** | `pose_images` (new Phase 2 table, `PHASE2_DATABASE.md` §2.3) |
| **Persistence source** | `pose_images.storage_reference`, `.pose_type`, `.status` |
| **API source** | `GET /api/v1/reports/{id}` → `visual_evidence.poses.<POSE_TYPE>` = `{asset_id, url, expires_at}` (`PHASE2_API_SPEC.md` §19.1) — signed URL only, never a raw storage key |
| **LLM use?** | The report-generation LLM consumes the structured analysis/evidence inputs authorized by `PHASE2_ARCHITECTURE.md` (Context Assembly → Prompt Construction, inheriting the deterministic-CV-to-generative-LLM pipeline shape from `ARCHITECTURE.md` §6, which shows the LLM fed by measurements + questionnaire context rather than image data directly). Raw pose-image access by the LLM must not be assumed unless explicitly authorized by the architecture — this document does not independently define that boundary. |
| **User-facing?** | Yes — Multi-Pose Evidence Overview (§11) and feature-relevant subsets (§9) |
| **Transformation?** | None to the image itself; captioning only (pose label) |

### 3.5 Pose Validation Metadata

| Aspect | Definition |
|---|---|
| **Authoritative source** | `pose_images.validation_details`, `.validation_version`, `.status`, `.rejection_reason` (`PHASE2_DATABASE.md` §3.2) |
| **Persistence source** | Same |
| **API source** | Capture-flow endpoints only (`PHASE2_API_SPEC.md` §7) — **not** exposed in the report/reports endpoints; this is a capture-time concern, not a report-content concern |
| **LLM use?** | No |
| **User-facing (in the report)?** | No — validation is resolved before analysis begins (`PHASE2_REQUIREMENTS_ANALYSIS.md` §6); a completed Phase 2 report only ever reflects already-`VALID` poses. Validation detail has no report-mapping destination. |
| **Transformation?** | N/A — out of report scope |

### 3.6 Deterministic CV Measurements

| Aspect | Definition |
|---|---|
| **Authoritative source** | `facial_analyses.measurements` (extended JSONB, `PHASE2_DATABASE.md` §6.2) |
| **Persistence source** | Same — `measurements.<feature>.measurements[]` with `source_poses`, `reliability`, `fusion`, `algorithm_version` |
| **API source** | 🔴 **Not directly exposed to the client** — `PHASE2_API_SPEC.md` §15.2 confirms `measurements_used` (the raw/normalized measurement detail) is explicitly **not** returned in the API response; it exists for LLM explainability and internal debugging only |
| **LLM use?** | Yes — indirectly, via `feature_scores.<feature>.explanation_inputs`/`measurements_used`/`signals`, not the raw `measurements` JSONB directly (`PHASE2_SCORING_SPEC.md` §25, §19) |
| **User-facing?** | Never directly — always mediated through LLM narrative or the scoring layer; raw measurement values, landmark IDs, or algorithm versions must never appear in report copy (`PHASE2_REPORT_TEMPLATE.md` §17.2) |
| **Transformation?** | Feeds Feature Score Computation (scoring layer) and Detailed Findings narrative (LLM layer) — two independent consumers of the same source, per `PHASE2_SCORING_SPEC.md` §8 |

### 3.7 Structured Facial-Analysis Output (Narrative)

| Aspect | Definition |
|---|---|
| **Authoritative source** | `facial_analyses.analysis_content` (unchanged Phase 1 JSONB, extended in content depth only — `PHASE2_DATABASE.md` §13) |
| **Persistence source** | Same |
| **API source** | `GET /api/v1/reports/{id}.analysis_content` (`PHASE2_API_SPEC.md` §18.1) — absent (`null`) pre-payment |
| **LLM use?** | This **is** LLM output — the LLM's primary write surface |
| **User-facing?** | Yes — the core of every Feature Section (§9) |
| **Transformation?** | Already the transformed/final form; no further transformation before display beyond formatting |

**Authority classification for `analysis_content` path references used throughout this document:**

- `analysis_content.<feature>` (the top-level per-feature object — e.g., `analysis_content.hair`) — ✅ **CONFIRMED**: this level of nesting is explicitly shown in `PHASE2_API_SPEC.md` §18.1's response example, and `PHASE2_REPORT_TEMPLATE.md` §13.1 confirms all eleven feature keys are always present at this level.
- Any path nested deeper than the feature key (e.g., a specific sub-field for "summary," "findings," or "recommendation" content) — 🔴 **GAP/TBD**, not explicitly defined or finalized by any upstream document. `PHASE2_API_SPEC.md` §18.1's example response illustrates one possible shape (`summary`/`findings`/`recommendations`) but is not confirmed as authoritative schema. Wherever this document references such content below the feature-key level, it does so conceptually (by content role, not by an asserted JSON key) unless stated otherwise.

### 3.8 Scoring Output

| Aspect | Definition |
|---|---|
| **Authoritative source** | `facial_analyses.overall_score`, `.overall_confidence`, `.overall_score_contributing_features`, `.feature_scores`, `.scoring_version` (`PHASE2_DATABASE.md` §8–§10) |
| **Persistence source** | Same |
| **API source** | `GET /api/v1/analysis/{id}.preview.overall_score`/`.overall_confidence` (pre-payment); `GET /api/v1/reports/{id}.scoring.*` (post-payment full detail) — `PHASE2_API_SPEC.md` §13, §15.2 |
| **LLM use?** | Read-only, for explanation — never computed or altered by the LLM (`PHASE2_SCORING_SPEC.md` §18, hard rule) |
| **User-facing?** | Yes — Overview (§8) and every Feature Section's score/status field (§9) |
| **Transformation?** | Display formatting only (numeral, confidence badge); no recalculation |

### 3.9 Confidence / Scoring Status

| Aspect | Definition |
|---|---|
| **Authoritative source** | `feature_scores.<feature>.scoring_status`, `.confidence`; `facial_analyses.overall_confidence` |
| **Persistence source** | `PHASE2_DATABASE.md` §8.1, §19 |
| **API source** | `PHASE2_API_SPEC.md` §15.2, §16 |
| **LLM use?** | Read-only — confidence levels are never independently decided by the LLM (`PHASE2_SCORING_SPEC.md` §18 "LLM SHOULD NOT... independently decide confidence levels") |
| **User-facing?** | Conditionally — 🔴 whether confidence is shown to end users at all remains open (`PHASE2_SCORING_SPEC.md` §27 item 3); see §22 |
| **Transformation?** | Display as qualitative label only, never a numeric percentage (`PHASE2_REPORT_TEMPLATE.md` §9.5) |

### 3.10 Derived Evidence (Crops / Annotations)

| Aspect | Definition |
|---|---|
| **Authoritative source** | `analysis_derived_assets` (new Phase 2 table, `PHASE2_DATABASE.md` §4.3) |
| **Persistence source** | `.feature`, `.source_pose_image_id`, `.asset_type`, `.storage_reference`, `.status` |
| **API source** | `GET /api/v1/reports/{id}.visual_evidence.derived[]` = `{asset_id, feature, asset_type, source_pose, url, expires_at}` (`PHASE2_API_SPEC.md` §19.1) |
| **LLM use?** | Caption/context generation only (§18 of `PHASE2_REPORT_TEMPLATE.md`) — never a measurement input |
| **User-facing?** | Optional — P1, may be absent (§17 below) |
| **Transformation?** | None to the asset itself; optional caption text only |

### 3.11 Generated Before/After Assets

| Aspect | Definition |
|---|---|
| **Authoritative source** | `before_after_assets` (new Phase 2 table, `PHASE2_DATABASE.md` §12.1) |
| **Persistence source** | `.feature`, `.source_pose_image_id`, `.generated_storage_reference`, `.status`, `.provider`, `.provider_model_version` |
| **API source** | `GET /api/v1/reports/{id}/before-after` = `before_after.<feature>.{status, before, after, provider_model_version}` (`PHASE2_API_SPEC.md` §20.2) |
| **LLM use?** | Caption/explanatory content only (§20 of `PHASE2_REPORT_TEMPLATE.md`) — the LLM does not generate the image itself and never treats it as measurement evidence |
| **User-facing?** | Selective — only for `before_after_available_features` (§18 below) |
| **Transformation?** | None to the asset; mandatory AI-generated/simulated labelling text always accompanies it |

### 3.12 Payment / Unlock Status

| Aspect | Definition |
|---|---|
| **Authoritative source** | `payments`, `facial_analyses.is_unlocked` (unchanged Phase 1 tables/columns, `PHASE2_DATABASE.md` §14) |
| **Persistence source** | Same |
| **API source** | `is_unlocked` field on `GET /api/v1/reports/{id}` (`PHASE2_API_SPEC.md` §18.1, §22) |
| **LLM use?** | No |
| **User-facing?** | Indirectly — governs which content renders at all (§20 below); never itself displayed as a data value beyond the lock/unlock UI state |
| **Transformation?** | None — a boolean gate, not content |

### 3.13 Report / PDF Metadata

| Aspect | Definition |
|---|---|
| **Authoritative source** | `report_files` (unchanged Phase 1 table, `PHASE2_DATABASE.md` §1.B); `facial_analyses.schema_version`, new `scoring_version`/`fusion_version`/`measurement_version` |
| **Persistence source** | Same |
| **API source** | `GET /api/v1/reports/{id}/download` (unchanged, `PHASE2_API_SPEC.md` §1.A) |
| **LLM use?** | No |
| **User-facing?** | Report ID/reference: optional, de-emphasized (§8 below). `scoring_version`: 🔵 optional footer note only, never prominent (`PHASE2_REPORT_DESIGN_SPEC.md` §6.1) |
| **Transformation?** | None |

**GAP/TBD note:** no category above is invented to fill a report need that upstream documents do not support. Where the report requires something no category above supplies, it is listed in §28, not silently assigned to the nearest category.

---

## 4. Global Data-Mapping Rules

These rules govern every mapping in §7 onward and are not repeated at each individual field:

1. **Never fabricate missing data.** No field mapping in this document ever substitutes a plausible-looking value for an absent Source.
2. **`score: null` must remain `null`.** Never rendered, stored, or transformed as `0` (`PHASE2_SCORING_SPEC.md` §16; `PHASE2_API_SPEC.md` §15.2, §16; `PHASE2_DATABASE.md` §8.2).
3. **`score:null` must never map to `0`.** Restated because this is the single most safety-critical rule in the entire mapping — see §22 for the full missing-data matrix.
4. **Score and confidence remain separate.** No mapping ever merges `feature_scores.<feature>.score` and `.confidence` into one derived value (`PHASE2_SCORING_SPEC.md` §15; `PHASE2_REPORT_TEMPLATE.md` §9.1).
5. **Questionnaire data must never become a CV measurement.** No questionnaire field maps into `facial_analyses.measurements` or any measurement-derived value (`PHASE2_SCORING_SPEC.md` §7, §17).
6. **Questionnaire data must not alter deterministic scoring unless `PHASE2_SCORING_SPEC.md` explicitly permits it.** Per `PHASE2_SCORING_SPEC.md` §17, no such permission currently exists for any of the eleven features — every feature's questionnaire note there is narrative/personalization-only. This document does not introduce one.
7. **Original evidence, derived evidence, and generated visualization remain separate source categories.** §3.4, §3.10, and §3.11 are never merged into a single mapping row or a single "asset" concept, mirroring the structural separation in `PHASE2_DATABASE.md` §4.5 and `PHASE2_API_SPEC.md` §19.2.
8. **Generated Before/After assets are never measurement evidence.** No mapping routes a `before_after_assets` value into `measurements`, `feature_scores`, or any scoring input (`PHASE2_SCORING_SPEC.md` §21; `PHASE2_DATABASE.md` §12.4).
9. **LLM-generated narrative is derived content, not authoritative measurement data.** `analysis_content` is never treated as a Source for scoring, measurement, or Before/After eligibility mappings — those flow the other direction (scoring/measurement data is a Source *for* narrative, never the reverse).
10. **Payment state controls visibility, not underlying analytical truth.** `is_unlocked` never alters what a score, measurement, or finding *is* — only whether §20's mapping renders it to the current viewer.
11. **Legacy Phase 1 reports must never receive fabricated Phase 2 data.** See §21 — a legacy row's absent `pose_capture_set_id`/`feature_scores`/etc. is never backfilled with invented Phase 2-shaped content.
12. **Missing optional data should omit/degrade the corresponding report content rather than fabricate fallback values.** Directly carried from Phase 1's own governing principle (`REPORT_TEMPLATE.md` §12), restated as a Phase 2 hard rule in `PHASE2_REPORT_TEMPLATE.md` §24.3: *"If evidence is missing, say less."*

## 5. Report-Level Mapping

Covers the report-level content defined in `PHASE2_REPORT_TEMPLATE.md` §5–§10 (Cover, Disclaimer, Introduction, Overview/Summary).

| Report Element | Source | Source Type | Transformation | Destination | Req/Opt | Missing-Data Behavior | LLM Allowed? | Notes / Authority |
|---|---|---|---|---|---|---|---|---|
| Report title | Static brand config | System | None | Cover | Required | N/A — static | No | `PHASE2_REPORT_TEMPLATE.md` §5.2 |
| User-facing name | `users` display-name field | User account | None | Cover | Required | ✅ CONFIRMED (inherited unchanged from Phase 1): `REPORT_DATA_MAPPING.md` §11 defines the exact fallback for this scenario ("Metadata unavailable (e.g., no display name captured)") as "Falls back to a defined neutral value (e.g., 'Your Report') rather than an empty or malformed field," citing `REPORT_TEMPLATE.md` §3 — this document does not invent an alternative fallback | No | §3.1; `REPORT_DATA_MAPPING.md` §11 |
| Report generation date | `facial_analyses.created_at` (or `report_files` generation timestamp) | Analysis metadata | Date formatting | Cover | Required | N/A — always set once analysis completes | No | §3.2 |
| Optional report reference | 🔵 Human-readable reference code, if implemented | Report/PDF metadata | Formatting only | Cover (optional) | Optional | Omitted entirely if not implemented | No | `PHASE2_REPORT_DESIGN_SPEC.md` §5 marks this 🔵 proposed, not confirmed; `PHASE2_REPORT_TEMPLATE.md` §5.3 — never the raw internal analysis ID |
| Disclaimer | Standing legal/product copy | System/config | None — never AI-generated | Disclaimer | Required | N/A — never omitted, never shortened | No | `PHASE2_REPORT_TEMPLATE.md` §6.2; unchanged from `REPORT_TEMPLATE.md` §5.2 |
| Introduction | Synthesized statement of questionnaire + seven-pose evidence basis | Questionnaire (§3.3) + analysis metadata (seven-pose statement is static per `capture_model: "phase2"`) | LLM synthesis (by theme, never verbatim) | Introduction | Required | Falls back to a generic evidence-basis statement if questionnaire context is thin; never blank | Yes — synthesis only, per `PHASE2_REPORT_TEMPLATE.md` §7 |
| Overall score | `facial_analyses.overall_score` via `scoring.overall_score` (unlocked) or `preview.overall_score` (pre-payment) | Scoring output (§3.8) | Numeral display, 🔵 proposed 0–100 scale pending confirmation (`PHASE2_SCORING_SPEC.md` §14) | Overview | Required, where scoring exists for the analysis | Absent (not `null`-placeholder) for a legacy analysis — `PHASE2_API_SPEC.md` §13 | Read-only, for explanation | `PHASE2_REPORT_TEMPLATE.md` §8.1 |
| Overall confidence | `facial_analyses.overall_confidence` | Scoring output (§3.9) | Qualitative label display | Overview | Required, where present and where confidence display is adopted | 🔴 Whether shown to users at all remains open — see §22 item 3; omitted from narrative entirely if rejected | Read-only | `PHASE2_REPORT_TEMPLATE.md` §8.1, §9.4 |
| Overall score interpretation sentence | Fixed conceptual meaning (harmony, symmetry, proportions, feature balance — `PHASE2_SCORING_SPEC.md` §4) + `overall_score`/`overall_confidence` as context | Scoring output, as narrative input | LLM narrative synthesis | Overview | Required, where scoring exists | Omitted if no scoring exists (legacy) | Yes | `PHASE2_REPORT_TEMPLATE.md` §8.1, §8.3 — LLM must never calculate the score itself |
| Radar/harmony chart | `feature_scores` (all numerically-scorable features) | Scoring output (§3.8) | Chart Data Adapter reads `feature_scores` directly — no second calculation (`PHASE2_ARCHITECTURE.md` §14) | Overview | Required, where chart is shown | Chart element does not render for a legacy report; for Phase 2, axes for non-scorable/insufficient-evidence features are omitted or shown unavailable, never fabricated (`PHASE2_SCORING_SPEC.md` §20) | No — pure presentation consumer | §10 below |
| Radar chart accessible/textual summary | Same `feature_scores` object as the chart | Scoring output | Same source, alternate rendering (table/text) | Overview (accessibility) | Required alongside the chart, where chart is shown | Same as chart — never an independent recalculation | No | `PHASE2_SCORING_SPEC.md` §20: "the accessibility representation must not become an independent calculation" |
| Key strengths / highlights | `analysis_content` (all 11 features) + `feature_scores` as context | Narrative output (§3.7) + Scoring output (§3.8) | LLM synthesis across features | Overview | Required | Never fabricated to fill the slot — reflects only what the underlying feature content actually supports | Yes | `PHASE2_REPORT_TEMPLATE.md` §8.1 |
| Important observations | `analysis_content` | Narrative output | LLM synthesis | Overview | Required | Same as above | Yes | `PHASE2_REPORT_TEMPLATE.md` §8.1 |
| Recommended focus areas | `analysis_content` recommendations (all 11) cross-referenced to feature sections | Narrative output | LLM synthesis, cross-referenced | Overview | Required | Falls back to Strengths-led framing if zero Priority/Recommended items exist, per the Phase 1 pattern (`REPORT_DATA_MAPPING.md` §11) carried forward | Yes | `PHASE2_REPORT_TEMPLATE.md` §8.1 |
| Contributing-features reference (optional) | `facial_analyses.overall_score_contributing_features` | Scoring output | Narrative-level acknowledgment only, not a re-derivation of aggregation | Overview (optional) | Optional | Omitted where the underlying data does not clearly support a natural-language reference | Yes — acknowledgment only, never recomputation | `PHASE2_REPORT_TEMPLATE.md` §8.2; `PHASE2_API_SPEC.md` §15.2 |
| Report/PDF metadata | `report_files`, `facial_analyses.schema_version` | Report/PDF metadata (§3.13) | None | Footer | Required (mechanical) | N/A | No | Unchanged from `REPORT_TEMPLATE.md` §4; `scoring_version` optional footer addition (`PHASE2_REPORT_DESIGN_SPEC.md` §6.1) |

---

## 6. Seven-Pose Evidence Mapping

Maps exactly the seven confirmed poses (`PHASE2_REQUIREMENTS_ANALYSIS.md` §6; `pose_images.pose_type` enum, `PHASE2_DATABASE.md` §2.3): Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head. No new pose is introduced; all seven form one combined evidence set (`PHASE2_REQUIREMENTS_ANALYSIS.md` §9), never seven independent mini-reports (`PHASE2_REPORT_TEMPLATE.md` §11.4).

| Pose | Original Asset (Source) | Validation Status (capture-time only, §3.5) | Relevant Metadata | Report Evidence-Overview Usage | Feature-Section Usage |
|---|---|---|---|---|---|
| **Front Face** | `pose_images` row where `pose_type = FRONT_FACE`; API descriptor `visual_evidence.poses.FRONT_FACE` | `VALID` (guaranteed by the time a Phase 2 analysis exists, §5 of `PHASE2_DATABASE.md`) | Baseline frontal geometry; bilateral symmetry reference (`PHASE2_SCORING_SPEC.md` §7) | Contact-sheet gallery tile, given visual primacy (`PHASE2_REPORT_DESIGN_SPEC.md` §8.2) | Relevant to all eleven features (§13.3 of `PHASE2_REPORT_TEMPLATE.md`) |
| **Left Profile** | `pose_images` row, `pose_type = LEFT_PROFILE` | Same | Profile-dependent geometry (nose, jaw, chin, neck-jaw transition, ear) | Gallery tile | Nose, Jaw, Chin, Neck, Ears |
| **Right Profile** | `pose_images` row, `pose_type = RIGHT_PROFILE` | Same | Same as Left Profile, opposite side; enables bilateral profile comparison | Gallery tile | Nose, Jaw, Chin, Neck, Ears |
| **Left 45°** | `pose_images` row, `pose_type = LEFT_45` | Same | Intermediate depth cues (brow projection, cheekbone contour) | Gallery tile | Brows, Eyes, Cheeks, Jaw |
| **Right 45°** | `pose_images` row, `pose_type = RIGHT_45` | Same | Same as Left 45°, opposite side | Gallery tile | Brows, Eyes, Cheeks, Jaw |
| **Smile** | `pose_images` row, `pose_type = SMILE` | Same | Dynamic evidence (lid behavior, lip behavior under expression) | Gallery tile | Eyes, Lips |
| **Top of Head** | `pose_images` row, `pose_type = TOP_OF_HEAD` | Same | Crown/hair-coverage visibility, not available from any other pose | Gallery tile | Hair |

**Required content per the overview (`PHASE2_REPORT_TEMPLATE.md` §11.3):** a short introduction that the seven images together form the evidence base; pose labels/captions; an optional short explanation that different views contribute different observations. **Content-generation rule:** no long independent per-pose analysis — the overview contains only original-evidence captions (§11.4); any feature-specific observation belongs in the relevant Feature Section (§7 below), not here.

---

## 7. Pose-to-Feature Mapping

Reuses the single authoritative pose-to-feature traceability table, defined once in `PHASE2_REQUIREMENTS_ANALYSIS.md` §8 and restated identically (not re-derived) in `PHASE2_REPORT_TEMPLATE.md` §13.3 and `PHASE2_REPORT_DESIGN_SPEC.md` §9.2. This document does not create a new mapping — it cites the same table as its data-layer justification for which pose assets are eligible Sources for each Feature Section.

| Feature | Relevant Pose Source(s) | Primary/Supporting Distinction | Evidence Available to Narrative Generation | Evidence Available for Visual Rendering | Derived-Evidence Availability |
|---|---|---|---|---|---|
| **Hair** | Front Face + Top of Head | Not defined upstream as primary/supporting — both are simply "relevant" per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8; this document does not invent that distinction | `analysis_content.hair` + `feature_scores.hair.explanation_inputs` | `visual_evidence.poses.FRONT_FACE`, `.TOP_OF_HEAD` | `analysis_derived_assets` where `feature = hair` (optional, §17) |
| **Brows** | Front Face + Left/Right 45° (where useful) | Not defined upstream | `analysis_content.brows` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_45`, `.RIGHT_45` | Optional |
| **Eyes** | Front Face + Left/Right 45° + Smile (where useful) | Not defined upstream | `analysis_content.eyes` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_45`, `.RIGHT_45`, `.SMILE` | Optional |
| **Nose** | Front Face + Left/Right Profile + 45° views (where useful) | Not defined upstream | `analysis_content.nose` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_PROFILE`, `.RIGHT_PROFILE`, `.LEFT_45`, `.RIGHT_45` | Optional |
| **Cheeks** | Front Face + Left/Right 45° | Not defined upstream | `analysis_content.cheeks` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_45`, `.RIGHT_45` | Optional |
| **Jaw** | Front Face + Left/Right Profiles + Left/Right 45° | Not defined upstream | `analysis_content.jaw` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_PROFILE`, `.RIGHT_PROFILE`, `.LEFT_45`, `.RIGHT_45` | Optional |
| **Lips** | Front Face + Smile + Profile views (where relevant) | Not defined upstream | `analysis_content.lips` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.SMILE`, `.LEFT_PROFILE`, `.RIGHT_PROFILE` | Optional |
| **Chin** | Front Face + Left/Right Profiles | Not defined upstream | `analysis_content.chin` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_PROFILE`, `.RIGHT_PROFILE` | Optional |
| **Skin** | Multiple usable facial views | Not defined upstream | `analysis_content.skin` + explanation inputs | All available `visual_evidence.poses.*` | Optional |
| **Neck** | Front Face + Left/Right Profiles | Not defined upstream | `analysis_content.neck` + explanation inputs | `visual_evidence.poses.FRONT_FACE`, `.LEFT_PROFILE`, `.RIGHT_PROFILE` | Optional |
| **Ears** | Left Profile + Right Profile | Not defined upstream | `analysis_content.ears` + explanation inputs | `visual_evidence.poses.LEFT_PROFILE`, `.RIGHT_PROFILE` | Optional |

**If a given pose is unavailable or excluded for a specific analysis** (in practice this should not occur for a completed Phase 2 analysis, since all seven are validated before analysis begins), it is simply omitted from that feature's evidence — this never blocks the section from rendering in full (`PHASE2_REPORT_TEMPLATE.md` §13.4, §24).

## 8. Feature Section Mapping

Uses the reusable feature contract from `PHASE2_REPORT_TEMPLATE.md` §13.2 (fields A–I). For each content slot: Source, Transformation, Destination, Missing-Data Behavior, LLM Responsibility, Non-LLM Responsibility.

### 8.1 Feature Header (Field A)

- **Source:** Static feature name (one of the fixed eleven) + `q_concern_areas` (questionnaire, §3.3) for the priority badge
- **Transformation:** None (name); badge is a conditional display flag
- **LLM:** No role
- **Non-LLM:** Report-assembly logic sets the badge from questionnaire data
- **Missing-data behavior:** Badge simply absent if area wasn't flagged — never a placeholder badge (Phase 1 pattern, `REPORT_DATA_MAPPING.md` §5, carried forward unchanged)

### 8.2 Feature Score / Status (Field B)

- **Source:** `feature_scores.<feature>.scoring_status`, `.score`, `.confidence` (§3.8, §3.9)
- **Transformation:** Display formatting only (numeral + confidence badge, OR one of two non-numeric states — §9 below)
- **LLM:** May explain; must NOT calculate, recalculate, or modify (`PHASE2_SCORING_SPEC.md` §18)
- **Non-LLM:** Scoring engine is the sole writer
- **Missing-data behavior:** See §9 (Feature Score Mapping) and §22 (Null/Missing Matrix) — the *state* is always present even when the numeric value is not

### 8.3 Concise Feature Summary (Field C)

- **Source:** 🔵 CONCEPTUAL — `analysis_content` → feature-specific one-line summary content, within the `analysis_content.<feature>` object (✅ CONFIRMED as a top-level per-feature key, `PHASE2_API_SPEC.md` §18.1; `PHASE2_REPORT_TEMPLATE.md` §13.1). **Exact nested field/path:** 🔴 GAP/TBD — not explicitly defined upstream. `PHASE2_API_SPEC.md` §18.1's example response shows an illustrative `summary`/`findings`/`recommendations` shape for `analysis_content.hair`, but that example is not confirmed as the final/authoritative schema by any upstream document, and this mapping does not treat it as one.
- **Transformation:** LLM narrative synthesis
- **LLM:** Primary generator
- **Non-LLM:** None
- **Missing-data behavior:** Required field — must degrade to brief content, never to nothing (`PHASE2_REPORT_TEMPLATE.md` §14.2; Phase 1 precedent `REPORT_DATA_MAPPING.md` §5)

### 8.4 Detailed Findings (Field D)

- **Source:** `analysis_content.<feature>` narrative body, informed by `feature_scores.<feature>.explanation_inputs` and relevant `measurements` (§3.6, mediated — never raw), plus questionnaire context (§3.3) for interpretation only
- **Transformation:** LLM narrative synthesis, multi-pose-aware (§16 of `PHASE2_REPORT_TEMPLATE.md`)
- **LLM:** Primary generator
- **Non-LLM:** Supplies the explainability inputs the LLM synthesizes from; never supplies the prose itself
- **Missing-data behavior:** Narrative specificity narrows with evidence availability — never fabricated to appear comprehensive (`PHASE2_REPORT_TEMPLATE.md` §15.2, §24.3)

### 8.5 Evidence Traceability (Field E)

- **Source:** `visual_evidence.poses` for the feature-relevant subset (§7 above)
- **Transformation:** LLM references which views supported a finding in plain language (e.g., "most visible in the frontal and 45-degree views") — never raw asset IDs, storage keys, or landmark identifiers (`PHASE2_REPORT_TEMPLATE.md` §17.2)
- **LLM:** May generate the traceability sentence; must not expose internal identifiers
- **Non-LLM:** Supplies which poses are relevant (§7); inline image rendering is a `PHASE2_REPORT_DESIGN_SPEC.md` presentation decision, not a content-layer requirement
- **Missing-data behavior:** Required as traceability (the underlying evidence is never absent for a completed Phase 2 analysis); inline image display may vary per feature section without affecting completeness

### 8.6 Multi-Angle Observations (Field F)

- **Source:** Same as Detailed Findings (§8.4), specifically where cross-view evidence is materially relevant
- **Transformation:** LLM narrative synthesis — one coherent feature-level interpretation across views, never seven independent mini-analyses (`PHASE2_REPORT_TEMPLATE.md` §16.2)
- **LLM:** Primary generator
- **Non-LLM:** None
- **Missing-data behavior:** Optional — present only where materially relevant (`PHASE2_REPORT_TEMPLATE.md` §13.2 field F); omitted otherwise, not padded

### 8.7 Optional Derived-Evidence Explanation (Field G)

- **Source:** `analysis_derived_assets` for the feature (§3.10), where present
- **Transformation:** Short LLM caption/context, always traceable to its source pose (`PHASE2_REPORT_TEMPLATE.md` §12.2)
- **LLM:** May generate the caption; never describes a crop/annotation as an independent finding
- **Non-LLM:** Supplies the asset itself and its `source_pose_image_id`
- **Missing-data behavior:** Simply omitted — never "Image unavailable" / "Crop failed" placeholder text (`PHASE2_REPORT_TEMPLATE.md` §18.3, hard rule)

### 8.8 General/Cosmetic Recommendations (Field H)

- **Source:** 🔵 CONCEPTUAL — recommendation content within `analysis_content.<feature>` (✅ CONFIRMED at the feature-key level, §3.7's authority note; exact nested field/path 🔴 GAP/TBD, not finalized upstream), informed by questionnaire context (`q_procedure_openness`, `q_previous_procedures`, concern-detail fields — §3.3) and feature findings
- **Transformation:** LLM narrative synthesis, tiered (Priority/Recommended/Consider — unchanged Phase 1 three-tier system, `REPORT_TEMPLATE.md` §8.1)
- **LLM:** Primary generator
- **Non-LLM:** None
- **Missing-data behavior:** Legitimately absent for a feature with no actionable finding — never fabricated as filler merely to occupy the slot (`PHASE2_REPORT_TEMPLATE.md` §19.5, hard rule)

### 8.9 Optional Before/After Explanation (Field I)

- **Source:** `before_after_assets` for the feature (§3.11), where eligible
- **Transformation:** LLM explanatory content per §20 of `PHASE2_REPORT_TEMPLATE.md` — see §18 below (Before/After Data Mapping)
- **LLM:** May generate explanatory caption; never generates the image
- **Non-LLM:** Supplies generation status and asset URLs
- **Missing-data behavior:** Selective, only for eligible features (§18) — absent, not "not applicable," for ineligible features

**Always-required vs. conditionally-present, restated for the data layer:** Fields A–E are always populated (even if brief) for every one of the eleven sections, for every `capture_model: "phase2"` analysis. Fields F–I are conditionally present, populated only where the underlying Source genuinely supports them (`PHASE2_REPORT_TEMPLATE.md` §13.2).

---

## 9. Feature Score Mapping

Explicit mappings for feature score, feature scoring status, feature confidence, overall-score contribution, non-scorable state, and insufficient-evidence state — respecting `PHASE2_SCORING_SPEC.md` exactly.

| Concept | Source | API Path | Values | Report Treatment |
|---|---|---|---|---|
| **Feature score** | `feature_scores.<feature>.score` | `GET /reports/{id}.scoring.feature_scores.<feature>.score` | Numeric (range 🔴 pending confirmation, `PHASE2_SCORING_SPEC.md` §14) or `null` | Displayed only when `scoring_status = scorable_with_score` (illustrative enum value, `PHASE2_API_SPEC.md` §15.2 — not finalized) |
| **Feature scoring status** | `feature_scores.<feature>.scoring_status` | Same object | 🔵 CONCEPTUAL enum — the three-way *distinction* is ✅ CONFIRMED (`PHASE2_SCORING_SPEC.md` §16); the exact string values are not: `PHASE2_API_SPEC.md` §15.2 illustrates `structurally_non_scorable` \| `scorable_with_score` \| `scorable_insufficient_evidence`, while `PHASE2_DATABASE.md` §19 illustrates the same distinction with hyphenated values (`structurally-non-scorable` etc.) — 🔴 GAP/TBD, exact string format is an implementation detail neither document finalizes; this mapping treats them as the same conceptual three states, not two different taxonomies | Governs which of the three narrative states (§9.3 of `PHASE2_REPORT_TEMPLATE.md`) renders |
| **Feature confidence** | `feature_scores.<feature>.confidence` | Same object | 🔵 CONCEPTUAL — `High` \| `Medium` \| `Low` (illustrative, `PHASE2_SCORING_SPEC.md` §15 explicitly frames these as illustrative-only) or `null` | Only shown alongside an actual score — never a placeholder confidence badge for a non-scorable/insufficient-evidence feature (`PHASE2_REPORT_DESIGN_SPEC.md` §10.2) |
| **Overall-score contribution, where exposed** | `facial_analyses.overall_score_contributing_features` | `GET /reports/{id}.scoring.overall_score_contributing_features` | Array of feature keys | Optional narrative acknowledgment only (§5 above); never a re-derivation |
| **Non-scorable state** | 🔵 CONCEPTUAL — `scoring_status = structurally_non_scorable` (illustrative string value, exact format 🔴 GAP/TBD per above) | Same | N/A | A clearly labeled non-numeric state — methodology-level fact, not per-analysis (`PHASE2_REPORT_DESIGN_SPEC.md` §10.1); exact copy 🔴 open, see §28 |
| **Insufficient-evidence state** | `scoring_status = scorable_insufficient_evidence` (illustrative) | Same | N/A | A clearly labeled non-numeric state, distinct in wording from non-scorable; exact copy 🔴 open, see §28 |

**Hard rules preserved end-to-end (never overridden by this mapping):**

- **A (numeric/scorable), B (structurally non-scorable), and C (scorable but insufficient evidence) are never collapsed into each other.** `PHASE2_SCORING_SPEC.md` §16; `PHASE2_REPORT_TEMPLATE.md` §9.3.
- **B and C are never mapped to:** `0`, `"N/A"` without context, `failed`, `bad`, `poor`, or any other unapproved wording (`PHASE2_SCORING_SPEC.md` §16, restated in the task instructions). This document does not invent final user-facing copy for either state — see §28, GAP.

---

## 10. Overall Score Mapping

Complete data flow:

```
Deterministic scoring output (feature_scores, overall_score, overall_confidence, scoring_version)
        ↓  (PHASE2_DATABASE.md §8–§10)
API/report data (GET /analysis/{id}.preview — pre-payment; GET /reports/{id}.scoring — post-payment)
        ↓  (PHASE2_API_SPEC.md §13, §15.2)
Report overview (facial-harmony/symmetry/proportion/balance numeral + confidence badge)
        ↓  (§5 above)
Narrative explanation (LLM, read-only consumer)
        ↓  (PHASE2_REPORT_TEMPLATE.md §8.3)
```

**`overall_score` vs. LLM-generated overall interpretation — the distinction this mapping preserves:**

| | `overall_score` | Overall interpretation sentence |
|---|---|---|
| **Source** | `facial_analyses.overall_score`, a single deterministic numeric value | LLM narrative, using `overall_score`/`overall_confidence` as read-only context |
| **Who computes it** | Scoring engine only | LLM, but only explains — never recalculates |
| **Content** | The number itself | Plain-language synthesis of what harmony/symmetry/proportions/balance mean for this result (`PHASE2_SCORING_SPEC.md` §4) |

**The LLM must never calculate `overall_score`.** This is restated here because it is the single governing rule of this section, directly implementing `PHASE2_REPORT_TEMPLATE.md` §8.3's "most important rule."

**Contributing-feature metadata:** where `overall_score_contributing_features` exists in the authoritative API response, it is mapped per §5/§9 above as an optional narrative acknowledgment. **No weighting or aggregation logic is invented by this mapping** — `PHASE2_SCORING_SPEC.md` §13 explicitly defers the actual weighting/relevance formula to future calibration (RV-08, RV-16); this document maps only the data flow, not the arithmetic.

---

## 11. Radar Chart Mapping

Maps the radar chart **only** to authoritative numeric feature scores.

| Rule | Enforcement in this mapping |
|---|---|
| No LLM-generated numeric values | Chart Source is exclusively `feature_scores.<feature>.score` (§3.8) — the LLM has no write path to this field (`PHASE2_DATABASE.md` §16: "no schema mechanism lets `analysis_content` write to `feature_scores`") |
| No questionnaire-derived score values | Questionnaire data (§3.3) is never a chart Source, per Global Rule 5–6 (§4) |
| No null → zero conversion | A `null` `score` never renders as a zero-value chart point; the axis is omitted or shown unavailable (`PHASE2_SCORING_SPEC.md` §20) |
| No invented axes | Exactly the eleven feature keys always present in `feature_scores` (`PHASE2_API_SPEC.md` §15.2) — no twelfth axis, no sub-axis |
| No invented normalization | The chart consumes `feature_scores` values as-is; any normalization already happened in the scoring engine (`PHASE2_SCORING_SPEC.md` §11), not in the chart mapping |
| No synthetic value for structurally non-scorable features | That feature's axis contributes no numeric chart value — `scoring_status = structurally_non_scorable` |
| No synthetic value for insufficient-evidence features | Same treatment — `scoring_status = scorable_insufficient_evidence` |

**Accessible/textual summary:** maps to the exact same `feature_scores` source as the visual chart (§5 above) — "the accessibility representation must not become an independent calculation" (`PHASE2_SCORING_SPEC.md` §20).

**Whether the chart displays a fixed eleven-axis set (with unavailable axes shown) or a dynamically-sized axis set** is a report-design decision this document does not resolve (`PHASE2_ARCHITECTURE.md` §14; `PHASE2_SCORING_SPEC.md` §20) — either way, the data-mapping rule above holds: only validated numerically-scorable dimensions ever supply a numeric chart value.

## 12. Questionnaire Data Mapping

The 23-question questionnaire is unchanged (P2-09, `PHASE2_REQUIREMENTS_ANALYSIS.md` §4). This section maps how questionnaire context (§3.3) may feed Phase 2 report content, using the same field names already defined in `ONBOARDING_QUESTIONNAIRE_SPEC.md` §3 and its Report Mapping Table (§7 there) — no new questionnaire field is introduced.

| Destination | Permitted Questionnaire Source(s) | Nature of Influence |
|---|---|---|
| Introduction | Thematic synthesis of all sections | Personalization tone-setting only (§5 above) |
| Feature narrative emphasis (Detailed Findings, Multi-Angle Observations) | `q_concern_areas`, `q_concern_detail_1/2/3` for the relevant feature (per `ONBOARDING_QUESTIONNAIRE_SPEC.md` §7's Report Mapping Table) | Depth/emphasis, never measurement content (§8.4, §8.6 above) |
| Interpretation context | Feature-relevant fields (e.g., `q_skin_type`, `q_acne`, `q_aging_signs_detail` for Skin; `q_facial_hair` for Jaw/Chin) | Contextual framing only |
| Recommendation relevance | `q_procedure_openness` (recommendation *type* filter), `q_previous_procedures` (exclusion), `q_goal` (tone) | Governs which recommendations are eligible/appropriate, never which measurements exist |
| Personalization (general) | All fields, synthesized | Tone and framing throughout |
| Closing Summary, where supported | Same recommendation-relevance fields, as one signal among the authoritative `feature_scores`/`overall_score_contributing_features` data (`PHASE2_REPORT_TEMPLATE.md` §21.2) | The LLM must not invent a ranking formula not already present in the authoritative data |

**Explicitly prohibited** (Global Rules 5–6, §4 above; restated per-destination for completeness):

- Questionnaire answers must never map into CV measurements (`measurements`).
- Questionnaire answers must never map into pose validation (`pose_images.validation_details`).
- Questionnaire answers must never map into numeric feature scores (`feature_scores.<feature>.score`).
- Questionnaire answers must never map into the overall score (`overall_score`).
- Questionnaire answers must never map into radar values.
- Questionnaire answers must never map into fabricated visual observations (a questionnaire answer is never presented as if it were a photo-derived finding).

**No field-level mapping beyond what `ONBOARDING_QUESTIONNAIRE_SPEC.md` §7 already defines is introduced here.** Unless `PHASE2_SCORING_SPEC.md` explicitly permits a measurement-affecting exception (currently, none exists for any of the eleven features per its §17), this mapping does not introduce one.

---

## 13. Structured Analysis → Narrative Mapping

Defines the boundary between authoritative structured analysis (Sources) and LLM narrative generation (Destinations), for each narrative content slot.

| Content Slot | Inputs Allowed | Outputs Produced | Inputs Prohibited | Hallucination Constraints |
|---|---|---|---|---|
| **Concise feature summary** (§8.3) | `analysis_content.<feature>` context, `feature_scores.<feature>` (read-only) | One-line synthesis | Raw measurement values, internal IDs | Must not repeat detailed findings verbatim; must not exaggerate (`PHASE2_REPORT_TEMPLATE.md` §14.2) |
| **Detailed findings** (§8.4) | `explanation_inputs`, `measurements_used`, `poses_used` (§3.6/§3.8, mediated), questionnaire context (§12) | Deeper narrative | Fabricated measurements, invented asymmetry/proportions | `PHASE2_REPORT_TEMPLATE.md` §24.2 — the narrative layer must not invent measurements, scores, confidence, asymmetry, proportions, or pose observations |
| **Multi-angle observations** (§8.6) | Same as Detailed Findings, cross-view | Synthesized cross-view interpretation | Independent per-pose "mini-report" narration | Disagreement across views is surfaced, never silently resolved (`PHASE2_REPORT_TEMPLATE.md` §16.2) |
| **Overall interpretation** (§5, §10) | `overall_score`, `overall_confidence` (read-only) | Plain-language synthesis sentence | Any recalculated or alternative scoring dimension | Must not derive a "beauty score" or any dimension not returned by the scoring layer (`PHASE2_REPORT_TEMPLATE.md` §8.3) |
| **Closing synthesis** (§20 below) | `feature_scores`, `overall_score_contributing_features`, prior report content already generated | Cross-referencing summary, four fixed categories | New findings not already shown earlier in the report | Every item in Next Steps must trace back to a recommendation already shown (`PHASE2_REPORT_TEMPLATE.md` §21.3; `REPORT_TEMPLATE.md` §5.17) |

**The LLM may synthesize/explain. The LLM may NOT** (restated verbatim from `PHASE2_SCORING_SPEC.md` §18 and `PHASE2_REPORT_TEMPLATE.md` §24.2, as the governing constraint on every row above): invent measurements, invent pose observations, invent asymmetry, invent scores, invent confidence, invent questionnaire answers, invent evidence, or invent recommendation eligibility.

---

## 14. Evidence Traceability Mapping

Maps how a narrative finding is linked conceptually to supporting pose evidence.

| Aspect | Mapping |
|---|---|
| **User-facing traceability language** | Conceptually: *"most visible in the frontal and 45-degree views"* or *"most apparent when comparing the left and right profile views"* — plain, non-technical phrasing (`PHASE2_REPORT_TEMPLATE.md` §17.1) |
| **Source of the pose list referenced** | §7 above (Pose-to-Feature Mapping) — the LLM references only poses that are actually relevant per that table, for poses that were actually available |
| **Explicit exclusions — never exposed in user-facing prose** | Storage keys / R2 references (`pose_images.storage_reference`, `analysis_derived_assets.storage_reference`); database identifiers (`asset_id` is an opaque descriptor for API/UI use, not narrative content); raw landmark IDs; internal signal names (`signals`, `measurements_used`, `explanation_inputs` — `PHASE2_API_SPEC.md` §15.2 confirms these are not even returned to the client); model-confidence internals (numeric thresholds); raw CV debugging output (`PHASE2_REPORT_TEMPLATE.md` §17.2) |
| **Evidence-reference mechanism, if the upstream data model contains explicit fields for it** | 🔴 **GAP/TBD** — no upstream document (`PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`) defines a structured "this sentence maps to this specific asset_id" field. The narrative-to-evidence link that exists today is at the *feature* level (which poses are relevant to this feature, §7) and the *explainability* level (`explanation_inputs`, internal to the LLM prompt, not client-exposed), not a sentence-level citation mechanism. See §28. |

**If the upstream data model does not define an explicit evidence-reference field** (confirmed above — it does not), the traceability mechanism is marked GAP/TBD rather than invented, per the task's explicit instruction.

---

## 15. Derived Evidence Mapping

Maps crop, annotation, source original pose, feature association, and optional caption/explanation.

| Field | Source | Mapping |
|---|---|---|
| **Crop** | `analysis_derived_assets` where `asset_type = crop` (🔵 CONCEPTUAL — illustrative enum value, `PHASE2_DATABASE.md` §19 marks `asset_type` values as 🔵 PROPOSED, not confirmed) | API descriptor via `visual_evidence.derived[]` (`PHASE2_API_SPEC.md` §19.1) |
| **Annotation** | `analysis_derived_assets` where `asset_type = annotation` | Same array, same descriptor shape |
| **Source original pose** | `analysis_derived_assets.source_pose_image_id` → `pose_images` | API field `source_pose` in the `derived[]` descriptor |
| **Feature association** | `analysis_derived_assets.feature` | API field `feature` in the `derived[]` descriptor |
| **Optional caption/explanation** | LLM-generated, per §8.7 above | Always traceable to its source pose in the caption text; never presented as a standalone, unsourced image (`PHASE2_REPORT_TEMPLATE.md` §12.2) |

**Preserved distinctions (never merged):** derived evidence ≠ original evidence ≠ generated evidence — three structurally separate Sources (§3.4, §3.10, §3.11), never a shared "asset" mapping row (`PHASE2_DATABASE.md` §4.5; `PHASE2_API_SPEC.md` §19.2).

**If derived evidence is absent:** the corresponding content is omitted — never "crop unavailable" or "annotation failed" text, unless a genuine user-facing failure exists (which is distinct from the ordinary, expected case of a P1 enhancement simply not being present, `PHASE2_API_SPEC.md` §19.1; `PHASE2_REPORT_TEMPLATE.md` §18.3, hard rule).

---

## 16. Before/After Data Mapping

Maps the complete Before/After content lifecycle.

| Aspect | Source | Mapping |
|---|---|---|
| **Eligible feature list** | `before_after_available_features` (lightweight array, `PHASE2_API_SPEC.md` §18.1) pre-detail; full detail via `GET /reports/{id}/before-after` | Governs which of the eleven Feature Sections render a Before/After block at all (§18.1 of `PHASE2_REPORT_TEMPLATE.md`: not one of the fixed eleven guaranteed keys — a deliberate asymmetry with `feature_scores`) |
| **Generation status** | `before_after_assets.status` via API `before_after.<feature>.status` | 🔵 CONCEPTUAL enum — `pending` \| `generating` \| `generated` \| `failed` (illustrative, `PHASE2_DATABASE.md` §12.1 marks these 🔵 PROPOSED) — locked pre-payment to `available`/`is_locked` only, no detailed status (`PHASE2_API_SPEC.md` §20.2) |
| **Original/Before asset** | `before_after_assets.source_pose_image_id` → the same `pose_images` original already used elsewhere in the section (§8.9) — reused, not a new asset | API `before_after.<feature>.before` |
| **Generated/After asset** | `before_after_assets.generated_storage_reference` | API `before_after.<feature>.after`, always carrying `label: "AI-generated / simulated"` (or equivalent, exact copy 🔴 open per §28) |
| **Recommendation being illustrated** | The `analysis_content.<feature>` recommendation that made this feature Before/After-eligible in the first place (LLM/recommendation-pipeline determination, `PHASE2_ARCHITECTURE.md` §15) | Explained in narrative form (§8.9), never as a separate authoritative field this document defines |
| **Failure state** | `before_after_assets.status = failed`, `.failure_reason` | API `before_after.<feature>.failure_message` — scoped to the visualization only, never "Analysis failed" (`PHASE2_API_SPEC.md` §21) |
| **Disclosure/caption content** | LLM-generated, per §8.9/§20 of `PHASE2_REPORT_TEMPLATE.md` | Identifies the After image as AI-generated/simulated/illustrative; states it is not a guaranteed real-world outcome; never medical/surgical framing (`PHASE2_REPORT_TEMPLATE.md` §20.4) |

**Support required for all four states** (`PHASE2_REPORT_TEMPLATE.md` §20.2): not eligible → no block at all; pending/generating → lightweight in-progress note, rest of section unaffected; generated → full content per above; failed → isolated note only.

**Hard rules preserved:**

- Before uses original evidence only; After uses generated simulation only — never swapped or merged (§3.4 vs. §3.11).
- Generated asset is never treated as analytical evidence — no mapping in §9, §10, or §11 above ever reads from `before_after_assets`.
- Failure affects only the optional Before/After block for that one feature — never propagates to `facial_analyses.status`, the feature's score, or the feature's written analysis (`PHASE2_DATABASE.md` §12.3; `PHASE2_API_SPEC.md` §21).
- No generated image may replace an original image in the evidence model (§3.4 vs. §3.11, structurally distinct Sources).

## 17. Recommendation Data Mapping

Maps recommendation inputs, limited to those supported upstream.

| Input | Source | Permitted? |
|---|---|---|
| Structured feature findings | `analysis_content.<feature>` | ✅ Yes — primary input |
| Questionnaire context | `q_procedure_openness`, `q_previous_procedures`, `q_goal`, feature-specific concern-detail fields (§12 above) | ✅ Yes — relevance/type filtering and personalization |
| Existing Phase 1 recommendation-tier logic | Three-tier system (Priority/Recommended/Consider), unchanged (`REPORT_TEMPLATE.md` §8.1) | ✅ Yes — no new tier is introduced (`PHASE2_REPORT_TEMPLATE.md` §19.1) |
| Recommendation eligibility data, if defined | Whatever `before_after_available_features` implies about eligibility (§16 above) | ✅ Yes, where relevant to the Before/After explanation only — not a general recommendation-confidence input |
| Scoring confidence as recommendation confidence | `feature_scores.<feature>.confidence` | ❌ **Not permitted** — `PHASE2_REPORT_TEMPLATE.md` explicitly distinguishes these; scoring confidence must not be assumed to equal recommendation confidence |
| A derived "recommendation confidence" concept | N/A | ❌ **Not permitted** unless an authoritative upstream document defines one — none currently does (`PHASE2_REPORT_TEMPLATE.md`, recommendation-confidence section) |

**If no evidence-supported recommendation exists** for a feature, none is fabricated (§8.8 above, hard rule). **No new recommendation tier is introduced** — Priority, Recommended, and Consider remain the only three, mapped identically to their Phase 1 definitions (`REPORT_DATA_MAPPING.md` §8.1).

---

## 18. Payment / Visibility Mapping

```
payment/unlock state (facial_analyses.is_unlocked, §3.12)
        ↓
report content visibility
```

Payment is never treated as an analysis-data Source (Global Rule 10, §4) — it controls visibility only.

| Content | Pre-payment | Post-payment | Source |
|---|---|---|---|
| Overall score | ✅ Visible | ✅ Visible | `preview.overall_score` / `scoring.overall_score` (`PHASE2_API_SPEC.md` §13, §22.1) |
| Overall confidence | ✅ Visible (alongside overall score) | ✅ Visible | Same |
| Feature scores | 🔒 Locked (absent, not a partial/`null`-placeholder response) | ✅ Full | `scoring.feature_scores` (`PHASE2_API_SPEC.md` §15.2, §22.1) |
| Feature narratives (`analysis_content`) | 🔒 Locked (`null`) | ✅ Full | `PHASE2_API_SPEC.md` §22.1 — unchanged Phase 1 rule |
| Radar chart | 🔒 Locked/blurred preview only | ✅ Full | Same `feature_scores` object (§11 above) |
| Original evidence (poses) | 🔴 **Not explicitly addressed upstream** — this document follows the same conservative default already adopted by `PHASE2_API_SPEC.md` §22.1/§40 and `PHASE2_REPORT_DESIGN_SPEC.md` §14.1: treated as locked/unavailable pre-payment, pending product confirmation. This mapping does not resolve it more permissively. | ✅ Full | `visual_evidence.poses` |
| Derived evidence | Same conservative posture as original evidence | ✅ Full | `visual_evidence.derived` |
| Recommendations | 🔒 Locked (part of `analysis_content`) | ✅ Full | Same as feature narratives |
| Before/After | 🔒 `available` + `is_locked: true` only — no images, no detailed status | ✅ Full generation status + images | `PHASE2_API_SPEC.md` §20.2 |
| PDF download | 🔒 `403` | ✅ Available | `PHASE2_API_SPEC.md` §23 — unchanged Phase 1 rule |

**This document does not resolve the one open row (original/derived visual-evidence pre-payment visibility) — it inherits the existing conservative posture rather than deciding it independently, per the explicit instruction not to resolve open product decisions.** See §28.

---

## 19. Legacy Phase 1 Mapping

Dedicated compatibility section, per §1 above.

### 19.1 When `capture_model = legacy`

Use the existing, unmodified Phase 1 `REPORT_DATA_MAPPING.md` in full. This document's mappings (§5–§18 above) **do not apply**.

**Explicitly never fabricated for a legacy row:**

- Seven pose records — a legacy row has exactly one `uploaded_images` reference (`PHASE2_DATABASE.md` §21.1), never a synthetic `pose_capture_set_id`.
- Phase 2 feature scores — `feature_scores` is `NULL` for a legacy row; the API omits `scoring` entirely rather than returning `null`-shaped placeholders (`PHASE2_API_SPEC.md` §13: "not `null` placeholders").
- Scoring statuses — no `scoring_status` value is invented for a feature that was never scored.
- Radar data — the chart element does not render at all (`PHASE2_REPORT_TEMPLATE.md` §23.2), rather than rendering with all-unavailable axes.
- Multi-angle observations — a legacy row has one photo; no multi-view narrative is fabricated.
- Phase 2 derived evidence — `analysis_derived_assets` rows do not exist for a legacy analysis (no `facial_analysis_id` FK target predates Phase 2 for that row).
- Before/After data — `before_after_assets` rows do not exist for a legacy analysis.

### 19.2 When `capture_model = phase2`

Use this document (`PHASE2_REPORT_DATA_MAPPING.md`) in full.

### 19.3 No Hybrid Mapping

There is no partial/hybrid content state. A report is mapped entirely per one system or the other, based on the single `capture_model` discriminator (`PHASE2_API_SPEC.md` §18.1; `PHASE2_REPORT_TEMPLATE.md` §27.3; `PHASE2_REPORT_DESIGN_SPEC.md` §23.3) — no upstream document defines a hybrid legacy/Phase 2 mapping, and this document does not invent one.

---

## 20. Null / Missing / Optional Data Behavior

| Data Condition | Meaning | Report Behavior | LLM Behavior | Must NOT Happen |
|---|---|---|---|---|
| `score = null` | `scoring_status` is not `scorable_with_score` (either non-scorable or insufficient evidence) | Non-numeric state rendered (§9 above) | May explain the state exists; must not invent a number | Rendering `0`, an empty progress bar collapsing to zero, or any numeric stand-in (`PHASE2_REPORT_DESIGN_SPEC.md` §10.2) |
| `confidence` absent | No score exists for this feature | No confidence badge shown | N/A | Displaying a placeholder confidence badge (`PHASE2_REPORT_DESIGN_SPEC.md` §10.2) |
| Structurally non-scorable | No validated methodology exists for this feature at all — methodology-level, not per-analysis | Feature section renders in full (qualitative content); score slot shows the non-numeric state | Must not imply "this feature failed to score" | Implying any numeric evaluation of any kind (`PHASE2_REPORT_TEMPLATE.md` §9.3) |
| Insufficient evidence | Methodology exists, but this analysis's evidence wasn't sufficient this time | Feature section renders in full; score slot shows the distinct non-numeric state | Must not imply the user did anything wrong | Conflating with the structural-non-scorable state (`PHASE2_REPORT_TEMPLATE.md` §9.3) |
| Derived evidence absent | Optional P1 enhancement simply not present for this feature/analysis | Feature section renders in full without derived-evidence content | Omits derived-evidence narrative entirely | "Crop unavailable" / "Annotation missing" text (`PHASE2_REPORT_TEMPLATE.md` §18.3) |
| Before/After not eligible | No meaningful cosmetic recommendation for this feature | No Before/After block at all | N/A | A "not applicable" placeholder (`PHASE2_API_SPEC.md` §20.2) |
| Before/After pending | Generation in progress | Lightweight in-progress note; rest of section unaffected | May state generation is in progress | Blocking or degrading the rest of the section |
| Before/After failed | Generation attempt failed | Isolated failure note, scoped to the visualization only | Must not say "Analysis failed" | Implying the base analysis/report is compromised (`PHASE2_API_SPEC.md` §21) |
| Optional questionnaire context absent | Branch-skipped or optional field not answered | Narrative proceeds with generic (not miscalibrated) framing | Must not fabricate an answer | Treating a designed skip as missing/error data (Phase 1 principle, `REPORT_DATA_MAPPING.md` §11, carried forward) |
| Optional report reference absent | Feature not implemented / not populated for this report | Cover simply omits the reference line | N/A | Fabricating a reference code |

**Governing principle (restated, carried unchanged from Phase 1):** *"Missing evidence should reduce specificity, not increase speculation."* (`REPORT_TEMPLATE.md` §12; `PHASE2_REPORT_TEMPLATE.md` §24.3.)

## 21. LLM Input Allowlist

Data the report-generation LLM is permitted to consume, based only on authoritative upstream documents.

| Category | Allowed? | Basis |
|---|---|---|
| Structured facial findings (`analysis_content`, prior LLM output as context for later sections) | ✅ Yes | `PHASE2_SCORING_SPEC.md` §18 "LLM MAY" |
| Relevant measurements — mediated via `feature_scores.<feature>.explanation_inputs`/`measurements_used`/`signals` | ✅ Yes | `PHASE2_SCORING_SPEC.md` §19, §25 |
| Raw `measurements` JSONB directly | 🔴 **Not confirmed as a direct LLM input** — upstream documents describe the LLM consuming `explanation_inputs` (a structured, purpose-built explainability record), not the raw `measurements` JSONB itself. This document does not assume equivalence. See §28. |
| Pose/evidence references (which poses are relevant per feature, §7) | ✅ Yes — for traceability-sentence generation (§14 above) |
| Questionnaire context | ✅ Yes — narrative/personalization only (§12 above) |
| Authoritative score/status/confidence | ✅ Yes — read-only (§9 above) |
| Recommendation context (prior findings, questionnaire relevance signals) | ✅ Yes |
| Raw internal/debugging data (storage keys, asset IDs, internal signal names) | ❌ **No** — explicitly not client/LLM-appropriate content per `PHASE2_API_SPEC.md` §15.2 (these fields are not even returned to the client) and `PHASE2_REPORT_TEMPLATE.md` §17.2 |
| `before_after_assets` generated image content, as a measurement input | ❌ **No** — `PHASE2_SCORING_SPEC.md` §21, structural independence |
| Other analyses' data (cross-user or cross-analysis) | ❌ **No** — no upstream document describes any cross-analysis LLM input; not assumed |

This allowlist is based only on the categories §3 defines as having an "LLM use?" of "Yes" or a qualified yes — no category is promoted to LLM-allowed status beyond what §3 already establishes.

---

## 22. LLM Output Responsibilities

Which report fields the LLM may produce, where authoritative.

| Output | LLM Responsibility? | Authority |
|---|---|---|
| Introduction synthesis | ✅ Yes | §5 above; `PHASE2_REPORT_TEMPLATE.md` §7 |
| Overall score explanation | ✅ Yes (explanation only, never the score itself) | §10 above; `PHASE2_REPORT_TEMPLATE.md` §8.3 |
| Feature summary | ✅ Yes | §8.3 above |
| Detailed findings | ✅ Yes | §8.4 above |
| Multi-angle explanation | ✅ Yes, where relevant | §8.6 above |
| Recommendation wording | ✅ Yes | §8.8, §17 above |
| Closing summary | ✅ Yes | §13 above; `PHASE2_REPORT_TEMPLATE.md` §21 |
| Derived-evidence captions | ✅ Yes | §8.7, §15 above |
| Before/After explanatory text | ✅ Yes (never the image) | §8.9, §16 above |
| Any authoritative numeric value it computed itself | ❌ **Never** | Global Rules 2–4 (§4); `PHASE2_SCORING_SPEC.md` §18 |

**If the LLM mentions a score, it must use the supplied authoritative score** — never a value it derived independently. This is restated here because it is the single rule every "Yes" row above is conditioned on.

---

## 23. Non-LLM Data Responsibilities

Data that must come directly from deterministic or persisted sources, never the LLM.

| Field | Source (deterministic/persisted) |
|---|---|
| Analysis/report ID | `facial_analyses.id` (§3.2) |
| User identity | `users` (§3.1) |
| Generation date | `facial_analyses.created_at` / `report_files` timestamp (§3.2, §3.13) |
| Pose assets | `pose_images` (§3.4) |
| Validation status (capture-time only, not report-facing) | `pose_images.validation_details`/`.status` (§3.5) |
| Measurements | `facial_analyses.measurements` (§3.6) |
| Scores | `facial_analyses.overall_score`, `feature_scores.<feature>.score` (§3.8) |
| Confidence | `facial_analyses.overall_confidence`, `feature_scores.<feature>.confidence` (§3.9) |
| Scoring status | `feature_scores.<feature>.scoring_status` (§3.9) |
| Payment status | `payments`, `facial_analyses.is_unlocked` (§3.12) |
| Generated asset URLs/references | `before_after_assets`, `analysis_derived_assets`, `pose_images` — always via signed-URL descriptor, never a raw storage key (§3.4, §3.10, §3.11; `PHASE2_API_SPEC.md` §19.2) |
| Report/PDF metadata | `report_files`, `schema_version`, `scoring_version` (§3.13) |

**The LLM may explain these values. The LLM does not own them.** No field in this table has any write path from `analysis_content` or any other LLM-generated content, per `PHASE2_DATABASE.md` §16's structural confirmation that no such write path exists.

---

## 24. Data Lineage

```
Authenticated User
       │
       ├── Questionnaire (§3.3 — unchanged 23 questions)
       │
       └── Seven Validated Poses (§3.4 — pose_images, frozen at analysis start)
                    │
                    ▼
          Deterministic CV Analysis (§3.6 — facial_analyses.measurements)
                    │
                    ▼
          Structured Analysis Data (facial_analyses row)
                    │
             ┌──────┴──────┐
             ▼             ▼
       Scoring Layer   Narrative Layer
    (feature_scores,   (analysis_content,
     overall_score —    LLM-generated,
     §3.8, §9–§11)       §3.7, §13, §21–§22)
             │             │
             └──────┬──────┘
                    ▼
             Report Data Model
             (this document's
              mapping output)
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
      Web Report          PDF Report
      (report_files)

Before/After Assets (§3.11, §16) — a SEPARATE generated-asset branch, connected to
eligible recommendations (via source_pose_image_id + feature), NOT feeding back into
CV/scoring evidence (PHASE2_SCORING_SPEC.md §21; PHASE2_DATABASE.md §12.4).

Derived Evidence (§3.10, §15) — a separate, optional branch computed from original
pose evidence, feeding only report presentation, never scoring.
```

This lineage diagram uses only terminology already defined in `PHASE2_ARCHITECTURE.md` §10.4's own scoring-pipeline restatement and `PHASE2_DATABASE.md`'s table names — no new component is invented.

## 25. Complete Report Data Mapping Matrix

Consolidated matrix covering the entire report. This is the primary reference table for implementation; it does not introduce any Source, Destination, or rule not already established in §5–§20 above — it only re-tabulates them together.

| Report Section | Content Element | Authoritative Source | Exact Field/Path (if confirmed) | Transformation | LLM Role | Req/Opt | Missing Behavior | Visibility | Authority |
|---|---|---|---|---|---|---|---|---|---|
| Cover | Title, user name, date | Users / analysis metadata | `users`, `facial_analyses.created_at` | Formatting | No | Required | Neutral fallback for name | Always | §5 |
| Cover | Report reference | Report metadata | 🔴 not fixed | None | No | Optional | Omitted | Always | §5 |
| Disclaimer | Standing legal copy | System/config | N/A | None | No | Required | N/A | Always | §5 |
| Introduction | Evidence-basis statement | Questionnaire + capture model | N/A | LLM synthesis | Yes | Required | Generic fallback | Always | §5 |
| Overview | Overall score | Scoring output | `scoring.overall_score` / `preview.overall_score` | Formatting | Read-only | Required (Phase 2) | Absent for legacy | Pre- and post-payment | §5, §10 |
| Overview | Overall confidence | Scoring output | `overall_confidence` | Label display | Read-only | Conditional | 🔴 open, §28 item 3 | Pre- and post-payment | §5, §22 item 3 |
| Overview | Score interpretation | Scoring output (context) | N/A | LLM synthesis | Yes | Required (Phase 2) | Omitted if no scoring | Pre- and post-payment | §5, §10 |
| Overview | Radar chart | Scoring output | `feature_scores` | Chart adapter, no recalculation | No | Required, where shown | Locked pre-payment; absent for legacy | Post-payment full; pre-payment locked | §5, §11, §18 |
| Overview | Key strengths / observations / focus areas | Narrative + scoring context | `analysis_content` | LLM synthesis | Yes | Required | Strengths-led fallback | Post-payment | §5 |
| Multi-Pose Evidence Overview | 7 pose gallery | Original pose images | `visual_evidence.poses` | Captioning | Limited (captions only) | Required (Phase 2) | N/A — always populated | 🔴 pre-payment open, §18 | §6 |
| Feature Section (×11) | Header + badge | Static + questionnaire | `q_concern_areas` | None | No | Required | Badge absent | Post-payment | §8.1 |
| Feature Section (×11) | Score/status | Scoring output | `feature_scores.<feature>` | Formatting / 3-state | Read-only | Required (state) | 3-state matrix, §20 | Post-payment (feature-level) | §8.2, §9 |
| Feature Section (×11) | Summary | Narrative output | `analysis_content.<feature>` | LLM synthesis | Yes | Required | Brief fallback | Post-payment | §8.3 |
| Feature Section (×11) | Detailed findings | Narrative + measurements (mediated) | `analysis_content`, `explanation_inputs` | LLM synthesis | Yes | Required | Reduced specificity | Post-payment | §8.4, §13 |
| Feature Section (×11) | Evidence traceability | Pose evidence | `visual_evidence.poses` (relevant subset) | LLM plain-language reference | Yes (sentence only) | Required (traceability) | N/A | Post-payment | §8.5, §14 |
| Feature Section (×11) | Multi-angle observations | Narrative | `analysis_content` | LLM synthesis | Yes | Optional | Omitted | Post-payment | §8.6 |
| Feature Section (×11) | Derived-evidence caption | Derived assets | `visual_evidence.derived` | LLM caption | Yes (caption only) | Optional | Omitted, no placeholder | Post-payment | §8.7, §15 |
| Feature Section (×11) | Recommendations | Narrative + questionnaire | `analysis_content` | LLM synthesis, tiered | Yes | Optional | Omitted, never fabricated | Post-payment | §8.8, §17 |
| Feature Section (×11) | Before/After | Generated assets | `before_after.<feature>` | LLM caption; asset itself non-LLM | Yes (caption only) | Optional, selective | 4-state matrix, §16 | Locked signal pre-payment; full post-payment | §8.9, §16 |
| Closing Summary | Key Takeaways / Strengths / Areas for Improvement / Next Steps | Narrative + scoring (signal only) | `analysis_content`, `feature_scores` | LLM synthesis | Yes | Required | N/A | Post-payment | §13 |
| Footer | Report/schema/scoring version | Report metadata | `report_files`, `schema_version`, `scoring_version` | None | No | Required (mechanical) | N/A | Always | §5 |

Every content element listed in `PHASE2_REPORT_TEMPLATE.md` §4's content architecture (Cover, Disclaimer, Introduction, Overview, Multi-Pose Evidence Overview, Eleven Feature Sections, Closing Summary, Report metadata) has a row above.

---

## 26. Data Gaps / Open Mappings

Anything the report requires but current upstream documents do not clearly provide.

| Gap | Why Report Needs It | Current Closest Source | Blocking? | Document That Should Resolve It | Status |
|---|---|---|---|---|---|
| Exact sentence-level evidence-reference mechanism (beyond feature-level pose relevance) | To let a specific finding cite a specific asset, if ever required beyond plain-language pose references | Feature-level pose-to-feature table (§7); `explanation_inputs` (internal, not client-exposed) | No — plain-language traceability (§14) already satisfies the confirmed requirement | `PHASE2_API_SPEC.md` (future), if a sentence-level citation feature is ever confirmed | 🔴 Gap/TBD |
| Final score scale (0–100 vs. other) | Determines how the Overview/Feature Score numerals are formatted | 🔵 0–100 recommended, not confirmed (`PHASE2_SCORING_SPEC.md` §14) | No — mapping is scale-agnostic; only display formatting depends on it | `PHASE2_SCORING_SPEC.md` (future confirmation) | 🔵 Design consideration |
| Final confidence display behavior (shown to users at all?) | Determines whether §5/§9's confidence mappings render anything | 🔴 Open (`PHASE2_SCORING_SPEC.md` §27 item 3) | No — this mapping's confidence rows are written conditionally already | `PHASE2_SCORING_SPEC.md` / product decision | 🔴 Gap/TBD |
| Exact non-scorable state copy | User-facing text for the structurally-non-scorable state | 🔴 Open (`PHASE2_SCORING_SPEC.md` §27 item 4; `PHASE2_REPORT_DESIGN_SPEC.md` §10.1) | No — the *state* is mapped; only final copy is open | `PHASE2_REPORT_TEMPLATE.md` (future copy finalization) | 🔴 Gap/TBD |
| Exact insufficient-evidence state copy | User-facing text for the insufficient-evidence state | Same as above | No | Same | 🔴 Gap/TBD |
| Exact evidence-category labels ("Original Photo" / "Analysis Crop" / "AI-Generated Simulation") | Caption/label text distinguishing the three evidence categories | 🔵 Proposed at design layer, not finalized (`PHASE2_REPORT_DESIGN_SPEC.md` §11.1; `PHASE2_REPORT_TEMPLATE.md` §12.3) | No — the *distinction* is mapped and enforced; only final copy is open | `PHASE2_REPORT_TEMPLATE.md` (future copy finalization) | 🔴 Gap/TBD |
| Pre-payment visual-evidence visibility (original poses, derived crops) | Determines §18's one open row | 🔴 Not resolved upstream — conservative default followed (`PHASE2_API_SPEC.md` §40; `PHASE2_REPORT_DESIGN_SPEC.md` §14.1) | No — this mapping already follows the conservative default without resolving it further | Product decision, then `PHASE2_API_SPEC.md`/`PHASE2_REPORT_DESIGN_SPEC.md` update | 🔴 Gap/TBD |
| Before/After disclosure copy (exact wording) | Exact caption text for the After image's mandatory labelling | Content *rules* defined (`PHASE2_REPORT_TEMPLATE.md` §20.3); exact copy not finalized | No — the mapping specifies the required content, not the final string | `PHASE2_REPORT_TEMPLATE.md` (future copy finalization) | 🔴 Gap/TBD |
| Human-readable report reference availability | Whether Cover's optional reference field is ever populated | 🔵 Proposed, not confirmed (`PHASE2_REPORT_DESIGN_SPEC.md` §5) | No — mapped as optional; simply omitted if not implemented | `PHASE2_REPORT_DESIGN_SPEC.md` (future confirmation) | 🔵 Design consideration |
| Whether raw `measurements` JSONB (vs. only `explanation_inputs`) is a confirmed direct LLM input | Affects §21's allowlist precision | Not explicitly confirmed either way upstream | No — this mapping conservatively assumes only `explanation_inputs`/`measurements_used`/`signals` are LLM inputs, per `PHASE2_SCORING_SPEC.md` §19/§25's explicit framing of those as "the structured explainability record" | `PHASE2_ARCHITECTURE.md` / prompt-design work (future) | 🔴 Gap/TBD |
| Overall-score contribution weighting/relevance formula | Would let §10's "contributing features" narrative be more specific | Explicitly deferred (`PHASE2_SCORING_SPEC.md` §13, RV-08/RV-16) | No — this mapping already treats it as acknowledgment-only, not requiring the formula | `PHASE2_SCORING_SPEC.md` (future calibration) | 🔴 Gap/TBD (inherited, not created here) |

**No gap above is fixed by inventing a field.** Each is either already-flagged upstream (inherited) or a narrower mapping-layer consequence of an upstream flag, restated here so implementation has a single place to check for undefined origins.

---

## 27. Traceability to Report Template

For every required content slot in `PHASE2_REPORT_TEMPLATE.md` §4's architecture, this document provides either a valid Source mapping or an explicit GAP/TBD:

| `PHASE2_REPORT_TEMPLATE.md` Content Slot | Mapped in This Document | Status |
|---|---|---|
| Cover (§5) | §5 | ✅ Sourced |
| Disclaimer (§6) | §5 | ✅ Sourced (static) |
| Introduction (§7) | §5 | ✅ Sourced |
| Overview / Summary of Findings (§8–§10) | §5, §9, §10, §11 | ✅ Sourced |
| Multi-Pose Evidence Overview (§11) | §6 | ✅ Sourced |
| Original/Derived/Generated labelling (§12) | §15, §16 | ✅ Sourced (labels themselves 🔴 §26) |
| Eleven Feature Sections (§13–§20) | §7, §8, §9, §13–§17 | ✅ Sourced (non-scorable/insufficient-evidence copy 🔴 §26) |
| Closing Summary (§21) | §13, §25 | ✅ Sourced |
| Questionnaire Personalization (§22) | §12 | ✅ Sourced |
| Content Quality / Hallucination rules (§23–§25) | §4 (Global Rules), §13, §21–§22 | ✅ Sourced (as constraints, not data fields) |
| Locked vs. Unlocked (§26) | §18 | ✅ Sourced |
| Legacy Phase 1 Reports (§27) | §19 (and §1) | ✅ Sourced |

No content slot in `PHASE2_REPORT_TEMPLATE.md` §4 is left without a source mapping or an explicit gap reference above.

---

## 28. Traceability to API / Database / Scoring / Report Design

| Verification | Result |
|---|---|
| Persisted data maps back to `PHASE2_DATABASE.md` | ✅ Every Source in §3 cites its owning table/column (`pose_capture_sets`, `pose_images`, `analysis_derived_assets`, `before_after_assets`, `facial_analyses` extensions) |
| Client-facing data maps to `PHASE2_API_SPEC.md` | ✅ Every Destination that reaches the client cites its response field path (`preview.*`, `scoring.*`, `visual_evidence.*`, `before_after.*`) |
| Score data maps to `PHASE2_SCORING_SPEC.md` | ✅ §9–§11 cite the conceptual data contract (§25 there) verbatim in shape |
| Narrative content maps to allowed analysis/questionnaire inputs | ✅ §13, §21 restate the exact LLM MAY/MUST NOT boundary from `PHASE2_SCORING_SPEC.md` §18 |
| Report design elements map to `PHASE2_REPORT_DESIGN_SPEC.md` | ✅ §6–§7, §11 (visual evidence categories), §10.1 (three-state score display), §14.1 (payment matrix) are all cited by section number, not re-derived |

**No schema is duplicated.** This document references table/column names, JSONB paths, and API field paths for traceability only — it never restates their types, constraints, or full shapes (already owned by `PHASE2_DATABASE.md` and `PHASE2_API_SPEC.md` respectively).

---

## 29. Final Validation

- [x] Exactly 7 poses (§6, §7) — Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head; no eighth introduced
- [x] Exactly 11 feature areas (§7, §8) — Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears; none added or removed
- [x] Questionnaire remains unchanged (§12) — same 23 questions, same field names, no new field introduced
- [x] No new API field invented (§3, §5–§20 all cite only fields already present in `PHASE2_API_SPEC.md`)
- [x] No new DB field invented (§3, §5–§20 all cite only columns/JSONB paths already present in `PHASE2_DATABASE.md`)
- [x] No new scoring field invented (§9–§11 cite only `PHASE2_SCORING_SPEC.md` §25's conceptual contract)
- [x] No new CV measurement invented (§3.6 references the existing `measurements` JSONB shape only)
- [x] No new recommendation tier invented (§17 — Priority/Recommended/Consider only)
- [x] `score != confidence` (Global Rule 4, §4; enforced throughout §8–§9)
- [x] `score:null != 0` (Global Rules 2–3, §4; §20 matrix)
- [x] LLM never calculates scores (§10, §13, §21–§22 — read-only throughout)
- [x] Questionnaire never becomes measurement data (Global Rules 5–6, §4; §12's explicit prohibition list)
- [x] Original ≠ derived ≠ generated evidence (Global Rule 7, §4; §3.4/§3.10/§3.11; §15–§16)
- [x] Generated Before/After never becomes evidence (Global Rule 8, §4; §16's hard rules)
- [x] Before/After failure does not fail the base analysis/report (§16)
- [x] Optional data absence degrades gracefully (§20 matrix; Global Rule 12)
- [x] Payment affects visibility, not analytical truth (Global Rule 10, §4; §18)
- [x] Phase 1 legacy mapping remains intact (§19.1 — points to the unmodified `REPORT_DATA_MAPPING.md`)
- [x] No unsupported hybrid legacy/Phase 2 mapping (§19.3)
- [x] Every report-template content slot has a source or explicit GAP (§27)
- [x] All open product decisions remain open (§26, §28 — no gap is resolved by invention)
- [x] No code was modified — this document contains no implementation
- [x] No other document was modified

---

*This document is a data-mapping specification only. It does not implement report generation, PDF generation, frontend components, scoring, CV, or LLM prompt logic, and does not modify any database, API, architecture, scoring, questionnaire, or report document — Phase 1 or Phase 2. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, and `PHASE2_REPORT_DESIGN_SPEC.md`, and it is the authoritative data-mapping bridge to `PHASE2_REPORT_TEMPLATE.md`.*
