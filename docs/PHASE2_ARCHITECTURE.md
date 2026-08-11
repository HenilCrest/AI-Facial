# PHASE2_ARCHITECTURE.md
### AI Facial Analysis Platform — Phase 2 Technical Architecture

**Status:** Draft technical architecture, ready for review before database/API design begins
**Legend:** ✅ Confirmed · 🔵 Proposed / recommendation · 🔴 TBD / requires research or a later decision

---

## 1. Architecture Overview

### 1.1 Purpose

This document defines **how** the confirmed Phase 2 capabilities fit technically into the existing Phase 1 application. It is an architecture-design artifact only: it does not modify Phase 1 code or documentation, does not create migrations or endpoints, and does not implement CV, scoring, or image-generation logic.

### 1.2 Scope

Covers the 19 confirmed Phase 2 capabilities: seven-pose guided capture (camera + upload), per-pose and image-quality validation, resumable capture, multi-pose facial analysis, deterministic CV measurement extraction, numeric scoring, confidence/reliability handling, enriched 11-feature reporting, feature-specific visual evidence, radar/harmony visualization, AI Before/After visualization, and continuity of the existing questionnaire, authentication, Stripe gating, dashboard, PDF generation, and R2 storage.

### 1.3 Authority

This document is built from, in order:

1. `PHASE2_REQUIREMENTS_ANALYSIS.md`
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md` — **exists in the repository** and is the authoritative technical input for everything scoring-related in this document (Scoring Engine Architecture, §10; Multi-View Evidence Fusion, §9; the CV feasibility classification, §7.1; and the scoring-dependent parts of the radar/harmony chart, §14). Every scoring-related section below is reconciled directly against its content, not written to be merely "compatible" with a future document. Where the scoring spec itself leaves something 🔴 TBD (formulas, weights, thresholds, per-feature scorability determinations), this document preserves that TBD status rather than resolving it — see §10, §29, §30.
5. Existing Phase 1 documents: `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `PROJECT_OVERVIEW.md`, `REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, `REPORT_DATA_MAPPING.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `TESTING_PLAN.md`, `TASKS.md`, `CLAUDE.md`.

