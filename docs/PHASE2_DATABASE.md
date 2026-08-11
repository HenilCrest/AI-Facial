# PHASE2_DATABASE.md
### AI Facial Analysis Platform — Phase 2 Database Design

**Status:** Draft database design — ready for API design; not an implementation artifact
**Legend:** ✅ Confirmed (from upstream documents) · 🔵 Proposed (database-design recommendation, not client-specified) · 🔴 TBD / open decision

---

## 0. Document Purpose and Authority

This document is the **Phase 2 persistence design** for the AI Facial Analysis Platform. It defines tables, columns, relationships, constraints, and indexes at a logical/conceptual level — no SQL, no Prisma/SQLAlchemy models, no migration scripts. It is the direct precursor to that implementation work, exactly as Phase 1's `DATABASE.md` was.

**Authority order consulted (highest first):**
1. `PHASE2_REQUIREMENTS_ANALYSIS.md` — finalized Phase 2 requirements baseline
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md`
5. `PHASE2_ARCHITECTURE.md`

**Phase 1 documents consulted so this design extends, not redesigns, the existing system:** `DATABASE.md`, `ARCHITECTURE.md`, `API_SPEC.md`, `REPORT_DATA_MAPPING.md`, `REPORT_TEMPLATE.md`, `REPORT_DESIGN_SPEC.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `CLAUDE.md`.

**This document does not:** modify code, create migrations, modify Phase 1 `DATABASE.md` or any other existing document, create API endpoints, implement ORM models, implement CV/scoring/image-generation logic, modify `TASKS.md`, or begin implementation.

---

## 1. Phase 1 → Phase 2 Impact Analysis

### A. Existing Phase 1 tables that remain UNCHANGED

| Table | Why unchanged |
|---|---|
| `users` | No Phase 2 requirement touches authentication or identity. |
| `questionnaire_responses` | P2-09 explicitly confirms the 23-question questionnaire is unchanged. |
| `payments` | Stripe webhook-exclusive unlock is explicitly preserved (`PHASE2_REQUIREMENTS_ANALYSIS.md` §14; `PHASE2_ARCHITECTURE.md` §18). |

### B. Existing Phase 1 tables that need to be EXTENDED

| Table | Extension | Why |
|---|---|---|
| `facial_analyses` | New nullable scoring columns, a new nullable `pose_capture_set_id` FK, `uploaded_image_id` becomes nullable, new versioning columns | Remains the single content-bearing record (confirmed non-negotiable, §13 below); must accommodate scoring output and the seven-pose capture model without becoming a second source of truth |
| `report_files` | None structurally required — reused as-is | The richer PDF is still one artifact per analysis with the same retry/versioning lifecycle; no new requirement changes its shape |

`uploaded_images` and `report_files` are **not modified in place** — see §C and §21 for why `uploaded_images` is preserved for legacy Phase 1 rows rather than repurposed for pose capture.

### C. New Phase 2 tables/entities that are genuinely required

| Table | Why it is genuinely new (not absorbable into an existing table) |
|---|---|
| `pose_capture_sets` | A seven-pose capture attempt has its own pre-analysis lifecycle (in-progress → frozen) that does not fit inside `facial_analyses`, which per Phase 1 design is only created once inputs are ready (see §2 for full justification) |
| `pose_images` | Seven independently-stateful slots per capture set, each with validation lifecycle, replace/remove semantics, and R2 references — structurally parallel to `uploaded_images` but multiplied by seven with per-slot identity (`pose_type`) that `uploaded_images` has no concept of |
| `analysis_derived_assets` | Feature-specific crops/annotated evidence have a distinct asset class (derived, not original, not generated) and a lifecycle materially simpler than Before/After generation but still requiring their own ownership/traceability row (see §4) |
| `before_after_assets` | AI-generated Before/After has a genuinely distinct lifecycle — generation status, failure/retry, provider metadata, per-feature association — that neither `pose_images` nor `analysis_derived_assets` can represent without conflating original/derived/generated semantics (see §4, §12) |

No other new tables are introduced. Scoring output, multi-view evidence, and measurement provenance are represented as **extensions to existing JSONB content plus a small number of new scalar columns on `facial_analyses`**, not new tables — see §9 for the full comparison that led to this decision.

### D. Existing fields/relationships Phase 2 can reuse directly

- `facial_analyses.user_id`, `.questionnaire_response_id`, `.status`, `.is_unlocked`, `.unlocked_at`, `.schema_version` — all reused unchanged in meaning.
- `payments` and its relationship to `facial_analyses` — entirely unchanged; Phase 2 content simply sits behind the same gate (`PHASE2_ARCHITECTURE.md` §18).
- `report_files` and its `(facial_analysis_id, created_at DESC)` "latest successful artifact" pattern — reused verbatim as the model for `before_after_assets`' own retry pattern (§12, §17).
- The existing R2-storage-reference-is-an-opaque-application-owned-key pattern (`DATABASE.md` §5.3 Notes) — reused for every new asset table below; no new access pattern is introduced (`PHASE2_ARCHITECTURE.md` §5.3).

### E. Phase 1 assumptions Phase 2 supersedes

| Phase 1 assumption | Phase 2 supersession |
|---|---|
| One `uploaded_images` row feeds one `facial_analyses` row via `uploaded_image_id` (NOT NULL) | A Phase 2 analysis is fed by **seven** validated pose images grouped under one `pose_capture_sets` row; `facial_analyses.uploaded_image_id` becomes nullable and a new nullable `pose_capture_set_id` is added, with exactly one of the two required per row (§21) |
| An image is validated once, independently, with a single `validation_status` | A pose image is validated against two layers (pose-correctness, image-quality) with a richer, structured result per slot (§3) |
| `facial_analyses` is created once its one input image is ready | `facial_analyses` is created only once **all seven** pose slots are `VALID` and the capture set is frozen (§5, §6) — an earlier gate than Phase 1's single-image case |

No new table is invented merely because a JSONB field *could* hold the same data — each new table above is justified by a genuinely distinct lifecycle, ownership path, or query need, per the guidance not to overload JSONB with unrelated lifecycle data. Conversely, scoring, measurement, and fusion data are kept in JSONB rather than exploded into relational tables **because** they lack that distinct lifecycle — see §9, §22.

---

## 2. Seven-Pose Capture Data Model

### 2.1 Is a dedicated capture-session/capture-set entity needed?

**✅ Yes — `pose_capture_sets` is introduced, and here is the justification the task requires:**

The alternative — letting `facial_analyses` itself own the seven pose rows — was evaluated and rejected for one concrete reason: **Phase 1's own established pattern is that `facial_analyses` is created only once its inputs already exist** (`DATABASE.md` §7: "created as soon as a validated image + completed questionnaire exist"). Seven-pose capture is explicitly resumable across sessions *before* any of that readiness exists — a user may have 3/7 poses uploaded, close the browser, and return days later, long before "Start Analysis" is ever pressed. If `pose_images` rows pointed directly at `facial_analyses.id`, a `facial_analyses` row would have to be created speculatively at 0/7 (or 1/7, or any partial count) just to give the pose rows something to reference — which would mean a `facial_analyses` row can exist with no measurements, no analysis content, and no committed intent to analyze, contradicting its Phase 1 meaning as "the record produced by the CV+AI pipeline." That would also complicate the dashboard's existing `(user_id, is_unlocked)` query (`DATABASE.md` §9), which is not designed to filter out incomplete-capture placeholder rows.

`pose_capture_sets` solves this cleanly: it is the direct multi-image analog of `uploaded_images` — a lightweight, independently-created-and-resumable container that `facial_analyses` references once ready, exactly the way `facial_analyses.uploaded_image_id` already references a pre-existing `uploaded_images` row today. This is the **least-disruptive** extension of the existing pattern, not a new architectural concept.

### 2.2 `pose_capture_sets`

**Purpose:** One logical seven-pose capture attempt, owned by an authenticated user, existing independently of (and prior to) any `facial_analyses` row.

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | PK |
| `user_id` | UUID | No | — | FK → `users.id` |
| `status` | TEXT (enum) | No | `'in_progress'` | 🔵 PROPOSED: `in_progress`, `frozen` (see §5) |
| `frozen_at` | TIMESTAMPTZ | Yes | — | Required if `status = 'frozen'` (check) |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |
| `updated_at` | TIMESTAMPTZ | No | `now()` | Bumped on any child `pose_images` mutation |

