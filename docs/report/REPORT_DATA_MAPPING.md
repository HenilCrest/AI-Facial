# REPORT_DATA_MAPPING.md
## AI Facial Analysis Platform — Report Data Contract Specification

**Status:** Draft for implementation — Phase 1 (MVP) scope only
**Depends on:** `BRD.md`, `PRD.md`, `PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`
**Legend:** ✅ Confirmed by source documents · 🔵 Design recommendation (not client-specified, follows confirmed scope) · 🔴 Open question / unresolved

---

## 1. Purpose

### 1.1 Why this document exists

Six documents already exist for this project, and each answers a different question:

| Document | Question it answers |
|---|---|
| `BRD.md` / `PRD.md` / `PROJECT_OVERVIEW.md` | Why are we building this, and what must it do? |
| `ARCHITECTURE.md` | How is the system structured technically? |
| `DATABASE.md` | How is the underlying data stored and related? |
| `API_SPEC.md` | How is that data exposed over HTTP? |
| `ONBOARDING_QUESTIONNAIRE_SPEC.md` | What does the platform ask the user, and how do answers become prompt fragments? |
| `REPORT_TEMPLATE.md` | What sections exist in the report, in what order, under what conditions, following what business rules? |
| `REPORT_DESIGN_SPEC.md` | How does the report *look* — layout, typography, charts, components? |
| **`REPORT_DATA_MAPPING.md` (this document)** | **For every field that ends up on the page, where did the value come from, what happened to it on the way, and what happens if it never arrives?** |

`REPORT_TEMPLATE.md` already states, for each section, its required/optional data and a named "Primary/Supporting Data Source" in prose. This document is the single place that traces those sources back through the full pipeline — questionnaire response, CV measurement, AI generation, or system metadata — down to the specific column, question ID, or pipeline stage each field descends from, and forward to every section that consumes it. It exists so that no engineer, QA tester, or AI coding agent ever has to reverse-engineer a field's origin by reading pipeline code.

### 1.2 What this document owns