No discrepancies were found between `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, and `PHASE2_SCORING_SPEC.md` on any point this document relies on — the scoring spec explicitly treats the product-level decisions in the requirements/BRD/PRD as fixed, non-reopened constraints (its own §4), and this document does the same. Where a Phase 1 document's assumption (single photo, single-image storage layout) is superseded by confirmed Phase 2 scope, that is called out explicitly rather than silently resolved. See §11 (end of document) for the outcome of a dedicated final cross-document consistency pass.

### 1.4 Phase 1 Baseline (what exists today)

Authentication (session-cookie), the 23-question branching questionnaire, single guided photo upload, a deterministic MediaPipe/OpenCV CV layer feeding a self-hosted open-source LLM generative layer, an 11-feature report with a single content-bearing `facial_analyses` table, Stripe-only webhook-gated payment, a basic dashboard, branded PDF export, and Cloudflare R2 object storage — all described in Phase 1 `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` and treated here as the working, unmodified starting point.

### 1.5 Phase 2 Architectural Goals

- Extend the single-image capture model to a seven-pose model without discarding any working Phase 1 module.
- Introduce a multi-pose analysis orchestration layer on top of the existing (unchanged) deterministic/generative split.
- Introduce scoring and Before/After as new, clearly-bounded subsystems that consume — but do not alter — the existing `facial_analyses` single-source-of-truth model.
- Keep every methodology detail that is not yet confirmed (scoring formulas, thresholds, fusion algorithms, image-generation provider) as an explicit, versioned, swappable interface rather than a hardcoded assumption.

### 1.6 Architectural Principles

- **Extension, not rebuild.** Every Phase 1 component is UNCHANGED unless a confirmed Phase 2 requirement forces an EXTENSION.
- **Deterministic/generative separation is preserved and extended**, not collapsed, across seven images instead of one.
- **Configurability over invention.** Where methodology is undecided (fusion, scoring, image generation), the architecture defines the interface and marks the implementation TBD/PROPOSED rather than guessing.
- **Graceful degradation over fabrication.** A missing feature score, a failed Before/After generation, or an unreliable measurement degrades that one part of the report — it never produces a fabricated placeholder and never invalidates the rest of the analysis.
- **Immutability boundary.** Once multi-pose analysis begins, the seven-pose capture set is frozen for that analysis, mirroring the existing `facial_analyses`-is-locked-once-`completed` pattern from Phase 1.

### 1.7 High-Level Architecture

Adapted to the actual Phase 1 component set (Next.js / FastAPI / MediaPipe+OpenCV / self-hosted LLM / Stripe / R2), rather than the generic conceptual flow supplied in the task brief:

```mermaid
flowchart TB
    User["User (Browser)"]
    FE["Next.js Frontend
(EXTENDED: 7-pose capture UI)"]
    Auth["Authentication
(UNCHANGED)"]
    Quest["Questionnaire
(UNCHANGED)"]
    Capture["Seven-Pose Capture
(NEW)"]
    Valid["Pose + Image-Quality Validation
(NEW)"]
    Store[("Cloudflare R2
originals / derived / generated / reports
(EXTENDED)")]
    Orch["Multi-Pose Analysis Orchestrator
(NEW)"]
    CV["Deterministic CV Pipeline
MediaPipe / OpenCV
(EXTENDED: per-pose)"]
    Score["Scoring Engine
(NEW)"]
    LLM["Generative LLM Layer
(EXTENDED: multi-pose + score-aware prompt)"]
    Report["Report Data (facial_analyses)
(EXTENDED schema)"]
    BA["Before/After Generation Pipeline
(NEW, independent)"]
    PDF["Report Rendering / PDF
(EXTENDED)"]
    Pay["Stripe Payment Gating
(UNCHANGED)"]
    Dash["Dashboard / Report History
(UNCHANGED)"]

    User -->|"HTTPS"| FE
    FE --> Auth --> Quest --> Capture --> Valid --> Store
    Valid --> Orch
    Orch --> CV --> Score
    CV --> LLM
    Score --> LLM
    Quest -.->|"context"| LLM
    LLM --> Report
    Store -->|"validated originals"| BA
    Report -->|"approved recommendations"| BA
    BA --> Store
    Report --> PDF --> Store
    Report --> Pay --> Dash
    PDF --> Dash
```

Notes on adaptation from the generic brief diagram: Phase 1 has no separate "asset storage" stage distinct from R2 — R2 **is** the asset storage layer, so it is drawn once and referenced by every stage that persists a file, matching `ARCHITECTURE.md` §11. Before/After is drawn as a parallel branch off validated originals and approved report recommendations, not a serial pipeline stage, per the confirmed requirement that its failure must not affect the base analysis (§12, §21 below).

---

## 2. Existing Phase 1 Architecture (and its Phase 2 disposition)

| Component | Phase 1 Role | Phase 2 Status |
|---|---|---|
| Next.js Frontend | Questionnaire, single-photo upload UI, teaser/full report views, checkout handoff, dashboard | **EXTENDED** — seven-pose capture UI, scoring/chart display, Before/After display |
| FastAPI Backend | Single orchestration point for all modules | **EXTENDED** — new orchestrator, scoring, and Before/After modules added alongside existing ones |
| Authentication | Session-cookie, account-based, `get_current_user` on every route | **UNCHANGED** |
| Questionnaire Module | 23-question branching, JSONB `responses` | **UNCHANGED** |
| Upload Module | Single image validation (type/size/basic content) | **EXTENDED** — becomes per-pose, with pose-correctness and image-quality validation added |
| Computer Vision Module (MediaPipe + OpenCV) | Deterministic landmark/measurement extraction from one frontal image | **EXTENDED** — runs per validated pose, feeds a fusion/scoring stage |
| AI Report Generation Module (self-hosted LLM) | Turns CV measurements + questionnaire into `analysis_content` | **EXTENDED** — richer, multi-pose-aware, score-aware prompt; same non-invention constraints |
| Database (`facial_analyses` etc.) | Single source of truth: `measurements` + `analysis_content` | **EXTENDED** — new pose-tagged image dimension, scoring fields, generated-asset references (schema itself is Phase 2 database work, not defined here) |
| Payment Module (Stripe) | Webhook-exclusive unlock | **UNCHANGED** |
| Report Generator (PDF) | Renders `analysis_content` to on-screen view + PDF | **EXTENDED** — consumes richer content (scores, crops, Before/After) |
| Dashboard Module | Lists user's own reports | **UNCHANGED**, possibly minor display extension (§19) |
| Deployment (Replit) | Single Replit project hosting FE+BE+LLM | **AT RISK / EXTENDED** — see §24 |
| Storage (Cloudflare R2) | Photos + PDFs | **EXTENDED** — new asset categories (§5) |
| Scoring Engine | Does not exist | **NEW** |
| Before/After Generator | Does not exist | **NEW** |
| Multi-Pose Analysis Orchestrator | Does not exist (Phase 1's flow is implicitly orchestrated inline) | **NEW** |

---

## 3. Seven-Pose Capture Architecture

### 3.1 Required Poses

Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head — all seven mandatory, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §6. No pose may be skipped or substituted.

### 3.2 Capabilities

- **Input methods:** camera capture and file upload, both available on every pose slot.
- **Order:** unconstrained — any pose slot may be filled at any time.
- **Progress:** an "N/7 completed" concept plus a per-pose state.
- **Mutation before analysis:** replace, remove, re-capture, re-upload — all freely available while the capture set has not yet been submitted for analysis.
- **Resume:** an in-progress capture set (e.g., 4/7) must survive the user leaving and returning, scoped to the authenticated user.

### 3.3 Conceptual Per-Pose States

Illustrative only — not a final enum:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> UPLOADED_CAPTURED: image submitted
    UPLOADED_CAPTURED --> VALIDATING
    VALIDATING --> VALID: passes pose + quality checks
    VALIDATING --> REJECTED: fails either check
    REJECTED --> UPLOADED_CAPTURED: user retries
    VALID --> UPLOADED_CAPTURED: user replaces (pre-analysis only)
    VALID --> PENDING: user removes (pre-analysis only)
```

### 3.4 Immutability Boundary

Per the confirmed requirement (`PHASE2_REQUIREMENTS_ANALYSIS.md` §6, BR2-007), once multi-pose analysis begins, the seven validated images for that analysis become immutable. Architecturally this boundary should be enforced at the same point Phase 1 already enforces `facial_analyses` immutability: the orchestrator (§6) freezes the capture set as its first action, and the backend must reject any subsequent replace/remove/re-upload request against images already associated with an analysis that has left the `pending` capture state. This is the same pattern as Phase 1's existing rule that `facial_analyses` becomes read-only once `status = 'completed'` (`DATABASE.md` §5.4) — Phase 2 applies an analogous freeze one step earlier, at the input side rather than only the output side. A user wanting different photos uses "Start New Analysis," unchanged from Phase 1's existing regeneration pattern (`ARCHITECTURE.md` §4.9, `TASKS.md` TASK-8.10).

---

## 4. Photo Validation Pipeline

Two independent validation layers, per confirmed requirements:

```mermaid
flowchart LR
    A[Image submitted] --> B[Basic file validation
type / size]
    B --> C[Face detection]
    C --> D[Pose classification /
pose-correctness check]
    D --> E[Image-quality checks
sharpness, lighting,
obstruction, framing]
    E --> F[Pose-specific
visibility checks]
    F --> G{VALID?}
    G -->|Yes| H[Slot marked VALID]
    G -->|No| I[Slot REJECTED +
actionable feedback]
```

- **A. Pose correctness** — verifies a submitted image reasonably matches the selected pose slot (e.g., a frontal photo submitted as "Left Profile" is rejected).
- **B. Image-quality validation** — face detected, exactly one usable face, sharpness, lighting, no material obstruction, appropriate framing, pose-required regions visible, overall downstream usability.

This extends Phase 1's existing single-stage "basic file validation" (`ARCHITECTURE.md` §4.4) into the two-layer pipeline above; basic file validation (type/size) is unchanged and simply runs first, once per submitted image, regardless of pose.

🔴 Pose-angle tolerance, blur/sharpness thresholds, lighting-adequacy thresholds, framing thresholds, and the pose-classification implementation itself are explicitly **not** defined here — they are calibration/technical decisions per `PHASE2_REQUIREMENTS_ANALYSIS.md` §19.

---

## 5. Storage Architecture

### 5.1 Existing Backend

✅ **Verified from the repository documentation:** Cloudflare R2 is the confirmed Phase 1 object store (`ARCHITECTURE.md` §11, §13; `DATABASE.md` §5.3 Notes), resolving what `PHASE2_REQUIREMENTS_ANALYSIS.md` §2/§19 still lists as a "reconciliation item." Phase 2 storage design below builds directly on R2, not on an assumption from planning material alone.

### 5.2 Conceptual Organization

```
user/
 └── analysis/{analysis_id}/
      ├── originals/
      │    ├── front
      │    ├── left-profile
      │    ├── right-profile
      │    ├── left-45
      │    ├── right-45
      │    ├── smile
      │    └── top
      ├── derived/
      │    └── crops / annotated evidence
      ├── generated/
      │    └── before-after
      └── reports/
           └── pdf
```

This is conceptual only; final R2 key-naming conventions are Phase 2 database/implementation work, not defined here — Phase 1 already treats `storage_reference` as an opaque application-owned key (`DATABASE.md` §5.3 Notes), and Phase 2 should preserve that pattern rather than encoding structure the application must parse.

### 5.3 Requirements Addressed

- **Ownership:** every stored asset (original, derived, generated, report) inherits the same user/analysis ownership model already enforced for Phase 1 images and PDFs (`ARCHITECTURE.md` §9).
- **Access control:** retrieval remains brokered through an authorized backend endpoint that re-checks `user_id` ownership — never a publicly listable path and never a bare object key, unchanged from Phase 1's confirmed R2 pattern (`ARCHITECTURE.md` §11, `CLAUDE.md` §14).
- **Signed/private access:** if the eventual R2 access pattern uses signed URLs, that decision is already Phase 1's to make (`API_SPEC.md` Open Question 10) — Phase 2 does not introduce a second access pattern.
- **Original-vs-generated separation:** enforced structurally (`originals/` vs. `generated/`), matching the confirmed Before/After requirement that generated assets never overwrite or co-locate with originals (`PHASE2_REQUIREMENTS_ANALYSIS.md` §12).
- **Asset lifecycle (conceptual):** an asset's lifecycle mirrors its owning record's lifecycle — an original is written once at capture time and is never mutated after the analysis freeze (§3.4); a generated asset is written once per successful generation attempt and a failed attempt produces no partial/orphaned asset (§21).
- **Failure cleanup (conceptual):** a failed upload, failed CV run, or failed generation should not leave an orphaned R2 object referenced nowhere in the database; the exact cleanup mechanism (synchronous rollback vs. periodic reconciliation) is a later implementation decision.

🔴 **Retention policy remains unresolved** at the product level (`PHASE2_REQUIREMENTS_ANALYSIS.md` §18/§28 item 11) and is not invented here — this mirrors Phase 1's own open retention question (`ARCHITECTURE.md` §9, `DATABASE.md` §13 item 2).

---

## 6. Multi-Pose Analysis Orchestrator

### 6.1 Responsibility

A new coordination layer, sitting where Phase 1's implicit inline flow (upload → CV → LLM) currently sits, now explicitly responsible for sequencing seven pose-tagged inputs into one analysis result.

```mermaid
flowchart TD
    A[Verify all 7 poses VALID] --> B[Freeze capture set — immutability boundary]
    B --> C[Load relevant original assets from R2]
    C --> D[Run pose-specific CV processing]
    D --> E[Collect measurements]
    E --> F[Assess measurement reliability]
    F --> G[Combine relevant multi-view evidence
per feature — §9]
    G --> H[Invoke Scoring Engine — §10]
    H --> I[Produce structured analysis evidence]
    I --> J[Invoke LLM report narrative generation]
    J --> K[Trigger report asset generation
crops, Before/After]
    K --> L[Produce final report data → facial_analyses]
```

### 6.2 Orchestration Concerns

- **State transitions:** mirrors and extends Phase 1's existing `facial_analyses.status` progression (`pending → processing → completed/failed`, `DATABASE.md` §5.4); Phase 2 needs internal sub-stage visibility (CV done, scoring done, narrative done) without necessarily exposing new top-level statuses — see §17.
- **Retry boundaries:** CV processing, scoring, and narrative generation should each be independently retryable, consistent with Phase 1's existing principle that CV and LLM failures have different causes and different retry semantics (`ARCHITECTURE.md` §13).
- **Failure boundaries — two distinct cases, not one:**
  - **Poor-quality/unreliable evidence from one pose, where other relevant poses still support the feature.** `PHASE2_SCORING_SPEC.md` §16 gives this a defined conceptual behavior: that pose's contribution is down-weighted or excluded per its individual reliability, rather than excluding the whole feature — this is the scoring spec's own stated direction, not an invention of this document, though it is a conceptual behavior rather than an implementation-ready algorithm.
  - **An outright CV processing failure/exception for a pose** (the pipeline errors rather than simply producing a low-confidence result) is a distinct, harder failure mode that neither `PHASE2_SCORING_SPEC.md` nor any confirmed Phase 2 requirement addresses. Whether such a failure should degrade gracefully (proceed with reduced evidence) or fail the whole analysis remains 🔵 **PROPOSED**, not confirmed — a technical design question for whichever team builds the orchestrator, and it must not be treated as settled by the reliability-degradation behavior above.
- **Idempotency:** re-invoking the orchestrator for an analysis already in progress must not duplicate CV runs, LLM calls, or generated assets — see §22.
- **Partial processing:** analysis only ever begins once all seven poses are VALID (§3), so the orchestrator does not need to support starting with fewer than seven — this materially simplifies its entry condition versus a partial-pose design.

---

## 7. Deterministic CV Pipeline

Phase 1's existing principle — MediaPipe/OpenCV deterministic measurement is architecturally distinct from LLM interpretation (`ARCHITECTURE.md` §6, `CLAUDE.md` §6) — is preserved and extended from one image to seven pose-tagged images.

```mermaid
flowchart LR
    A[Pose image] --> B[Landmark / visual extraction]
    B --> C[Pose-specific measurement extraction]
    C --> D[Measurement quality / reliability]
    D --> E[Structured evidence]
```

### 7.1 Feasibility Classification

This table reconciles directly with `PHASE2_SCORING_SPEC.md` §9's measurement-category feasibility assessment, which is the authoritative source for this classification — it supersedes the coarser categorization this document previously derived on its own:

| Capability | Status |
|---|---|
| Frontal landmark detection, normalized distances, within-image facial-region ratios | ✅ **ESTABLISHED IN PHASE 1** |
| Bilateral (left/right) comparison **within a single frontal image** | 🔵 **LIKELY FEASIBLE FOR PHASE 2** — extends directly from Phase 1's established landmark/normalization techniques |
| Bilateral comparison **across a pose pair** (e.g., Left Profile vs. Right Profile, Left 45° vs. Right 45°) | 🔴 **REQUIRES PHASE 2 VALIDATION** — a materially different, new case; requires the two images to be reasonably comparable in camera distance/angle |
| 2D angle measurement within a single non-frontal pose (e.g., a profile-derived jaw angle) | 🔵 **LIKELY FEASIBLE FOR PHASE 2** — feasible in principle from MediaPipe/OpenCV output, but not part of Phase 1's frontal-only measurement set; achievable precision requires validation |
| Profile projection/protrusion relationships (e.g., nasal or chin projection along a profile silhouette) | 🔵 **LIKELY FEASIBLE FOR PHASE 2** as a 2D silhouette-relative measure — net-new, no Phase 1 precedent; **not** a true 3D projection measurement |
| Contour/boundary relationships (e.g., jawline contour, hairline/crown contour from Top of Head) | 🔵 **LIKELY FEASIBLE FOR PHASE 2** where contour detection is expected to be reliable; precision varies by occlusion, lighting, and image quality — **requires per-feature validation** |
| Image-derived appearance signals that are **not** landmark-geometry-based (e.g., skin texture/tone uniformity, hair density/coverage) | 🔴 **REQUIRES PHASE 2 VALIDATION** — technically plausible via classical image processing, but materially more sensitive to lighting/camera/compression variation than landmark geometry; must not be assumed reliable without empirical testing |
| Cross-pose / multi-view fusion measurements (a single fused signal combining evidence from two or more poses) | 🔴 **REQUIRES PHASE 2 VALIDATION** — this is the same open "multi-view measurement fusion approach" question as §9; no fusion algorithm is assumed |
| True 3D surface/volume/depth measurement | ❌ **NOT RECOMMENDED** — ordinary 2D consumer photographs do not support genuine 3D reconstruction; claiming this would overstate the precision the input data can support |
| Population-normed / demographic-reference measurement | ❌ **NOT RECOMMENDED** — explicitly excluded by `PHASE2_REQUIREMENTS_ANALYSIS.md` §21; no "ideal face" or demographic-norm target is invented anywhere in this architecture |

**Important clarification, carried directly from the scoring spec:** Phase 1 proves feasibility only for measurements already implemented and running against a single frontal photo. It does not, by itself, prove feasibility or accuracy for the same measurement type applied to profile, 45°, smile, or top-of-head poses, or for any cross-pose comparison — each capability above is assessed on its own merits rather than inherited from Phase 1's frontal-only track record.

`PHASE2_SCORING_SPEC.md` is the authority for measurement/scoring boundaries; this section describes the CV **pipeline shape** consistently with it, not a competing or independent assessment.

---

## 8. Pose-to-Feature Processing

Directly from the confirmed traceability baseline (`PHASE2_REQUIREMENTS_ANALYSIS.md` §8) — reproduced here as an architectural routing table, not re-derived:

| Feature | Relevant Pose(s) |
|---|---|
| Hair | Front + Top of Head |
| Brows | Front + Left/Right 45° (where useful) |
| Eyes | Front + Left/Right 45° + Smile (where useful) |
| Nose | Front + Left/Right Profile + 45° (where useful) |
| Cheeks | Front + Left/Right 45° |
| Jaw | Front + Left/Right Profile + Left/Right 45° |
| Lips | Front + Smile + Profile (where relevant) |
| Chin | Front + Left/Right Profile |
| Skin | Multiple usable views |
| Neck | Front + Left/Right Profile |
| Ears | Left/Right Profile |

Architecturally, the CV/orchestration layer should select relevant evidence per feature using this table rather than sending all seven images into every per-feature analysis operation — both for cost/latency reasons (§23) and because irrelevant views add noise, not signal, to a given feature's measurement set.

`PHASE2_SCORING_SPEC.md` §7 and §12 restate this same routing at scoring-methodology depth — per-pose conceptual contribution (e.g., Front Face as baseline/bilateral signal, profiles as profile-dependent geometry, 45° views as intermediate depth cues, Smile as secondary dynamic evidence, Top of Head as Hair-specific) and, per feature, candidate signals, reliability considerations, and confidence handling. This document's table is the architectural routing summary; the scoring spec is authoritative for what each pose actually measures and how reliably.

---

## 9. Multi-View Evidence Fusion

```mermaid
flowchart LR
    A[Measurements from
multiple relevant poses] --> B[Measurement reliability]
    B --> C[Cross-view consistency /
disagreement assessment]
    C --> D[Feature evidence]
```

The architecture defines this boundary as a **replaceable, configurable component** — a `fusion_strategy` (or equivalent) interface that the orchestrator calls per feature, versioned independently of the orchestrator itself. This remains deliberate: `PHASE2_SCORING_SPEC.md` §9 independently confirms "cross-pose / multi-view fusion measurements" as 🔴 **REQUIRES PHASE 2 VALIDATION**, explicitly restating that this is the same open "multi-view measurement fusion approach" question `PHASE2_REQUIREMENTS_ANALYSIS.md` §9/§19 leaves as unresolved technical design — no fusion algorithm is assumed by either document, and this architecture does not resolve it either.

What the scoring spec **does** define, and this fusion boundary must accommodate, is the surrounding reliability/disagreement handling (`PHASE2_SCORING_SPEC.md` §10, §16):

- **Cross-view agreement is a first-class reliability signal, not an afterthought.** Where a feature can be estimated from more than one pose, large disagreement between those estimates must lower confidence rather than being silently averaged away.
- **Per-pose contribution degrades gracefully.** If one relevant pose contributes poor-quality evidence for a feature that has other relevant poses available, that pose's contribution is down-weighted or excluded per its individual reliability — the whole feature is not excluded merely because one of its several relevant poses is weak.
- **Exact disagreement-range thresholds are unquantified** (`PHASE2_SCORING_SPEC.md` Research/Validation Register item RV-13 — e.g., Eyes/Lips Smile-vs-Front comparison) — natural expression and capture variability make this an empirical question, not one this architecture or the scoring spec settles.

No mathematical fusion algorithm is defined here — this section guarantees the fusion step has a stable, versioned seam the rest of the pipeline can call, populated according to the reliability principles above, without the orchestrator needing to know the fusion strategy's internals.

---

## 10. Scoring Engine Architecture

This section is reconciled directly against `PHASE2_SCORING_SPEC.md`, which now exists and is authoritative for scoring methodology boundaries. This document does not restate the spec's content in full — it defines how the scoring engine fits architecturally into the orchestrator (§6) and the rest of the pipeline, using the spec's own conceptual pipeline and data contract rather than an independently invented one.

### 10.1 Scoring Pipeline (per `PHASE2_SCORING_SPEC.md` §8)

```mermaid
flowchart TD
    A[Landmark / Visual Measurement Extraction — DETERMINISTIC] --> B[Measurement Quality / Confidence Assessment — DETERMINISTIC]
    B --> C[Per-Feature Signal Selection — DETERMINISTIC]
    C --> D[Signal Normalization — DETERMINISTIC]
    D --> E[Feature Score Computation — DETERMINISTIC, formula TBD]
    E --> F[Feature Confidence Computation — DETERMINISTIC]
    F --> G[Overall Score Aggregation — DETERMINISTIC, weights TBD]
    G --> H[Overall Confidence Computation — DETERMINISTIC]
    H --> I[LLM Explanation / Narrative — AI/LLM, explanatory only]
```

Every stage through Overall Confidence Computation is DETERMINISTIC, consistent with — and an extension of — Phase 1's existing deterministic/generative split (`ARCHITECTURE.md` §6, §13). Only the final narrative stage is AI/LLM, and it explains the score, it does not (re)generate it (§11 of this document, ADR-P2-04).

### 10.2 Score Meaning (Confirmed, Carried Forward — Not Reopened)

The overall score represents facial harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing; it must never be labeled Beauty/Attractiveness/Golden-Ratio/Medical/Health. Feature-level scores are feature-appropriate rather than identical across all eleven areas. Both are fixed product decisions (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11, `PHASE2_PRD.md` §15) that `PHASE2_SCORING_SPEC.md` itself treats as non-reopened constraints (its own §4) — this architecture does the same.

### 10.3 Report Feature vs. Numerically Scorable Feature (structural distinction, per `PHASE2_SCORING_SPEC.md` §12/§16)

The architecture must represent two independent axes, not one:

- **Report feature** — one of the fixed eleven; always present, always receives qualitative analysis, regardless of scoring outcome.
- **Numerically scorable feature** — a report feature for which a validated, responsible, reproducible numeric scoring methodology exists at all. This is decided **once per feature**, at the methodology level, via the scoring spec's Research/Validation Register (§26 of that document) — not re-decided per individual analysis.

Within a numerically scorable feature, an individual analysis can still fail to produce a score for a different reason — **per-instance insufficient evidence** (this particular analysis's image quality, occlusion, or cross-view disagreement isn't sufficient this time). Both cases collapse to "no numeric score for this feature" for that analysis, but the architecture must be able to distinguish *why*, since they have different implications (a structurally non-scorable feature will never have a score under the current methodology; an insufficient-evidence feature might, on a better capture).

`PHASE2_SCORING_SPEC.md` §12/§26 flags **Hair, Skin, and Ears** as the features currently most likely to require the numeric-score-unavailable treatment, based on its per-feature measurement-category feasibility assessment — this is a flagged candidate list, not a decided outcome; validation work may show others need it too, or that these three are ultimately supportable. This architecture does not prejudge that outcome either.

**Hard rule, carried forward as an architectural invariant:** the system must never generate a fabricated measurement or placeholder numeric score to "complete" a score set — neither to cover structural non-scorability nor per-instance insufficient evidence.

### 10.4 Scoring Data Contract (conceptual, per `PHASE2_SCORING_SPEC.md` §25)

```
overall_score
overall_confidence
overall_score_contributing_features   (which numerically scorable features fed the overall score)
scoring_version

feature_scores:
  {feature}: {
    scoring_status,       # structurally-non-scorable | scorable-with-score | scorable-insufficient-evidence (exact enum: implementation detail)
    score,                # present only per scoring_status; null otherwise — never a fabricated placeholder
    confidence,
    signals,               # candidate signals actually used
    measurements_used,
    poses_used,             # which of the 7 poses contributed usable evidence
    explanation_inputs      # structured contributing-observations data for the LLM narrative stage
  }
```

All eleven feature keys are always present in this structure — mirroring the always-present eleven report sections — but a given feature's `score` is not guaranteed to be populated. This is explicitly conceptual (per the scoring spec's own framing); exact schema is `PHASE2_DATABASE.md`/`PHASE2_API_SPEC.md` work, not defined here.

### 10.5 Confidence Model (per `PHASE2_SCORING_SPEC.md` §15)

Confidence is a **separate concept from the score itself**, never conflated with or folded into the numeric score value — a feature can have a moderate score with high confidence (strong, consistent evidence) or a moderate score with low confidence (weak or conflicting evidence that happens to average to a moderate value), and the architecture must be able to represent both distinctly. Confidence conceptually depends on: image quality of the relevant pose(s), pose-angle accuracy, landmark-detection confidence, number of relevant usable views actually available, cross-view agreement, and feature-specific measurement-stability considerations (§12 of the scoring spec, per feature).

🔵 Proposed conceptual confidence levels (High/Medium/Low) are illustrative only — no numeric thresholds are defined; those require empirical calibration (scoring spec Research/Validation Register item RV-09) and are explicitly 🔴 TBD.

### 10.6 Overall Score Aggregation (per `PHASE2_SCORING_SPEC.md` §13)

- **Not every numerically scorable feature automatically contributes.** The overall score draws only from validated scoring dimensions genuinely relevant to harmony/symmetry/proportions/feature balance — meeting the numeric-scoring bar (§10.3 above), not merely existing as a report section. Whether e.g. Hair, Skin, Neck, or Ears contribute is explicitly 🔴 **REQUIRES RESEARCH/CALIBRATION** per scoring-spec Research/Validation Register items RV-15/RV-16, not assumed either way.
- **No default equal-weighting is assumed.** Whether every contributing feature is weighted equally, or some more than others (e.g., higher-confidence geometric features like Jaw/Nose vs. lower-confidence appearance-based features like Skin), is 🔴 TBD — REQUIRES CALIBRATION.
- **Reliability-aware contribution is the proposed direction**, not a fixed formula: a low-confidence feature should not contribute with the same strength as a high-confidence one; the exact mechanism (down-weighting vs. exclusion vs. hybrid) remains 🔵 proposed, not fixed.

### 10.7 Normalization Boundaries (per `PHASE2_SCORING_SPEC.md` §11)

Proposed conceptual approach only, no formula fixed:

- **Face-relative normalization** — raw distances/dimensions expressed relative to an in-image reference so camera distance/scale don't distort the signal; standard practice, does not require an external reference dataset.
- **Bilateral-difference normalization** — left/right differences expressed as a proportion of a reference measurement, not an absolute pixel/unit difference.
- **Bounded transformation** — a normalized measurement is mapped into a bounded range (conceptually ~0–1) before contributing to a score, so no single extreme measurement dominates unpredictably. The exact mapping function is 🔴 TBD.
- **Measurement-quality weighting** — a lower-reliability signal should contribute less than a higher-reliability signal of the same conceptual type; the exact weighting mechanism is 🔴 TBD.

### 10.8 Score Range and Presentation — Genuinely Open, Not Architecture's to Decide

`PHASE2_SCORING_SPEC.md` §14/§27 recommends but does not confirm a 0–100 scale, and flags as open product decisions (not reopened here, only carried forward): the insufficient-evidence presentation behavior (labelled state vs. omission vs. other), whether confidence levels are shown to end users at all, and how a structurally non-scorable feature is communicated in the UI. This architecture's data contract (§10.4) is deliberately shaped to support any of these outcomes without a schema-level rework, rather than presuming one.

### 10.9 What Remains Explicitly Not Invented

Formulas, weights, thresholds, normalization functions, confidence-level numeric thresholds, calibration datasets, and per-feature/overall-score participation decisions are **not** invented here or in the scoring spec itself — they are tracked as open Research/Validation Register items within `PHASE2_SCORING_SPEC.md` §26 (e.g., RV-09 confidence thresholds, RV-13 cross-view disagreement ranges, RV-15 per-feature scorability, RV-16 overall-score relevance) and Open Product Decisions §27, not as a gap blocking this document's existence (see §30, §32 below for how this affects readiness).

---

## 11. LLM / Generative Analysis Architecture

Preserves Phase 1's deterministic/generative split (`ARCHITECTURE.md` §6, `CLAUDE.md` §6). The LLM layer may receive: questionnaire context, validated measurements, fused feature evidence, feature scores where available, confidence, pose references, and explanation inputs from the scoring engine (§10.4). It produces: detailed explanations, personalized narrative, general/cosmetic recommendations, and report text.

**The LLM must not:** invent measurements, assign or override scores, fabricate a missing feature score, or produce medical/clinical claims — extending the same non-clinical boundary already governing Phase 1's report content, now applied to the added scoring and Before/After surfaces (`PHASE2_REQUIREMENTS_ANALYSIS.md` §13).

### 11.1 Existing Implementation

✅ Phase 1's confirmed direction is a **self-hosted open-source LLM** (`ARCHITECTURE.md` §4.6, §13). This document does not select a new provider. It records, per `CLAUDE.md` open item 8, that this diverges from what was discussed with the client during scoping ("OpenAI Vision"/similar) and that this has **not yet been reconfirmed with the client** — Phase 2's larger generative workload (richer narrative + Before/After) amplifies the importance of resolving this before implementation, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §28 item 10a. This is a client-communication risk, not a technical one, and is carried into §29/§30 below rather than resolved here.

---

## 12. Enriched Report Architecture

```mermaid
flowchart TD
    Q[Questionnaire Answers] --> S[Structured Report Data]
    O[Original Pose Evidence] --> S
    M[Measurements] --> S
    FE[Feature Evidence] --> S
    FS[Feature Scores where available] --> S
    C[Confidence] --> S
    OS[Overall Score] --> S
    CR[Feature Crops / Visual Evidence] --> S
    BA[Before/After Assets where generated] --> S
    S --> R[Report Renderer]
    R --> W[Web Report]
    R --> P[Branded PDF]
```

All eleven feature areas remain fixed and always present, exactly as in Phase 1 (`ARCHITECTURE.md` §4.6, `DATABASE.md` §5.4 Notes). Separation of concerns is preserved and extended along Phase 1's existing document boundaries: `REPORT_TEMPLATE.md` owns content logic, `REPORT_DESIGN_SPEC.md` owns visual presentation, `DATABASE.md` owns the `analysis_content`/scoring schema, `REPORT_DATA_MAPPING.md` owns field-path wiring. This document does not redesign report content — those three documents receive their own Phase 2 updates later (§27, §31).

`facial_analyses` remains the single content-bearing record (`DATABASE.md` §5.4, §12) — Phase 2 does not introduce a parallel Report table; new content (scores, pose-tagged evidence, generated-asset references) extends the existing JSONB content and/or adds narrowly-scoped new columns/tables, which is Phase 2 database work, not this document's.

---

## 13. Feature-Specific Visual Evidence

```mermaid
flowchart LR
    A[Original Pose] --> B[Relevant Region Selection]
    B --> C[Feature Crop / Annotation
where appropriate]
    C --> D[Derived Asset]
    D --> E[Report Section]
```

Examples (illustrative, not exhaustive): Eyes → eye-region crop; Nose → front/profile evidence; Jaw → profile evidence; Hair → front/top evidence; Ears → profile evidence — directly following the pose-to-feature table in §8.

Asset categories are kept structurally distinct (§5.2): **original** (as captured), **derived** (crops/annotated evidence computed from an original), **generated** (AI-produced, Before/After only). Exact crop coordinates, annotation algorithms, and visual style are not defined here — those belong to the CV implementation and `REPORT_DESIGN_SPEC.md`'s Phase 2 update.

---

## 14. Radar / Harmony Chart Architecture

```mermaid
flowchart LR
    A[Scoring Engine] --> B[Applicable Feature Scores]
    B --> C[Chart Data Adapter]
    C --> D[Radar / Harmony Visualization]
```

The chart is a pure consumer of scoring-engine output — it never computes a score itself. Per `PHASE2_SCORING_SPEC.md` §20, the chart's underlying data must be exactly one normalized score per **numerically scorable** feature (§10.3 above) — not automatically all eleven report areas; a structurally non-scorable feature or one with per-instance insufficient evidence contributes no numeric value, and no missing value may be fabricated to fill an axis. The scoring version that produced the displayed values must travel with the chart data for traceability.

Whether the chart dynamically resizes its axis set or displays a visibly "unavailable" placeholder axis is a **later report-design decision**, per the scoring spec's own framing (its §20) — this document does not decide it either, only guarantees the data layer can support whichever choice is made.

**Payment behavior (confirmed, unchanged mechanism):** pre-payment, the chart is shown only as a locked/blurred preview; the overall score alone may be shown as part of the pre-payment teaser; the full chart and all feature-level scores are available only post-payment — using Phase 1's existing webhook-exclusive unlock, not a new gating mechanism (`PHASE2_PRD.md` §8/§15, `ARCHITECTURE.md` §10).

---

## 15. AI Before/After Architecture

```mermaid
flowchart TD
    A[Original Validated Image] --> C[Before/After Generation Service]
    B[Approved Cosmetic Recommendation] --> C
    C --> D[Generated Simulation]
    D --> E[Validation / Safety /
Failure Handling]
    E --> F[Generated Asset Storage — R2 generated/]
    F --> G[Report]
```

This is architecturally **independent** of the scoring pipeline (§10) — Before/After eligibility is driven by whether a feature has a meaningful, visualizable, non-clinical cosmetic recommendation (§8 of `PHASE2_PRD.md`), not by whether that feature has a numeric score.

### 15.1 Confirmed Constraints (reproduced as hard architectural requirements, not guidelines)

- Original image is never modified; generated image is stored separately (§5.2's `generated/` category).
- Generated image is clearly, visibly distinguishable from the original and labeled AI-generated/simulated/illustrative — never presented as a guaranteed outcome.
- Generated asset stays correctly associated with the owning user and analysis.
- Identity preservation is attempted "as appropriate as technically feasible" — not guaranteed.
- The system avoids unrelated/unrequested facial changes.
- **A failed generation attempt must not corrupt the underlying analysis or report** — enforced by keeping Before/After as a branch off the orchestrator's output (§6.1 diagram: it consumes the finished report's recommendations, it does not sit in the report's critical path).
- Not all 11 features require a Before/After transformation — selective, per confirmed scope.

### 15.2 Not Decided Here

🔴 Image-generation model, provider, hosting approach (API vs. self-hosted), diffusion architecture, or supporting infrastructure — explicitly deferred, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §12/§19.

---

## 16. Asynchronous Processing / Job Architecture

Phase 2's workload — seven-image CV processing, multi-view fusion, scoring, richer LLM generation, Before/After generation, PDF generation — is substantially larger than Phase 1's single-image, single-generation pipeline.

### 16.1 Recommendation

🔵 **PROPOSED:** treat the orchestrator's stages (§6.1) as an asynchronous, create-then-poll job, extending — not replacing — the pattern `API_SPEC.md` already established for Phase 1's analysis endpoint (`POST /api/v1/analysis` + polling, per `API_SPEC.md` §2 "Scalability" row). Phase 1 already runs this synchronously within a single request/response cycle for one image; Phase 2's seven-image, multi-stage workload is large enough that this is where Phase 1's own explicitly-anticipated evolution (`ARCHITECTURE.md` §12: "move the LLM invocation off the synchronous request path") most plausibly becomes necessary rather than merely future-proofed.

```mermaid
flowchart LR
    A[Analysis Requested] --> B[Analysis Job]
    B --> C[CV Processing]
    C --> D[Scoring]
    D --> E[Report Generation]
    E --> F[Before/After Generation]
    F --> G[PDF Generation]
    G --> H[COMPLETED]
```

### 16.2 Why / Whether a Queue Is Actually Needed

- **Why:** seven parallel-or-sequential CV runs, a scoring pass, an enriched LLM call, and one-or-more image-generation calls per analysis is enough sequential/parallel work that a single synchronous request handler becomes a poor fit — timeouts, retry granularity, and independent scaling of the generative (LLM/image-gen) workload from the deterministic (CV) workload all argue for decoupling.
- **Does Phase 2 MVP truly require a dedicated queue (Redis/BullMQ/RabbitMQ)?** 🔴 Not established by this document. A simpler alternative — background tasks within the existing FastAPI process (e.g., `BackgroundTasks` or a lightweight in-process async job runner), polling the same way Phase 1 already does — may be sufficient for Phase 2 MVP volume and should be evaluated first, consistent with `CLAUDE.md` §16's explicit instruction not to introduce queueing infrastructure preemptively in Phase 1 and its "measure before optimizing" principle, which this document extends to Phase 2 rather than assuming a queue is required on day one.
- **If load, Replit resource constraints, or generation latency make an in-process approach infeasible** (see §24), a dedicated queue becomes the fallback — marked here as:

🔵 **PROPOSED (conditional):** External queue (e.g., Redis-backed) for the CV/LLM/Before-After/PDF stages, adopted only if in-process background processing proves insufficient under real Phase 2 load — not adopted by default.

---

## 17. Analysis State Model

Conceptual lifecycle, mapped onto Phase 1's existing `facial_analyses.status` enum wherever possible rather than inventing a parallel state machine:

```mermaid
stateDiagram-v2
    [*] --> QUESTIONNAIRE
    QUESTIONNAIRE --> CAPTURING
    CAPTURING --> CAPTURE_COMPLETE: all 7 poses VALID
    CAPTURE_COMPLETE --> ANALYSIS_PENDING
    ANALYSIS_PENDING --> ANALYZING: orchestrator begins (capture set frozen)
    ANALYZING --> REPORT_GENERATING
    REPORT_GENERATING --> READY_LOCKED: analysis_content complete, pre-payment
    READY_LOCKED --> UNLOCKED: Stripe webhook confirms payment
    ANALYZING --> FAILED
    REPORT_GENERATING --> FAILED
    FAILED --> ANALYZING: retry
```

`CAPTURING`/`CAPTURE_COMPLETE`/`ANALYSIS_PENDING` are new, pre-`facial_analyses` states describing the seven-pose capture flow (§3.3) that Phase 1 never needed for a single-photo flow. `ANALYZING` → `REPORT_GENERATING` → `READY_LOCKED`/`UNLOCKED`/`FAILED` map directly onto Phase 1's existing `pending`/`processing`/`completed`/`failed` + `is_unlocked` model (`DATABASE.md` §5.4) — Phase 2 does not need a structurally different unlock mechanism, only a richer definition of what "processing" contains internally (§6).

---

## 18. Payment Architecture

**Unchanged mechanism.** Stripe checkout + webhook-exclusive unlock is preserved exactly as-is (`ARCHITECTURE.md` §4.7, §10; `DATABASE.md` §5.5). Phase 2 only changes what content sits behind the existing gate:

| Content | Pre-payment | Post-payment |
|---|---|---|
| Overall score | May be visible (teaser) | Visible |
| Feature-level scores | Locked | Visible |
| Radar/harmony chart | Locked/blurred preview | Full chart |
| Before/After visualization | Locked/blurred preview | Full visualization |
| Full enriched report | Follows existing Phase 1 unlock behavior | Unlocked |

No new payment provider, no new checkout flow, no change to the webhook-verification rule that a client-side redirect is never sufficient proof of payment (`ARCHITECTURE.md` §10, `TESTING_PLAN.md` §7).

---

## 19. Dashboard Compatibility

**Preserved as-is.** Phase 2 analyses continue to appear in the same authenticated user's report history via the existing `GET /api/v1/reports` listing (`ARCHITECTURE.md` §4.9, `TASKS.md` TASK-11.1 — "no new backend surface is created for the dashboard"). No confirmed Phase 2 requirement calls for the dashboard to visually distinguish a Phase 1-style analysis from a Phase 2 seven-pose analysis; unless product direction says otherwise, the dashboard should treat every analysis uniformly and this document does not introduce a distinction that hasn't been requested.

---

## 20. Security / Privacy Architecture

Extends Phase 1's existing security posture (`ARCHITECTURE.md` §9, `CLAUDE.md` §14) rather than replacing it:

- **Authenticated + analysis + pose-image + generated-asset ownership:** every new Phase 2 resource type (pose image, derived crop, generated Before/After asset) follows the same "re-verify `user_id` ownership server-side on every read, never trust a client-supplied identifier" rule already enforced for Phase 1 resources.
- **Private storage / access authorization:** all new asset categories live under the same brokered-R2-access pattern as existing images/PDFs (§5.3) — no new public or semi-public access path is introduced.
- **Payment-gated report access:** unchanged (§18).
- **Original/generated separation:** structural, not just logical (§5.2, §15.1) — reduces the chance of an access-control bug accidentally exposing a generated asset as if it were an original or vice versa.
- **Upload validation / malicious-upload protection:** the existing file-type/size/basic-content validation (`ARCHITECTURE.md` §9) now runs seven times per analysis instead of once — no change in kind, an increase in volume (relevant to §23 rate-limiting).
- **Sensitive image handling:** facial photos remain sensitive personal data; Phase 2's default posture (minimal retention, restricted access, absent a confirmed policy) is unchanged from Phase 1's existing default (`ARCHITECTURE.md` §9).
- **Logging hygiene:** extends §25 below — no raw images, no full generation prompts, no private asset URLs in logs.

🔴 **Retention/consent policy remains unresolved** — inherited directly from Phase 1's own open item, now amplified by seven originals plus derived plus generated assets per analysis (`PHASE2_REQUIREMENTS_ANALYSIS.md` §17/§18). Marked **TBD — PRODUCT / LEGAL DECISION**, not invented here.

---

## 21. Failure Handling

| Failure | Handling principle |
|---|---|
| Individual pose upload failure | That pose slot alone is REJECTED; the other six are unaffected (§3.3) |
| Pose validation failure | Actionable rejection reason; slot stays incomplete; no impact on other slots |
| Image-quality rejection | Same as above |
| Storage failure | Upload/generation treated as failed; no orphaned DB row referencing a missing R2 object (§5.3) |
| CV processing failure (single pose) | 🔵 **PROPOSED:** if enough other poses still support a given feature (§8), that feature's analysis can proceed on reduced evidence with lower confidence rather than failing the whole analysis — this graceful-degradation posture is proposed, not confirmed, and should be validated against actual scoring-spec confidence semantics once that document exists |
| Measurement extraction failure (all relevant poses for a feature) | That feature's `scoring_status` reflects insufficient evidence (§10.3/§10.4); the written qualitative analysis for that feature still exists, drawing on whatever evidence remains, per the confirmed "not every feature needs a score" rule |
| Low-confidence evidence | Surfaced as low confidence, not hidden and not silently upgraded |
| Scoring failure | Overall score aggregation excludes the failed feature (§10.6); does not block report generation |
| LLM failure | Retryable independent of CV/scoring, per Phase 1's existing retry-semantics distinction (§7, §11) |
| Before/After generation failure | **Must not** invalidate the underlying facial analysis or report (§15.1) — this is a confirmed hard requirement, not a preference |
| PDF generation failure | On-screen report remains viewable independent of PDF export, unchanged from Phase 1 (`ARCHITECTURE.md` §10) |
| Payment/webhook failure | Unchanged from Phase 1 — no partial/inconsistent unlock state is ever visible (`ARCHITECTURE.md` §10) |

**Core rule carried through every row above:** a single unsupported feature score, or a single failed generation, degrades that one part of the report — it never invalidates the rest.

---

## 22. Idempotency / Retry Model

Operations that should be safely retryable: image validation, CV extraction (per pose), scoring, LLM report generation, Before/After generation, PDF generation — the same retryability principle Phase 1 already applies to its LLM and PDF stages (`ARCHITECTURE.md` §10, `DATABASE.md` §5.6 Notes), extended to the new stages.

Retries must avoid:

- **Duplicate generated assets** — a retried Before/After or CV run should not leave two competing assets both marked as current; the pattern Phase 1 already uses for `report_files` (multiple rows allowed, latest-successful is authoritative via `(facial_analysis_id, created_at DESC)`, `DATABASE.md` §5.6) is a reasonable model to extend, but the exact schema is Phase 2 database work.
- **Duplicate analysis records** — re-invoking the orchestrator for an analysis already `processing` should resume/no-op, not spawn a second `facial_analyses` row for the same capture set.
- **Duplicate payment unlocks** — unaffected by any of this; Phase 1's webhook-idempotency pattern (`DATABASE.md` §5.5 partial-unique constraint) is untouched.
- **Inconsistent scoring versions** — a retried scoring pass must not silently mix output from two different `scoring_version`s within the same analysis; the version travels with the whole scoring run, not per-feature.

Exact database implementation (unique constraints, idempotency keys) is not defined here.

---

## 23. Performance / Cost Considerations

Phase 2 substantially increases workload versus Phase 1's single-image pipeline:

- 7 images instead of 1 → 7× CV invocations (before considering fusion overhead)
- Multi-view fusion adds a new computation stage with unknown cost until a fusion strategy exists (§9)
- Larger LLM context (multi-pose evidence + scores + questionnaire) versus Phase 1's single-image context
- Image generation (Before/After) adds a new, likely latency-heavy stage per eligible feature
- Larger reports (more imagery, crops, chart, Before/After pairs) increase PDF-generation complexity
- More stored assets per analysis increase storage volume materially (§5, §20)
- If the LLM runtime remains self-hosted, local/self-hosted model latency — already an **unvalidated, flagged risk in Phase 1** (`ARCHITECTURE.md` open items, `CLAUDE.md` open item 2, `TASKS.md` TASK-8.6/TASK-13.3) — is directly amplified by Phase 2's larger generative workload, not newly introduced by it.

🔴 No performance SLAs are invented here. Current known limitation: Phase 1's local-LLM-on-Replit feasibility was already unvalidated before Phase 2's added load; if Phase 1's own performance testing (`TESTING_PLAN.md` §11) has not yet closed that gate, Phase 2 inherits it as a **higher-severity version of the same open risk**, not a new one. Likely bottlenecks: LLM inference latency, image-generation latency, and seven-image CV throughput — all require measurement once the underlying implementations exist, not before.

---

## 24. Replit Deployment Considerations

Phase 1's deployment target is Replit, with Next.js frontend, FastAPI backend, and an optionally-self-hosted open-source LLM runtime all inside one Replit deployment, backed by external PostgreSQL/R2 (`ARCHITECTURE.md` §11).

### 24.1 Separating Concerns for Phase 2 Load

| Workload | Phase 1 Location | Phase 2 Consideration |
|---|---|---|
| Web application hosting (Next.js + FastAPI) | Replit | Unchanged — remains the orchestration/API surface |
| CV processing (MediaPipe/OpenCV) | Replit (inline) | 7× the Phase 1 volume per analysis; CPU-bound — feasibility on Replit's standard tiers at Phase 2 volume is 🔴 **unvalidated**, an extension of the same class of risk already flagged for the LLM (below) |
| LLM processing | Replit (inline, if self-hosted) | Already an **explicitly unvalidated Phase 1 risk** (`ARCHITECTURE.md` open items); Phase 2's richer, multi-pose-aware prompts make this materially more acute, not newly created |
| Image generation (Before/After) | Does not exist in Phase 1 | 🔴 **New, unvalidated** — no assumption is made here about whether this can run on Replit at all; depends entirely on the not-yet-selected provider/approach (§15.2) |
| Asset storage | Cloudflare R2 (external, already decoupled from Replit) | Unaffected — R2 already scales independently of Replit compute |

### 24.2 Architectural Position

🔵 **PROPOSED, not decided:** if CV, LLM, and/or image-generation workloads prove infeasible on Replit's standard tiers at Phase 2 volume — which is plausible given that the LLM feasibility question was already open before Phase 2 — some or all of these workloads may need to move to an external worker/service, reached from the Replit-hosted backend the same way R2 already is (an external dependency reached over the network, not co-located compute). This is recorded as an **architectural option and risk**, not a provider selection; no such external service is chosen here.

Background jobs, request timeouts, and concurrency all interact with this decision (§16) — a queue/background-job design that assumes co-located compute would need revisiting if any stage moves off-Replit.

---

## 25. Observability

Conceptual logging/tracing dimensions for Phase 2 stages: `analysis_id`, `user_id` (where safe), pose type, validation stage, CV stage, `scoring_version`, report-generation stage, Before/After generation stage, payment state, failure reason, and per-stage processing duration — extending Phase 1's existing logging hygiene rules (`CLAUDE.md` §14, `ARCHITECTURE.md` §9) to the new stages rather than replacing them.

**Never logged:** raw images, sensitive questionnaire answers, full AI prompts, private asset URLs, secrets — unchanged from Phase 1.

---

## 26. Phase 2 Component Map

| Component | Phase 1 Status | Phase 2 Action | Responsibility |
|---|---|---|---|
| Frontend | Exists | EXTENDED | 7-pose capture UI, scoring/chart UI, Before/After UI |
| Authentication | Exists | UNCHANGED | Session-cookie identity |
| Questionnaire | Exists | UNCHANGED | 23-question branching context |
| Capture UI | Exists (single photo) | EXTENDED → effectively rebuilt UI, same underlying auth/ownership model | 7-pose guided capture |
| Upload API | Exists (single image) | EXTENDED | Per-pose upload, replace/remove, progress |
| Validation | Exists (basic) | EXTENDED | + pose-correctness, + image-quality depth |
| Storage | Exists (R2) | EXTENDED | + derived/generated asset categories |
| CV Engine | Exists (frontal only) | EXTENDED | Per-pose landmark/measurement extraction |
| Multi-view Processor | Does not exist | NEW | Fusion across relevant poses per feature |
| Scoring Engine | Does not exist | NEW | Overall + feature scores, confidence |
| LLM Analysis | Exists | EXTENDED | Multi-pose, score-aware narrative |
| Before/After Generator | Does not exist | NEW | Selective cosmetic visualization |
| Report Builder | Exists | EXTENDED | + scores, crops, Before/After |
| PDF Renderer | Exists | EXTENDED | Richer content, same rendering contract |
| Stripe | Exists | UNCHANGED | Payment gating |
| Dashboard | Exists | UNCHANGED | Report history |
| Database | Exists | EXTENDED (Phase 2 doc, not this one) | Pose-tagged images, scoring fields, generated-asset entities |
| Deployment | Exists (Replit) | AT RISK / possibly EXTENDED | See §24 |

---

## 27. Data Flow Diagrams

**A. Seven-pose capture**

```mermaid
flowchart LR
    U[User] --> Sel[Select pose slot]
    Sel --> Cap[Camera capture or file upload]
    Cap --> Sub[Submit to backend]
    Sub --> Prog[Update N/7 progress]
```

**B. Pose validation**

```mermaid
flowchart LR
    Sub[Submitted image] --> Basic[Basic file validation]
    Basic --> Face[Face detection]
    Face --> Pose[Pose correctness]
    Pose --> Qual[Image quality]
    Qual --> Vis[Pose-specific visibility]
    Vis --> Res{Valid?}
    Res -->|Yes| Ok[VALID]
    Res -->|No| Rej[REJECTED + reason]
```

**C. Multi-pose analysis**

```mermaid
flowchart LR
    Frozen[Frozen 7-pose set] --> CV[Per-pose CV]
    CV --> Fuse[Multi-view fusion per feature]
    Fuse --> Ev[Structured evidence]
```

**D. Scoring**

```mermaid
flowchart LR
    Ev[Structured evidence] --> Sel[Signal selection]
    Sel --> Norm[Normalization]
    Norm --> Feat[Feature scores + confidence]
    Feat --> Ov[Overall score + confidence]
```

**E. Report generation**

```mermaid
flowchart LR
    Ev[Evidence] --> LLM[LLM narrative]
    Sc[Scores] --> LLM
    Q[Questionnaire] --> LLM
    LLM --> Content[analysis_content]
    Content --> Render[Report renderer]
    Render --> Web[Web report]
    Render --> PDF[PDF]
```

**F. Before/After generation**

```mermaid
flowchart LR
    Orig[Original image] --> Gen[Generation service]
    Rec[Approved recommendation] --> Gen
    Gen --> Val[Safety / validation]
    Val --> Store[Generated asset storage]
    Store --> Report[Report]
```

**G. Payment / unlock**

```mermaid
flowchart LR
    Report[Locked report] --> Checkout[Stripe Checkout]
    Checkout --> Webhook[Stripe webhook]
    Webhook --> Unlock[is_unlocked = true]
    Unlock --> Full[Full report + chart + Before/After]
```

---

## 28. Architectural Decisions

| ID | Decision | Status | Rationale | Source | Impact |
|---|---|---|---|---|---|
| ADR-P2-01 | Seven-pose capture extends the existing single-image analysis model rather than replacing it structurally | CONFIRMED | Phase 1 preservation principle; seven poses are additive input, not a new product concept | `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 | Capture UI, upload API, validation pipeline |
| ADR-P2-02 | Original and generated assets are stored and access-controlled separately | CONFIRMED | Explicit Before/After requirement | `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 | Storage architecture (§5) |
| ADR-P2-03 | Scoring remains deterministic (rule/measurement-based) and explicitly versioned; the deterministic pipeline shape is confirmed by `PHASE2_SCORING_SPEC.md` §8, but its formulas/weights remain 🔴 TBD pending the spec's own Research/Validation Register | CONFIRMED (pipeline + principle); formulas/weights TBD-pending-research | Prevents arbitrary/unreproducible scores; matches Phase 1's `schema_version`/`prompt_version` pattern | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11; `PHASE2_SCORING_SPEC.md` §5, §8, §24 | Scoring engine contract (§10) |
| ADR-P2-04 | The LLM does not generate, assign, or override numeric scores | CONFIRMED | Explicit constraint separating deterministic scoring from generative narrative | `PHASE2_PRD.md` §15 | LLM prompt/response contract (§11) |
| ADR-P2-05 | Before/After pipeline is architecturally independent from scoring, and its failure cannot invalidate the base analysis | CONFIRMED | Explicit failure-isolation requirement | `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 | Orchestrator design (§6), failure handling (§21) |
| ADR-P2-06 | Multi-view fusion strategy is implemented behind a replaceable, versioned interface rather than hardcoded | PROPOSED | No fusion algorithm is confirmed or should be invented here | `PHASE2_REQUIREMENTS_ANALYSIS.md` §9/§19 | Fusion boundary (§9) |
| ADR-P2-07 | Phase 2 workload is modeled as an asynchronous job (create-then-poll), extending Phase 1's existing analysis-endpoint pattern | PROPOSED | Volume/latency increase makes Phase 1's synchronous handling a poor fit at Phase 2 scale | `ARCHITECTURE.md` §12, this doc §16 | API design, orchestrator |
| ADR-P2-08 | A dedicated external job queue (e.g. Redis-backed) is adopted only if in-process background processing proves insufficient | PROPOSED (conditional) | Avoids preemptive infrastructure per `CLAUDE.md` §16's stated principle | `CLAUDE.md` §16 | Deployment, §16/§24 |
| ADR-P2-09 | Not every one of the 11 features is required to carry a numeric score; overall score aggregates only validated contributing dimensions | CONFIRMED | Explicit scoring requirement | `PHASE2_PRD.md` §15 | Scoring engine, radar chart (§10, §14) |
| ADR-P2-10 | `facial_analyses` remains the single content-bearing record; no parallel Report table is introduced for Phase 2 content | CONFIRMED (continuation of Phase 1 decision) | Avoids content-drift between duplicated stores | `DATABASE.md` §12 | Report architecture (§12) |

---

## 29. Architectural Risks

| Risk | Impact | Likelihood | Mitigation Direction | Status |
|---|---|---|---|---|
| 7-image processing cost (compute + storage) | Higher latency, higher storage spend per analysis | Likely, given 7× volume increase | Measure actual per-pose CV cost early; consider selective pose-to-feature routing (§8) to avoid redundant processing | Open |
| Pose-validation accuracy | Misclassified poses degrade downstream measurement quality | Not established without prototyping | Build pose validation as an isolated, independently testable component before it gates the analysis flow | Open |
| Profile/45°/top-of-head landmark reliability | May be materially less reliable than Phase 1's proven frontal case | Not established | Explicit Phase 2 validation before treating these measurements as production-ready (§7.1) | Open — flagged REQUIRES VALIDATION |
| Multi-view fusion complexity | Poor fusion could produce misleading combined evidence | Not established | Keep fusion behind a versioned, swappable interface (ADR-P2-06); validate against known ground truth before trusting output | Open |
| Scoring calibration | An uncalibrated score could mislead or feel arbitrary to users | High, until Research/Validation Register items are resolved | Do not implement any formula, weight, or threshold until the relevant `PHASE2_SCORING_SPEC.md` §26 Research/Validation Register items (e.g., RV-09 confidence thresholds, RV-13 disagreement ranges) are closed | Open — blocking (§30) |
| Per-feature numeric scorability undetermined | Hair, Skin, and Ears are flagged as candidates for structural non-scorability (`PHASE2_SCORING_SPEC.md` §12/§26 RV-15); treating them as scorable by default would risk a fabricated or unreliable score | Flagged likely for these three, unresolved for all eleven until validated | Complete RV-15 per-feature validation before any feature is treated as numerically scorable in implementation | Open |
| Fairness/bias across demographic variation | Scoring could systematically disadvantage some users | Not established | `PHASE2_SCORING_SPEC.md` §5 states a "bias-aware" principle (no demographic morphology, skin tone, or hair type treated as a scoring disadvantage; no invented "ideal face" targets) and §9 explicitly excludes population-normed/demographic-reference measurement — but empirical fairness validation is not yet performed | Open — inherited from Phase 1's open ethnicity/proportion-norm question; scoring spec sets the principle, not the validation |
| Local LLM latency (self-hosted, amplified by Phase 2) | Slow report generation, poor UX, possible timeouts | Already flagged as high-likelihood in Phase 1 | Validate before/alongside Phase 2 build; consider async job model (§16) to absorb latency | Open — inherited and amplified |
| Replit compute constraints (CV + LLM + image-gen, all at once) | Deployment may not support Phase 2 workload as-is | Not established | Explicit feasibility testing per workload (§24); external worker option kept open, not selected | Open |
| Image-generation latency/cost | Slow or expensive Before/After generation | Unknown — no provider selected | Defer cost/latency analysis until provider evaluation happens (§15.2) | Open |
| Identity preservation in generated images | Users could receive a Before/After that doesn't look like them | Real risk of any face-generation approach | Constrain to conservative, feature-scoped transformations (§15.1) rather than broad reshaping | Open — mitigated by scope constraint, not eliminated |
| R2 storage growth | Seven originals + derived + generated assets per analysis materially increase storage volume/cost over Phase 1 | Likely | Resolve retention policy (§20) as a prerequisite to cost planning | Open — blocked on retention decision |
| PDF generation complexity | Richer report content (scores, chart, Before/After) increases render complexity and failure surface | Likely, proportional to content growth | Keep PDF generation independently retryable, as in Phase 1 (§21) | Open, mitigated by existing retry pattern |
| Failure/retry complexity across more stages | More stages = more places a partial failure can leave inconsistent state | Likely | Explicit per-stage failure/retry rules (§21, §22) rather than one blanket retry policy | Open |

No numeric probabilities are asserted for any risk above; likelihood is described qualitatively only where reasonably inferable from what is already known (e.g., Phase 1's already-flagged LLM latency risk).

---

## 30. Open Technical Decisions

Unresolved and explicitly not solved here. Scoring-related items below are restated from `PHASE2_SCORING_SPEC.md`'s own Research/Validation Register (§26) and Open Product Decisions (§27), not invented by this document:

- Pose classification / pose-estimation implementation
- Pose-angle, blur, lighting, and framing validation thresholds
- Multi-view measurement fusion algorithm (`PHASE2_SCORING_SPEC.md` §9: "cross-pose / multi-view fusion measurements" — 🔴 REQUIRES PHASE 2 VALIDATION)
- Final scoring formulas, per-feature and overall-score weights, and normalization mapping functions (`PHASE2_SCORING_SPEC.md` §11, §13, §26)
- Per-feature numerically-scorable determinations — which of the eleven features have a validated methodology at all (`PHASE2_SCORING_SPEC.md` §26 RV-15; Hair, Skin, Ears flagged as likely candidates for non-scorability, not decided)
- Which numerically scorable features/dimensions are relevant to overall-score aggregation, and their relative weighting (`PHASE2_SCORING_SPEC.md` §13, §26 RV-16)
- Confidence-level numeric thresholds (`PHASE2_SCORING_SPEC.md` §15, §26 RV-09)
- Cross-view disagreement-range thresholds (`PHASE2_SCORING_SPEC.md` §26 RV-13)
- Score range/scale confirmation — 0–100 is recommended, not confirmed (`PHASE2_SCORING_SPEC.md` §14, §27 item 1)
- Insufficient-evidence and non-scorable-feature presentation behavior to end users (`PHASE2_SCORING_SPEC.md` §16, §20, §27 items 2/4)
- Before/After image-generation provider, model, and hosting approach
- Background-job infrastructure choice (in-process vs. external queue) — see ADR-P2-08
- Replit vs. external-worker boundary for CV/LLM/image-generation workloads (§24)
- Asset retention implementation (duration, deletion lifecycle) — blocked on the still-open product/legal retention decision
- Image-generation retry strategy
- Reconfirmation of the AI-service direction (self-hosted LLM vs. what was discussed with the client) — a client-communication item, not a technical one, but it blocks finalizing the LLM-hosting-dependent parts of this architecture (§11.1)

---

## 31. Downstream Document Impact

Not modified now. `PHASE2_SCORING_SPEC.md` already exists and precedes this document in the authority chain (§1.3); it is not a downstream artifact of this architecture. The corrected sequence, reflecting the actual document set in the repository:

```
PHASE2_REQUIREMENTS_ANALYSIS.md
        ↓
PHASE2_BRD.md
        ↓
PHASE2_PRD.md
        ↓
PHASE2_SCORING_SPEC.md
        ↓
PHASE2_ARCHITECTURE.md (this document)
        ↓
PHASE2_DATABASE.md
        ↓
PHASE2_API_SPEC.md
        ↓
Phase 2 updates to REPORT_DESIGN_SPEC.md / REPORT_TEMPLATE.md / REPORT_DATA_MAPPING.md
        ↓
PHASE2_TASKS.md
        ↓
Phase 2 TESTING_PLAN.md updates
        ↓
Implementation
```

`PHASE2_DATABASE.md` and `PHASE2_API_SPEC.md` can now be designed directly against this architecture's reconciled scoring contract (§10.4), itself reconciled against `PHASE2_SCORING_SPEC.md` §25 — no further scoring-specification document is a prerequisite to starting that work (see §32 below).

---

## 32. Implementation Readiness

### 32.1 Settled

Seven-pose capture and its states, any-order completion, progress tracking, pose-validation and image-quality-validation *requirements* (not thresholds), resumable capture, the multi-pose analysis concept, the deterministic/generative split extended to multiple poses, the confirmed scoring and Before/After product meanings, the scoring engine's conceptual pipeline shape and data contract (§10.1, §10.4, reconciled with `PHASE2_SCORING_SPEC.md` §8/§25), the Report-Feature-vs-Numerically-Scorable-Feature structural distinction (§10.3), and full preservation of Phase 1's authentication, questionnaire, payment, dashboard, and PDF systems.

This matches `PHASE2_SCORING_SPEC.md` §30's own readiness assessment, which states its content is already **"sufficient to begin Phase 2 architecture/database/API design"** — this document's scoring sections (§10, §14) are built to satisfy exactly that bar, not to go beyond it.

### 32.2 Configurable / Deferred by Design

Fusion strategy (§9), scoring formulas/weights/normalization mapping (§10.6, §10.7), image-generation provider (§15.2), and background-job infrastructure (§16) are all deliberately built as swappable, versioned interfaces so implementation can proceed on their surrounding structure without waiting on their final internals — directly mirroring `PHASE2_SCORING_SPEC.md` §30's own instruction that downstream design "must remain open/configurable," not finalized, on final formulas/weights, score range, insufficient-evidence presentation, confidence thresholds, and per-feature scorability determinations.

### 32.3 Can Proceed in Parallel

The scoring specification itself is done; what can proceed in parallel with `PHASE2_DATABASE.md`/`PHASE2_API_SPEC.md` work now is the **research/validation and product-decision work the spec identifies as still open**, per its own §26/§27:

- Scoring Research/Validation Register items — e.g., per-feature numeric-scorability validation (RV-15), overall-score relevance determination (RV-16), confidence-threshold calibration (RV-09), cross-view disagreement-range testing (RV-13), contour-detection reliability for Hair/Neck, and the other feature-specific validation items in `PHASE2_SCORING_SPEC.md` §12/§26
- Scoring Open Product Decisions — score range/scale confirmation, insufficient-evidence presentation behavior, confidence-level end-user presentation, non-scorable-feature communication (`PHASE2_SCORING_SPEC.md` §27), routed to product/client ownership
- Pose-validation threshold research/calibration (separate from scoring — image-quality/pose-angle thresholds, `PHASE2_REQUIREMENTS_ANALYSIS.md` §19)
- Image-generation provider evaluation
- Replit feasibility testing for CV/LLM at 7× volume

### 32.4 Blocks Database Design

- Nothing in this document or in `PHASE2_SCORING_SPEC.md` blocks starting `PHASE2_DATABASE.md`. Per `PHASE2_PRD.md` §31.2 and `PHASE2_SCORING_SPEC.md` §30 itself, database/API design may represent unresolved scoring methodology using versioned, configurable contracts (the `scoring_version`/nullable-score/`scoring_status` pattern in §10.4) rather than waiting for finalized formulas.

### 32.5 Does Not Block Database Design

Final scoring formulas/weights, fusion algorithm finalization, per-feature scorability determinations (RV-15), overall-score-relevance determinations (RV-16), score-range confirmation, image-generation provider selection — all can be represented as versioned/configurable fields now and swapped later without a schema rewrite, provided the interface shape in §9/§10/§15 is respected. This directly follows `PHASE2_SCORING_SPEC.md` §30's own explicit readiness criteria.

### 32.6 Blocks Implementation

- Reconfirmation of the AI-service direction with the client (§11.1, §30) — implementation choices premised on which AI service is used should not be finalized until this is resolved, per `PHASE2_PRD.md` §31.2.
- Retention/consent policy — implementation of any deletion/lifecycle logic should not be finalized until this is resolved.
- Finalizing the scoring engine's actual internals (formulas, weights, thresholds, per-feature scorability determinations) before the corresponding `PHASE2_SCORING_SPEC.md` §26 Research/Validation Register items are closed and §27 Open Product Decisions are routed and resolved — consistent with the scoring spec's own statement that it is "not itself an implementation readiness gate for coding the scoring engine's internals," only a sufficient prerequisite to *begin* architecture/database/API design.

### 32.7 Does Not Block Implementation

Everything else in §32.1/§32.2 above may proceed once `PHASE2_DATABASE.md` and `PHASE2_API_SPEC.md` exist.

---

## Consistency Check

1. ✅ Phase 1 working functionality is preserved throughout (§2, §18, §19).
2. ✅ Exactly seven poses are used, named consistently (§3, §8, §27A).
3. ✅ All seven poses are mandatory (§3.1).
4. ✅ Exactly eleven report feature areas remain, named consistently (§8, §12).
5. ✅ Questionnaire remains unchanged (§2, §11).
6. ✅ Original images remain structurally separate from generated assets (§5.2, §15.1, §20).
7. ✅ Scoring remains deterministic in principle, with no formula invented (§10).
8. ✅ LLM does not invent numeric scores (§11, ADR-P2-04).
9. ✅ Not all eleven report sections automatically require numeric scores (§10.3, ADR-P2-09).
10. ✅ Overall score does not automatically aggregate all eleven features (§10.6, ADR-P2-09).
11. ✅ Scoring methodology remains versionable (`scoring_version`, §10.4).
12. ✅ Before/After does not influence scoring — architecturally independent (§15, ADR-P2-05).
13. ✅ Before/After failure does not destroy the base analysis (§15.1, §21).
14. ✅ Payment rules match the PRD (§18).
15. ✅ No unresolved scoring mathematics were invented anywhere in this document (§10, §29, §30).
16. ✅ Replit constraints are acknowledged as an open risk, not assumed away (§24, §29).
17. ✅ No Phase 1 or Phase 2 source document was modified in producing this document.
18. ✅ No application code was modified in producing this document.
19. ✅ `PHASE2_SCORING_SPEC.md` is correctly treated as existing and authoritative throughout (§1.3, §10, §29, §30, §31, §32) — no remaining reference to it as not-yet-created.

### Final Cross-Document Consistency Pass

A dedicated re-check across `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, and this document found **no contradictions** on any point this architecture relies on. In particular: the scoring spec's own §4 explicitly treats the requirements/BRD/PRD's confirmed decisions (score meaning, payment visibility, feature-appropriateness, the eleven feature areas, capture-set immutability) as fixed and non-reopened, and this document does the same; the scoring spec's Open Product Decisions (§27) and Research/Validation Register (§26) are narrower, newer questions that only became visible at scoring-methodology depth — they refine, rather than conflict with, the upstream documents. No discrepancy was found and silently resolved; none remains to report.

---

## Summary

**1. Architecture sections created:** All 32 requested sections plus a consistency check, covering capture, validation, storage, orchestration, CV, fusion, scoring, LLM, reporting, visual evidence, chart, Before/After, async processing, state model, payment, dashboard, security, failure handling, idempotency, performance, deployment, observability, component map, data-flow diagrams, ADRs, risks, open decisions, downstream impact, and implementation readiness.

**2. Existing Phase 1 components preserved:** Authentication, questionnaire, Stripe payment gating, dashboard, report history, PDF download, and the `facial_analyses` single-source-of-truth content model — all UNCHANGED (§2). The Cloudflare R2 storage **technology** is unchanged, but its **usage/data organization is EXTENDED**, not unchanged, to cover seven originals, derived crops, and AI-generated assets per analysis (§5, §2 component table). The deterministic-CV/generative-LLM separation is preserved as a principle but its scope is EXTENDED from one image to seven pose-tagged images (§7).

**3. Phase 2 components introduced:** Multi-pose analysis orchestrator, per-pose validation pipeline, scoring engine, multi-view fusion boundary, Before/After generation pipeline, and expanded storage asset categories — all NEW (§2, §26).

**4. Seven-pose capture/validation architecture:** Defined with conceptual per-pose states, resumability, replace/remove semantics, and a post-analysis immutability boundary enforced at the orchestrator (§3, §4).

**5. Multi-pose CV architecture:** Extends Phase 1's proven frontal-only MediaPipe/OpenCV pipeline per pose, reconciled against `PHASE2_SCORING_SPEC.md` §9's own measurement-category feasibility table; profile/45°/top-of-head reliability and multi-view fusion remain flagged as requiring Phase 2 validation, not assumed proven (§7).

**6. Scoring-engine architecture:** Rebuilt against the actual `PHASE2_SCORING_SPEC.md` — its confirmed deterministic pipeline shape (§8 of that spec), conceptual data contract (§25), the Report-Feature-vs-Numerically-Scorable-Feature structural distinction (§12/§16), and the confidence model (§15) — with every formula, weight, and threshold still explicitly TBD, exactly as the spec itself leaves them (§10).

**7. Enriched-report architecture:** Extends Phase 1's existing content/design/data-mapping document separation; no redesign of report content itself (§12).

**8. Before/After architecture:** An independent, failure-isolated pipeline with hard-required constraints (originals preserved, generated assets labeled and separated, selective feature coverage) and no provider selected (§15).

**9. Storage architecture:** Builds on the verified existing Cloudflare R2 backend; its usage is extended (not left unchanged) to a conceptual originals/derived/generated/reports organization, with no retention policy invented (§5).

**10. Async/job-processing recommendation:** Proposed create-then-poll async model, with external queue infrastructure treated as conditional rather than default (§16, ADR-P2-07/08).

**11. Replit/deployment considerations:** CV, LLM, and image-generation workload feasibility on Replit at Phase 2 volume are each flagged as open, not assumed workable (§24).

**12. Major architectural risks:** Scoring calibration (now tied to specific Research/Validation Register items rather than "spec doesn't exist"), per-feature numeric-scorability uncertainty (Hair/Skin/Ears flagged), pose-validation accuracy, profile/45°/top-of-head reliability, local LLM latency (amplified), Replit compute constraints, R2 storage growth, and identity preservation in generated imagery (§29).

**13. Open technical decisions:** Pose thresholds, fusion algorithm, final scoring formulas/weights, per-feature scorability and overall-score-relevance determinations, confidence thresholds, cross-view disagreement thresholds, score-range confirmation, insufficient-evidence presentation, image-generation provider, queue infrastructure, Replit/external-worker boundary, retention implementation, and AI-service client reconfirmation (§30) — all now sourced from `PHASE2_SCORING_SPEC.md`'s own Research/Validation Register and Open Product Decisions where scoring-related, not invented by this document.

**14. Confirmation — no scoring formulas/weights/thresholds were invented:** Confirmed; every such item is explicitly marked TBD and traced to the specific `PHASE2_SCORING_SPEC.md` §26/§27 item that leaves it open, rather than attributed to a nonexistent document (§10, §29, §30).

**15. Confirmation — no other document or application code was modified:** Confirmed; only `docs/PHASE2_ARCHITECTURE.md` was modified in this correction pass. `PHASE2_SCORING_SPEC.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_REQUIREMENTS_ANALYSIS.md`, Phase 1 documents, code, database, APIs, and `TASKS.md` were read for reconciliation but not modified.