**Primary Key:** `id`
**Foreign Keys:** `user_id` → `users.id` (ON DELETE RESTRICT, consistent with Phase 1's conservative posture, §8 below)
**Indexes:** `(user_id)`; `(user_id, status)` — directly supports "resume my in-progress capture" (find the authenticated user's `in_progress` set); `(user_id, created_at DESC)` for listing.

### 2.3 `pose_images`

**Purpose:** One row per required pose slot per capture set — exactly seven rows once complete, fewer while in progress. This is the "one current image per pose slot" model (§2.4).

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | PK |
| `pose_capture_set_id` | UUID | No | — | FK → `pose_capture_sets.id` |
| `pose_type` | TEXT (enum) | No | — | ✅ CONFIRMED set: `FRONT_FACE`, `LEFT_PROFILE`, `RIGHT_PROFILE`, `LEFT_45`, `RIGHT_45`, `SMILE`, `TOP_OF_HEAD` |
| `capture_source` | TEXT (enum) | No | — | 🔵 PROPOSED: `camera`, `upload` — per P2-02 |
| `storage_reference` | TEXT | Yes | — | R2 key; null while slot is `PENDING` |
| `mime_type` | TEXT | Yes | — | Mirrors `uploaded_images.mime_type` |
| `file_size_bytes` | INTEGER | Yes | — | `> 0` when present (check); mirrors `uploaded_images` |
| `status` | TEXT (enum) | No | `'PENDING'` | 🔵 PROPOSED, per `PHASE2_ARCHITECTURE.md` §3.3: `PENDING`, `UPLOADED_CAPTURED`, `VALIDATING`, `VALID`, `REJECTED` |
| `validation_details` | JSONB | Yes | — | Structured validation result — see §3.2 |
| `validation_version` | TEXT | Yes | — | Validation methodology/model version that produced `validation_details` (traceability; distinct from `scoring_version`) |
| `rejection_reason` | TEXT | Yes | — | Human-readable summary; structured detail lives in `validation_details` |
| `validated_at` | TIMESTAMPTZ | Yes | — | Set when `status` last transitioned to `VALID` or `REJECTED` |
| `created_at` | TIMESTAMPTZ | No | `now()` | Slot-row creation (may exist at `PENDING` before any image is submitted, if slots are pre-created — 🔵 alternative: rows are created only on first submission; either is compatible with this schema, see §21 open item) |
| `updated_at` | TIMESTAMPTZ | No | `now()` | Bumped on every replace/re-validate |

**Primary Key:** `id`
**Foreign Keys:** `pose_capture_set_id` → `pose_capture_sets.id` (ON DELETE RESTRICT)
**Unique Constraints:** `(pose_capture_set_id, pose_type)` — **exactly one current row per pose slot per capture set** (§2.4)
**Check Constraints:**
- `file_size_bytes IS NULL OR file_size_bytes > 0`
- `status IN ('PENDING','UPLOADED_CAPTURED','VALIDATING','VALID','REJECTED')`
- `status <> 'VALID' OR storage_reference IS NOT NULL`

**Indexes:** `(pose_capture_set_id)`; `(pose_capture_set_id, status)` — supports deriving N/7 progress (§2.5) and "which slots are rejected" queries.

### 2.4 Why "current row per slot," not an append-only attempt log

The confirmed requirements (replace, remove, re-capture, re-upload, resumability) describe **slot state**, not attempt history — nothing in `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 or `PHASE2_ARCHITECTURE.md` §3 asks the product to show a user their previous rejected attempts for a slot. Modeling each pose slot as a single row that is *updated* in place (new `storage_reference`, `status` reset to `UPLOADED_CAPTURED`, `validation_details` cleared) on replace is simpler, matches the `uploaded_images`-style precedent of "the metadata row *is* the current state," and avoids an unnecessary abstraction (an attempt-history table) that no confirmed requirement calls for. If attempt history is later wanted for QA/debugging, it is additive (a new `pose_image_attempts` table) — it does not require restructuring this table.

### 2.5 N/7 Progress — Derived, Not Stored

Per the explicit instruction not to blindly store "3/7" as authoritative state: **progress is always derived** as `COUNT(*) WHERE pose_capture_set_id = ? AND status = 'VALID'` against the seven fixed `pose_type` values. No `poses_completed_count` column is introduced on `pose_capture_sets` — it would be redundant, mutable state that could drift from the `pose_images` rows themselves, which is exactly the kind of denormalization Phase 1 avoided everywhere except the one deliberate, transaction-guarded exception (`facial_analyses.is_unlocked`, `DATABASE.md` §12). A pose-count column has no analogous transactional-consistency justification, so it is not added.

---

## 3. Pose Validation Model

### 3.1 Lifecycle Representation

The `pose_images.status` enum directly represents the conceptual lifecycle from `PHASE2_ARCHITECTURE.md` §3.3:

```
PENDING → UPLOADED_CAPTURED → VALIDATING → VALID
                                        ↘ REJECTED → (replace) → UPLOADED_CAPTURED
```

🔵 **This exact enum naming is a database-design proposal**, not fixed elsewhere — `PHASE2_ARCHITECTURE.md` itself calls its version "illustrative only, not a final enum" (§3.3).

### 3.2 `validation_details` (JSONB) — Conceptual Shape

Stored on `pose_images.validation_details`, populated after each validation attempt. This is **validation RESULT storage** — it records what the validation run found, not the thresholds/methodology that decided it (§3.3).

```
{
  "pose_correctness": { "passed": true|false, "detected_pose": "<pose_type or null>" },
  "face_detected": true|false,
  "single_usable_face": true|false,
  "sharpness": { "passed": true|false },
  "lighting": { "passed": true|false },
  "obstruction": { "passed": true|false, "detail": "<free text, optional>" },
  "framing": { "passed": true|false },
  "pose_specific_regions_visible": { "passed": true|false, "detail": "<free text, optional>" },
  "overall_usable": true|false,
  "rejection_reasons": ["<code or free text>", ...]
}
```

No numeric thresholds appear inside this structure — every sub-check is a pass/fail result *produced by* a threshold decision made elsewhere (application/CV layer), not a threshold value itself. This is why `validation_details` is JSONB (nested, evolves as validation checks are added/refined) rather than one column per check (§22).

### 3.3 Validation Result vs. Validation Threshold/Methodology — Explicit Separation

| Concept | Where it lives |
|---|---|
| **Result** — did *this* image pass sharpness/lighting/framing/etc. | `pose_images.validation_details` (per-row, per-attempt) |
| **Methodology/version** — which validation model/ruleset produced that result | `pose_images.validation_version` (per-row, traceability only) |
| **Threshold values** (blur cutoff, lighting minimum, angle tolerance) | 🔴 **Not represented in the database at all** — these are calibration/technical TBDs per `PHASE2_REQUIREMENTS_ANALYSIS.md` §19, owned by application/CV configuration, not schema. Inventing columns for them would imply they are already decided, which they are not. |

---

## 4. Image / Asset Model

### 4.1 Options Evaluated

| Option | Verdict |
|---|---|
| A. Existing specialized tables only (extend `uploaded_images`) | ❌ Rejected as the sole answer — `uploaded_images` has no `pose_type`, no per-slot replace semantics, and repurposing it would force every Phase 1 single-photo assumption (`facial_analyses.uploaded_image_id` NOT NULL, one row per analysis) to be renegotiated. It remains untouched for Phase 1 legacy rows instead (§21). |
| B. One extended `uploaded_images` model covering everything | ❌ Rejected — would conflate original pose evidence, derived crops, and AI-generated Before/After into one table with wildly different lifecycles (a crop has no "capture source"; a Before/After asset has generation status/failure/provider metadata that a photo upload never has), violating the required original/derived/generated architectural separation. |
| C. One new generic `analysis_assets` table for everything new | ❌ Rejected per the explicit instruction not to default to a universal asset table — Before/After's failure/retry/provider lifecycle is materially richer than a crop's, and forcing both into one polymorphic table would mean most columns are null for one asset type or the other, and a single status enum would have to serve two unrelated state machines. |
| D. Combination of specialized + generic, split by actual lifecycle complexity | ✅ **Selected** — see §4.2 |

### 4.2 Selected Model

| Asset class | Table | Why this table specifically |
|---|---|---|
| **ORIGINAL** (seven pose images) | `pose_images` (§2.3) | Already justified by its own distinct capture/validation lifecycle; naturally the home for original evidence too |
| **DERIVED** (feature crops, annotation/geometry overlays) | `analysis_derived_assets` (new, §4.3) | Genuinely new ownership/traceability need (which feature, which source pose) but a **simple** lifecycle — computed once during report/asset generation, no multi-stage retry-with-provider-metadata concern |
| **GENERATED** (AI Before/After) | `before_after_assets` (new, §4.4) | Materially richer lifecycle (generation status, failure reason, provider/model metadata, retry) that would bloat a shared table with mostly-null columns for the simpler DERIVED case |
| **REPORT** (branded PDF) | `report_files` (existing, unchanged) | Already correctly modeled in Phase 1 with exactly the retry/versioning semantics it needs; no reason to touch it |

This directly preserves the architectural separation required by `PHASE2_REQUIREMENTS_ANALYSIS.md` §12: original, derived, and generated are **structurally** distinct tables, not a shared table distinguished only by a type column — so a generated asset can never be queried, joined, or accidentally rendered as if it were an original (§20).

### 4.3 `analysis_derived_assets`

**Purpose:** Feature-specific crops and annotated/geometry-overlay evidence computed from original pose images, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §10 and `PHASE2_ARCHITECTURE.md` §13.

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | PK |
| `facial_analysis_id` | UUID | No | — | FK → `facial_analyses.id` |
| `feature` | TEXT (enum) | No | — | One of the eleven fixed report features |
| `source_pose_image_id` | UUID | No | — | FK → `pose_images.id` — which original this derives from |
| `asset_type` | TEXT (enum) | No | — | 🔵 PROPOSED: `crop`, `annotation` (extensible) |
| `storage_reference` | TEXT | Yes | — | R2 key; null until generated |
| `status` | TEXT (enum) | No | `'pending'` | 🔵 PROPOSED: `pending`, `generated`, `failed` — mirrors `report_files` |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |

**Primary Key:** `id`
**Foreign Keys:** `facial_analysis_id` → `facial_analyses.id` (ON DELETE RESTRICT); `source_pose_image_id` → `pose_images.id` (ON DELETE RESTRICT)
**Indexes:** `(facial_analysis_id)`; `(facial_analysis_id, feature)` — supports "all visual evidence for this report section" (report-rendering access pattern).

### 4.4 `before_after_assets`

See §12 for full design (generation lifecycle is substantial enough to warrant its own section).

### 4.5 Generated Assets Never Overwrite Originals — Enforcement

Enforced **structurally**, not by a runtime check: `before_after_assets` and `analysis_derived_assets` are separate tables from `pose_images`, with their own primary keys and their own R2 key namespace (`generated/`, `derived/` vs. `originals/`, per `PHASE2_ARCHITECTURE.md` §5.2). There is no column anywhere that allows a generated or derived asset's storage reference to be written into a `pose_images` row. This is a stronger guarantee than an application-level check because the schema makes the invalid state unrepresentable.

---

## 5. Capture Freeze / Immutability

### 5.1 What Freezes, and When

Per the confirmed requirement (`PHASE2_REQUIREMENTS_ANALYSIS.md` §6; `PHASE2_ARCHITECTURE.md` §3.4), once multi-pose analysis begins, the seven pose images for that capture set become immutable. This is represented by `pose_capture_sets.status` transitioning `in_progress → frozen`, set as the **first action** of the orchestrator's analysis-start sequence (`PHASE2_ARCHITECTURE.md` §6.1 step B), before `facial_analyses` is created.

### 5.2 Database-Level vs. Application-Level Enforcement

| Invariant | Level | Why |
|---|---|---|
| A `pose_capture_sets` row cannot be referenced by more than one `facial_analyses` row | **DATABASE** | `facial_analyses.pose_capture_set_id` carries a UNIQUE constraint (§6.3) — a second `facial_analyses` row for the same frozen set is rejected outright by the database, closing the "two Start Analysis requests" race described in §17 |
| `facial_analyses.pose_capture_set_id` may only reference a `frozen` capture set | **APPLICATION** | Expressing "FK target's status column must equal X" is not a plain PostgreSQL foreign-key capability without a trigger; the orchestrator freezes the set and creates `facial_analyses` in the same transaction (§5.3), which is sufficient without adding trigger complexity for a single call site |
| No `UPDATE`/replace/remove on a `pose_images` row once its parent `pose_capture_sets.status = 'frozen'` | **APPLICATION**, with a **DATABASE-level backstop available** | The primary enforcement is the orchestrator/service layer refusing the request once it reads `frozen`. A 🔵 optional backstop — a `BEFORE UPDATE` trigger on `pose_images` that raises if the parent set is frozen — is noted as available but **not required by this design**; per the explicit instruction to avoid inventing complex triggers without strong reason, and because the same single orchestrator code path is the only place capture-set freezing happens, the application-level check is judged sufficient. This should be revisited if a second write path to `pose_images` is ever introduced. |

### 5.3 Transactional Sequencing

The freeze and the `facial_analyses` row creation happen inside one transaction: `UPDATE pose_capture_sets SET status='frozen', frozen_at=now() WHERE id=? AND status='in_progress'` (an affected-row-count check guards against a race — see §17) followed by `INSERT INTO facial_analyses (... pose_capture_set_id ...)` in the same transaction. This mirrors Phase 1's existing pattern of tying two related state changes together transactionally (`DATABASE.md` §8, for `payments.status`/`facial_analyses.is_unlocked`).

---

## 6. Multi-Pose CV / Measurement Data

### 6.1 Traceability Chain

analysis → feature → measurement/evidence → source pose(s) is represented **entirely within `facial_analyses.measurements` (JSONB)**, extending Phase 1's existing field rather than introducing a relational measurement table. See §9 and §22 for the full JSONB-vs-relational justification; the short version is that measurements have no independent lifecycle, ownership, or query-filtering need beyond "read the whole thing for this one analysis," which is exactly JSONB's strength.

### 6.2 Conceptual Shape (extends Phase 1's existing `measurements` JSONB)

```
measurements: {
  "<feature>": {
    "measurements": [
      {
        "id": "<measurement identifier>",
        "type": "<measurement type>",
        "raw_value": <number>,
        "normalized_value": <number|null>,
        "unit": "<unit or null>",
        "source_poses": ["FRONT_FACE", "LEFT_PROFILE", ...],
        "reliability": "<High|Medium|Low>",
        "fusion": "single-pose" | "multi-pose-fused",
        "algorithm_version": "<CV extractor version>"
      }
    ]
  },
  ...
}
```

No measurement formulas, reference/ideal values, true-3D claims, or demographic norms appear anywhere in this shape or elsewhere in this schema — consistent with the hard prohibitions in `PHASE2_SCORING_SPEC.md` §5, §9, §22.

### 6.3 Reproducibility Across Methodology Evolution

`facial_analyses.schema_version` (existing Phase 1 column) already captures the shape of `analysis_content`; Phase 2 adds a parallel `measurement_version` column (§10) to independently version the CV/measurement-extraction methodology, since it can evolve on a different cadence than the LLM prompt schema or the scoring formula. A historical analysis's `measurements` JSONB remains exactly as originally computed — nothing in this design re-derives or overwrites it when methodology changes (§11).

---

## 7. Multi-View Evidence / Fusion

Fusion provenance is represented **inside the same `measurements` JSONB structure** (§6.2's `source_poses` and `fusion` fields), extended with a per-analysis `fusion_version` column on `facial_analyses` (§10) so the whole analysis is traceable to the fusion strategy that produced it — consistent with `PHASE2_ARCHITECTURE.md` §9's requirement that fusion be a "replaceable, configurable component ... versioned independently."

Cross-view agreement/disagreement information, where available, is represented per-measurement:

```
"cross_view_agreement": { "evaluated": true|false, "disagreement_detected": true|false }
```

No fusion algorithm, disagreement threshold, or weighting scheme is defined by this schema — those remain `PHASE2_SCORING_SPEC.md` Research/Validation Register items (RV-03, RV-13). The schema only guarantees a place to record *what the fusion step produced*, not *how* it decided.

---

## 8. Scoring Data Model

### 8.1 Conceptual Contract Represented

Directly per `PHASE2_SCORING_SPEC.md` §25 and `PHASE2_ARCHITECTURE.md` §10.4 — this schema does not invent a parallel structure:

```
overall_score                          → facial_analyses.overall_score            (new column)
overall_confidence                     → facial_analyses.overall_confidence       (new column)
overall_score_contributing_features    → facial_analyses.overall_score_contributing_features (new column, JSONB array)
scoring_version                        → facial_analyses.scoring_version          (new column)

feature_scores: { <feature>: {
    scoring_status, score, confidence, signals,
    measurements_used, poses_used, explanation_inputs
} }                                     → facial_analyses.feature_scores           (new column, JSONB)
```

### 8.2 Missing Scores Stay NULL

`feature_scores.<feature>.score` is `null` whenever `scoring_status` is not `scorable_with_score`. No placeholder numeric value (including `0`) is ever written — this is a hard rule carried forward from `PHASE2_SCORING_SPEC.md` §16 and enforced by convention/application logic, since a JSONB field cannot itself forbid a sibling application from writing a bad value; §16 documents this as an explicit, named invariant precisely because the database cannot fully guarantee it alone.

### 8.3 All Eleven Features Always Represented

`feature_scores` always contains all eleven feature keys (mirroring the eleven always-present report sections), even when a given feature's `score` is null. This is an **application-level population contract**, not a database CHECK — see §16 for why.

---

## 9. Feature Score Storage Decision

### 9.1 Options Compared

**Option A — Feature scores embedded in `facial_analyses` JSONB (single `feature_scores` column, no new table)**
- ✅ Matches the always-fixed eleven feature areas — no relational table needed to enumerate a set that never changes and is never queried independently of its owning analysis.
- ✅ Report rendering and PDF generation consume the whole structure at once — exactly JSONB's strength, and identical to how Phase 1 already consumes `analysis_content` as a whole (`DATABASE.md` §12, "no standalone Report table").
- ✅ No join required to build the radar chart's payload — a single row read returns everything.
- 🔵 Cannot filter/query "all analyses where jaw score > X" without a JSONB path expression or a future GIN index — but no confirmed requirement asks for that kind of cross-analysis query (Phase 1's own `DATABASE.md` §9 already made this same call for `measurements`/`analysis_content`).

**Option B — Separate `feature_score` rows (one row per feature per analysis)**
- ✅ Enables relational filtering/aggregation across analyses (e.g., "average jaw score this month") if that is ever needed.
- ❌ Forces eleven rows to be written per analysis for a set of keys that **never varies** — normalization with no corresponding query benefit today, contradicting the explicit instruction not to choose relational tables "simply because normalization is possible."
- ❌ Reconstructing the radar chart or report content requires a join + application-side reassembly into the same structure Option A gives for free.
- ❌ `explanation_inputs` (nested, per-feature, variable-shape) would still need to be JSONB *within* each row anyway — the normalization benefit is partial at best.

**Option C — Hybrid: scalar overall-score fields as columns, feature-level detail as JSONB**
- ✅ `overall_score`, `overall_confidence`, `scoring_version` are genuinely scalar, queried/filtered on their own (e.g., "find analyses scored under version X" for a future recalibration sweep, or a payment-visibility check that shouldn't require parsing JSON), and small in number — good column candidates.
- ✅ `feature_scores` (the eleven-key nested object) gets all of Option A's benefits for the part of the data that is genuinely always-nested, always-consumed-as-a-whole.
- ✅ Directly matches the versioning/traceability requirement (§11) by giving `scoring_version` a first-class, indexable column rather than burying it in JSON.

### 9.2 Decision: **Option C (Hybrid)**

🔵 **Selected.** Reasoning, mapped to the required evaluation criteria:

| Criterion | How Option C satisfies it |
|---|---|
| Current `facial_analyses` design | Extends the existing JSONB-for-variable-content pattern (`measurements`, `analysis_content`) exactly as Phase 1 designed it to be extended — no redesign |
| Always-fixed 11 feature areas | `feature_scores` JSONB holds all eleven every time — no relational explosion for a set that never changes shape |
| Scoring versioning | `scoring_version` is a first-class column — directly queryable/indexable, matching the existing `schema_version`/`prompt_version` precedent |
| Query requirements | No confirmed requirement needs per-feature relational querying; the one genuinely scalar, query-worthy value (`overall_score`, for pre-payment display logic) is a column, not buried in JSON |
| Report rendering | Single-row read reconstructs everything needed for both the on-screen report and the radar chart |
| Reproducibility | `scoring_version` column + immutable JSONB content together fully answer "what produced this score" |
| Traceability | `explanation_inputs`, `measurements_used`, `poses_used` stay nested per feature, which is exactly where their traceability value lives — flattening them into columns would require a wide, mostly-null schema |
| Schema complexity | Adds four scalar columns and one JSONB column to one existing table — far simpler than an 11-row-per-analysis child table |
| Future methodology changes | New `scoring_status` values, new signal types, or new explanation-input shapes are additive within JSONB — no migration required, matching the "configurable, not finalized" posture `PHASE2_SCORING_SPEC.md` §30 and `PHASE2_ARCHITECTURE.md` §32.2 require |

---

## 10. Overall Score Model

New columns on `facial_analyses`:

| Column | Type | Nullable | Notes |
|---|---|---|---|
| `overall_score` | NUMERIC | Yes | 🔴 Range/scale not confirmed (`PHASE2_SCORING_SPEC.md` §14 recommends but does not confirm 0–100); NUMERIC rather than INTEGER so the schema does not foreclose a decimal scale if confirmed later |
| `overall_confidence` | TEXT (enum) | Yes | 🔵 PROPOSED: `High`, `Medium`, `Low` — no numeric thresholds implied (`PHASE2_SCORING_SPEC.md` §15) |
| `overall_score_contributing_features` | JSONB (array) | Yes | List of feature keys that actually fed the overall score — **not** assumed to be all eleven (`PHASE2_SCORING_SPEC.md` §13); JSONB array rather than a fixed-length column set because the contributing set is explicitly not fixed |
| `scoring_version` | TEXT | Yes | e.g. `"phase2-v1"` (illustrative only, per `PHASE2_SCORING_SPEC.md` §24) |
| `fusion_version` | TEXT | Yes | Versions the multi-view fusion strategy independently of `scoring_version` (§7) |
| `measurement_version` | TEXT | Yes | Versions the CV/measurement-extraction methodology independently of both of the above (§6.3) |
| `feature_scores` | JSONB | Yes | Per §8, §9 |

No weights, formulas, or a confirmed numeric range are hard-coded anywhere in this schema — `overall_score_contributing_features` and `feature_scores` are populated by whatever the (still-TBD) scoring engine produces, and the schema imposes no assumption about which or how many features that will be.

---

## 11. Scoring Versioning / Reproducibility

### 11.1 Default Principle: Historical Reproducibility, Not Silent Recalculation

✅ **Confirmed default architectural principle** (task instruction, consistent with `PHASE2_SCORING_SPEC.md` §23–§24): once a `facial_analyses` row has `scoring_version = 'phase2-v1'` and populated `overall_score`/`feature_scores`, those values are **never rewritten** when the scoring methodology evolves to `'phase2-v2'`. A later methodology change does not touch existing rows.

### 11.2 What Happens to Historical Analyses When Methodology Evolves

| Question | Answer |
|---|---|
| Retain original score/version? | ✅ Yes — by design, since nothing in this schema ever updates `overall_score`/`feature_scores`/`scoring_version` after initial write, mirroring `facial_analyses`' existing "locked once completed" pattern (`DATABASE.md` §7) |
| Recalculated automatically? | ❌ No — no background job or trigger recomputes scores; this schema provides no mechanism for it |
| Require explicit re-analysis? | ✅ Yes — a user wanting a newer-methodology score uses the existing "Start New Analysis" flow (`PHASE2_ARCHITECTURE.md` §3.4), producing a new `facial_analyses` row (and, if desired, reusing the same frozen `pose_capture_set_id` is **not** possible per the one-`facial_analyses`-per-set unique constraint, §6.3 — a genuinely new capture or an explicitly-designed "re-score existing capture" flow would be a distinct, not-yet-confirmed feature) |

This is a 🔵 database-design recommendation consistent with the task's stated default ("historical reproducibility rather than silently changing old scores") — no upstream document mandates it explicitly, but none contradicts it either, and it is the only option consistent with `scoring_version` existing at all.

---

## 12. Before / After Generated Assets

### 12.1 `before_after_assets`

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | PK |
| `facial_analysis_id` | UUID | No | — | FK → `facial_analyses.id` |
| `user_id` | UUID | No | — | FK → `users.id` — denormalized owning-user for direct ownership checks without a join through `facial_analyses` (mirrors the "every user-owned table carries a direct or one-hop traceable `user_id`" principle, `DATABASE.md` §10) |
| `feature` | TEXT (enum) | No | — | One of the eleven fixed report features — the feature this visualization relates to |
| `source_pose_image_id` | UUID | No | — | FK → `pose_images.id` — the original, unmodified source |
| `generated_storage_reference` | TEXT | Yes | — | R2 key; populated only on success. Structurally separate column/table from `source_pose_image_id`'s target — the original reference is never overwritten (§4.5) |
| `status` | TEXT (enum) | No | `'pending'` | 🔵 PROPOSED: `pending`, `generating`, `generated`, `failed` |
| `failure_reason` | TEXT | Yes | — | Set only when `status = 'failed'` |
| `provider` | TEXT | Yes | — | Plain text, not a hardcoded assumption — mirrors `payments.provider`'s pattern for exactly the same reason (provider not yet selected, `PHASE2_ARCHITECTURE.md` §15.2) |
| `provider_model_version` | TEXT | Yes | — | — |
| `generation_params` | JSONB | Yes | — | Directly reuses the shape Phase 1's own `DATABASE.md` §11 already proposed for future generated-media assets (`generation_params JSONB`) |
| `requested_at` | TIMESTAMPTZ | No | `now()` | — |
| `completed_at` | TIMESTAMPTZ | Yes | — | Required if `status IN ('generated','failed')` (check) |

**Primary Key:** `id`
**Foreign Keys:** `facial_analysis_id` → `facial_analyses.id` (ON DELETE RESTRICT); `user_id` → `users.id` (ON DELETE RESTRICT); `source_pose_image_id` → `pose_images.id` (ON DELETE RESTRICT)
**Check Constraints:**
- `status IN ('pending','generating','generated','failed')`
- `status <> 'generated' OR generated_storage_reference IS NOT NULL`
- `status NOT IN ('generated','failed') OR completed_at IS NOT NULL`

**Indexes:** `(facial_analysis_id)`; `(facial_analysis_id, feature, created_at DESC)` — fetch the latest successful generation per feature, directly reusing `report_files`' proven "latest-successful-is-authoritative" pattern (`DATABASE.md` §5.6, cited directly by `PHASE2_ARCHITECTURE.md` §22 as the model to extend); `(status)` for operational monitoring, mirroring `uploaded_images`/`facial_analyses`.

### 12.2 Retry / Multiple Attempts

Multiple rows per `(facial_analysis_id, feature)` are expected and intentional — exactly Phase 1's `report_files` precedent (`DATABASE.md` §5.6 Notes): a failed generation can be retried without disturbing any other row, and the most recent `generated` row for a given feature is authoritative via the composite index above.

### 12.3 Failure Isolation (Hard Requirement)

`before_after_assets.status = 'failed'` has **no effect whatsoever** on `facial_analyses.status`. There is no foreign key, trigger, or column anywhere that propagates a Before/After failure upward — this is a direct, structural implementation of the confirmed requirement that "a failed generation attempt must not corrupt the original analysis or report" (`PHASE2_REQUIREMENTS_ANALYSIS.md` §12) and the architectural mandate that Before/After sits off the orchestrator's output, not in its critical path (`PHASE2_ARCHITECTURE.md` §15, ADR-P2-05).

### 12.4 Independence from Scoring

No column in `before_after_assets` references `facial_analyses.overall_score` or `feature_scores`, and no column in `feature_scores` (§8) references `before_after_assets`. This structural absence of any FK or shared key between the two is the schema-level enforcement of `PHASE2_SCORING_SPEC.md` §21's confirmed independence requirement.

---

## 13. Report / PDF Compatibility

`facial_analyses` remains the single content-bearing source of truth — ✅ confirmed non-negotiable throughout every upstream document (`PHASE2_ARCHITECTURE.md` §12, ADR-P2-10; `PHASE2_SCORING_SPEC.md` §3). No second content table is introduced anywhere in this design.

**What the richer Phase 2 report consumes, and where each piece lives:**

| Report input | Source |
|---|---|
| Questionnaire context | `questionnaire_responses.responses` (unchanged) |
| Measurements | `facial_analyses.measurements` (extended JSONB, §6) |
| Multi-view evidence | Nested within `facial_analyses.measurements` (§7) |
| Feature scores | `facial_analyses.feature_scores` (§8, §9) |
| Overall score / confidence | `facial_analyses.overall_score` / `.overall_confidence` (§10) |
| Pose references | `pose_images` via `pose_capture_set_id` (§2) |
| Derived visual assets (crops) | `analysis_derived_assets` (§4.3) |
| Generated Before/After assets | `before_after_assets` (§12) |
| Narrative content | `facial_analyses.analysis_content` (unchanged JSONB) |
| PDF artifact | `report_files` (unchanged) |

No report content is duplicated into a second store anywhere — every table above is either the existing single source of truth or a narrowly-scoped table that `facial_analyses` (or the report renderer) references, never copies from.

---

## 14. Payment Compatibility

**No changes to `payments`.** The table, its columns, its webhook-idempotency unique constraints, and its relationship to `facial_analyses.is_unlocked` are reused exactly as Phase 1 defined them (`DATABASE.md` §5.5, §8).

Phase 2's payment-visibility rules (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11, §12; `PHASE2_ARCHITECTURE.md` §18) are enforced **entirely at the application/API layer** reading the existing `facial_analyses.is_unlocked` flag — the database does not need a second gating mechanism, a per-field lock flag, or a new table. `overall_score` may be read and returned pre-unlock; `feature_scores`, the full chart data, and `before_after_assets.generated_storage_reference` are withheld by the API layer pre-unlock. This is a query/serialization-layer decision, not a schema one, consistent with the instruction that Phase 2 scoring/generated assets "inherit the existing analysis/report unlock semantics rather than create their own payment system."

---

## 15. Ownership / Security

### 15.1 Ownership Path

```
User
  → Pose Capture Set  (direct user_id)
      → Pose Image     (one hop via pose_capture_set_id)
  → Facial Analysis    (direct user_id, unchanged)
      → Analysis Derived Asset  (one hop via facial_analysis_id)
      → Before/After Asset      (direct user_id AND one hop via facial_analysis_id — denormalized for fast ownership checks, §12.1)
      → Report File             (one hop via facial_analysis_id, unchanged)
      → Payment                 (one hop via facial_analysis_id, unchanged)
```

Every new table carries either a direct `user_id` or a single-hop traceable path to one, consistent with Phase 1's stated security principle (`DATABASE.md` §10) that "ownership checks never require ambiguous joins."

### 15.2 Client-Supplied Identifiers

No table in this design accepts a client-supplied `user_id`, `pose_capture_set_id` ownership assertion, or similar at the API boundary — every write path re-resolves ownership server-side from the authenticated session, exactly as Phase 1 already requires (`ARCHITECTURE.md` §9, reused unchanged for every new table here).

### 15.3 R2 References Stay Opaque

`pose_images.storage_reference`, `analysis_derived_assets.storage_reference`, and `before_after_assets.generated_storage_reference` are all opaque, application-owned R2 keys — never a signed URL, never a publicly-resolvable path — directly reusing the existing `uploaded_images.storage_reference` pattern (`DATABASE.md` §5.3 Notes; `PHASE2_ARCHITECTURE.md` §5.3). No signed URL or other transient credential is ever persisted as a database value anywhere in this schema.

### 15.4 Cascading / Deletion

No cascading deletes are introduced anywhere in this design — every new foreign key uses `ON DELETE RESTRICT`, matching Phase 1's deliberately conservative posture (`DATABASE.md` §8, §12) precisely because a retention/deletion policy remains 🔴 unresolved at the product level (`PHASE2_REQUIREMENTS_ANALYSIS.md` §18). This schema does not invent a retention duration, TTL, or soft-delete mechanism — see §25.

---

## 16. Indexes / Constraints / Invariants

| Invariant | Enforceable relationally? | Where enforced |
|---|---|---|
| Exactly seven fixed pose types, no eighth | ✅ Partially — the `pose_type` enum restricts values to the seven named poses (no invalid value can be stored) | DATABASE (enum) — but "exactly seven **present**" (all filled) is not something a CHECK constraint on one row can express, since it depends on sibling rows; that half is APPLICATION |
| No duplicate active pose slot | ✅ Yes | DATABASE — `UNIQUE (pose_capture_set_id, pose_type)` (§2.3) |
| All seven valid before analysis start | ❌ Not practically expressible as a row-level CHECK (requires aggregating seven sibling rows) | APPLICATION — orchestrator verifies `COUNT(*) WHERE status='VALID' = 7` before freezing (§5) |
| Generated asset cannot masquerade as original | ✅ Yes, structurally | DATABASE — separate tables, no shared key path (§4.5) |
| `feature_scores.<feature>.score` NULL when `scoring_status` says unavailable | ❌ Not practically expressible for nested per-key JSONB without a bespoke check per key (would need to enumerate all eleven paths in one CHECK, brittle against future feature additions) | APPLICATION — documented as a named hard rule (§8.2), not database-enforced |
| `overall_score_contributing_features` drawn only from features with `scoring_status = scorable_with_score` | ❌ Cross-field JSONB consistency, not practical as a CHECK | APPLICATION |
| One `scoring_version` per scoring run | ✅ Yes, trivially | DATABASE — single scalar column, cannot represent two values at once (§10) |
| No mutation of frozen pose inputs | 🔵 Primarily APPLICATION, DATABASE backstop available but not adopted by default | See §5.2 |
| One `facial_analyses` row per `pose_capture_set_id` | ✅ Yes | DATABASE — `UNIQUE (pose_capture_set_id)` on `facial_analyses` (§6.3 below) |
| A `pose_capture_sets` row must be `frozen` before a `facial_analyses` row references it | 🔵 APPLICATION (transaction-sequenced, §5.3) | Not a plain FK-expressible constraint |

**Indexes summary (new, beyond what's stated inline in each table's section above):**

| Index | Table | Purpose |
|---|---|---|
| `(user_id, status)` | `pose_capture_sets` | Resume flow — find the authenticated user's `in_progress` set |
| `(pose_capture_set_id, status)` | `pose_images` | Derive N/7 progress; find rejected slots |
| `(facial_analysis_id, feature)` | `analysis_derived_assets` | Report-section visual-evidence lookup |
| `(facial_analysis_id, feature, created_at DESC)` | `before_after_assets` | Latest-successful-generation lookup, per feature |
| `(status)` | `before_after_assets` | Operational monitoring of stuck/failed generations |
| `(scoring_version)` on `facial_analyses` | `facial_analyses` | 🔵 Supports a future recalibration sweep ("find all analyses scored under version X") — added proactively since this is exactly the kind of query `scoring_version`'s existence anticipates |

---

## 17. Transaction / Concurrency Considerations

| Race | Handling |
|---|---|
| **Replacing a pose while its validation is running** | The `UPDATE pose_images ... WHERE id=? AND status != 'VALIDATING'` pattern (an application-level compare-and-swap using the existing `status` column) prevents a replace from landing mid-validation; if validation completes first, the replace simply proceeds against the now-settled row. No new column needed — `status` itself is the lock signal. |
| **Removing a pose while analysis submission starts** | Closed by §5.3's transactional freeze: the orchestrator's freeze step re-reads `pose_capture_sets.status='in_progress'` as part of its `UPDATE ... WHERE status='in_progress'`; if a concurrent remove request already changed something, the freeze still succeeds (removal only touches `pose_images`, not `pose_capture_sets.status`) — 🔴 this specific interleaving (remove lands *after* freeze) is a genuine edge case the application layer must also guard by checking the parent's `status` before permitting the remove itself, per §5.2's "no mutation of frozen pose inputs" rule. |
| **Two "Start Analysis" requests for the same capture set** | ✅ Closed at the DATABASE level — the `UNIQUE (pose_capture_set_id)` constraint on `facial_analyses` means the second concurrent `INSERT` fails outright, no distributed lock needed. |
| **Duplicate generation retries (Before/After)** | Not prevented at the database level — multiple `before_after_assets` rows for the same `(facial_analysis_id, feature)` are expected (§12.2). The application layer is responsible for not *initiating* a redundant generation while one is already `generating`, checked via a read of the latest row's status before insert — the same idempotency posture Phase 1 already applies to `report_files`. |
| **Duplicate webhook events** | Unaffected — Phase 1's existing `payments` partial-unique-index pattern is untouched (§14). |
| **Concurrent report/PDF generation** | Unaffected — Phase 1's existing `report_files` retry model already handles this (§4.2, unchanged). |

No distributed locking is introduced. Every race above is closed with either a unique constraint, a status-column compare-and-swap, or an explicitly-flagged application-level check — consistent with the instruction to prefer these over over-engineered locking.

---

## 18. Failure / Retry Persistence

| Stage | Independent failure/retry representation |
|---|---|
| Pose validation | `pose_images.status = 'REJECTED'` + `rejection_reason`/`validation_details`; retried by replace (§2.4) — does not affect other slots or the capture set |
| CV processing | Represented within `measurements` JSONB per-measurement `reliability`; a single-pose CV exception is **not** given its own status column on `facial_analyses` — see §18.1 |
| Scoring | `feature_scores.<feature>.scoring_status` carries the per-feature outcome (§8); a scoring-stage failure for one feature does not require any change to `facial_analyses.status` as a whole |
| LLM narrative | Represented by `facial_analyses.status` remaining `processing`/`failed` exactly as Phase 1 already models LLM failure (`DATABASE.md` §7) — unchanged |
| Before/After generation | `before_after_assets.status = 'failed'` (§12), fully isolated (§12.3) |
| PDF generation | `report_files.status = 'failed'` (existing, unchanged) |

### 18.1 The Unresolved Single-Pose CV Exception Point

`PHASE2_ARCHITECTURE.md` §6.2 explicitly leaves open whether an outright CV processing *exception* for one pose (distinct from a merely low-confidence result) should degrade the affected feature gracefully or fail the whole analysis. **This schema deliberately does not decide that policy.** Both outcomes are representable without a schema change:

- **Graceful degradation:** the affected pose's measurements are simply absent from `measurements`, and any feature relying solely on that pose gets `scoring_status = scorable_insufficient_evidence`; `facial_analyses.status` proceeds to `completed`.
- **Whole-analysis failure:** `facial_analyses.status = 'failed'`, exactly as Phase 1's existing status enum already allows.

No new column (e.g., a per-pose "CV exception" flag) is added specifically for this undecided policy — doing so would presuppose which of the two directions is chosen. If per-pose CV-exception detail is later needed for debugging regardless of policy, it is additive within `measurements` JSONB (e.g., an `"error": "<code>"` key on that pose's contribution) rather than a schema change.

### 18.2 Core Rule Preserved

Every row above confirms the same principle stated in `PHASE2_ARCHITECTURE.md` §21: one failed feature, one failed generation, or one degraded measurement never sets `facial_analyses.status = 'failed'` as a side effect — only a failure of the analysis's own core stages (CV entirely, LLM narrative) does, exactly matching Phase 1's existing meaning of that status value.

---

## 19. Status / Enum Design

Phase 1 enums (`facial_analyses.status`, `payments.status`, `report_files.status`, `uploaded_images.validation_status`) are **reused unmodified** — none are touched by this design.

| New enum | Values | Status |
|---|---|---|
| `pose_capture_sets.status` | `in_progress`, `frozen` | 🔵 PROPOSED |
| `pose_images.pose_type` | `FRONT_FACE`, `LEFT_PROFILE`, `RIGHT_PROFILE`, `LEFT_45`, `RIGHT_45`, `SMILE`, `TOP_OF_HEAD` | ✅ CONFIRMED (the seven names themselves are fixed product requirements; their exact string representation is 🔵 proposed) |
| `pose_images.capture_source` | `camera`, `upload` | 🔵 PROPOSED |
| `pose_images.status` | `PENDING`, `UPLOADED_CAPTURED`, `VALIDATING`, `VALID`, `REJECTED` | 🔵 PROPOSED, following `PHASE2_ARCHITECTURE.md` §3.3's own "illustrative, not final" state names |
| `analysis_derived_assets.asset_type` | `crop`, `annotation` | 🔵 PROPOSED |
| `analysis_derived_assets.status` | `pending`, `generated`, `failed` | 🔵 PROPOSED |
| `before_after_assets.status` | `pending`, `generating`, `generated`, `failed` | 🔵 PROPOSED |
| `feature_scores.<feature>.scoring_status` (JSONB value, not a DB enum) | 🔵 PROPOSED conceptual values: `structurally_non_scorable`, `scorable_with_score`, `scorable_insufficient_evidence` | Directly names the three-way distinction from `PHASE2_SCORING_SPEC.md` §12/§16; exact string values are this document's proposal, standardized to match `PHASE2_API_SPEC.md` §15.2 |
| `overall_confidence` / feature-level `confidence` (JSONB value) | 🔵 PROPOSED: `High`, `Medium`, `Low` | Per `PHASE2_SCORING_SPEC.md` §15 — explicitly illustrative there too |
| `feature` (used across `feature_scores` keys, `analysis_derived_assets.feature`, `before_after_assets.feature`) | `hair`, `brows`, `eyes`, `nose`, `cheeks`, `jaw`, `lips`, `chin`, `skin`, `neck`, `ears` | ✅ CONFIRMED set (the eleven feature areas are fixed product scope); exact lowercase string form is 🔵 proposed |

---

## 20. Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ QUESTIONNAIRE_RESPONSES : submits
    USERS ||--o{ UPLOADED_IMAGES : uploads
    USERS ||--o{ POSE_CAPTURE_SETS : captures
    USERS ||--o{ FACIAL_ANALYSES : owns
    USERS ||--o{ BEFORE_AFTER_ASSETS : owns

    POSE_CAPTURE_SETS ||--|{ POSE_IMAGES : contains
    POSE_CAPTURE_SETS ||--o| FACIAL_ANALYSES : "frozen into"

    QUESTIONNAIRE_RESPONSES ||--o{ FACIAL_ANALYSES : "provides context for"
    UPLOADED_IMAGES ||--o{ FACIAL_ANALYSES : "is analyzed into (legacy Phase 1)"

    FACIAL_ANALYSES ||--o{ PAYMENTS : "is gated by"
    FACIAL_ANALYSES ||--o{ REPORT_FILES : "is rendered as"
    FACIAL_ANALYSES ||--o{ ANALYSIS_DERIVED_ASSETS : "has visual evidence"
    FACIAL_ANALYSES ||--o{ BEFORE_AFTER_ASSETS : "has generated visualizations"

    POSE_IMAGES ||--o{ ANALYSIS_DERIVED_ASSETS : "source of"
    POSE_IMAGES ||--o{ BEFORE_AFTER_ASSETS : "source of"

    USERS {
        uuid id PK
        text email
        text password_hash
    }
    POSE_CAPTURE_SETS {
        uuid id PK
        uuid user_id FK
        text status
        timestamptz frozen_at
    }
    POSE_IMAGES {
        uuid id PK
        uuid pose_capture_set_id FK
        text pose_type
        text capture_source
        text storage_reference
        text status
        jsonb validation_details
    }
    FACIAL_ANALYSES {
        uuid id PK
        uuid user_id FK
        uuid questionnaire_response_id FK
        uuid uploaded_image_id FK
        uuid pose_capture_set_id FK
        jsonb measurements
        jsonb analysis_content
        numeric overall_score
        text overall_confidence
        jsonb overall_score_contributing_features
        jsonb feature_scores
        text scoring_version
        text fusion_version
        text measurement_version
        text status
        boolean is_unlocked
    }
    ANALYSIS_DERIVED_ASSETS {
        uuid id PK
        uuid facial_analysis_id FK
        uuid source_pose_image_id FK
        text feature
        text asset_type
        text storage_reference
        text status
    }
    BEFORE_AFTER_ASSETS {
        uuid id PK
        uuid facial_analysis_id FK
        uuid user_id FK
        uuid source_pose_image_id FK
        text feature
        text generated_storage_reference
        text status
        text provider
        jsonb generation_params
    }
    PAYMENTS {
        uuid id PK
        uuid facial_analysis_id FK
        text status
    }
    REPORT_FILES {
        uuid id PK
        uuid facial_analysis_id FK
        text storage_reference
        text status
    }
```

This diagram reflects the actual recommended Phase 2 model after review of the Phase 1 schema, not the illustrative entity list from the task brief — notably, `pose_capture_sets` sits as its own pre-analysis entity (§2.1) rather than being folded into `facial_analyses`, and CV/evidence/scoring data are represented as JSONB extensions of `facial_analyses` (dashed conceptually — shown here as columns, not separate boxes) rather than as separate ER entities, per §9's decision.

---

## 21. Table-by-Table Specification

*(Full column-level detail for each table already appears in its own section above — §2.2, §2.3, §4.3, §12.1. This section consolidates the required NEW/EXTENDED/EXISTING classification and the `facial_analyses` extension specifically, since that table's existing columns are not repeated in full above.)*

### 21.1 `facial_analyses` — EXTENDED

| Column | Status | Nullable | Notes |
|---|---|---|---|
| `id`, `user_id`, `questionnaire_response_id`, `measurements`, `analysis_content`, `schema_version`, `prompt_version`, `status`, `is_unlocked`, `unlocked_at`, `created_at`, `updated_at` | EXISTING | unchanged | No change in type, nullability, or meaning |
| `uploaded_image_id` | EXTENDED | **Changed: NOT NULL → nullable** | Legacy Phase 1 (single-photo) rows populate this; Phase 2 (seven-pose) rows leave it null |
| `pose_capture_set_id` | NEW | Yes | FK → `pose_capture_sets.id`; UNIQUE (§6.3, §17); Phase 2 rows populate this, legacy rows leave it null |
| `overall_score` | NEW | Yes | §10 |
| `overall_confidence` | NEW | Yes | §10 |
| `overall_score_contributing_features` | NEW | Yes | §10 |
| `feature_scores` | NEW | Yes | §8, §9 |
| `scoring_version` | NEW | Yes | §10, §11 |
| `fusion_version` | NEW | Yes | §7, §10 |
| `measurement_version` | NEW | Yes | §6.3, §10 |

**New Check Constraint (backward-compatibility discriminator, §23):**
`(uploaded_image_id IS NOT NULL AND pose_capture_set_id IS NULL) OR (uploaded_image_id IS NULL AND pose_capture_set_id IS NOT NULL)` — exactly one capture model per row, never both, never neither.

**New Unique Constraint:** `pose_capture_set_id` (where not null) — enforces §6.3/§17's one-`facial_analyses`-per-capture-set rule.

**New Index:** `(scoring_version)` — §16.

### 21.2 `pose_capture_sets` — NEW (full spec: §2.2)
### 21.3 `pose_images` — NEW (full spec: §2.3)
### 21.4 `analysis_derived_assets` — NEW (full spec: §4.3)
### 21.5 `before_after_assets` — NEW (full spec: §12.1)

### 21.6 Tables Unchanged (full spec: Phase 1 `DATABASE.md`, not repeated here)

`users`, `questionnaire_responses`, `uploaded_images`, `payments`, `report_files` — every column, constraint, and index exactly as Phase 1 defined them.

---

## 22. JSONB vs. Relational Storage

| Data | Decision | Why |
|---|---|---|
| Questionnaire responses | **JSONB** (unchanged, existing) | Already correctly modeled in Phase 1; branching shape, not filtered on |
| `analysis_content` | **JSONB** (unchanged, existing) | Already correctly modeled; narrative content, consumed as a whole |
| `measurements` (extended) | **JSONB** | Nested per-feature/per-measurement structure; evolves as CV methodology extends to profile/45°/top poses; no confirmed need to filter/query individual measurements across analyses; ownership/lifecycle is entirely at the analysis level, not the measurement level |
| Pose validation details | **JSONB** (`pose_images.validation_details`) | Nested, evolves as validation checks are refined, consumed as a whole per validation attempt; the one thing that *does* need to be relationally queryable — overall pass/fail — already is, via the sibling `status` column |
| Feature scores | **JSONB** (`facial_analyses.feature_scores`) | Fixed 11-key shape, consumed as a whole for report/chart rendering; see full comparison in §9 |
| Fusion/evidence provenance | **JSONB** (nested within `measurements`) | Same reasoning as measurements — no independent lifecycle |
| Generated-asset metadata (`generation_params`) | **JSONB** (`before_after_assets.generation_params`) | Provider-specific, variable shape depending on not-yet-selected image-generation technology; exactly the kind of "structure may evolve" case JSONB is for |
| Overall score, confidence, versioning | **Relational (columns)** | Scalar, individually meaningful, queried/filtered/indexed on their own merit (§9, §10) |
| Pose type, capture source, validation status, generation status | **Relational (enum columns)** | Ownership/lifecycle/uniqueness/filtering all matter — exactly the "relational when" criteria from the task's own framing |
| Feature identity (which of the 11) on `analysis_derived_assets`/`before_after_assets` | **Relational (enum column)** | Foreign-key-adjacent identity used for filtering ("all crops for Jaw") and joins, not nested content |

This lands deliberately between the two extremes: nothing in this schema is "everything JSONB" (scoring status, versioning, pose identity, and asset lifecycle are all relational) and nothing is "normalize everything" (measurements, validation detail, and feature-score content stay nested where relational filtering has no confirmed use case).

---

## 23. Migration Strategy

*(Conceptual only — no migration scripts are produced by this document.)*

- **Existing Phase 1 single-photo analyses:** require **no backfill**. `uploaded_image_id` remains populated exactly as it is today; `pose_capture_set_id` and every new scoring column are simply `NULL` for these rows, which is a valid, well-defined state under the new check constraint (§21.1).
- **Distinguishing legacy vs. Phase 2 rows:** derivable directly from which of `uploaded_image_id` / `pose_capture_set_id` is populated — no new `capture_model` discriminator column is required, since the mutually-exclusive check constraint already makes this unambiguous. (🔵 A convenience `capture_model` TEXT column, generated or maintained redundantly, could be added purely to simplify application-layer branching/reporting queries — noted as optional, not required.)
- **Can existing reports continue to render?** ✅ Yes — the report renderer's existing read path for `analysis_content`/`measurements` is untouched; it simply never encounters populated `feature_scores`/`overall_score` for a legacy row and renders the Phase 1 report shape, which `REPORT_TEMPLATE.md`'s Phase 2 update (not this document) will need to account for as a conditional rendering path.
- **Additive/backward-compatible?** ✅ Yes throughout — every new column on `facial_analyses` is nullable; every new table is additive; the one non-additive change (`uploaded_image_id` NOT NULL → nullable) is a widening, not a narrowing, of what's valid, so it cannot invalidate any existing row.
- **Nullable for legacy rows:** every Phase 2-specific column (`pose_capture_set_id`, `overall_score`, `overall_confidence`, `overall_score_contributing_features`, `feature_scores`, `scoring_version`, `fusion_version`, `measurement_version`) is nullable specifically so legacy rows require zero migration.

---

## 24. Data Lifecycle

```
Pose Capture Set created (status = in_progress, first pose slot submitted)
        ↓
Pose Images created/updated (per-slot: PENDING → UPLOADED_CAPTURED → VALIDATING → VALID/REJECTED;
                              replace/remove/re-upload freely available)
        ↓
[resumable — user may leave and return any number of times here]
        ↓
Freeze (all 7 VALID → pose_capture_sets.status = frozen, frozen_at set,
        in the same transaction as the next step)
        ↓
Facial Analysis created (status: pending → processing;
                          measurements populated after CV stage;
                          feature_scores / overall_score populated after scoring stage;
                          analysis_content populated after LLM stage;
                          status → completed or failed)
        ↓
Analysis Derived Assets created (crops/annotations, generated once during/after CV+report stage)
        ↓
Payment  (unchanged: pending at checkout → succeeded via webhook only →
          facial_analyses.is_unlocked flipped in the same transaction)
        ↓
Before/After Assets created (independent branch, may run before, during, or after payment —
                              generation itself is not payment-gated, only its visibility is;
                              failure here never loops back to affect facial_analyses.status)
        ↓
Report File  (created after is_unlocked = true, same as Phase 1; retryable independently)
```

**Immutability points:**
- `pose_images` rows become immutable once the parent `pose_capture_sets.status = 'frozen'` (§5).
- `facial_analyses.measurements`/`feature_scores`/`overall_score`/`analysis_content` become effectively read-only once `status = 'completed'`, exactly matching Phase 1's existing lock-on-completion pattern (`DATABASE.md` §7).
- `before_after_assets` and `analysis_derived_assets` rows are written once per (successful) generation attempt and never mutated afterward — a new attempt is a new row, not an update, matching `report_files`' existing pattern.

No retention duration is invented anywhere in this lifecycle — see §25.

---

## 25. Database Risks / Open Decisions

| Decision / Risk | Why it matters | Current status | Source | What must happen before implementation |
|---|---|---|---|---|
| Retention/deletion policy | Determines whether soft-delete/TTL columns are needed on `pose_images`, `before_after_assets`, `analysis_derived_assets` — none exist in this design | 🔴 Open | `PHASE2_REQUIREMENTS_ANALYSIS.md` §18; `PHASE2_ARCHITECTURE.md` §20 | Product/legal confirmation of retention duration and deletion lifecycle; this schema can absorb either outcome additively (new nullable `deleted_at`/TTL columns) without redesign |
| Per-feature numeric scorability (RV-15) | Determines which `feature_scores` entries will actually carry a `score` in practice vs. permanently show `structurally_non_scorable` | 🔴 Open | `PHASE2_SCORING_SPEC.md` §26 | Validation work per feature; schema already supports either outcome per feature without change |
| Overall-score relevance determination (RV-16) | Determines the practical contents of `overall_score_contributing_features` | 🔴 Open | `PHASE2_SCORING_SPEC.md` §13, §26 | Same as above — schema-neutral |
| Fusion methodology | Affects only the *content* written into `measurements`' `fusion`/`cross_view_agreement` fields, not their existence | 🔴 Open | `PHASE2_SCORING_SPEC.md` §9, RV-03 | Technical validation; no schema impact expected |
| Single-pose CV exception behavior | Determines which of two failure-representation paths (§18.1) is actually exercised in practice | 🔵 Deliberately left open by this document | `PHASE2_ARCHITECTURE.md` §6.2, §21 | Orchestrator-level product/technical decision; both outcomes already representable |
| Image-generation provider metadata shape | Determines the actual keys inside `before_after_assets.generation_params` | 🔴 Open | `PHASE2_ARCHITECTURE.md` §15.2 | Provider selection; JSONB absorbs any shape without migration |
| Legacy Phase 1 compatibility | Whether `capture_model` convenience column (§23) is worth adding | 🔵 Optional, not blocking | This document, §23 | Team preference; purely additive either way |
| Score range/scale (0–100 vs. other) | Affects only whether `overall_score`/feature scores are conventionally interpreted as 0–100; column type (`NUMERIC`) already accommodates any bounded scale | 🔴 Open | `PHASE2_SCORING_SPEC.md` §14, §27 | Product confirmation; no schema impact — `NUMERIC` was chosen specifically to avoid pre-committing to an integer 0–100 assumption |
| Insufficient-evidence presentation behavior (RV-11) | Affects only which `scoring_status` value/UI treatment is chosen, not the schema's ability to represent it | 🔴 Open | `PHASE2_SCORING_SPEC.md` §16, §27 | Product decision; `scoring_status` already has a slot for whatever value is chosen |

Already-resolved decisions (e.g., "does `facial_analyses` remain the source of truth," "are original/generated assets separated") are **not** listed here, per the instruction not to list resolved items as open.

---

## 26. Database Design Decisions (ADR-like Summary)

| ID | Decision | Status | Reason | Source | Impact |
|---|---|---|---|---|---|
| DB-P2-01 | Introduce `pose_capture_sets` as a pre-analysis capture container, separate from `facial_analyses` | 🔵 DATABASE DESIGN RECOMMENDATION | Resumable, multi-session capture cannot cleanly attach to a table (`facial_analyses`) whose Phase 1 meaning is "created once inputs are ready" (§2.1) | `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 (CONFIRMED requirement); table choice is this document's own | Capture API, orchestrator freeze step |
| DB-P2-02 | One row per pose slot, updated in place (no attempt-history log) | 🔵 DATABASE DESIGN RECOMMENDATION | No confirmed requirement asks for attempt history; simplest model satisfying all confirmed capabilities (§2.4) | This document | Upload/replace API semantics |
| DB-P2-03 | `facial_analyses.uploaded_image_id` becomes nullable; new nullable `pose_capture_set_id` added, mutually exclusive via CHECK | 🔵 DATABASE DESIGN RECOMMENDATION | Additive backward compatibility (§23) — CONFIRMED requirement is that Phase 1 remains compatible | `PHASE2_REQUIREMENTS_ANALYSIS.md` §14 | Legacy analyses require zero migration |
| DB-P2-04 | No standalone measurement/evidence relational table — extends existing `measurements` JSONB | 🔵 DATABASE DESIGN RECOMMENDATION | No confirmed cross-analysis query need for individual measurements; matches Phase 1's own established JSONB precedent (§6, §22) | `DATABASE.md` §9, §12 (Phase 1 precedent) | Report rendering unchanged in shape |
| DB-P2-05 | Feature scores stored as hybrid: scalar overall-score columns + one JSONB `feature_scores` column (Option C) | 🔵 DATABASE DESIGN RECOMMENDATION | Full comparison in §9 — best fit for fixed 11-key shape plus genuinely scalar, query-worthy overall/version fields | `PHASE2_SCORING_SPEC.md` §25; `PHASE2_ARCHITECTURE.md` §10.4 (CONFIRMED conceptual contract); storage mechanism is this document's own | Scoring engine write path, radar chart read path |
| DB-P2-06 | Three independent version columns (`scoring_version`, `fusion_version`, `measurement_version`) rather than one combined version string | 🔵 DATABASE DESIGN RECOMMENDATION | Each methodology axis can evolve independently per the architecture's own framing of fusion as a separately-versioned interface (§7, §10, §11) | `PHASE2_ARCHITECTURE.md` §9 ADR-P2-06 | Future recalibration/reproducibility queries |
| DB-P2-07 | Original/derived/generated assets split across `pose_images` / `analysis_derived_assets` / `before_after_assets` — no universal asset table | 🔵 DATABASE DESIGN RECOMMENDATION | Lifecycle complexity differs enough (§4.1) that a shared table would be mostly-null for one class or the other | `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 (CONFIRMED separation requirement); table split is this document's own | Storage/API asset-category boundaries |
| DB-P2-08 | `before_after_assets` denormalizes `user_id` directly (not only reachable via `facial_analysis_id`) | 🔵 DATABASE DESIGN RECOMMENDATION | Fast, unambiguous ownership check without a join, matching Phase 1's own stated ownership principle | `DATABASE.md` §10 | Access-control query simplicity |
| DB-P2-09 | Capture-set freeze enforced primarily at application level, with a documented-but-not-adopted trigger backstop | 🔵 DATABASE DESIGN RECOMMENDATION | Single write path today; avoids inventing trigger complexity without a second write path forcing it (§5.2) | This document | Orchestrator responsibility, noted risk if a second write path emerges |
| DB-P2-10 | No new payment/unlock mechanism; existing `payments`/`is_unlocked` gate all new content | ✅ CONFIRMED (continuation of Phase 1/Phase 2 decision) | Explicit non-redesign requirement | `PHASE2_REQUIREMENTS_ANALYSIS.md` §14; `PHASE2_ARCHITECTURE.md` §18 | No schema change to `payments` |
| DB-P2-11 | `facial_analyses` remains the sole content-bearing table; no parallel Report table | ✅ CONFIRMED (continuation of Phase 1 decision) | Explicit non-negotiable requirement | `DATABASE.md` §12; `PHASE2_ARCHITECTURE.md` §12 ADR-P2-10 | All new content attaches to or extends this one table |

---

## 27. Downstream Impact

*(No downstream document is modified by this document — impact assessment only.)*

| Document | Expected impact |
|---|---|
| `PHASE2_API_SPEC.md` (future) | Needs endpoints for: per-pose-slot upload/replace/remove, capture-set progress/resume, "Start Analysis" (freeze + create), scoring/chart data retrieval (payment-gated per field, §14), Before/After generation status polling. Request/response shapes should mirror the column/JSONB structures defined here. |
| `REPORT_DATA_MAPPING.md` (Phase 2 update) | Needs new field-path entries mapping `facial_analyses.feature_scores.<feature>.*`, `.overall_score`, `.overall_confidence`, `pose_images`, `analysis_derived_assets`, and `before_after_assets` into report content fields, following its existing origin→transformation→consumption→fallback pattern |
| `REPORT_TEMPLATE.md` (Phase 2 update) | Needs conditional content logic for the legacy-vs-Phase-2 row distinction (§23) and for `scoring_status`-driven presence/absence of numeric content per feature |
| `REPORT_DESIGN_SPEC.md` (Phase 2 update) | Needs visual treatment guidance keyed to the same `scoring_status`/`confidence` values this schema defines, and to the derived/generated asset categories |
| `TASKS.md` (Phase 2 update, not created here) | Needs task breakdown reflecting these seven new/extended tables, the freeze transaction, and the two asset pipelines |
| `TESTING_PLAN.md` (Phase 2 update, not created here) | Needs coverage for: the unique-constraint race in §17, the mutual-exclusion check in §21.1, resumability across sessions, freeze-boundary rejection of late mutations, and Before/After failure isolation (§12.3) |

---

## 28. Implementation Readiness

| Database area | Status | Notes |
|---|---|---|
| Seven-pose persistence (`pose_capture_sets`, `pose_images`) | **READY TO IMPLEMENT** | Fully specified; no blocking unknown — pose-angle/quality *thresholds* are not schema concerns (§3.3) |
| Validation persistence (`validation_details`, `validation_version`) | **READY TO IMPLEMENT** | Structure defined; specific check keys can expand additively as validation methodology is built, without migration |
| R2 asset references (all `storage_reference`/`generated_storage_reference` columns) | **READY TO IMPLEMENT** | Directly reuses Phase 1's proven opaque-key pattern |
| Multi-view evidence (`measurements` extensions) | **READY TO IMPLEMENT** | JSONB shape defined (§6.2); the *fusion algorithm* populating it is a formula-not-calibrated concern, not a schema blocker |
| Scoring persistence (`feature_scores`, overall-score columns) | **READY TO IMPLEMENT** | Full conceptual contract represented (§8–§10); scoring *formulas/weights* are explicitly not a database-readiness gate, per `PHASE2_SCORING_SPEC.md` §30's own stated principle, which this document treats as authoritative |
| Before/After persistence (`before_after_assets`) | **READY TO IMPLEMENT** | Fully specified; provider selection affects only `provider`/`generation_params` *content*, not the schema |
| Report/PDF compatibility (`report_files`, content sourcing) | **READY TO IMPLEMENT** | Unchanged table; sourcing paths defined in §13 |
| Payment compatibility (`payments`, `is_unlocked` gating of new fields) | **READY TO IMPLEMENT** | Unchanged table; gating logic is API-layer, not schema |

**No database area is BLOCKED.** Consistent with the explicit instruction not to confuse "formula not calibrated" with "database schema cannot be designed" — every unresolved item in §25 is a content/methodology question this schema is deliberately shaped to absorb without a future migration, not a structural gap.

---

## Final Consistency Pass

Re-checked against `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, and Phase 1 `DATABASE.md`:

1. ✅ Seven poses are mandatory — `pose_type` enum is exactly the seven, and "all seven `VALID`" gates the freeze (§5).
2. ✅ Camera + upload both supported — `pose_images.capture_source` (§2.3).
3. ✅ Capture is resumable — `pose_capture_sets`/`pose_images` exist and persist independently of any analysis (§2).
4. ✅ All seven must be valid before analysis begins — orchestrator-enforced, application-level (§5, §16), consistent with the requirement that this is not database-CHECK-expressible across sibling rows.
5. ✅ Capture set becomes immutable once analysis begins — `pose_capture_sets.status='frozen'` + transactional sequencing (§5).
6. ✅ Questionnaire remains unchanged — `questionnaire_responses` untouched (§1.A).
7. ✅ Cloudflare R2 remains the storage technology, usage extended — every new `storage_reference`-style column reuses the exact same opaque-key pattern (§15.3).
8. ✅ `facial_analyses` remains the content-bearing source of truth — no parallel content table anywhere (§13, DB-P2-11).
9. ✅ No independent Report table introduced — confirmed throughout.
10. ✅ Scoring remains deterministic and versioned — `scoring_version`/`fusion_version`/`measurement_version` columns (§10, §11); no formula stored or implied.
11. ✅ LLM cannot generate/override scores — no schema mechanism lets `analysis_content` (LLM output) write to `feature_scores`/`overall_score`; they are populated by a distinct write path (application-enforced, consistent with `PHASE2_ARCHITECTURE.md` §11 ADR-P2-04).
12. ✅ Missing scores are not fabricated — `score` stays NULL, never a placeholder (§8.2).
13. ✅ Report feature ≠ automatically numerically scorable feature — `scoring_status` explicitly represents the three-way distinction (§8, §19).
14. ✅ Confidence is separate from score — distinct JSONB keys/columns throughout (§8, §10, §15.2 field list).
15. ✅ Before/After is independent from scoring — no shared key/FK between `before_after_assets` and `feature_scores` (§12.4).
16. ✅ Before/After failure does not fail the base analysis — no propagating column/trigger exists (§12.3).
17. ✅ Original/generated images remain separate — structurally distinct tables (§4.5).
18. ✅ Stripe webhook-exclusive unlock remains unchanged — `payments` untouched (§14).
19. ✅ Phase 1 data remains backward compatible — every Phase 2 column nullable, mutual-exclusion CHECK is additive (§23).
20. ✅ No scoring formula/threshold/reference dataset was invented — confirmed throughout §6–§11, §25.

**No contradiction was found and silently resolved.** One genuine tension was identified and is explicitly flagged rather than resolved:

### Cross-Document Conflict / Decision Required

**None found requiring escalation.** The only open items are the already-enumerated, already-flagged upstream TBDs (§25) — no upstream document was found to contradict another on any point this database design relies on. `PHASE2_SCORING_SPEC.md` §30's own statement that database design "may begin now" against its conceptual contract, and `PHASE2_ARCHITECTURE.md` §32.4's explicit confirmation that "nothing... blocks starting `PHASE2_DATABASE.md`," are both consistent with every other document reviewed.

---

*This document is a database-design artifact only. It does not implement code, create migrations, modify Phase 1 `DATABASE.md` or any other existing document, create API endpoints, implement CV/scoring/image-generation logic, or begin implementation. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, and `PHASE2_ARCHITECTURE.md`.*