- The logical journey of every report field: origin → transformation → consumption → fallback.
- The classification of every data source (user-provided, CV-derived, AI-generated, system-generated, derived/computed).
- The dependency graph between report sections at the *data* level (as distinct from `REPORT_TEMPLATE.md`'s *content/business-rule* level).
- Ownership and lifecycle of report data end-to-end.
- Validation and missing-data rules stated as a single cross-referenced table, rather than scattered per-section notes.
- Extensibility guidance for how future data sources slot into the existing map.

### 1.3 What this document does not own

- **Visual presentation** (`REPORT_DESIGN_SPEC.md`'s domain) — this document never specifies color, layout, chart styling, or typography.
- **Section existence, ordering, and business rules** (`REPORT_TEMPLATE.md`'s domain) — this document assumes those decisions as given and maps data onto them; it does not re-derive them.
- **Physical schema** (`DATABASE.md`'s domain) — this document references table/column names for traceability but never defines types, constraints, or indexes.
- **Wire contract** (`API_SPEC.md`'s domain) — this document never defines request/response shapes, HTTP verbs, or status codes.
- **Implementation** — no JSON Schemas, SQL, Python, React, or prompt code appear anywhere below. Every statement here is a logical mapping, not an artifact.

### 1.4 Relationship to the other documents

```
REPORT_TEMPLATE.md   —  "This section exists, in this order, under these conditions."
REPORT_DESIGN_SPEC.md —  "This section looks like this."
REPORT_DATA_MAPPING.md — "This section's fields come from here, transformed like this,
                           and degrade like this if the source is unavailable."
```

`REPORT_DATA_MAPPING.md` sits *underneath* both — it is the traceability layer that lets a change in `DATABASE.md` (e.g., a new `measurements` key) or `ONBOARDING_QUESTIONNAIRE_SPEC.md` (e.g., a new question) be checked against every report field it touches, without re-reading `REPORT_TEMPLATE.md` or `REPORT_DESIGN_SPEC.md` in full.

---

## 2. Data Flow Overview

```
User Upload (photo)                 Questionnaire Responses (23 answers)
        │                                        │
        ▼                                        │
Image Validation                                 │
 (format, size, face-detected)                   │
        │                                        │
        ▼                                        │
Computer Vision Analysis                         │
 (MediaPipe/OpenCV landmark                      │
  detection → measurements)                      │
        │                                        │
        └───────────────────┬────────────────────┘
                             ▼
                  AI Analysis (LLM)
        (measurements + questionnaire context
           → structured analysis_content)
                             │
                             ▼
                Structured Analysis Data
        (facial_analyses row: measurements +
          analysis_content, locked once complete)
                             │
                             ▼
                     Report Template
        (REPORT_TEMPLATE.md's sections, business
          rules, ordering, conditional rendering)
                             │
                             ▼
                     Report Design
        (REPORT_DESIGN_SPEC.md's layout, charts,
          typography, components)
                             │
                             ▼
                            PDF
              (and the on-screen report view —
               both render from the same content)
```

### 2.1 Stage purposes

| Stage | Purpose | Primary Source Document |
|---|---|---|
| **User Upload** | Captures the raw material (a facial photo) the entire analysis depends on. | `DATABASE.md` §5.3 (`uploaded_images`) |
| **Image Validation** | Confirms the photo is usable (format, size, a detectable face) *before* any pipeline resource is spent on it. | `DATABASE.md` §5.3, `API_SPEC.md` §8.4 |
| **Computer Vision Analysis** | Deterministic, repeatable landmark/measurement extraction — the factual, non-generative half of the analysis. | `ARCHITECTURE.md` §6, `DATABASE.md` §5.4 |
| **Questionnaire Inputs** | Captures user-reported context (goals, concerns, skin type, lifestyle) that CV alone cannot see. | `ONBOARDING_QUESTIONNAIRE_SPEC.md` |
| **AI Analysis** | Generative synthesis of CV measurements + questionnaire context into narrative findings, scores, and recommendations. | `ARCHITECTURE.md` §6 |
| **Structured Analysis Data** | The single persisted record (`facial_analyses.measurements` + `.analysis_content`) that is the system's one source of truth for a report's content. | `DATABASE.md` §5.4, §12 |
| **Report Template** | Decides which sections exist, their order, and the business rules governing what they may say. | `REPORT_TEMPLATE.md` |
| **Report Design** | Decides how the template's sections are visually rendered. | `REPORT_DESIGN_SPEC.md` |
| **PDF / On-Screen View** | The two rendered outputs, both consuming the identical structured content (`ARCHITECTURE.md` §13). | `ARCHITECTURE.md` §13, `DATABASE.md` §12 |

### 2.2 A governing principle carried through every stage

Per `DATABASE.md` §12 and `ARCHITECTURE.md` §13, `facial_analyses` is the **only** content-bearing record — there is no separate "Report" table, and no report-rendering surface (on-screen view, PDF) is permitted to hold its own independent copy of report content. Every mapping in this document terminates at that one record (plus a small set of system/config sources for metadata, branding, and legal copy — §3, §8). This is the load-bearing assumption behind every fallback rule in §11: if a field is missing, it is missing *from that one record*, not out of sync between two copies of it.

---

## 3. Data Sources

Every report field ultimately descends from one of six logical sources. This section defines each once; §5–§7 map individual fields back to these definitions rather than re-describing them.

### 3.1 Uploaded Images

| Aspect | Definition |
|---|---|
| **Purpose** | The raw visual material the CV and AI stages analyze. |
| **Owner** | User (the person submitting their own photo). |
| **Availability** | Required before analysis can start (`API_SPEC.md` §8.6 validation rules — `uploaded_image_id` must reference an image with `validation_status = 'valid'`). |
| **Reliability** | Variable — lighting, angle, resolution, and occlusion (hair, glasses, facial hair) all affect what downstream stages can reliably extract. This is *why* CV measurements and AI observations are always optional/best-effort rather than guaranteed (§11). |
| **Dependencies** | None — this is the pipeline's entry point. |

**Amended v1.1 (2026-07-29):** report content is no longer limited to reading only what CV/AI *derived* from this source — the Report Module (`backend/app/modules/report/image_crops.py`) now reads the original photo bytes directly at render time, to produce each feature area's Image field (§5). This re-runs landmark detection against the *already-validated* photo (a read-only operation against the Upload module's stored file, via the same storage abstraction `ARCHITECTURE.md` §4.11 defines) rather than requiring `facial_analyses.measurements` to persist raw landmark coordinates, which it does not — see §3.3 for why. This is the one exception to "report content only reads derived output"; it does not change this source's Purpose/Owner/Availability/Reliability rows above.

### 3.2 Questionnaire Responses

| Aspect | Definition |
|---|---|
| **Purpose** | User-reported context the platform cannot see from a photo alone — goals, concern priorities, skin type, lifestyle, history. |
| **Owner** | User. |
| **Availability** | Required and complete before analysis starts (`API_SPEC.md` §8.6: `questionnaire_response_id` must reference a response with `completed_at` set). Individual questions within a completed response may still be legitimately absent due to branching (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §3's Branch rules) — this is a designed skip, not missing data (§11 distinguishes the two). |
| **Reliability** | Self-reported — treated as the user's honest account, not independently verified. Where an answer materially affects a claim's confidence (e.g., `q_facial_hair` affecting Jaw/Chin measurement interpretation), that caveat is carried into AI Analysis, not silently trusted at face value. |
| **Dependencies** | None — parallel entry point alongside Uploaded Images. |

### 3.3 Computer Vision Measurements

| Aspect | Definition |
|---|---|
| **Purpose** | Deterministic, landmark-based measurements (e.g., symmetry, proportion) — the factual evidentiary layer beneath the AI's narrative. |
| **Owner** | Computer Vision module (`ARCHITECTURE.md` §6). |
| **Availability** | Populated once the CV stage completes for a given `facial_analyses` row (`DATABASE.md` §5.4: `measurements` "populated once CV stage completes"). Per-feature availability varies — a feature whose landmarks weren't confidently detected (occlusion, angle) simply has no measurement for that feature, without failing the whole pipeline run. |
| **Reliability** | High for what it does produce (deterministic, repeatable) but narrow in scope — it produces *measurements*, never narrative, scores, or recommendations. `REPORT_TEMPLATE.md` §6 is explicit that a Measurements value is "never presented as a diagnostic/clinical value; always framed as a descriptive measurement." |
| **Dependencies** | Uploaded Images (§3.1); a valid, landmark-detectable face. |

**Note on raw landmarks (v1.1):** only the *derived ratios* shown above (`FacialMeasurements` — symmetry score, width ratios, etc.) are persisted to `facial_analyses.measurements`. The raw per-point landmark coordinates the CV stage computes them from are not persisted anywhere — they exist only transiently during the Analysis pipeline run (Phase 8). The Report Module's per-feature Image field (§5) needs those raw points back, so it re-runs the same deterministic landmark detection against the original photo at render time rather than requiring a schema change to persist them; see §3.1's v1.1 amendment.

### 3.4 AI Generated Analysis

| Aspect | Definition |
|---|---|
| **Purpose** | The generative layer that turns CV measurements + questionnaire context into narrative Observations, per-feature and overall Scores, Strengths, Weaknesses, Recommendations, Confidence labels, and the Overall Summary. |
| **Owner** | AI/LLM module (`ARCHITECTURE.md` §6). |
| **Availability** | Populated once the AI stage completes (`DATABASE.md` §5.4: `analysis_content` "populated once AI stage completes"); the row's overall `status` only reaches `completed` once this stage finishes successfully (`API_SPEC.md` §8.7). |
| **Reliability** | Generative and non-deterministic — this is precisely why a `Confidence` field exists per feature (`REPORT_TEMPLATE.md` §6) and why the pipeline validates AI output "against the report schema" before persisting it (`API_SPEC.md` §11's sequence diagram). |
| **Dependencies** | Computer Vision Measurements (§3.3) and Questionnaire Responses (§3.2) — the AI stage's prompt is explicitly built from both (`ARCHITECTURE.md` §6, `ONBOARDING_QUESTIONNAIRE_SPEC.md` §5's AI Prompt Mapping Table). |

**Relationship to §3.7 (v1.3):** this source's output (specifically the `summary` field) is the required starting point §3.7's optional enrichment step expands from — §3.7 is additive to, and never a substitute for, this source. A report renders correctly from this source alone; §3.7 is a pure enhancement layer on top.

### 3.5 Application Metadata / System Configuration

| Aspect | Definition |
|---|---|
| **Purpose** | Content that describes the report or the platform itself, never the user's face — Report ID, dates, version numbers, brand/logo, the standing Disclaimer copy. |
| **Owner** | Backend application / product configuration (not AI, not the user). |
| **Availability** | Always available — this content does not depend on pipeline success and exists independent of any single analysis run. |
| **Reliability** | Fixed and authoritative — this is the one source category with no "confidence" concept; a metadata field is either present (it always should be) or represents a genuine defect, not an expected gap. |
| **Dependencies** | For per-report values (Report ID, Generated Date): the `facial_analyses` row's own identity and timestamps (`DATABASE.md` §5.4). For static values (brand, logo, disclaimer body): product/legal configuration, not a database row at all. |

### 3.6 Derived / Computed Data

| Aspect | Definition |
|---|---|
| **Purpose** | Values calculated from other values already described above, rather than sourced fresh from any pipeline stage — e.g., Overall Score aggregated from 11 feature scores, feature section reading order, recommendation priority grouping. |
| **Owner** | Cuts across AI Generated Analysis and Report Template logic — some derived values are computed by the AI stage itself as part of `analysis_content` (e.g., a per-feature score), others are computed by the report-assembly logic that reads `analysis_content` and applies `REPORT_TEMPLATE.md`'s ordering/grouping rules (e.g., §8.2's reading order). |
| **Availability** | Only computable once its full set of inputs exists — an Overall Score cannot be computed from 8 of 11 feature scores as if it were 11 (§11 defines the fallback). |
| **Reliability** | Inherits the reliability of its weakest input; a derived value is never more trustworthy than the least trustworthy value that feeds it. |
| **Dependencies** | Explicitly enumerated per derived value in §9. |

### 3.7 AI Content Enrichment (Optional, self-hosted only) — added v1.3, Gemini removed 2026-07-30

| Aspect | Definition |
|---|---|
| **Purpose** | Expands the terse `summary` each feature area already has (from §3.4) into the fuller field set `REPORT_TEMPLATE.md` §6 describes (`observations`, `strengths`, `weaknesses`, `recommendations`, `confidence`) — for the PDF render only. |
| **Owner** | `backend/app/modules/report/enrichment.py` (Report Module) — a distinct owner from AI Generated Analysis (§3.4), which is owned by the Analysis module (Phase 8). |
| **Generator** | `report/router.py::_build_enrichment_client` builds a single self-hosted Ollama client (`Settings.llm_runtime_url`/`llm_model_name`, `qwen2.5vl:3b`) — the same runtime the core Analysis pipeline already uses. **Google Gemini was removed 2026-07-30 (client-directed)**; there is no hosted-API fallback or cascade. `enrich_analysis_content` gets one bounded retry (initial attempt + one retry) before falling back to the unenriched content. |
| **Availability** | Fully optional, at two levels: (1) only attempted when `llm_runtime_url` is configured; (2) even when attempted, a failure (network, timeout, malformed response, both attempts) falls back to the unenriched content rather than blocking generation. |
| **Reliability** | Generative and non-deterministic, same posture as §3.4 — but explicitly *not* trusted as a replacement for §3.4's content: it is grounded in (required to reference, not contradict) the existing summary and measurements, never asked to invent an independent analysis. Schema-validated identically to §3.4's output before use (`enrichment.py::_validate_response`). |
| **Dependencies** | AI Generated Analysis (§3.4, the existing summary it expands), Computer Vision Measurements (§3.3, for grounding), Questionnaire Responses (§3.2, for personalization context). |
| **Data sent externally** | None. The Ollama runtime is local — nothing leaves the machine. (Prior to 2026-07-30, a client-confirmed, scoped exception briefly sent the existing per-feature summaries, measurement ratios, and questionnaire responses to Google's Gemini API; that exception was reversed the same day it was superseded — see `CLAUDE.md` §19 for the full history.) |
| **Never affects** | `facial_analyses.analysis_content` (never written back to — the enriched content exists only for the one PDF render that produced it), the on-screen report (`GET /api/v1/reports/{id}`, which always reads the persisted, un-enriched content directly), or the Analysis module's own pipeline (Phase 8, `analysis/ai/*`, completely untouched). |

---

## 4. Report Section Mapping

This section is the core cross-reference: for every section named in `REPORT_TEMPLATE.md` §5, this table states the data-level facts `REPORT_TEMPLATE.md` intentionally left to this document — the *specific* originating source category (§3) per field, not just "AI" or "CV" in prose, plus explicit consumption and fallback pointers.

Legend for **Primary/Supporting Data Source**: UI = Uploaded Image, QR = Questionnaire Response, CV = Computer Vision Measurement, AI = AI Generated Analysis, META = Application Metadata/System Config, DER = Derived/Computed.

| Section | Required Inputs | Optional Inputs | Primary Source | Supporting Sources | Transformation Summary | Consumed By | Fallback Behavior |
|---|---|---|---|---|---|---|---|
| **Cover** | User display name, Generated Date, Brand/Logo | — | META | — | None — passthrough of metadata fields. | Nothing downstream; terminal display only. | Missing display name → neutral fallback value (e.g., "Your Report"), never a blank field (§11, `REPORT_TEMPLATE.md` §3). |
| **Disclaimer** | Standing disclaimer body copy | Region-specific variant | META | — | None — fixed, legally-reviewed copy, never AI-paraphrased per report. | Governs interpretive framing of every later section (`REPORT_TEMPLATE.md` §5.2). | Never omitted, shortened, or substituted — a missing disclaimer blocks report delivery entirely, it does not degrade (§11). |
| **Introduction** | Glossary/methodology reference text | Structured questionnaire-input summary, data-limitations note | META | QR (for the optional structured summary) | Methodology text is fixed reference copy; the optional questionnaire summary is a direct, unmodified restatement of the raw responses (distinct from the AI-synthesized version used elsewhere — `REPORT_TEMPLATE.md` §5.3). | Sets vocabulary used by every subsequent section. | Optional sub-fields simply omit if the underlying questionnaire summary isn't produced; core glossary content is fixed and cannot be "missing." |
| **Overall Summary** | 2–4 sentence holistic synthesis | — | AI | All 11 Feature Sections' AI Observations/Scores (as synthesis inputs, not concatenation targets) | AI re-synthesizes across all 11 feature findings into one holistic narrative — explicitly *not* a concatenation of feature one-liners (`REPORT_TEMPLATE.md` §5.4.1, §9). | Sets the tone/register readers carry into every Feature Section. | If any feature's AI content is incomplete, the synthesis notes a full picture isn't yet available for that area rather than silently omitting it (§11, mirrors `REPORT_TEMPLATE.md` §12). |
| **Radar Chart** | One score per feature area (11 data points) | — | DER | AI (each feature's Overall Score, §6 below) | Direct plot of the 11 individually-computed feature scores — no independent recomputation; must never disagree with the 11 Feature Sections (`REPORT_TEMPLATE.md` §9). | Nothing downstream computationally; visual index only. | A feature with a genuinely unavailable score is flagged as "not yet available" on the chart, never plotted as zero (§11, `REPORT_TEMPLATE.md` §12 — zero would misrepresent "no data" as "worst finding"). |
| **Overall Score** | One aggregate numeric/graded value, one qualitative label | — | DER | AI (11 feature scores) | Aggregation logic owned by the AI/analysis pipeline (not this document, not `REPORT_TEMPLATE.md`) — always derived from the same 11 feature scores the Radar Chart plots. | Nothing downstream computationally. | Computed from whatever complete feature scores exist; never silently defaults to a placeholder number (§11). |
| **Hair** | Header, Overall Score, Observations, Strengths, Summary | Measurements, Weaknesses, Recommendations, Confidence | AI | CV (Measurements only), QR (`q_hair_concern`, `q_hair_concern_detail`, `q_facial_hair`) | Questionnaire hair-related answers become prompt fragments (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §5) that shape AI Observations/Recommendations depth; CV measurement (if present) is surfaced as supporting evidence, never restated as the finding itself. | Overall Summary, Radar Chart, Overall Score (via its feature score), Overall Recommendations (via its tiered recommendations). | See §5 (Feature Mapping) and §11 — required fields degrade to brief content, never disappear. |
| **Eyebrows** | Same required set as Hair | Same optional set | AI | CV, QR (`q_concern_detail_*` if Brows selected as a top-3 concern) | Same pattern as Hair. | Same as Hair. | Same as Hair. |
| **Eyes** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Eyes, `q_sleep_quality`, `q_lifestyle_habits` for aging/under-eye framing) | Sleep/lifestyle answers feed under-eye and puffiness-related Observations framing specifically (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §5). | Same as Hair. | Same as Hair. |
| **Nose** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Nose, `q_ethnicity` for proportion-norm calibration) | `q_ethnicity`, where answered, calibrates the proportion baseline the AI applies before narrating Observations (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §3, Section 1). | Same as Hair. | Same as Hair; `q_ethnicity` is optional at the source, so its absence simply means a generic (not miscalibrated) baseline applies, not a missing section. |
| **Cheeks** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Cheeks, `q_ethnicity`) | Same pattern as Nose. | Same as Hair. | Same as Hair. |
| **Jaw** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Jaw, `q_facial_hair`, `q_gender`) | `q_facial_hair` directly qualifies whether a jaw measurement is a clean read or beard-coverage-affected — this qualification is carried into both the CV-adjacent Measurements framing and the AI Observations text (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §5; `REPORT_TEMPLATE.md` §9). | Same as Hair; additionally consumed by the Overall Summary's structural-framing language (`REPORT_TEMPLATE.md` §9). | Same as Hair. |
| **Lips** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Lips) | Same pattern as Hair. | Same as Hair. | Same as Hair. |
| **Chin** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Chin, `q_facial_hair`) | Same facial-hair qualification pattern as Jaw. | Same as Hair. | Same as Hair. |
| **Skin** | Same required set | Same optional set | AI | CV, QR (`q_skin_type`, `q_acne`, `q_acne_severity`, `q_aging_signs`, `q_aging_signs_detail`, `q_skincare_routine`, `q_sunscreen_daily`, `q_lifestyle_habits`) | The highest-personalization feature area — seven dedicated questionnaire fields feed directly into AI prompt fragments governing recommendation type and intensity (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §2, §5). | Same as Hair; additionally often colors the Overall Summary's general tone if a Priority-tier Skin finding exists (`REPORT_TEMPLATE.md` §9). | Same as Hair. |
| **Neck** | Same required set | Same optional set | AI | CV, QR (`q_aging_signs`, `q_aging_signs_detail`, `q_sleep_quality`) | Aging-signs and sleep-quality answers feed Neck framing alongside Skin (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §5). | Same as Hair. | Same as Hair. |
| **Ears** | Same required set | Same optional set | AI | CV, QR (`q_concern_detail_*` for Ears) | Same pattern as Hair. | Same as Hair. | Same as Hair. |
| **Recommendations (Overall)** | Priority + Recommended tier items re-synthesized across all 11 feature areas | Consider-tier items at lower prominence | AI | All 11 Feature Sections' AI Recommendations sub-fields (DER — a re-synthesis, not a copy) | Grouped by priority tier (not feature area); re-synthesized rather than copy-pasted from feature-level one-liners (`REPORT_TEMPLATE.md` §5.16, §9). | Next Steps. | If zero Priority/Recommended items exist across all 11 areas, the section still renders, leading with Strengths instead of an empty priority list (`REPORT_TEMPLATE.md` §5.16, §11). |
| **Next Steps** | Concrete, ordered action list derived from Overall Recommendations | — | DER | AI (Overall Recommendations) | Translates *what to consider* into *what to do, in order* — a business-logic transformation of the same underlying recommendation set, not a new data source. | Nothing downstream; a report-closing call to action. | Inherits Overall Recommendations' fallback — an all-Consider-tier report still produces a Next Steps list, just a lower-urgency one. |
| **Appendix** | Glossary, methodology note | Structured questionnaire-input summary (detailed), data-limitations note | META | QR (optional detail) | Reference content; explanatory, not evidentiary — introduces no new findings (`REPORT_TEMPLATE.md` §5.18-equivalent reference section rules). | Nothing — terminal reference material. | Self-contained; no missing-data scenario applies beyond the same optional-field omission pattern as the Introduction. |

---

## 5. Feature Mapping

All 11 feature areas (Hair, Eyebrows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) share one identical field-level content contract (`REPORT_TEMPLATE.md` §6) and, correspondingly, one identical data-mapping contract below. Per-feature specifics (which questionnaire fields feed which area) are already itemized in §4's table; this section defines the *shape* of that mapping once, so it is not repeated 11 times.

| Field (from `REPORT_TEMPLATE.md` §6) | Required Data | Optional Data | Questionnaire Inputs | Computer Vision Inputs | AI Generated Outputs | Final Report Field | Business Rules | Dependencies | Fallback Rules |
|---|---|---|---|---|---|---|---|---|---|
| **Header** | Feature area's full name | Priority badge | `q_concern_areas` (determines badge) | — | — | Static label + conditional badge | Full name only, matching Radar Chart axis labels (`REPORT_TEMPLATE.md` §6) | Radar Chart axis naming (§4) | Badge simply absent if area wasn't flagged — never a placeholder badge. |
| **Image** *(added v1.1)* | — | A close-up crop of this feature area from the user's own photo | — | Yes — a landmark-derived bounding box, re-detected at render time (not sourced from the persisted `measurements`; see §3.3's note) | — | Embedded image + caption | Never a stock/generic image; approximate framing for the 7 areas with no dedicated landmarks (`REPORT_DESIGN_SPEC.md` §10.1) | Uploaded Images (§3.1, read directly — the one exception to "CV/AI-derived only") | Omitted if the photo can't be re-read or re-detection fails — the rest of the section still renders (§11). |
| **Overall Score** | One numeric/graded value | — | — | — | Yes — this is an AI-computed output, informed by CV measurements where present | Score/Progress component value | Same scale convention across all 11 areas + Radar Chart + Overall Score (§9) | Feeds Radar Chart, Overall Score (§4) | If genuinely uncomputable, the feature is flagged as "not yet available" rather than defaulting to zero (§11). |
| **Measurements** | — | CV-derived metric, where produced | — | Yes — sole source | No — CV output is surfaced as-is, only formatted for display, never restated by the AI as a separate claim | Supporting-evidence value | Never framed as diagnostic/clinical (`REPORT_TEMPLATE.md` §6) | None | Omitted entirely when landmarks weren't confidently detected for this feature (§11) — Observations may still render independently. |
| **Observations** | Narrative description | — | Relevant `q_concern_detail_*`, feature-specific questionnaire fields (§4) feed emphasis/detail | Informs AI narrative when available, but not required for AI to produce Observations | Yes — primary source | Narrative text | Evidence-first; describes what's observed, not merely concluded (`REPORT_TEMPLATE.md` §6) | Loosely informed by Measurements when present | If CV Measurements are absent, Observations still renders from the photo generally where the AI stage can support it (§11, mirrors `REPORT_TEMPLATE.md` §12). |
| **Strengths** | At least brief content | — | — | — | Yes | Narrative text | Never omitted, even in a heavily-flagged area (`REPORT_TEMPLATE.md` §6, §11) | — | Required field — must degrade to brief content, never to nothing (§11). |
| **Weaknesses / Areas of Note** | — | Present only where genuinely identified | Feature-specific concern-detail answers may surface here | May surface here | Yes | Narrative text | Phrased descriptively, never judgmentally (`REPORT_TEMPLATE.md` §6) | — | Legitimately absent when no genuine concern exists — not an error state, not a gap to fill. |
| **Recommendations** | — | Present only where a genuine recommendation applies | `q_procedure_openness` gates recommendation *type* (natural-only vs. all types); feature-specific concern/lifestyle answers gate *content* | — | Yes | Recommendation Card(s), each tiered (§8 tiers) | Each recommendation carries exactly one of three tiers (`REPORT_TEMPLATE.md` §8.1); ordered highest-priority-first within the section | Overall Recommendations rollup (§4) | Legitimately absent for a feature with no actionable finding — not padded to manufacture one (§11). |
| **Confidence** | — | Qualitative label, where the AI pipeline exposes one | — | Indirectly — CV data availability affects how confidently the AI can speak | Yes | Qualitative label only, never a numeric percentage (`REPORT_TEMPLATE.md` §6) | — | Low confidence still surfaces the finding with a qualifying label — never silently suppressed (§11, `REPORT_TEMPLATE.md` §12). |
| **Summary** | One-line synthesis | — | — | — | Yes | Narrative text | Must be distinct from (not reused as a fragment of) the Overall Summary's synthesis (`REPORT_TEMPLATE.md` §6) | Overall Summary (informs, does not source from, this field — §9) | Required field — same brief-but-present rule as Strengths. |

---

## 6. Questionnaire Mapping

`ONBOARDING_QUESTIONNAIRE_SPEC.md` §5 already defines, per question, the exact prompt-fragment logic used to build the AI's input. This section maps the *report-facing effect* of each questionnaire section — how an answer changes what a reader ultimately sees — without repeating the full 23-question prompt table.

```
Question
    ↓
Affected Feature(s)
    ↓
Purpose (why this answer matters to the analysis)
    ↓
Report Impact (priority / personalization / confidence / ordering / depth)
```

| Questionnaire Section | Affected Feature(s) | Report Impact |
|---|---|---|
| **About You** (`q_gender`, `q_age_range`, `q_ethnicity`) | All (tone), Jaw/Chin (beard branch), Skin (aging framing), Nose/Cheeks/Jaw (proportion calibration) | **Personalization** of tone across every section; **calibration** of proportion baselines where `q_ethnicity` is answered; **gates** whether `q_facial_hair` is asked at all. |
| **Your Goals** (`q_goal`, `q_concern_areas`, `q_procedure_openness`) | All (via `q_goal`'s tone-setting), the up-to-3 areas named in `q_concern_areas`, all Recommendation fields (via `q_procedure_openness`) | **Priority / Section Ordering** — up to 3 named concern areas are elevated earlier in feature-section reading order (`REPORT_TEMPLATE.md` §8.2); **Recommendation type filtering** — `q_procedure_openness = "Natural only"` restricts all recommendations report-wide to non-invasive types. |
| **Concern Deep-Dive** (`q_concern_detail_1/2/3`) | Whichever areas were named in `q_concern_areas` | **Depth of Analysis** — turns a vague "Jaw" concern into a specific, addressable detail ("weak definition" vs. "asymmetry"), directly increasing that feature section's Observations/Recommendations specificity. |
| **Skin** (`q_skin_type` through `q_sunscreen_daily`, 7 fields) | Skin (primary), Neck (aging-signs overlap) | **Personalization + Recommendation depth** — the single highest-density personalization input in the questionnaire (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §2); directly determines whether Skin recommends a *new* routine or a *refinement*, and whether sunscreen is reinforced or newly prioritized. |
| **Hair** (`q_hair_concern`, `q_hair_concern_detail`, `q_facial_hair`) | Hair (primary), Jaw + Chin (via `q_facial_hair`) | **Depth of Analysis + Confidence framing** — `q_facial_hair` doesn't just inform Hair, it qualifies how confidently Jaw/Chin Measurements and Observations can be stated, since beard coverage can obscure landmarks. |
| **Lifestyle** (`q_lifestyle_habits`, `q_sleep_quality`) | Skin, Eyes, Neck | **Recommendation priority + framing** — smoking/sun-exposure/sleep answers feed aging-risk and under-eye/dullness framing without requiring a corresponding CV finding to justify the recommendation (these are risk-factor-driven, not finding-driven, recommendations). |
| **History & Additional Context** (`q_previous_procedures`, `q_additional_context`) | All Recommendation fields | **Recommendation exclusion + personalization** — prevents the AI from recommending a treatment the user already had (maintenance framing instead); `q_additional_context` is appended verbatim (sanitized, length-capped) as free-form personalization context. |

**Note on `q_ethnicity`:** this field is a sensitive attribute (per `ONBOARDING_QUESTIONNAIRE_SPEC.md` §6's security/privacy note) and is optional-leaning by design (§1's governing constraint). Its report impact is strictly calibration of proportion-norm baselines — it is never used to gate access, alter tone judgmentally, or exclude a user from full analysis. Where absent, generic (not miscalibrated) baselines apply.

---

## 7. AI Generated Content Mapping

Every field in this section is produced by the AI/LLM stage (`ARCHITECTURE.md` §6) from a prompt built out of CV Measurements (§3.3) and Questionnaire Responses (§3.2), then validated against the report schema before being persisted into `facial_analyses.analysis_content` (`API_SPEC.md` §11's sequence diagram).

| AI Field | Inputs | Expected Output | Business Rules | Validation Rules | Fallback |
|---|---|---|---|---|---|
| **Overall Summary** | All 11 feature areas' Observations + Scores (post-generation, as a synthesis input) | 2–4 sentence holistic narrative | Must reference the whole face holistically — never a concatenation of the 11 feature one-liners (`REPORT_TEMPLATE.md` §5.4.1, §9) | Must be internally consistent with all 11 Feature Sections — a contradiction here is a data-integrity bug (`REPORT_TEMPLATE.md` §9) | If one or more features' content is incomplete, notes that a full picture isn't yet available for that area (§11). |
| **Per-Feature Score** | CV Measurements (where available) + questionnaire context | One numeric/graded value per feature, on a scale shared across all 11 areas and the Overall Score | Never presented as a bare percentage implying diagnostic precision (`REPORT_TEMPLATE.md` §5.4.3, §11) | Must use the same scale convention as all other 10 feature scores and the aggregate Overall Score | Flagged as "not yet available," never defaulted to zero (§11). |
| **Feature Observations** | CV Measurements (where available), relevant questionnaire answers (§4, §6) | Evidence-first narrative description | Describes what is observed, not merely what is concluded (`REPORT_TEMPLATE.md` §6) | Schema-validated on generation (`API_SPEC.md` §11) | Still renders from the photo generally if CV data is absent for this feature (§11). |
| **Recommendations** | Feature findings + `q_procedure_openness` + relevant lifestyle/history answers | Zero or more tiered recommendation items | Exactly one of three tiers per item: Consider / Recommended / Priority (`REPORT_TEMPLATE.md` §8.1); ordered highest-priority-first | Priority tier reserved for significance + confidence meeting a defined threshold (threshold owned by the AI/analysis pipeline, not this document) | Absent where no genuine recommendation applies — never manufactured to fill the field (§11). |
| **Strengths** | Feature findings | At least brief narrative content | Never omitted, even in a heavily-flagged area — keeps tone balanced (`REPORT_TEMPLATE.md` §6, §11's "never shame" rule) | Required field | Must degrade to brief content, never to nothing. |
| **Areas for Improvement (Weaknesses)** | Feature findings | Optional narrative content | Phrased descriptively, never judgmentally (`REPORT_TEMPLATE.md` §6) | — | Legitimately absent when no genuine concern was identified. |
| **Next Steps** | Overall Recommendations (Priority + Recommended tier items) | Concrete, ordered action list | Re-synthesized, never a copy-paste of feature-level recommendation text (`REPORT_TEMPLATE.md` §5.16 pattern extended to Next Steps) | Must be traceable back to a specific feature section's recommendation — no orphan recommendation may appear here | Inherits Overall Recommendations' all-Consider-tier fallback (§4, §11). |
| **Confidence** | CV data availability + AI's own generation-time uncertainty | Qualitative label only (e.g., "Based on visible indicators") | Never a numeric percentage — protects against implying false diagnostic precision (`REPORT_TEMPLATE.md` §6, §13 design rule) | — | Low confidence still surfaces the finding with a qualifier, never suppressed (§11). |

---

## 8. System Generated Content

Content in this table is **never** AI-generated. It is fixed, configuration- or database-metadata-sourced, and identical in kind across every report of a given version/region.

| Field | Source | Notes |
|---|---|---|
| **Report ID** | `facial_analyses.id` (`DATABASE.md` §5.4) | UUID; also the resource identifier used by `GET /api/v1/reports/{id}` (`API_SPEC.md` §8.12). |
| **Generated Date / Generation Timestamp** | `facial_analyses.created_at` / `.updated_at`, or `report_files.generated_at` for the specific PDF artifact (`DATABASE.md` §5.4, §5's `report_files` table) | Distinct from `unlocked_at`, which marks payment confirmation, not report generation. |
| **Report Version** | Template Version concept (`REPORT_TEMPLATE.md` §14) — tracked in Report Metadata | Changes only when section order, mandatory/optional status, or the Feature Section Template itself changes. |
| **Analysis Version / Schema Version** | `facial_analyses.schema_version` (`DATABASE.md` §5.4) | Distinct axis from Report Version — tracks the shape of `analysis_content`, not the report's structure (`REPORT_TEMPLATE.md` §14). |
| **Questionnaire Version** | Application-level questionnaire configuration (`DATABASE.md` §5.2 Notes — the question set itself is not a database entity) | Not tied to a specific `questionnaire_responses` row; tracks which version of the question set/branching logic was in effect. |
| **Logo / Brand** | Product/brand configuration | Static across all reports of a given deployment; not user- or analysis-specific. |
| **Disclaimer body copy** | Legal/product-owned standing copy (`REPORT_TEMPLATE.md` §5.2) | Explicitly never AI-generated, never paraphrased per-report. |
| **Headers / Footers** | Report Design Spec's layout components (`REPORT_DESIGN_SPEC.md`) | Structural chrome, not content — mentioned here only because they are frequently mistaken for AI output; they never carry generated text beyond static labels. |
| **Language / Region metadata** | Report Metadata, per `REPORT_TEMPLATE.md` §13 | Single-language/single-market in Phase 1 — these fields exist now specifically so future localization doesn't require new fields, only new content variants. |

---

## 9. Derived Data

Values in this section are computed, not sourced fresh — each row states exactly what it depends on and who owns the computation.

| Derived Value | Computed From | Owner of Computation | Dependency Notes |
|---|---|---|---|
| **Overall Score** | The 11 per-feature scores (§7) | AI/analysis pipeline (aggregation logic is explicitly *not* defined by this document or `REPORT_TEMPLATE.md`, which both defer it — `REPORT_TEMPLATE.md` §5.4.3) | Must never disagree with the Radar Chart's 11 plotted points, since both derive from the identical 11 values (`REPORT_TEMPLATE.md` §9). |
| **Radar Chart Values** | The same 11 per-feature scores | Same as Overall Score — a direct plot, not an independent computation | Any divergence between this and Overall Score is a data-integrity bug, not a content-design choice (`REPORT_TEMPLATE.md` §9). |
| **Priority Levels (recommendation tiers)** | Per-recommendation significance + AI confidence, evaluated against a threshold (§8.1's tier table) | AI/analysis pipeline | Threshold definition is owned by the pipeline, not this document — this document only maps that a threshold-driven tier exists and where its output lands (§4, §7). |
| **Feature Section Order** | (1) `q_concern_areas` top-3 flags, (2) each feature's own finding severity, (3) a stable default order as tiebreaker (`REPORT_TEMPLATE.md` §8.2) | Report-assembly logic (reads `analysis_content` + the questionnaire response, applies `REPORT_TEMPLATE.md`'s ordering rule) | Depends on both AI Generated Analysis (§3.4, for severity) and Questionnaire Responses (§3.2, for concern flags) — a genuinely cross-source derived value. |
| **Overall Summary Inputs** | All 11 Feature Sections' Observations + Scores | AI/analysis pipeline (synthesis is itself an AI-generation step, but its *inputs* are derived by first requiring all 11 feature analyses to exist) | Cannot be generated from a subset of the 11 — an incomplete input set means the Overall Summary itself must flag partial availability (§4, §11). |
| **Confidence Labels** | CV data availability for the relevant feature + AI's own generation-time signal | AI/analysis pipeline | Qualitative only by design — never converted to or displayed as a numeric score (§7). |
| **Recommendation Rollup Grouping** | All 11 Feature Sections' Recommendation sub-fields, filtered to Priority + Recommended tiers | Report-assembly logic, applying `REPORT_TEMPLATE.md` §5.16's grouping rule | Every item must be traceable back to a specific feature section — this rollup introduces no new recommendation content of its own (§7). |

---

## 10. Cross Section Dependencies

```
Feature Scores (11×, AI Generated Analysis)
        ↓
Overall Score  ──────────────┐
        ↓                    │
Radar Chart  (same 11 values, must agree with Overall Score)
        ↓                    │
Overall Summary  (synthesizes all 11 Feature Sections' narrative content)
        ↓                    │
Feature Section Recommendations (11×, per-section)
        ↓                    │
Overall Recommendations  (re-synthesized rollup, Priority + Recommended tiers)
        ↓                    │
Next Steps  (translates rollup into an ordered action list)
        ↓                    │
Appendix  (reference material only — depends on nothing above it substantively)
```

Additional cross-cutting dependencies not captured in the linear chain above:

| Relationship | Data-Level Reason |
|---|---|
| **Jaw / Chin ↔ Hair (`q_facial_hair`)** | A single questionnaire answer simultaneously informs Hair's own Observations and qualifies the confidence/interpretation of Jaw and Chin's Measurements and Observations — one source, three consuming fields. |
| **Skin ↔ Neck (`q_aging_signs`, `q_aging_signs_detail`)** | Both features are fed by the same questionnaire answers; their AI Observations must not contradict each other on the same underlying aging-signs input. |
| **Questionnaire top-3 concerns → Feature Section Order → Overall Summary emphasis** | `q_concern_areas` doesn't just reorder sections (§9) — the elevated areas typically also receive AI-generated additional depth, which the Overall Summary's synthesis then reflects. |
| **`q_procedure_openness` → every Feature Section's Recommendations → Overall Recommendations → Next Steps** | A single questionnaire answer constrains recommendation *type* at the point of AI generation, which then propagates unchanged through every downstream rollup — it is not re-applied as a filter at each stage, it is baked in once at generation time. |

---

## 11. Missing Data Strategy

This section consolidates every fallback rule referenced piecemeal in §4–§7 into one place, organized by failure scenario rather than by section.

| Scenario | Strategy | Governing Rule |
|---|---|---|
| **Image unavailable / failed validation** | The pipeline does not reach report generation in this state at all — `uploaded_images.validation_status` must be `valid` before `POST /api/v1/analysis` will even start a run (`API_SPEC.md` §8.6). A report is only ever generated for a `facial_analyses` row with `status = 'completed'`. | `DATABASE.md` §5.3, `API_SPEC.md` §8.6, `REPORT_TEMPLATE.md` §12. |
| **CV measurement unavailable for one feature** | That feature's Measurements sub-field is simply omitted; Observations (AI-generated, not CV-dependent) still renders if the AI stage can support it from the photo generally. | `REPORT_TEMPLATE.md` §6, §12. |
| **Questionnaire answer unavailable (designed skip via branching)** | Not treated as missing data at all — reduced recommendation depth for the affected feature (fewer, more generic-but-still-evidence-based suggestions) rather than fabricated personalization the pipeline has no grounds for. | `ONBOARDING_QUESTIONNAIRE_SPEC.md` §3 (Branch rules), `REPORT_TEMPLATE.md` §7. |
| **Questionnaire genuinely incomplete** | Cannot occur at report-generation time — `POST /api/v1/analysis` requires `completed_at` set on the questionnaire response (`API_SPEC.md` §8.6). | `API_SPEC.md` §8.6, `REPORT_TEMPLATE.md` §12. |
| **Low AI confidence for a specific finding** | The Confidence field surfaces a qualifying note (e.g., "based on visible indicators, lower certainty"); the finding itself is still presented, softened in language, never silently hidden. | `REPORT_TEMPLATE.md` §6, §7, §12. |
| **Analysis incomplete for one or more feature areas** | The Overall Summary and Radar Chart note that a full picture isn't yet available for the affected area(s) rather than omitting it from the chart or fabricating a placeholder score. | `REPORT_TEMPLATE.md` §12, §4 (this document). |
| **Some feature scores unavailable** | Overall Score and Radar Chart compute from whatever complete feature scores exist; a genuinely unavailable score is flagged as such, never plotted as zero (zero would misrepresent "no data" as "worst possible finding"). | `REPORT_TEMPLATE.md` §12, §9 (this document). |
| **Metadata unavailable (e.g., no display name captured)** | Falls back to a defined neutral value (e.g., "Your Report") rather than an empty or malformed field. | `REPORT_TEMPLATE.md` §3. |
| **Zero Priority/Recommended-tier recommendations exist** | The Overall Recommendations section still renders, leading with Strengths instead of an empty priority list. | `REPORT_TEMPLATE.md` §5.16. |
| **Feature-area Image unavailable *(added v1.1)*** — the original photo can't be re-read, or landmark re-detection finds no single face | That feature section (or, in the photo-unreadable case, every feature section) simply renders without an Image; every other field in the section is unaffected. Never a broken layout, a placeholder graphic, or a blocked report — this is the single largest-blast-radius fallback in this table (it can affect all 11 areas at once, unlike a per-feature CV measurement gap), so it's treated with the same "degrade, never break" posture rather than an escalated one. | `REPORT_TEMPLATE.md` §6, §12; `REPORT_DESIGN_SPEC.md` §10.1. |
| **Gemini enrichment unavailable or fails *(added v1.3)*** — `GEMINI_API_KEY` unset, the API is unreachable, times out, or returns a malformed response after its one retry | The report renders exactly as it would have before this feature existed — the original, un-enriched `analysis_content` (§3.4). This is not a degraded state at all from the reader's perspective; it's simply the report's default, always-correct baseline. Every report is fully complete and coherent with zero enrichment, by design (§3.7). | `REPORT_TEMPLATE.md` §12; §3.7 (this document); `enrichment.py::enrich_analysis_content`. |

**Governing principle (carried unchanged from `REPORT_TEMPLATE.md` §12):** the report must never look "broken." Every fallback above degrades gracefully into still-readable, honestly-labeled content — never a blank section, a placeholder Lorem-ipsum-style value, or a silently fabricated finding.

---

## 12. Data Ownership

| Data | Owner |
|---|---|
| Uploaded Image | User |
| Questionnaire Responses | User |
| Measurements | Computer Vision module |
| Per-Feature Scores, Observations, Strengths, Weaknesses, Recommendations, Confidence, Overall Summary | AI/LLM module |
| Overall Score, Radar Chart Values, Feature Section Order, Recommendation Rollup | Report-assembly / derivation logic (reads AI + questionnaire output, applies `REPORT_TEMPLATE.md` rules) |
| Report ID, Generated Date/Timestamp, Report Version, Schema Version, Questionnaire Version | Backend application (`facial_analyses` row identity/timestamps) |
| Brand, Logo, Disclaimer body copy, Language/Region defaults | Product / legal configuration (not a per-report database row) |
| PDF artifact (file itself) | `report_files` (`DATABASE.md` §5's `report_files` table) — a distinct lifecycle from the content it renders |

---

## 13. Data Lifecycle

```
Created
    ↓  (Questionnaire Response + Uploaded Image submitted independently)
Validated
    ↓  (Image validation_status → valid; Questionnaire completed_at set)
Processed
    ↓  (CV stage populates measurements; AI stage populates analysis_content;
        facial_analyses.status → completed)
Stored
    ↓  (facial_analyses row is effectively locked/read-only once completed —
        DATABASE.md §5.4, §7 — no endpoint mutates it after creation)
Retrieved
    ↓  (GET /api/v1/reports/{id} — gated by is_unlocked, i.e. a confirmed payment)
Rendered
    ↓  (Report Template + Report Design apply their rules to the same
        locked content, for both the on-screen view and the PDF)
Archived
    (report_files retains the generated PDF artifact, independently
     retryable/re-renderable without touching the underlying analysis row)
```

**Stage notes:**

- **Created / Validated** mirror `DATABASE.md` §7's lifecycle for `questionnaire_responses` and `uploaded_images` exactly — this document does not redefine those stages, only confirms that report content cannot begin processing until both are in a valid state.
- **Processed / Stored** are the stages this document is most concerned with: this is where every field mapped in §4–§7 gets its actual value, and where the "locked once completed" rule (§2's governing principle) takes effect.
- **Retrieved** is payment-gated, not report-content-gated — a `facial_analyses` row can be fully `completed` and still return a locked-state response from `GET /api/v1/reports/{id}` if `is_unlocked = false` (`API_SPEC.md` §8.12). This document's field-level mappings all assume the *unlocked* path.
- **Rendered** happens twice from the same source (on-screen view and PDF) — never from two independently maintained content copies (§2).
- **Archived** covers only the PDF artifact's own retryable lifecycle (`report_files`); the underlying analysis content itself has no separate archival step distinct from ordinary database retention (open question — `DATABASE.md` §13, Open Question 2).

---

## 14. Validation Rules

| Data Category | Required | Optional | Validation Rules | Business Constraints | Dependencies |
|---|---|---|---|---|---|
| **Uploaded Image** | A valid, format/size-compliant image with `validation_status = 'valid'` | — | Enforced at `POST /api/v1/images/upload` and re-checked at `POST /api/v1/analysis` (`API_SPEC.md` §8.6) | An image still `pending` or `rejected` cannot start analysis | None (entry point) |
| **Questionnaire Response** | All 23 questions per branching rules, `completed_at` set | Branch-skipped fields (e.g., `q_acne_severity` when `q_acne = No`) | Enforced at `POST /api/v1/analysis` (`API_SPEC.md` §8.6) | Branch-skipped ≠ incomplete — the response can be `completed` while several fields are legitimately absent (§11) | None (entry point) |
| **CV Measurements** | — (entirely best-effort per feature) | Every individual feature's measurement | Schema-validated on generation; per-feature presence, not an all-or-nothing set | Never presented as diagnostic/clinical (`REPORT_TEMPLATE.md` §6) | Uploaded Image |
| **AI Generated Analysis** | Header, Overall Score, Observations, Strengths, Summary per feature (§5); Overall Summary; Report-level Overall Score | Measurements-derived commentary, Weaknesses, Recommendations, Confidence per feature | Validated against the report schema before persistence (`API_SPEC.md` §11) | All 11 feature areas must always exist — questionnaire personalizes depth/emphasis, never existence (`REPORT_TEMPLATE.md` §5.5–5.15, `BRD.md` BR-004) | CV Measurements + Questionnaire Responses |
| **System Metadata** | Report ID, Generated Date, Report Version, Schema Version, Brand, Logo | Region variant, Questionnaire Version display | Sourced from `facial_analyses` row identity/timestamps or static config — never generated, never optional in practice | Must be internally consistent across Cover, Disclaimer, and Appendix appearances of the same values | `facial_analyses` row existence |
| **Derived Aggregates (Overall Score, Radar Chart)** | All 11 feature scores present and consistent | — | Recomputation must exactly match the 11 underlying values — any divergence is a defect (`REPORT_TEMPLATE.md` §9) | Never computed from a partial set as if it were complete (§11) | AI Generated Analysis (all 11 features) |

---

## 15. Future Extensibility

| Future Capability | How This Mapping Accommodates It |
|---|---|
| **Multiple Images** | Report content structure (§4–§7) is designed around one synthesized set of findings per feature area, regardless of how many source images fed it (`REPORT_TEMPLATE.md` §15) — this remains a Computer Vision/AI *input* change, not a change to any field's mapping, transformation, or consumption defined here. |
| **Video Analysis** | Would primarily enrich the Computer Vision Measurements source category (§3.3) — at the mapping level, it surfaces as richer/more measurements per feature, not new sections or new field types. |
| **Historical Reports / Progress Tracking / Before-After Comparisons** | Report Metadata (§8) already carries a Report ID and Generated Date per report; comparing two reports is a dashboard-level concern operating *across* two already-complete data maps, not a change to how any single report's fields are sourced. |
| **AI Simulations (hairstyle, outfit, aging previews)** | Would appear as new optional sub-fields within the existing Feature Mapping contract (§5) — e.g., a Hair section gaining an optional "style preview" field — following the same Required/Optional/Fallback pattern already defined there, not a new mapping structure. |
| **Medical Integrations** | Would introduce a new, distinctly-sourced "Professional Referral" field, explicitly not conflated with the existing Priority-tier recommendation (§7's tier definitions) — a referral to a specific provider is a materially different claim requiring its own source/ownership/validation row in §4 and §14, not an extension of an existing one. |
| **New Facial Features (a 12th area)** | The Feature Mapping template (§5) is area-agnostic by design — a new area slots in using the identical Required/Optional/Source/Fallback contract, and joins the Radar Chart and Overall Score aggregation (§9) as a 12th input rather than requiring new aggregation logic. |
| **Localization / Multi-language** | System Generated Content (§8) already separates Language/Region metadata as distinct fields specifically so future localized content variants are new *values*, not new *fields* or new mapping relationships. |

---

## 16. Data Mapping Checklist

- [ ] Every report section (§4) has a defined Primary Data Source and, where applicable, Supporting Data Sources.
- [ ] Every field has a stated Owner (§12).
- [ ] Every AI-generated field (§7) has explicit Inputs traced back to CV Measurements and/or Questionnaire Responses.
- [ ] Every system-generated field (§8) has a stated non-AI source.
- [ ] Every optional field (§5, §7) has documented Fallback Behavior.
- [ ] Every derived value (§9) lists its full dependency set.
- [ ] Cross-section dependencies (§10) are documented, including cross-cutting ones not captured by the linear content flow.
- [ ] No report field anywhere in §4–§9 has an undefined origin.
- [ ] Every section can still render independently under the Missing Data Strategy (§11) without the report appearing broken.
- [ ] Missing/branch-skipped/low-confidence data is handled gracefully and distinctly from one another (§11 explicitly separates "missing" from "designed skip").
- [ ] This document introduces no JSON Schema, SQL, API contract, or rendering logic — all such detail remains the responsibility of `DATABASE.md`, `API_SPEC.md`, and `REPORT_DESIGN_SPEC.md` respectively (§1.3).
- [ ] The one exception to "report content only reads CV/AI-derived output" (the Image field's direct read of Uploaded Images, §3.1 v1.1 amendment) is called out explicitly, not left implicit.
