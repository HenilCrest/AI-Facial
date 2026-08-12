# PHASE2_API_SPEC.md
### AI Facial Analysis Platform — Phase 2 API Contract / Design Specification

**Status:** Draft API contract — design only, not an implementation artifact
**Legend:** ✅ Confirmed (from upstream documents) · 🔵 Proposed (API-design recommendation, not client-specified) · 🔴 TBD / open decision

---

## 0. Document Purpose and Authority

This document defines the **Phase 2 API contract** for the AI Facial Analysis Platform: HTTP endpoints, request/response shapes, status codes, error codes, authorization rules, idempotency, and concurrency behavior. It contains **no route implementations, no controller/service code, no ORM/database migrations, no CV/scoring/image-generation logic, and no frontend components.**

**Authority order consulted (highest first):**
1. `PHASE2_REQUIREMENTS_ANALYSIS.md`
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md`
5. `PHASE2_ARCHITECTURE.md`
6. `PHASE2_DATABASE.md` — the authoritative persistence design for this API; this document does not silently contradict or redesign it.

**Phase 1 documents consulted for backward compatibility:** `API_SPEC.md`, `DATABASE.md`, `ARCHITECTURE.md`, `REPORT_DATA_MAPPING.md`, `REPORT_TEMPLATE.md`, `REPORT_DESIGN_SPEC.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `CLAUDE.md`.

**This document does not:** modify code, implement routes/controllers/services, create database migrations, modify Phase 1 `API_SPEC.md` or any other existing document, modify `TASKS.md`, implement CV/scoring/Before-After logic, implement frontend components, or begin Phase 2 implementation. It produces exactly one artifact: `docs/PHASE2_API_SPEC.md`.

---

## 1. Phase 1 → Phase 2 API Impact Analysis

### A. Existing Phase 1 endpoints that remain UNCHANGED

| Endpoint | Why unchanged |
|---|---|
| `POST /api/v1/auth/signup`, `/signin`, `/signout`, `GET /api/v1/auth/me` | No Phase 2 requirement touches authentication (P2-14). |
| `GET /api/v1/questionnaire`, `POST /api/v1/questionnaire/responses`, `GET /api/v1/questionnaire/responses/{id}` | P2-09 confirms the 23-question questionnaire is unchanged. |
| `POST /api/v1/images/upload`, `GET /api/v1/images/{id}` | Serve Phase 1 legacy single-photo analyses only; not used by the Phase 2 seven-pose flow. Retained for backward compatibility (`PHASE2_DATABASE.md` §1.A, §23). |
| `POST /api/v1/payments/checkout`, `POST /api/v1/payments/webhook`, `GET /api/v1/payments/{id}` | Stripe webhook-exclusive unlock explicitly preserved (`PHASE2_REQUIREMENTS_ANALYSIS.md` §14; `PHASE2_ARCHITECTURE.md` §18). |
| `GET /api/v1/reports/{id}/download` | Reuses the unchanged `report_files` model (`PHASE2_DATABASE.md` §13). |

### B. Existing Phase 1 endpoints that need to be EXTENDED

| Endpoint | Extension | Why |
|---|---|---|
| `POST /api/v1/analysis` | Accepts a new, mutually-exclusive `pose_capture_set_id` input alongside the existing `uploaded_image_id` input | This **is** the confirmed "Start Analysis" operation (§12) — extending it avoids a duplicate endpoint for the same business action, and mirrors `facial_analyses`' own mutual-exclusion design (`PHASE2_DATABASE.md` §21.1) |
| `GET /api/v1/analysis/{id}` | `preview` gains an optional `overall_score`/`overall_confidence` (pre-payment-visible per `PHASE2_REQUIREMENTS_ANALYSIS.md` §11); an optional, best-effort derived `processing_stage` field may also be exposed (§13.1) | Same resource, richer content — not a new resource |
| `GET /api/v1/reports/{id}` | Response gains `feature_scores`, `overall_score_contributing_features`, `scoring_version`, `chart`, `visual_evidence`, `before_after`, and asset descriptors, all payment-gated per field | Extends the existing report envelope rather than introducing a parallel Report resource (`PHASE2_ARCHITECTURE.md` §12, ADR-P2-10) |
| `GET /api/v1/reports` | List items gain lightweight fields: `capture_model`, `overall_score` (nullable), `before_after_available` (boolean) | Dashboard/report-history extension per `PHASE2_PRD.md` §18 |

### C. New Phase 2 endpoints that are genuinely required

| Endpoint | Why it is needed |
|---|---|
| `POST /api/v1/capture-sets` | A seven-pose capture attempt has its own pre-analysis, resumable lifecycle that no existing endpoint represents (`PHASE2_DATABASE.md` §2.1) |
| `GET /api/v1/capture-sets/active` | Resume flow needs a way to find the authenticated user's in-progress capture without knowing its ID |
| `GET /api/v1/capture-sets/{id}` | Retrieves capture-set state and derived N/7 progress in one response |
| `PUT /api/v1/capture-sets/{id}/poses/{poseType}` | Upload/replace/recapture/re-upload a single pose slot — one resource represents "the pose slot's current image" (§6) |
| `DELETE /api/v1/capture-sets/{id}/poses/{poseType}` | Remove a pose slot, returning it to `PENDING` |
| `GET /api/v1/reports/{id}/before-after` | Before/After has a genuinely distinct, selective, retryable lifecycle that does not fit inside the base report GET without bloating it for the common case where a feature has no Before/After |
| `POST /api/v1/reports/{id}/before-after/{feature}/retry` | Explicit, confirmed retry requirement (§21) for a failure-isolated pipeline |

No endpoint is introduced merely because a new database table exists — `analysis_derived_assets` (crops/annotations), for example, is exposed as an embedded field inside `GET /api/v1/reports/{id}` (§18–19), not as its own CRUD resource, because the confirmed requirement is "the report shows relevant visual evidence," not "the client manages derived assets independently."

### D. Existing Phase 1 authentication/payment/report contracts reused

- Session-cookie authentication (§4) — unchanged, reused for every new endpoint.
- The `{success, message, data|errors}` envelope (§5) — unchanged, reused for every new endpoint.
- The Stripe webhook-exclusive `is_unlocked` gate — unchanged; Phase 2 content is withheld/shown per-field at the same gate (§14).
- The create-then-poll pattern already established for `POST /api/v1/analysis` → `GET /api/v1/analysis/{id}` — extended, not replaced, for pose validation and capture-set operations (§8).
- Ownership-scoping (`user_id` re-verified server-side on every read) — reused unchanged for every new resource (`PHASE2_DATABASE.md` §15).

### E. Existing endpoints that should NOT be duplicated

- No separate `/poses/upload`-vs-`/poses/camera` split — camera and file upload feed the same `PUT .../poses/{poseType}` contract (§6), per the explicit instruction not to fork on capture source.
- No separate `/capture-sets/{id}/progress` endpoint — `GET /capture-sets/{id}` already derives and returns progress (§11).
- No separate `/analyses/{id}/scores` endpoint — scores are embedded in `GET /analysis/{id}` (overall, pre-payment) and `GET /reports/{id}` (full, post-payment) (§15).
- No separate crop/annotation CRUD endpoints — embedded in the report response (§19).
- No separate "generate Before/After" endpoint — generation is orchestrator-triggered, not client-triggered (§20).

### F. Phase 1 endpoint assumptions superseded by seven-pose capture

| Phase 1 assumption | Phase 2 supersession |
|---|---|
| `POST /api/v1/analysis` takes exactly one `uploaded_image_id` | Now accepts exactly one of `uploaded_image_id` **or** `pose_capture_set_id` — mutually exclusive, mirroring the database check constraint (`PHASE2_DATABASE.md` §21.1) |
| `POST /api/v1/images/upload` is the only way to get analyzable image evidence into the system | Superseded for Phase 2 flows by the seven-pose capture-set/pose-slot endpoints (§6–§11); `POST /api/v1/images/upload` remains valid only for legacy single-photo analyses |
| An image's validation is a single pass/fail (`validation_status`) | A pose image's validation is two-layer (pose-correctness + image-quality) with a structured, multi-check result (§7) |

---

## 2. API Design Principles

Restated and applied from Phase 1's existing goals (`API_SPEC.md` §2), not reinvented:

- **REST-style contracts**, matching Phase 1's plural-noun, snake_case-JSON convention — no new style is introduced.
- **Authenticated ownership derived server-side.** No endpoint accepts or trusts a client-supplied `user_id`; every resource's owner is resolved from the session, exactly as Phase 1 requires (`ARCHITECTURE.md` §9; `PHASE2_DATABASE.md` §15.2).
- **User-facing resources scoped to the authenticated user.** Every capture-set, pose, derived-asset, and Before/After query is implicitly filtered to the caller.
- **Opaque UUID identifiers** throughout — matches `DATABASE.md`'s primary-key convention.
- **Consistent Phase 1 response envelope/error conventions** (§5–§6 below) — no second envelope shape is introduced for Phase 2 endpoints.
- **Idempotency where retries are realistically expected** — pose upload/replace, Start Analysis, Before/After retry, and (unchanged) the payment webhook (§30).
- **The API does not expose R2 object keys directly.** Every asset is returned as a signed/private URL descriptor, never a raw `storage_reference` (§19, per `PHASE2_ARCHITECTURE.md` §5.3, `PHASE2_DATABASE.md` §15.3).
- **Payment unlock remains webhook-exclusive.** No Phase 2 endpoint can set `is_unlocked = true`.
- **The LLM never calculates or overrides scores.** No endpoint accepts a client- or LLM-supplied score value; `feature_scores`/`overall_score` are read-only API output, never request input.
- **Generated Before/After assets remain simulations, not original evidence** — always returned as a structurally distinct object from original/derived assets, never merged into the same list without a type discriminator.
- **Phase 1 endpoints remain backward compatible** wherever possible — no Phase 1 endpoint's existing response shape loses a field or changes a field's meaning.

No new API style is invented — every decision below chooses the option closest to an existing Phase 1 precedent.

---

## 3. End-to-End Phase 2 API Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as Next.js Frontend
    participant BE as FastAPI Backend
    participant DB as PostgreSQL
    participant CV as CV Pipeline
    participant Score as Scoring Engine
    participant LLM as LLM Layer
    participant BA as Before/After Pipeline
    participant Stripe as Stripe

    User->>FE: Complete questionnaire (unchanged)
    FE->>BE: POST /api/v1/questionnaire/responses
    BE-->>FE: 201 Created (questionnaire_response_id)

    User->>FE: Begin seven-pose capture
    FE->>BE: POST /api/v1/capture-sets
    BE->>DB: INSERT pose_capture_sets (status=in_progress)
    BE-->>FE: 201 Created (capture_set_id, 0/7)

    loop For each of 7 poses, in fixed order starting FRONT_FACE (2026-08-11, §6.2)
        User->>FE: Capture (camera) or select (upload) a pose image
        FE->>BE: PUT /api/v1/capture-sets/{id}/poses/{poseType}
        BE->>DB: UPSERT pose_images (status=UPLOADED_CAPTURED→VALIDATING)
        BE-->>FE: 202 Accepted (status=VALIDATING)
        BE->>CV: Pose-correctness + image-quality validation
        CV-->>BE: validation_details
        BE->>DB: UPDATE pose_images (status=VALID|REJECTED)
        FE->>BE: GET /api/v1/capture-sets/{id} (poll)
        BE-->>FE: 200 OK (N/7, per-pose states)
    end

    User->>FE: Start Analysis (enabled once 7/7 VALID)
    FE->>BE: POST /api/v1/analysis (pose_capture_set_id)
    BE->>DB: Freeze capture set + INSERT facial_analyses (single transaction)
    BE-->>FE: 202 Accepted (analysis_id, status=pending)
    BE->>CV: Per-pose landmark/measurement extraction
    CV-->>BE: measurements
    BE->>Score: Fusion + scoring
    Score-->>BE: feature_scores, overall_score, confidence
    BE->>LLM: Multi-pose, score-aware narrative prompt
    LLM-->>BE: analysis_content
    BE->>DB: UPDATE facial_analyses (status=completed)
    BE->>BA: (async, independent) Generate eligible Before/After assets
    BA-->>BE: before_after_assets rows

    FE->>BE: GET /api/v1/analysis/{id} (poll)
    BE-->>FE: 200 OK (status=completed, preview incl. overall_score)

    FE->>BE: POST /api/v1/payments/checkout (unchanged)
    BE->>Stripe: Create Checkout Session
    Stripe-->>BE: session_url
    User->>Stripe: Pay
    Stripe->>BE: POST /api/v1/payments/webhook
    BE->>DB: payments.status=succeeded, facial_analyses.is_unlocked=true

    FE->>BE: GET /api/v1/reports/{id}
    BE-->>FE: 200 OK (full report: features, scores, chart, evidence, Before/After refs)

    FE->>BE: GET /api/v1/reports/{id}/before-after
    BE-->>FE: 200 OK (per-feature generation status + signed URLs)

    FE->>BE: GET /api/v1/reports/{id}/download (unchanged)
    BE-->>FE: 200 OK (PDF)

    FE->>BE: GET /api/v1/reports (unchanged, extended fields)
    BE-->>FE: 200 OK (dashboard list)
```

**No internal pipeline stage is a public endpoint.** CV extraction, multi-view fusion, scoring computation, and LLM narrative generation are internal orchestrator steps behind `POST /api/v1/analysis` → `GET /api/v1/analysis/{id}`, exactly as Phase 1 already hides CV/LLM behind one polled resource (`API_SPEC.md` §3). Before/After generation is orchestrator-triggered as a branch off the finished report, not a client-called "generate" endpoint (§20).

---

## 4. Capture Set API

### 4.1 Endpoint Decision

🔵 **API-P2-01:** Adopt

```
POST   /api/v1/capture-sets
GET    /api/v1/capture-sets/active
GET    /api/v1/capture-sets/{id}
```

— consistent with Phase 1's plural-noun resource convention (`questionnaire/responses`, `payments`). `GET .../active` (not a path-parameter lookup) is chosen over requiring the client to already know the ID, because the confirmed resumability requirement (P2-08) means the client frequently does **not** have the ID on hand (e.g., a fresh page load after returning days later) — this mirrors the same "the client shouldn't need to remember an ID to resume" reasoning already implicit in Phase 1's session-based auth design.

A single `GET /api/v1/capture-sets/{id}` response returns **both** capture-set metadata **and** derived pose progress (§11) — no separate `/progress` endpoint, per the explicit instruction to avoid a duplicate endpoint when one response can responsibly serve both needs.

### 4.2 `POST /api/v1/capture-sets`

**Purpose:** Begins a new seven-pose capture attempt.

**Authentication Required:** Yes.

**Request Body:** `{}` (no fields required — capture-set creation carries no input beyond the authenticated identity, matching `pose_capture_sets`' minimal column set, `PHASE2_DATABASE.md` §2.2).

**Business Rule — Single Active Capture Set:** 🔵 **PROPOSED:** if the caller already has an `in_progress` capture set, this endpoint returns the **existing** set (`200 OK`) rather than creating a second one, so the client can call it unconditionally on "Start New Analysis" without first checking for an existing draft. This behavior depends on the intended invariant **"at most one `in_progress` `pose_capture_sets` row may exist per user."**

> 🔴 **DATABASE/API CONSISTENCY CHANGE REQUIRED BEFORE IMPLEMENTATION.** `PHASE2_DATABASE.md` does not currently enforce this invariant with a database-level constraint, so it is presently **application-level only** and race-prone under concurrent requests (two simultaneous `POST /capture-sets` calls could each observe "no existing set" and both insert, producing two `in_progress` rows for the same user). This API is designed **assuming** the invariant holds. Recommended, but **not adopted here** (this document does not modify `PHASE2_DATABASE.md`): a database-level partial unique constraint/index conceptually equivalent to `UNIQUE(user_id) WHERE status = 'in_progress'` on `pose_capture_sets`. See §25 and §40 for the full cross-document gap record.

**Success Response — `201 Created` (new set):**

```json
{
  "success": true,
  "message": "Capture set created.",
  "data": {
    "id": "c1a2b3d4-...-captureset",
    "status": "in_progress",
    "poses_completed": 0,
    "poses_total": 7,
    "created_at": "2026-08-05T10:00:00Z"
  }
}
```

**Success Response — `200 OK` (existing in-progress set returned instead):** same shape, with current progress reflected.

**Error Responses:** `401`.

**HTTP Status Codes:** `200`, `201`, `401`, `500`.

---

### 4.3 `GET /api/v1/capture-sets/active`

**Purpose:** Resume flow — retrieves the authenticated user's `in_progress` capture set, if one exists, without the client needing to know its ID.

**Authentication Required:** Yes.

**Success Response — `200 OK` (exists):** same shape as `GET /capture-sets/{id}` (§4.4).

**Success Response — `200 OK` (none exists):**

```json
{ "success": true, "message": "", "data": null }
```

🔵 `200` with `data: null` (not `404`) is chosen because "no active capture" is an expected, common state (e.g., a brand-new user, or a user with only completed/frozen sets), not an error — matching the same reasoning Phase 1 uses for `GET /reports` returning an empty list rather than `404` when a user has no reports.

**HTTP Status Codes:** `200`, `401`.

---

### 4.4 `GET /api/v1/capture-sets/{id}`

**Purpose:** Retrieves capture-set state and per-pose progress in one response — the primary polling target during capture (§8) and the resume target once an ID is known.

**Authentication Required:** Yes. **Authorization:** caller must own the capture set.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "c1a2b3d4-...-captureset",
    "status": "in_progress",
    "poses_completed": 4,
    "poses_total": 7,
    "can_start_analysis": false,
    "poses": {
      "FRONT_FACE":     { "status": "VALID",       "capture_source": "camera", "rejection_reason": null, "validated_at": "2026-08-05T10:05:00Z" },
      "LEFT_PROFILE":   { "status": "VALID",       "capture_source": "upload", "rejection_reason": null, "validated_at": "2026-08-05T10:06:00Z" },
      "RIGHT_PROFILE":  { "status": "REJECTED",     "capture_source": "camera", "rejection_reason": "Image does not match the Right Profile pose.", "validated_at": "2026-08-05T10:07:00Z" },
      "LEFT_45":        { "status": "VALID",       "capture_source": "camera", "rejection_reason": null, "validated_at": "2026-08-05T10:08:00Z" },
      "RIGHT_45":       { "status": "UPLOADED_CAPTURED", "capture_source": "upload", "rejection_reason": null, "validated_at": null },
      "SMILE":          { "status": "PENDING",     "capture_source": null,    "rejection_reason": null, "validated_at": null },
      "TOP_OF_HEAD":    { "status": "VALID",       "capture_source": "camera", "rejection_reason": null, "validated_at": "2026-08-05T10:09:00Z" }
    }
  }
}
```

`can_start_analysis` is derived (`COUNT(status='VALID') = 7`), never stored, per `PHASE2_DATABASE.md` §2.5's explicit "progress is always derived" decision. All seven `pose_type` keys are always present, even for slots never yet touched (`status: "PENDING"`), so the client can render all seven slots from one response without conditional logic.

🔵 **This response intentionally omits per-pose `validation_details`** (the full structured check breakdown, `PHASE2_DATABASE.md` §3.2) to keep the polled resource lightweight; the full breakdown is returned only by the pose-slot response immediately after a submission (§6.4), where the user actually needs the detail to correct a rejection. If a client needs to re-display detailed rejection reasoning after a page reload, `rejection_reason` (human-readable summary) is sufficient for the confirmed requirement ("clear, actionable reason") — see §41 for the one open question this raises.

**Error Responses:** `403` (not owner), `404` (no such capture set).

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

---

## 5. Seven Required Poses

✅ **CONFIRMED set**, used verbatim as the `pose_type` path segment and JSON key:

`FRONT_FACE`, `LEFT_PROFILE`, `RIGHT_PROFILE`, `LEFT_45`, `RIGHT_45`, `SMILE`, `TOP_OF_HEAD`

— reusing `PHASE2_DATABASE.md` §2.3's exact enum values so the API requires no translation layer against the schema. All seven are mandatory (§10, §12); none may be omitted, substituted, or renamed at the API boundary.

**Camera capture and file upload feed the identical `PUT .../poses/{poseType}` contract** (§6) — the request carries `capture_source: "camera" | "upload"` as a form field, not a different endpoint or path, per the explicit instruction not to fork on capture source.

---

## 6. Pose Upload Contract

### 6.1 Endpoint Decision

🔵 **API-P2-02:** `PUT /api/v1/capture-sets/{captureSetId}/poses/{poseType}` — **upsert semantics**.

**Why PUT, not POST:** a pose slot has exactly one current image (`pose_images` has a `UNIQUE (pose_capture_set_id, pose_type)` constraint, `PHASE2_DATABASE.md` §2.3) — this is a textbook PUT-as-replace resource, not a collection a client appends to. `POST /capture-sets/{id}/poses` was evaluated and rejected: it would imply a growing collection (matching Phase 1's `POST /images/upload` pattern for a *new* resource each call), which is the wrong model here — replacing "Left Profile" must update the **same** logical slot, not create a second one requiring the client or server to disambiguate "which Left Profile image is current." `PUT` directly expresses "this is now the Left Profile image," matching HTTP's idempotent-replace semantics.

### 6.2 `PUT /api/v1/capture-sets/{captureSetId}/poses/{poseType}`

**Purpose:** Submit (initial upload, replace, recapture, or re-upload) the image for one pose slot.

**Authentication Required:** Yes. **Authorization:** caller must own the capture set.

**Content Type:** `multipart/form-data` (matches Phase 1's `POST /images/upload` convention, `API_SPEC.md` §8.4).

**Path Parameters:** `captureSetId` (UUID), `poseType` (one of the seven enum values, §5).

**Request Body (multipart fields):**

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | binary (image) | Yes | Same field name as Phase 1's image upload, for consistency |
| `capture_source` | string (`camera` \| `upload`) | Yes | Per P2-02; not inferred server-side |

**Validation Rules:**
- `captureSetId` must belong to the caller and have `status = 'in_progress'` (§9 — rejected with `409` once frozen).
- `poseType` must be one of the seven confirmed values (§5); any other value is `422`.
- File must be present, non-empty, and pass the same basic file-type/size checks as Phase 1's image upload (`ARCHITECTURE.md` §9); exact size/format limits are 🔴 TBD, see §33.
- **Concurrency guard:** if the slot's current `status = 'VALIDATING'`, the request is rejected with `409 Conflict` rather than allowed to race — see §9 and §31 for the full race analysis. The client is expected to poll (§8) until validation settles, then retry.
- **Order guard (2026-08-11 client direction — supersedes P2-FR-003/§21.2's "any order" acceptance criterion, `PHASE2_PRD.md`):** `poseType` must be the current next-expected pose in `POSE_TYPES` order (Front Face first) or an earlier, already-`VALID` slot being redone — a submission for a later pose while an earlier one isn't yet `VALID` is rejected with `409 Conflict` (`POSE_OUT_OF_ORDER`). Redoing an earlier `VALID` slot cascades: every later slot is deleted (reported as `PENDING` on next fetch, same as an untouched slot), since it was validated — including cross-slot face-identity matching — against a photo that no longer exists. See `docs/superpowers/specs/2026-08-11-pose-capture-order-design.md`.

**Success Response — `202 Accepted`:**

```json
{
  "success": true,
  "message": "Pose image submitted for validation.",
  "data": {
    "capture_set_id": "c1a2b3d4-...-captureset",
    "pose_type": "LEFT_PROFILE",
    "status": "VALIDATING",
    "capture_source": "camera"
  }
}
```

`202 Accepted` (not `201 Created`) is used deliberately, mirroring Phase 1's `POST /analysis` reasoning (`API_SPEC.md` §8.6): the resource is accepted immediately, but the meaningful result (`VALID`/`REJECTED`) is not yet known — the client polls `GET /capture-sets/{id}` (§4.4) or re-fetches this same pose slot (§6.4) for the outcome. See §8 for the full sync-vs-async decision.

**Error Responses:**
- `409 Conflict` — capture set is `frozen` (§9), the slot is currently `VALIDATING` (§31), or `poseType` is later than the current next-expected pose (`POSE_OUT_OF_ORDER`, 2026-08-11).
- `413 Payload Too Large`, `415 Unsupported Media Type`, `422 Unprocessable Entity` — same meaning as Phase 1's image upload (`API_SPEC.md` §8.4).
- `404 Not Found` — capture set does not exist or is not owned by the caller.

**HTTP Status Codes:** `202`, `401`, `404`, `409`, `413`, `415`, `422`, `500`.

**State Transitions:** `PENDING`/`REJECTED`/`VALID` → `UPLOADED_CAPTURED` → `VALIDATING` → `VALID`/`REJECTED`, per `PHASE2_DATABASE.md` §3.1. A replace against an already-`VALID` slot is permitted (pre-freeze) and re-enters the same pipeline, clearing the prior `validation_details`.

**Idempotency:** Not naturally idempotent at the HTTP-method level (each call submits a new image and re-triggers validation, so retrying with the *same* file after a network failure re-validates rather than no-ops) — see §30 for why this is acceptable and where a stronger guarantee would be needed.

---

### 6.3 Why Not `/replace`, `/reupload`, `/recapture`

🔵 **API-P2-03 (rejected alternative):** Separate `/replace`, `/reupload`, `/recapture` endpoints were evaluated and rejected — all three are the identical operation (PUT-upsert onto the same slot) with different user-facing labels for the same underlying request. Introducing three endpoints for one operation would violate the "avoid unnecessary endpoints when PUT/upsert semantics already represent the operation" instruction and would require the client to pick among three functionally-identical calls with no server-side behavioral difference.

---

### 6.4 `GET /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (single-slot detail)

🔵 **PROPOSED**, not explicitly requested by name in the source instructions but justified as the natural complement to `PUT`: returns the **full** `validation_details` breakdown (§7) for one slot immediately after submission, without the client re-fetching the entire capture set. `GET /capture-sets/{id}` (§4.4) remains the primary polling target for overall progress; this endpoint exists for the "show me exactly why this one image was rejected" UI moment.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "pose_type": "LEFT_PROFILE",
    "status": "REJECTED",
    "capture_source": "camera",
    "rejection_reason": "Image does not clearly show the required profile angle.",
    "validation": {
      "pose_correctness": { "passed": false, "detected_pose": "LEFT_45" },
      "face_detected": true,
      "single_usable_face": true,
      "sharpness": { "passed": true },
      "lighting": { "passed": true },
      "obstruction": { "passed": true },
      "framing": { "passed": true },
      "pose_specific_regions_visible": { "passed": false },
      "overall_usable": false
    },
    "user_guidance": [
      "The submitted image looks closer to a 45° angle than a full Left Profile. Turn your head further to the side so your ear is fully visible."
    ],
    "validated_at": "2026-08-05T10:07:00Z"
  }
}
```

This shape directly reuses `PHASE2_DATABASE.md` §3.2's `validation_details` JSONB, translated field-for-field into the API — no internal CV thresholds, model names, or numeric scores are exposed (§7). `user_guidance` is a derived, human-readable array built from whichever checks `passed: false`; it is not stored separately in the database.

**Error Responses:** `403`, `404` (capture set or pose slot not found — a `PENDING` slot with no submission yet still returns `200` with `status: "PENDING"` and `validation: null`, not `404`, matching §4.4's "all seven keys always present" principle).

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

---

## 7. Pose Validation Contract

The response shape at §6.4 already defines the validation contract; this section documents its design rationale.

- **Pose correctness** and **image quality** are represented as **sibling keys** (`pose_correctness` alongside `face_detected`, `sharpness`, etc.), not nested one inside the other — reflecting the confirmed requirement that they are "distinct product concerns" (`PHASE2_REQUIREMENTS_ANALYSIS.md` §7) while still being communicable together in one rejection.
- **No numeric thresholds are exposed** — every check is `{ passed: true|false, ...optional detail }`, never a raw blur score, angle-tolerance number, or confidence percentage. This directly matches `PHASE2_DATABASE.md` §3.2's own design ("no numeric thresholds appear inside this structure") and avoids leaking CV implementation/calibration detail to the client.
- **`rejection_reasons` (plural, internal) vs. `user_guidance` (API-facing):** the database's `validation_details.rejection_reasons` array (implementation-facing codes/free text) is translated into `user_guidance` (client-facing, actionable sentences) at the API boundary — the exact translation logic (code → sentence) is an implementation detail, not fixed by this contract.
- **`overall_usable`** is the single authoritative pass/fail the client should key its UI off of; `status: "VALID"`/`"REJECTED"` on the parent resource is derived from it.

---

## 8. Sync vs. Async Validation

🔵 **API-P2-04 — Decision: Async (Option B), with polling via the existing capture-set resource.**

**Reasoning, per the required evaluation against `PHASE2_ARCHITECTURE.md`:**
- `PHASE2_ARCHITECTURE.md` §4 describes validation as a multi-stage pipeline (basic file check → face detection → pose classification → image-quality checks → pose-specific visibility checks) — materially more work than Phase 1's single-image "basic content sanity check," which itself already returns `pending` and is polled (`API_SPEC.md` §8.4).
- `PHASE2_ARCHITECTURE.md` §16 recommends treating heavier Phase 2 workloads as asynchronous, create-then-poll, extending Phase 1's own anticipated evolution rather than inventing a new pattern.
- No WebSocket/SSE is introduced — `PHASE2_ARCHITECTURE.md` §16.2 explicitly frames external real-time infrastructure as adopted only if simple polling proves insufficient, not by default. Polling `GET /capture-sets/{id}` at a short interval (client-side polling cadence is a frontend implementation detail, not fixed here) is judged sufficient for a single-image validation pass, which is expected to complete quickly relative to the full seven-image analysis.

**No separate poll endpoint is introduced for validation** — the client polls the same `GET /capture-sets/{id}` (§4.4) it already needs for overall N/7 progress, or `GET .../poses/{poseType}` (§6.4) if only that slot's detail is needed. This satisfies the "avoid inventing WebSockets/SSE unless there is a real requirement" instruction and the "prefer the simpler design" default.

---

## 9. Replace / Re-upload / Re-capture

Handled entirely by the single `PUT .../poses/{poseType}` contract (§6.2) — no dedicated endpoints, per §6.3.

**Rules enforced:**
- **Blocked after freeze:** if `pose_capture_sets.status = 'frozen'`, every `PUT`/`DELETE` against its poses returns `409 Conflict` with `error.code = "CAPTURE_SET_FROZEN"` (§28) and a message directing the user to "Start New Analysis," per the confirmed post-analysis immutability requirement (P2-24/BR2-007).
- **Old validation invalidated on replace:** a `PUT` against a `VALID` slot immediately transitions it to `UPLOADED_CAPTURED` → `VALIDATING`, clearing the prior `validation_details` — old results never remain visible alongside a new image.
- **Stale-validation race (Image A vs. Image B):**

  **Analysis:** `PHASE2_DATABASE.md` §17 closes this race at the database layer via an application-level compare-and-swap: the validation-completion write is `UPDATE pose_images SET status='VALID'|'REJECTED', validation_details=... WHERE id=? AND status='VALIDATING'`, and — critically for the API layer — **this specification blocks a replace or remove request outright while the slot is `VALIDATING`** (§6.2's `409` rule, and §10.1 for `DELETE`), rather than allowing a second image to be accepted mid-validation. Concretely: Image A upload → `VALIDATING`; a `PUT` or `DELETE` attempting to touch the slot while Image A is still `VALIDATING` is rejected with `409` before it can touch the row; only once Image A's validation completes (`VALID` or `REJECTED`) may the user replace or remove the image.

  **Finding: closed for Phase 2 v1, by a deliberate design tradeoff — not the only possible long-term solution.** The database's status-based compare-and-swap, combined with this API's `409`-while-`VALIDATING` rule on both `PUT` and `DELETE`, fully closes the race described in the task brief for the current design (Image A's stale result can never be written against Image B, because Image B cannot be accepted until Image A's validation has already resolved). No version/request-identity token, upload-generation identifier, or validation-job identity is introduced to achieve this — the tradeoff is that the user cannot replace or remove a pose while it is actively validating; they must wait for the (expected-to-be-brief) validation pass to settle before retrying. 🔵 **This is a Phase 2 v1 design choice, not a structural inevitability:** if a future UX requirement calls for allowing immediate replacement while validation is still running (e.g., to avoid any perceptible "locked" moment in the capture UI), the persistence/API design would need to introduce a revision number, upload-generation identifier, validation-job identity, or an equivalent stale-result-protection mechanism so a late-arriving Image A validation result can be recognized as stale and discarded rather than blocked pre-emptively. No such mechanism is designed or implemented here — this paragraph documents the tradeoff for future reference, it does not propose adopting it now. This is recorded as **API-P2-05** in §42.

- **Progress effect:** removing or replacing a `VALID` slot immediately reduces the derived `poses_completed` count on the next `GET /capture-sets/{id}` — no client-side recalculation needed, since the count is always server-derived (§4.4).

---

## 10. Remove Pose

### 10.1 `DELETE /api/v1/capture-sets/{captureSetId}/poses/{poseType}`

**Purpose:** Removes a previously submitted pose image, returning the slot to `PENDING`.

**Authentication Required:** Yes. **Authorization:** owner only.

**Validation Rules:**
- Capture set must have `status = 'in_progress'` — `409 CAPTURE_SET_FROZEN` once frozen, same rule as §9.
- If the slot is currently `VALIDATING`, the request is rejected with `409` (same concurrency guard as §6.2/§9), so a remove cannot race an in-flight validation completion either.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "Pose removed.",
  "data": { "capture_set_id": "c1a2b3d4-...-captureset", "pose_type": "LEFT_PROFILE", "status": "PENDING" }
}
```

**Error Responses:** `404` (capture set or already-`PENDING` slot — removing an already-`PENDING` slot is treated as a no-op success, not an error, matching idempotent-DELETE semantics), `409`.

**HTTP Status Codes:** `200`, `401`, `403`, `404`, `409`.

**R2 Cleanup:** 🔴 **Not defined here.** Per the explicit instruction not to assume physical deletion behavior while retention policy remains open (`PHASE2_REQUIREMENTS_ANALYSIS.md` §18), this endpoint's contract is limited to the **logical** removal (the `pose_images` row/slot state) — whether the underlying R2 object is immediately deleted, retained, or garbage-collected later is an implementation/retention decision, not fixed by this API contract. See §40.

---

## 11. Capture Progress / Resume

Fully satisfied by `GET /api/v1/capture-sets/{id}` (§4.4) and `GET /api/v1/capture-sets/active` (§4.3) — no dedicated `/progress` endpoint, per the explicit instruction to avoid one if the capture-set GET already provides this naturally.

`poses_completed`, `poses_total` (always `7`), and `can_start_analysis` are **derived** on every read from the seven `pose_images` rows' `status` values (`PHASE2_DATABASE.md` §2.5) — never a stored counter, so there is no drift risk between a cached count and the underlying slot states. The full seven-key `poses` object (§4.4) gives the client everything needed to render "4/7 poses completed" plus each slot's individual state without a second request.

---

## 12. Start Analysis / Freeze Boundary

### 12.1 Endpoint Decision

🔵 **API-P2-06 — Decision: extend the existing `POST /api/v1/analysis`, not a new `POST /capture-sets/{id}/start-analysis`.**

**Evaluation against both options:**

| Option | Assessment |
|---|---|
| `POST /capture-sets/{id}/start-analysis` | Would create a second endpoint for the same business action ("begin full facial analysis") that Phase 1's `POST /analysis` already represents for the single-photo case — violating the instruction not to duplicate an existing endpoint for the same operation |
| **`POST /api/v1/analysis` extended** ✅ selected | Directly mirrors `facial_analyses`' own mutually-exclusive `uploaded_image_id`/`pose_capture_set_id` design (`PHASE2_DATABASE.md` §21.1) — the API's request shape follows the same "exactly one of two inputs" pattern as the row it creates. One resource ("Analysis"), one creation endpoint, two valid input shapes — consistent with Phase 1's existing single-endpoint-per-resource convention |

### 12.2 `POST /api/v1/analysis` (extended)

**Request Body — legacy (unchanged):**
```json
{ "questionnaire_response_id": "9c3e1a2e-...", "uploaded_image_id": "5b1e9f0a-...-image" }
```

**Request Body — Phase 2 (new):**
```json
{ "questionnaire_response_id": "9c3e1a2e-...", "pose_capture_set_id": "c1a2b3d4-...-captureset" }
```

**Validation Rules (new, additive to §8.6 of `API_SPEC.md`):**
- Exactly one of `uploaded_image_id` / `pose_capture_set_id` must be present — both or neither is `422 Unprocessable Entity`, mirroring the database's CHECK constraint (`PHASE2_DATABASE.md` §21.1) at the API boundary rather than relying on the database to reject it.
- `pose_capture_set_id` must belong to the caller, have `status = 'in_progress'`, and have all seven `pose_images` at `status = 'VALID'` — otherwise `409 Conflict` (`CAPTURE_NOT_READY`, §28).
- `questionnaire_response_id` must have `completed_at` set — same rule as Phase 1.

**Server-Side Sequence (atomic, matching `PHASE2_ARCHITECTURE.md` §6.1 / `PHASE2_DATABASE.md` §5.3):**
1. Authenticate user.
2. Verify ownership of `pose_capture_set_id` (or `uploaded_image_id`, legacy path).
3. Verify capture set `status = 'in_progress'`.
4. Verify all seven pose slots exist and are `VALID`.
5. **Single transaction:** `UPDATE pose_capture_sets SET status='frozen', frozen_at=now() WHERE id=? AND status='in_progress'` → **then** `INSERT INTO facial_analyses (... pose_capture_set_id ...)`.
6. Return the created analysis.

**Success Response — `202 Accepted`:** same shape as Phase 1 (`API_SPEC.md` §8.6), unchanged.

**Idempotency (concurrent double-submit):** ✅ **CONFIRMED behavior, per the task's explicit preference:** if a second `POST /api/v1/analysis` arrives for the **same** `pose_capture_set_id` after the first has already succeeded, the database's `UNIQUE (pose_capture_set_id)` constraint on `facial_analyses` (`PHASE2_DATABASE.md` §6.3, §17) causes the second `INSERT` to fail with a uniqueness violation; the API layer catches this specific violation and returns the **already-created** analysis with `200 OK` (not `202`, since nothing new was created) rather than a generic `500` or a confusing `409`. This is the "prefer returning/referencing the already-created analysis" behavior the task explicitly asks for, and it requires no distributed lock — the database's unique constraint **is** the concurrency control (`PHASE2_ARCHITECTURE.md` §22).

```json
{
  "success": true,
  "message": "Analysis already exists for this capture set.",
  "data": { "id": "1a2b3c4d-...-analysis", "status": "processing", "created_at": "2026-08-05T10:20:00Z" }
}
```

**Error Responses:** `404` (capture set/image not found or not owned), `409` (`CAPTURE_NOT_READY` — not all seven valid, or capture set already frozen by an unrelated cause), `422` (both/neither input provided), `429` (unchanged LLM-path rate limit).

**HTTP Status Codes:** `200` (idempotent replay), `202`, `401`, `404`, `409`, `422`, `429`, `500`.

**Legacy behavior preserved:** the existing Phase 1 rule that calling `POST /analysis` again with the same `uploaded_image_id` creates a **new** `facial_analyses` row (`API_SPEC.md` §8.6) is **unchanged** for the legacy path — only the Phase 2 `pose_capture_set_id` path gets the new one-analysis-per-set uniqueness/idempotency behavior, because only the Phase 2 schema carries the corresponding unique constraint.

---

## 13. Analysis Status API

### 13.1 `GET /api/v1/analysis/{id}` (extended)

Extends, does not duplicate, the existing Phase 1 endpoint (`API_SPEC.md` §8.7).

**Authoritative status, always present:** `status` (`pending | processing | completed | failed`) is the **only guaranteed** status field on this response, unchanged in meaning from the persisted `facial_analyses.status` enum (`PHASE2_DATABASE.md` §17 of Phase 1 `DATABASE.md`; carried forward unmodified). Every client integration can rely on `status` alone being present and correct.

**Success Response — `200 OK` (processing, with optional derived stage):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "status": "processing",
    "processing_stage": "scoring"
  }
}
```

🔵 **`processing_stage` is PROPOSED and OPTIONAL — not a mandatory Phase 2 API guarantee.** It is a **derived, presentation-level** value — `validating | analyzing | scoring | generating_report | generating_visuals | completed` — distinct from, and never a substitute for, the **persisted, authoritative** `facial_analyses.status` enum above. No new database column is introduced for it (per the explicit instruction not to persist a new state merely to expose it); where exposed, the backend derives `processing_stage` from internal orchestrator progress markers at read time.

This field **may be omitted entirely** from the response (the client must treat its absence as "no stage detail available," not as an error) whenever the implementation lacks a reliable source of truth for in-flight stage progress — for example, after a process restart, a handoff between workers, or multi-worker/multi-process execution of a single analysis, any of which can leave stage-tracking state stale, ambiguous, or unavailable. `processing_stage` should only be populated when the orchestrator can derive it reliably; an implementation may choose to expose only the authoritative `status` field and add `processing_stage` later once reliable stage tracking exists, without that being a breaking API change (an optional field going from absent to present is additive, per §34). No implementation-level detail (worker names, queue identifiers) is ever exposed regardless of whether `processing_stage` is populated. This document does not require WebSockets/SSE, and none is introduced to support this field.

**Success Response — `200 OK` (completed — preview extended):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "status": "completed",
    "is_unlocked": false,
    "preview": {
      "overall_summary": "Your analysis is ready. Unlock your full report to see detailed results across all 11 feature areas.",
      "overall_score": 74,
      "overall_confidence": "Medium",
      "scoring_version": "phase2-v1"
    }
  }
}
```

✅ `preview.overall_score`/`overall_confidence` are shown **pre-payment**, per the confirmed payment-visibility rule (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11) — this is the one Phase 2 scoring field allowed before unlock. `feature_scores`, the chart, and Before/After remain absent from this endpoint entirely (available only via `GET /reports/{id}`, §14–§20). For a legacy Phase 1 analysis (`pose_capture_set_id IS NULL`), `overall_score`/`overall_confidence`/`scoring_version` are simply omitted from `preview` (not `null` placeholders) — a legacy analysis never had scoring computed for it.

**Error Responses:** unchanged (`403`, `404`).

**HTTP Status Codes:** unchanged (`200`, `401`, `403`, `404`).

---

## 14. Multi-Pose Analysis API Boundary

✅ **CONFIRMED — no public endpoints for CV, fusion, or scoring internals.** `/run-mediapipe`, `/run-opencv`, `/fuse-measurements`, or any equivalent are **not** part of this contract. These are internal orchestrator operations (`PHASE2_ARCHITECTURE.md` §6, §14) reached only through `POST /api/v1/analysis` → `GET /api/v1/analysis/{id}` → `GET /api/v1/reports/{id}`. This boundary is restated explicitly here (and again at §37) because it is a load-bearing design constraint, not an oversight.

---

## 15. Scoring API Contract

### 15.1 Endpoint Decision

🔵 **API-P2-07 — Decision: embedded in existing resources, no dedicated `GET /analyses/{id}/scores`.**

**Evaluation:**
- **A. Scoring inside `GET /reports/{id}`** ✅ selected for the full, post-payment detail — a single report read already needs to assemble measurements, narrative, and evidence; adding `feature_scores` to the same response avoids a second round-trip for content the client needs simultaneously to render one report page.
- **B. Dedicated `GET /analyses/{id}/scores`** ❌ rejected as a separate endpoint — no confirmed UI need was identified for scores independent of the report they belong to, and a second endpoint would need to independently re-implement the same pre/post-payment gating already required for the report.
- **C. Hybrid** ✅ **actually adopted at the field level, not the endpoint level:** the **overall** score/confidence is embedded in `GET /analysis/{id}`'s `preview` (pre-payment, §13) precisely because it is the one score shown before unlock; the **full** `feature_scores` set is embedded only in `GET /reports/{id}` (post-payment only). This is the hybrid summary/detail split the task asks to evaluate — resolved as a field-visibility split across two *existing* resources rather than a third endpoint.

### 15.2 `GET /api/v1/reports/{id}` — Scoring Fields (extended)

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "is_unlocked": true,
    "capture_model": "phase2",
    "scoring": {
      "overall_score": 74,
      "overall_confidence": "Medium",
      "overall_score_contributing_features": ["jaw", "nose", "eyes", "brows", "cheeks", "chin", "lips", "neck"],
      "scoring_version": "phase2-v1",
      "feature_scores": {
        "hair":   { "scoring_status": "structurally_non_scorable", "score": null, "confidence": null },
        "brows":  { "scoring_status": "scorable_with_score", "score": 78, "confidence": "Medium" },
        "eyes":   { "scoring_status": "scorable_with_score", "score": 81, "confidence": "High" },
        "nose":   { "scoring_status": "scorable_with_score", "score": 69, "confidence": "Medium" },
        "cheeks": { "scoring_status": "scorable_with_score", "score": 75, "confidence": "Medium" },
        "jaw":    { "scoring_status": "scorable_with_score", "score": 80, "confidence": "High" },
        "lips":   { "scoring_status": "scorable_with_score", "score": 72, "confidence": "Medium" },
        "chin":   { "scoring_status": "scorable_with_score", "score": 77, "confidence": "Medium" },
        "skin":   { "scoring_status": "scorable_insufficient_evidence", "score": null, "confidence": null },
        "neck":   { "scoring_status": "scorable_with_score", "score": 70, "confidence": "Low" },
        "ears":   { "scoring_status": "structurally_non_scorable", "score": null, "confidence": null }
      }
    }
  }
}
```

- `signals`, `measurements_used`, `poses_used`, and `explanation_inputs` (the internal traceability fields from `PHASE2_SCORING_SPEC.md` §25 / `PHASE2_DATABASE.md` §8.1) are **not** included in this API response — they exist to support LLM explainability and internal debugging, not direct client consumption; there is no confirmed frontend requirement to expose raw measurement provenance to end users. If a future need arises (e.g., an "explain this score" UI), this is additive (§43).
- `scoring_status` **enum values shown above are PROPOSED, not fixed** — they map directly to `PHASE2_DATABASE.md` §19's own "🔵 PROPOSED conceptual values" for the JSONB `scoring_status` field; final strings are implementation-owned.
- **Pre-payment**, this entire `scoring` object is **absent** from `GET /reports/{id}` (which itself returns a locked-state response, §18) — only `GET /analysis/{id}`'s `preview.overall_score` is visible before unlock (§13).

**No fabricated placeholder is ever returned.** A `structurally_non_scorable` or `scorable_insufficient_evidence` feature always has `score: null`, never `0` or any other numeric stand-in — directly enforcing `PHASE2_SCORING_SPEC.md` §16's hard rule at the API boundary.

---

## 16. Score / Confidence Semantics

The response shape in §15.2 preserves every distinction the scoring spec requires:

- **`score != confidence`** — always two separate keys, never merged into one field or one derived "quality" number.
- **Missing score `!= 0`** — `score: null`, never `0`, whenever `scoring_status` is not `scorable_with_score`.
- **Not scorable != structurally non-scorable != insufficient evidence** — three distinct `scoring_status` values are preserved end-to-end from the database (§15.2), never collapsed into a boolean "has_score."
- **No enum string is finalized here** — `scoring_status` and `confidence` values shown throughout this document are illustrative examples matching `PHASE2_DATABASE.md` §19's own "PROPOSED, not final" framing; this document does not upgrade them to CONFIRMED.

---

## 17. Radar / Harmony Chart Contract

### 17.1 Endpoint Decision

🔵 **API-P2-08:** No separate chart endpoint. The chart is a **pure presentation view over `scoring.feature_scores`** (§15.2) — per `PHASE2_ARCHITECTURE.md` §14 ("the chart is a pure consumer of scoring-engine output — it never computes a score itself"), computing a second representation server-side would risk the exact "second scoring calculation" the task explicitly prohibits.

**Decision: return `feature_scores` (already in §15.2) and let the frontend construct the chart**, rather than a separate normalized chart-ready array. Reasoning:
- A second, chart-shaped array (`[{feature, score}, ...]`) would either (a) silently drop the `structurally_non_scorable`/`insufficient_evidence` features to produce a clean array — hiding information the report itself must show, or (b) need the same `scoring_status`/`null`-handling logic as `feature_scores` already has, at which point it is a redundant transformation of the same data with no new information.
- `feature_scores` already contains exactly what `PHASE2_SCORING_SPEC.md` §20 requires: "one normalized feature-level score per numerically scorable feature... its axis is either omitted or shown in a clearly non-numeric 'unavailable' state, never a fabricated value" — the frontend chart component reads `scoring_status` to decide per-axis rendering, using the same object the written report sections already use.

**Pre-payment chart visibility (locked/blurred preview):** ✅ enforced by the same gate as the rest of `scoring` — pre-payment, `GET /reports/{id}` omits `scoring` entirely (§15.2, §18), so the frontend renders its own locked/blurred chart placeholder from the **presence of a locked report**, not from partial chart data leaking through the API. No "chart preview" field is returned pre-payment; a `null`/absent `scoring` object combined with `is_unlocked: false` is sufficient signal for the frontend to render the locked state.

---

## 18. Enriched Report API

### 18.1 `GET /api/v1/reports/{id}` (extended)

Extends the existing Phase 1 endpoint (`API_SPEC.md` §13) rather than introducing a parallel resource, per `PHASE2_ARCHITECTURE.md` §12 (ADR-P2-10 — no new Report table, and by direct extension, no new Report endpoint).

**Success Response — `200 OK` (locked, `is_unlocked: false`):** unchanged from Phase 1 — `analysis_content: null`, and (new) `scoring`, `visual_evidence`, and `before_after` are likewise **absent**, not `null` placeholders with partial data.

**Success Response — `200 OK` (unlocked, Phase 2 analysis):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "is_unlocked": true,
    "capture_model": "phase2",
    "analysis_content": {
      "hair": { "summary": "...", "findings": ["..."], "recommendations": ["..."] },
      "brows": { "...": "..." }
    },
    "scoring": { "...": "see §15.2" },
    "visual_evidence": { "...": "see §19" },
    "before_after_available_features": ["jaw", "nose"],
    "created_at": "2026-08-05T10:20:00Z"
  }
}
```

`capture_model: "legacy" | "phase2"` is the API-facing discriminator derived from whether `uploaded_image_id` or `pose_capture_set_id` is populated (`PHASE2_DATABASE.md` §23) — exposed so the frontend can conditionally render Phase 1-shaped vs. Phase 2-shaped report content without inspecting internal IDs.

`before_after_available_features` is a lightweight array signaling which features **have** a Before/After entry at all (regardless of its generation status) — full detail is fetched via `GET /reports/{id}/before-after` (§20) only when the user opens that view, keeping the base report response from growing large with generation-status detail most page loads don't need.

**All eleven feature keys are always present in `analysis_content`**, unchanged from Phase 1 (`REPORT_TEMPLATE.md`, `DATABASE.md` §5.4 Notes) — Phase 2 does not add or remove feature areas.

---

## 19. Report Visual Evidence / Asset Access

### 19.1 `visual_evidence` Field Shape

```json
"visual_evidence": {
  "poses": {
    "FRONT_FACE":    { "asset_id": "p1...", "url": "https://...(signed)...", "expires_at": "2026-08-05T11:00:00Z" },
    "LEFT_PROFILE":  { "asset_id": "p2...", "url": "https://...", "expires_at": "2026-08-05T11:00:00Z" }
  },
  "derived": [
    { "asset_id": "d1...", "feature": "jaw",  "asset_type": "crop",       "source_pose": "LEFT_PROFILE", "url": "https://...", "expires_at": "..." },
    { "asset_id": "d2...", "feature": "eyes", "asset_type": "annotation", "source_pose": "FRONT_FACE",   "url": "https://...", "expires_at": "..." }
  ]
}
```

🔵 **`visual_evidence.poses` (original pose evidence) is always populated** once a Phase 2 analysis is `completed` — the seven validated originals always exist by the time analysis begins (§12).

🔵 **`visual_evidence.derived` (crops/annotations) is OPTIONAL, matching its confirmed P1 (valuable enhancement, exact form not fixed) priority** — `PHASE2_REQUIREMENTS_ANALYSIS.md` §15 and `PHASE2_PRD.md` §14 classify feature-specific crops and geometry/annotation overlays as P1, not P0/mandatory. This API contract must not silently promote a P1 report enhancement into a mandatory P0 guarantee, so `derived` is specified as follows:

- It **may be an empty array**, contain only `crop`-type entries, contain only `annotation`-type entries, contain both, or include entries for only some of the eleven features — any of these is a valid response.
- **Its absence or emptiness for one, several, or all feature areas must never:** fail the analysis, fail report generation, invalidate a feature's report section, block `is_unlocked`/payment unlock, or block PDF generation. A feature section's written/qualitative content (`analysis_content`, §18.1) and its score (`scoring`, §15.2) are fully independent of whether that feature has any `derived` visual evidence.
- A client should render each feature section from `analysis_content` (and `scoring`, where unlocked) regardless of whether matching `derived` entries exist, and should treat missing derived evidence for a feature as "no supplementary crop/annotation available for this analysis," not as an error or incomplete state.

### 19.2 Design Decisions

- **No R2 key is ever returned.** Every asset is `{asset_id, ...metadata, url, expires_at}` — `url` is a short-lived, server-generated signed URL (or Phase 1's existing brokered-access-endpoint pattern, whichever Phase 1's own still-open storage-access decision resolves to, `API_SPEC.md` §16 item 10) — never `pose_images.storage_reference`/`analysis_derived_assets.storage_reference` directly, per `PHASE2_ARCHITECTURE.md` §5.3 and `PHASE2_DATABASE.md` §15.3.
- **Signed URLs are not persisted** — generated fresh on each `GET /reports/{id}` call, consistent with the instruction not to store transient credentials.
- 🔴 **Exact TTL is not fixed here** (§40) — `expires_at` is present in every asset descriptor precisely so the frontend can detect and handle expiry (re-fetch the report) regardless of what TTL value implementation ultimately picks.
- **Ownership check:** every asset in this response is reachable only via the already-ownership-checked `GET /reports/{id}` call — no asset ID is independently guessable/fetchable without going through the parent report's authorization check (§27).
- **Original vs. derived vs. generated stay structurally distinct in the response**, mirroring the database's structural separation (§4.5 of `PHASE2_DATABASE.md`): `visual_evidence.poses` (original, always populated), `visual_evidence.derived` (crops/annotations, optional/P1, as above), and `before_after` (§20, generated, selective) are three separate top-level shapes, never merged into one polymorphic asset list — so a generated image can never be misrendered as if it were an original, and an absent P1 enhancement can never be confused with a missing original.

### 19.3 Asset Refresh Endpoint

🔵 **API-P2-09 (minor, PROPOSED):** `GET /api/v1/reports/{id}` is sufficient to refresh all asset URLs at once (simply re-fetch the report) — no dedicated per-asset "renew URL" endpoint is introduced, since re-fetching the parent resource is already cheap and re-verifies ownership/unlock state as a side effect, which a narrower endpoint would have to duplicate anyway.

---

## 20. Before / After API Contract

### 20.1 Generation Trigger Decision

🔵 **API-P2-10 — Decision: automatic, orchestrator-initiated. No public "generate" endpoint.**

Per `PHASE2_ARCHITECTURE.md` §15 ("Before/After Generation Service" consumes "Approved Cosmetic Recommendation" as a branch off the finished report, not a client-invoked step) and its explicit framing as independent-but-triggered-by-report-completion — this specification does **not** introduce `POST /reports/{id}/before-after` (initial generation). A `before_after_assets` row's *existence* (with a generation lifecycle) does not by itself justify a public creation endpoint, per the explicit instruction not to expose a table's lifecycle as an endpoint merely because the table has one.

### 20.2 `GET /api/v1/reports/{id}/before-after`

**Purpose:** Retrieves generation status and (once unlocked and generated) the actual visualization, per eligible feature.

**Authentication Required:** Yes. **Authorization:** report owner. **Requires:** `facial_analyses` exists for `{id}`; does **not** require `is_unlocked = true` to call (locked-state response still returns useful status, §20.3).

**Success Response — `200 OK` (locked):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "before_after": {
      "jaw":  { "available": true, "is_locked": true },
      "nose": { "available": true, "is_locked": true }
    }
  }
}
```

🔵 **Pre-payment contract deliberately minimized.** Only `available: true` (this feature has a Before/After eligible for this analysis) and `is_locked: true` are returned per feature — no `status`, no `url`, no `before`/`after` image references, and no detailed generation-lifecycle state (`pending`/`generating`/`generated`/`failed`). This is a deliberate simplification: the confirmed requirement is that Before/After is shown only as a locked/blurred preview before unlock (`PHASE2_REQUIREMENTS_ANALYSIS.md` §12); nothing upstream requires the client to know a locked feature's precise internal generation status, and returning it pre-payment would leak internal pipeline state the frontend has no confirmed use for while locked. A feature absent from this map has no eligible Before/After for this analysis at all (§20.2 note below) — this is distinguishable from a locked-but-eligible feature by the key's presence/absence, without needing a lifecycle status. The detailed lifecycle (`pending | generating | generated | failed`) is exposed only **after** unlock (below).

**Success Response — `200 OK` (unlocked, generated):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "before_after": {
      "jaw": {
        "status": "generated",
        "before": { "asset_id": "p2...", "url": "https://...", "expires_at": "..." },
        "after":  { "asset_id": "ba1...", "url": "https://...", "expires_at": "...", "label": "AI-generated / simulated" },
        "provider_model_version": "..."
      },
      "nose": { "status": "failed", "failure_message": "This visualization could not be generated." }
    }
  }
}
```

- Only features present in `before_after_available_features` (§18.1) appear here — features with no eligible cosmetic recommendation are simply absent, not shown as `not_applicable`, since Before/After eligibility is a per-analysis LLM/recommendation outcome, not one of the fixed eleven guaranteed keys (unlike `feature_scores`, which always has all eleven — this is a deliberate, confirmed asymmetry, §12 of `PHASE2_PRD.md`).
- `after.label` is always present and always says the asset is AI-generated/simulated — never omitted, per the hard labelling requirement.
- **`before` and `after` are always visibly separate keys** — never a single "comparison image" blob — so the frontend cannot accidentally render one without the other's distinguishing context.
- **A `failed` status never says "Analysis failed."** `failure_message` is scoped to the visualization only (§21 of the source task, `PHASE2_PRD.md` §20 table) — the base analysis and report remain fully accessible regardless of this status.

**Error Responses:** `403`, `404` (no such analysis).

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

### 20.3 `POST /api/v1/reports/{id}/before-after/{feature}/retry`

**Purpose:** Explicitly re-attempts generation for one feature after a `failed` status.

**Authentication Required:** Yes. **Authorization:** report owner.

**Validation Rules:**
- `{feature}` must currently have `status = 'failed'` for this analysis — retrying a `generated` or `generating` entry is rejected (§20.4).
- Does **not** require `is_unlocked = true` — retry is about generation, not visibility; a still-locked report may still want its generation to succeed by the time payment completes. 🔵 This is a design choice, not explicitly confirmed upstream — flagged in §40.

**Success Response — `202 Accepted`:**

```json
{ "success": true, "message": "Retry requested.", "data": { "feature": "nose", "status": "generating" } }
```

**Idempotency / Concurrency:** if a `generating` attempt for this `(facial_analysis_id, feature)` already exists, a second retry request returns the **existing** `generating` status (`200 OK`) rather than starting a duplicate generation — checked via a read of the latest row's status before insert, matching the same posture Phase 1 already applies to `report_files` (`PHASE2_ARCHITECTURE.md` §22; `PHASE2_DATABASE.md` §17).

**Error Responses:** `409 Conflict` (`BEFORE_AFTER_NOT_READY` — not in `failed` state), `404`, `429` (🔵 recommended rate limit, §32).

**HTTP Status Codes:** `200`, `202`, `401`, `403`, `404`, `409`, `429`, `500`.

### 20.4 Retry State Table

| Current status | Retry request result |
|---|---|
| `pending` / `generating` | `409` — not yet failed, nothing to retry (or `200` no-op if a generation is already in flight, per idempotency above) |
| `generated` | `409` — already succeeded; the endpoint is scoped to recovering failures, not re-rolling a successful result (re-generation-of-a-success is not a confirmed requirement) |
| `failed` | `202` — new attempt created |

---

## 21. Before / After Failure / Retry (additional detail)

- **Failure never fails the base analysis.** No code path in this API can cause a Before/After `failed` status to change `facial_analyses.status` — enforced by the database's structural independence (`PHASE2_DATABASE.md` §12.3, §12.4) and mirrored at the API layer by `GET /reports/{id}` (§18) never reading Before/After state to decide its own `status`/`analysis_content` availability.
- **Previous failed attempts are preserved internally** (multiple `before_after_assets` rows per feature, `PHASE2_DATABASE.md` §12.2) but `GET /reports/{id}/before-after` (§20.2) surfaces only the **latest** relevant row per feature — a normal frontend consumer never needs to reason about attempt history.
- **Concurrency:** duplicate simultaneous retries are prevented by the status-check-before-insert pattern (§20.3), not a database-level unique constraint (none exists on `before_after_assets`, by design, `PHASE2_DATABASE.md` §12.2) — this is an application-level idempotency guarantee, not a database one; see §30/§31.

---

## 22. Payment Gating

### 22.1 Pre-Payment vs. Post-Payment Content

| Content | Pre-payment | Post-payment | Enforced at |
|---|---|---|---|
| `analysis_content` (narrative, all 11 features) | Absent (`null`) | Full | `GET /reports/{id}` — unchanged Phase 1 rule |
| Overall score / confidence | **Visible** (in `GET /analysis/{id}.preview`) | Visible (also in `GET /reports/{id}.scoring`) | §13, §15 |
| Feature-level scores | Absent | Full (`GET /reports/{id}.scoring.feature_scores`) | §15.2 |
| Radar/harmony chart data | Absent (frontend renders a generic locked placeholder) | Full (same `feature_scores` object) | §17 |
| Before/After | `available` + `is_locked: true` only, no detailed generation status, no image URLs | Full generation `status` (`pending`/`generating`/`generated`/`failed`) + `before`/`after` URLs | §20.2 |
| Visual evidence (original poses, crops) | 🔴 Not explicitly addressed upstream — see §40 | Full | §19 |
| PDF download | `403` (unchanged Phase 1 rule) | Available | §23 |

This table directly implements `PHASE2_ARCHITECTURE.md` §18's payment-content table, restated at the API-field level.

### 22.2 What Is Preserved Unchanged

- Stripe checkout, webhook, `payments` table, and `is_unlocked` flag — **zero changes**, per §1.D.
- `POST /api/v1/payments/webhook` remains the **only** code path capable of writing `is_unlocked = true` — no Phase 2 endpoint (including Before/After retry, §20.3) has any write path to this flag.
- Frontend return from Stripe is still not, by itself, proof of payment — unchanged.

### 22.3 Cross-Document Product Decision Required?

None found. Every payment-visibility boundary needed for this API (overall score pre-payment; feature scores, chart, and Before/After locked; full report/PDF locked) is ✅ explicitly confirmed across `PHASE2_REQUIREMENTS_ANALYSIS.md` §11–§12, `PHASE2_PRD.md` §15–§16/§19/§21.17–21.18, and `PHASE2_ARCHITECTURE.md` §18 — no upstream conflict or silence was found requiring escalation here. The one genuinely unaddressed item (original/derived visual-evidence pre-payment visibility) is flagged in §40, not silently resolved.

---

## 23. Stripe Webhook Contract

`POST /api/v1/payments/webhook` — **unchanged**, per §1.A/§22.2. Restated for completeness per the task's explicit request:

- Verifies `Stripe-Signature` before processing any event (`401` if invalid — unchanged from `API_SPEC.md` §14).
- Idempotent via the existing `payments` partial-unique-index pattern (`DATABASE.md` §5.5) — a repeated event is acknowledged `200 OK` without reapplying any state change.
- On a new `succeeded` event: `payments.status = 'succeeded'` and `facial_analyses.is_unlocked = true` in a single transaction — unchanged.
- **No client endpoint anywhere in this Phase 2 contract can set `is_unlocked = true`** — verified explicitly for every new/extended endpoint in this document (§9, §10, §12, §20 all checked and confirmed to have no such write path).

---

## 24. Dashboard / Report History API

### 24.1 `GET /api/v1/reports` (extended)

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "reports": [
      {
        "id": "1a2b3c4d-...-analysis",
        "status": "completed",
        "is_unlocked": true,
        "capture_model": "phase2",
        "overall_score": 74,
        "before_after_available": true,
        "created_at": "2026-08-05T10:20:00Z"
      },
      {
        "id": "9f8e7d6c-...-analysis-legacy",
        "status": "completed",
        "is_unlocked": true,
        "capture_model": "legacy",
        "overall_score": null,
        "before_after_available": false,
        "created_at": "2026-06-01T09:00:00Z"
      }
    ],
    "page": 1,
    "page_size": 20
  }
}
```

**New fields, kept intentionally lightweight** (per the explicit instruction not to return seven full pose records or full `feature_scores` in a list): `capture_model` (legacy/phase2 discriminator), `overall_score` (nullable — `null` for a legacy row or a Phase 2 row still processing), `before_after_available` (boolean summary, not the per-feature detail from §20.2). No pose images, no `feature_scores`, no visual evidence appear in the list response — those require opening the individual report (`GET /reports/{id}`).

Pagination shape, `page`/`page_size` defaults — unchanged from Phase 1's own still-open item (`API_SPEC.md` §16 item 7); not newly resolved here.

### 24.2 Phase 1 Reports Remain Accessible

Both legacy and Phase 2 rows are returned from the same, single `GET /reports` call, unchanged in list mechanism — no migration, no separate legacy endpoint, per `PHASE2_PRD.md` §18.

---

## 25. Incomplete Capture Resume API

Handled by `GET /api/v1/capture-sets/active` (§4.3), deliberately **separate** from `GET /api/v1/reports` (§24) — an in-progress capture set never appears in the report list, since it has no `facial_analyses` row yet (`PHASE2_DATABASE.md` §2.1's core justification). This satisfies the explicit instruction not to make an incomplete capture look like a completed report.

**"Continue Analysis" minimum contract:** the frontend calls `GET /capture-sets/active` on the dashboard/landing load; a non-null response means "show a Continue Analysis card with N/7 progress," reusing the same shape as §4.4 — no separate summary endpoint is needed.

**Assumed invariant — flagged, not silently assumed:** this design assumes **at most one `in_progress` `pose_capture_sets` row may exist per user**. `PHASE2_DATABASE.md` does not currently enforce this with a database constraint (no partial unique index on `pose_capture_sets (user_id) WHERE status='in_progress'` is defined). 🔴 **DATABASE/API CONSISTENCY CHANGE REQUIRED BEFORE IMPLEMENTATION** — recorded as a **Cross-Document Database/API Gap** — see §4.2 and §40 — rather than silently assumed safe. Until closed, `POST /api/v1/capture-sets` (§4.2) enforces "return existing set instead of creating a second" at the **application** level only, which is race-prone under concurrent requests (two simultaneous `POST /capture-sets` calls could each pass the "no existing set" check and both insert). The minimal fix — a database-level partial unique constraint/index conceptually equivalent to `UNIQUE(user_id) WHERE status = 'in_progress'` — is recommended but not adopted here, since adopting it would mean modifying `PHASE2_DATABASE.md`, which this task explicitly prohibits.

---

## 26. PDF API

`GET /api/v1/reports/{id}/download` — **unchanged**, per §1.A. Reuses `report_files` exactly as Phase 1 defined it (`PHASE2_DATABASE.md` §13); the richer Phase 2 report content (scores, chart, crops, Before/After) is rendered into the same PDF artifact model, with no second report-generation persistence model introduced (`PHASE2_DATABASE.md` §1.B — `report_files` needs no structural extension). Retry behavior, `403` when locked, and `202` while generating are all unchanged from Phase 1 (`API_SPEC.md` §13).

---

## 27. Authorization Matrix

| Operation | Auth required? | Ownership required? | Payment unlock required? | Capture must be mutable? | Analysis status requirement |
|---|---|---|---|---|---|
| Create capture set | Yes | N/A (creates own) | No | N/A | N/A |
| Resume/get capture set | Yes | Yes | No | No | N/A |
| Upload/replace pose | Yes | Yes | No | Yes (`in_progress`, slot not `VALIDATING`) | N/A |
| Remove pose | Yes | Yes | No | Yes (`in_progress`, slot not `VALIDATING`) | N/A |
| Start Analysis | Yes | Yes | No | Yes (`in_progress`, all 7 `VALID`) | N/A |
| Get analysis status | Yes | Yes | No | N/A | Any |
| Get overall score | Yes | Yes | No (pre-payment preview) | N/A | `completed` |
| Get feature scores | Yes | Yes | **Yes** | N/A | `completed` |
| Get chart data | Yes | Yes | **Yes** | N/A | `completed` |
| Get enriched report (`analysis_content`) | Yes | Yes | **Yes** | N/A | `completed` |
| Get original visual evidence | Yes | Yes | 🔴 Not explicitly resolved upstream (§40) | N/A | `completed` |
| Get derived visual evidence (crops) | Yes | Yes | **Yes** (embedded in report) | N/A | `completed` |
| Get Before/After status | Yes | Yes | No (minimal `available`/`is_locked` only pre-payment; full status + images require unlock) | N/A | `completed` |
| Get Before/After images | Yes | Yes | **Yes** | N/A | `completed`, generated |
| Retry Before/After | Yes | Yes | No | N/A | `completed`, feature = `failed` |
| Download PDF | Yes | Yes | **Yes** | N/A | `completed` |
| Dashboard / report history | Yes | Yes (own reports only) | No | N/A | Any |

---

## 28. Error Contract

Reuses Phase 1's `{success:false, message, errors:[{field, code}]}` envelope (§5–§6) unchanged. New Phase 2 error codes, inspected against Phase 1's existing style (short, screaming-snake-case, one concept per code, `API_SPEC.md` §6, §8):

| Code | HTTP Status | Meaning | Retryable? |
|---|---|---|---|
| `CAPTURE_SET_NOT_FOUND` | 404 | Capture set doesn't exist or isn't owned by caller | No |
| `CAPTURE_SET_FROZEN` | 409 | Attempted mutation after freeze; direct user to "Start New Analysis" | No |
| `POSE_NOT_FOUND` | 404 | Invalid pose slot reference | No |
| `INVALID_POSE_TYPE` | 422 | `poseType` path segment not one of the seven confirmed values | No |
| `POSE_STILL_VALIDATING` | 409 | Replace/remove attempted while slot is `VALIDATING` (§9, §31) | Yes — after polling to settled state |
| `POSE_VALIDATION_FAILED` | 200 (not an HTTP error — a normal `REJECTED` result, §7) | N/A — reported via `status`/`rejection_reason`, not an error envelope | N/A |
| `ALL_POSES_REQUIRED` | 409 | Start Analysis attempted with fewer than 7 `VALID` slots | Yes — after completing capture |
| `CAPTURE_NOT_READY` | 409 | Start Analysis attempted against a non-`in_progress` set, or not all 7 valid | Yes |
| `ANALYSIS_ALREADY_STARTED` | 200 (idempotent replay, §12.2) | N/A — not surfaced as an error; existing analysis returned | N/A |
| `ANALYSIS_NOT_READY` | 409 | Report/scoring requested before `status = 'completed'` | Yes — after polling |
| `ANALYSIS_FAILED` | 200 (`status: "failed"` body, unchanged Phase 1 shape) | N/A — surfaced via status field, not error envelope | User retries via new `POST /analysis` |
| `SCORE_UNAVAILABLE` | 200 (`scoring_status`, not an error) | N/A — represented in-band per §15/§16, never a 4xx/5xx | N/A |
| `REPORT_LOCKED` | 200 (`is_unlocked: false`, unchanged Phase 1 shape) | N/A — not an error; expected pre-payment state | N/A |
| `BEFORE_AFTER_NOT_READY` | 409 | Retry attempted against a non-`failed` entry (§20.4) | Depends on current status |
| `BEFORE_AFTER_GENERATION_FAILED` | 200 (`status: "failed"`, §20.2) | N/A — surfaced in-band, not an error envelope | Yes — via retry endpoint |

🔵 **Design note, consistent with `PHASE2_PRD.md` §20's own framing:** several of the task's suggested "error codes" are deliberately **not** HTTP error responses at all — pose rejection, analysis failure, locked reports, and Before/After failure are all **normal, expected states** of an async resource, represented via a `status`/`scoring_status` field in a `200 OK` body, not a 4xx/5xx envelope. Treating a rejected pose as an HTTP error would contradict the confirmed principle that "pose validation rejection is often a normal user-correctable state, not necessarily a 500-level server error" (per the task's own explicit guidance). Only genuine request-level problems (wrong state to perform the requested mutation, not-found, not-yet-ready) use the error envelope.

---

## 29. HTTP Status Semantics

| Status | Used for |
|---|---|
| `200` | Successful synchronous read; idempotent replay of an already-completed action (e.g., Start Analysis double-submit, §12.2; Before/After retry already-in-flight, §20.3) |
| `201` | New capture set created (§4.2) |
| `202` | Accepted, async work started — pose submitted for validation (§6.2), analysis started (§12.2), Before/After retry started (§20.3) |
| `204` | Not used in this contract — every response, including no-op deletes, returns a small body for consistency with Phase 1's envelope-everywhere convention |
| `400` | Not used — malformed JSON is handled generically by the framework layer, not a Phase 2-specific contract decision |
| `401` | No valid session |
| `403` | Authenticated but not the resource owner |
| `404` | Resource does not exist (or, per Phase 1's existing security posture, exists but belongs to another user — not distinguished from true absence) |
| `409` | Conflict with current resource state — frozen capture set, slot mid-validation, not-all-seven-valid, before/after not in retryable state |
| `413` / `415` | Unchanged from Phase 1's image-upload semantics, applied to pose upload |
| `422` | Semantically invalid input — bad `pose_type`, both/neither analysis-creation input provided |
| `429` | Rate limit — Start Analysis (shares the existing LLM-path limit) and Before/After retry (new, §32) |
| `500` | Unhandled server error |
| `503` | Not used in this contract — no confirmed requirement for a maintenance/overload-specific status distinct from `500` |

`202` is used consistently for "accepted, result pending" exactly as Phase 1 already established for `POST /analysis` — Phase 2 extends this same convention to pose upload and Before/After retry rather than inventing a different async-signaling status.

---

## 30. Idempotency

| Operation | Idempotent? | Mechanism |
|---|---|---|
| Pose `PUT .../poses/{poseType}` | **No**, by design — each call submits a new image and re-triggers validation; retrying with the same bytes after a network failure simply re-validates (cheap, and produces the same result) rather than silently no-op'ing. An `Idempotency-Key` is not introduced here — unlike checkout or Start Analysis, a duplicate pose submission has no costly side effect (no payment, no duplicate expensive pipeline run) if accidentally repeated, so the "duplicate side effects" bar for adding a key is not met | HTTP semantics (PUT is naturally close-to-idempotent in effect, even though each call re-triggers a fresh validation pass) |
| `POST /api/v1/analysis` (Start Analysis) | **Yes**, for the Phase 2 path | Database uniqueness (`UNIQUE (pose_capture_set_id)`) + existing-resource-return pattern (§12.2) |
| Payment webhook | **Yes** (unchanged) | Stripe event ID + existing partial-unique-index pattern |
| Before/After retry | **Yes** | Status-check-before-insert (read latest row; no-op if already `generating`) |
| PDF generation/retry | **Yes** (unchanged) | Existing `report_files` "latest successful artifact" pattern |

**Where idempotency keys are NOT introduced:** pose upload (no costly side effect to duplicate) and Before/After status reads (naturally idempotent GETs). This matches the explicit instruction to use idempotency keys only where duplicate retries could cause duplicate side effects not already prevented by database uniqueness/status checks.

---

## 31. Concurrency / Race Conditions

| # | Race | Handling |
|---|---|---|
| 1 | Pose replacement while validation is running | `409 POSE_STILL_VALIDATING` — request rejected outright while `status = 'VALIDATING'` (§6.2, §9) |
| 2 | Old validation completing after a newer pose was uploaded | **Cannot occur** under this contract — #1's block means a newer pose cannot be accepted until the older validation has already resolved (§9). No stale-write race exists to close at the API layer beyond the block itself |
| 3 | Pose removal while Start Analysis executes | Start Analysis re-verifies "all seven `VALID`" and freezes transactionally (§12.2 step 4–5) immediately before creating `facial_analyses`; a concurrent remove that lands first simply causes Start Analysis's own readiness check to fail with `409 ALL_POSES_REQUIRED` on its next attempt. A remove that lands *after* the freeze is itself rejected by the frozen-capture-set check (§9, §10.1) — this exact ordering is flagged as a genuine edge case at the database layer too (`PHASE2_DATABASE.md` §17), and this API's `409`-on-frozen rule is the enforcement point |
| 4 | Two concurrent "Start Analysis" requests | Closed by the database's `UNIQUE (pose_capture_set_id)` constraint; the losing request's `INSERT` fails and the API returns the winning request's analysis with `200 OK` (§12.2) — no distributed lock |
| 5 | Duplicate Before/After retries | Status-check-before-insert; second concurrent retry returns the existing `generating` status (§20.3) |
| 6 | Duplicate PDF generation requests | Unaffected — Phase 1's existing `report_files` retry model handles this unchanged |
| 7 | Duplicate Stripe webhook events | Unaffected — Phase 1's existing idempotency pattern handles this unchanged |

---

## 32. Rate Limiting / Abuse Boundaries

🔵 Operations flagged as reasonably requiring rate limiting (no numeric thresholds invented, consistent with Phase 1's own still-open rate-limit item, `API_SPEC.md` §16 item 3):

- Pose uploads (`PUT .../poses/{poseType}`) — bounds repeated-submission abuse against the validation pipeline.
- Start Analysis (`POST /analysis`) — already rate-limited on the LLM-invocation path in Phase 1; the same limit extends naturally to the Phase 2 path since both share the same downstream LLM stage.
- Before/After retry (`POST .../before-after/{feature}/retry`) — bounds repeated-generation abuse against a compute/cost-bearing pipeline.
- PDF regeneration — unchanged, inherits whatever limit (if any) Phase 1 already applies.

Exact thresholds remain 🔴 **TBD**, consistent with the instruction not to invent numeric limits.

---

## 33. File Upload Constraints

Reuses Phase 1's existing image-upload validation approach conceptually (type/size/basic-content checks, ownership, private storage, signed access, validation before analysis, `API_SPEC.md` §8.4) for each of the seven pose submissions.

- **Allowed MIME types / max file size:** 🔴 **TBD** — Phase 1 itself never specified a numeric limit or format allowlist (`API_SPEC.md` §16 item 2); this document does not invent one for Phase 2 either, and does not assume seven-pose capture needs a *different* limit than Phase 1's single photo without confirmation.
- **Malformed image rejection**, **ownership**, **private storage**, **signed access**, and **validation before analysis** — all conceptually unchanged from Phase 1, applied per pose slot instead of once per analysis.

---

## 34. API Versioning / Backward Compatibility

- **Existing Phase 1 endpoints are retained**, unchanged in shape (§1.A).
- **No `/v2` is introduced.** Per the explicit instruction that "product phase != API major version," and because every change in this document is additive (new optional response fields, new endpoints, a new optional request-body variant with mutually-exclusive validation) — none of it breaks an existing `/api/v1` client. This matches Phase 1's own stated versioning strategy: only a shape-breaking change (removed field, renamed field, newly-required field on an existing endpoint) would warrant `/v2`, and this document introduces none.
- **`GET /analysis/{id}` and `GET /reports/{id}` return both Phase 1 and Phase 2 representations** from the same endpoint, discriminated by `capture_model` (§18.1) — a Phase 1 client that has never heard of `capture_model`, `scoring`, or `visual_evidence` continues to work unmodified, since none of its previously-consumed fields changed meaning.
- **`captureModel`/`schemaVersion`:** `capture_model` (§18.1) is the API-facing discriminator; it is derived, not stored redundantly (mirrors `PHASE2_DATABASE.md` §23's "no new discriminator column strictly required" framing, exposed at the API layer for frontend convenience even though the underlying schema infers it from nullable-FK presence).
- **Phase 1 reports continue downloading unchanged** — `GET /reports/{id}/download` behavior and PDF content model for a legacy analysis is untouched.

---

## 35. Request / Response Schemas

Full request/response schemas for every new/extended endpoint appear inline in their respective sections above: §4.2–§4.4 (capture sets), §6.2 & §6.4 (pose upload/detail), §10.1 (remove pose), §12.2 (Start Analysis), §13.1 (analysis status), §15.2 & §18.1 (report/scoring), §20.2–§20.3 (Before/After), §24.1 (dashboard). No secrets, R2 keys, or Stripe secrets appear in any example; scoring values are explicitly illustrative and do not imply an approved formula, weight, or reference range (per `PHASE2_SCORING_SPEC.md` §26–§28, restated at the API layer).

---

## 36. API Summary Table

| Method | Route | Purpose | Auth | Ownership | Payment Required? | Async? | Phase 1 / New / Extended |
|---|---|---|---|---|---|---|---|
| POST | `/api/v1/capture-sets` | Begin seven-pose capture | Yes | Self | No | No | New |
| GET | `/api/v1/capture-sets/active` | Resume in-progress capture | Yes | Self | No | No | New |
| GET | `/api/v1/capture-sets/{id}` | Capture-set state + progress | Yes | Yes | No | No | New |
| PUT | `/api/v1/capture-sets/{id}/poses/{poseType}` | Upload/replace/recapture a pose | Yes | Yes | No | Yes (202) | New |
| GET | `/api/v1/capture-sets/{id}/poses/{poseType}` | Single-slot validation detail | Yes | Yes | No | No | New |
| DELETE | `/api/v1/capture-sets/{id}/poses/{poseType}` | Remove a pose | Yes | Yes | No | No | New |
| POST | `/api/v1/analysis` | Start analysis (legacy or Phase 2) | Yes | Yes | No | Yes (202) | **Extended** |
| GET | `/api/v1/analysis/{id}` | Poll status + preview (incl. overall score) | Yes | Yes | No (preview only) | No | **Extended** |
| GET | `/api/v1/reports` | Dashboard list (extended fields) | Yes | Yes (own only) | No | No | **Extended** |
| GET | `/api/v1/reports/{id}` | Full report (content, scoring, evidence) | Yes | Yes | Yes (full content) | No | **Extended** |
| GET | `/api/v1/reports/{id}/before-after` | Before/After status + images | Yes | Yes | Yes (images only) | No | New |
| POST | `/api/v1/reports/{id}/before-after/{feature}/retry` | Retry failed generation | Yes | Yes | No | Yes (202) | New |
| GET | `/api/v1/reports/{id}/download` | PDF download | Yes | Yes | Yes | No (or 202 while generating) | Phase 1 (unchanged) |
| POST/GET | `/api/v1/questionnaire*`, `/api/v1/auth/*`, `/api/v1/images/*`, `/api/v1/payments/*` | Unchanged Phase 1 surfaces | — | — | — | — | Phase 1 (unchanged) |

---

## 37. Internal vs. Public Contracts

**PUBLIC API** — everything in §36, consumed by the Next.js frontend/browser.

**INTERNAL SERVICE CONTRACTS** — not HTTP endpoints in this specification; conceptual input/output only, matching `PHASE2_ARCHITECTURE.md` §6–§10, §15:

| Internal stage | Conceptual input | Conceptual output |
|---|---|---|
| CV extraction (per pose) | Original pose image | Landmarks/measurements (`measurements` JSONB shape, `PHASE2_DATABASE.md` §6.2) |
| Multi-view fusion | Per-pose measurements for a feature | Fused feature evidence (`source_poses`, `fusion`, `cross_view_agreement`) |
| Scoring engine | Fused evidence | `feature_scores`, `overall_score`, confidence (§15.2 shape) |
| LLM narrative generation | Measurements + scores + questionnaire context | `analysis_content` |
| Image generation (Before/After) | Original pose + approved recommendation | Generated asset + status |
| PDF rendering | Assembled report content | PDF binary → `report_files` |

None of these run over HTTP as a public route; they are in-process or internal-service calls the orchestrator makes, per `PHASE2_ARCHITECTURE.md` §1.7/§6. No endpoint in §36 exposes any of them individually.

---

## 38. API → Database Mapping

| Public operation | Reads | Writes |
|---|---|---|
| Create capture set | `pose_capture_sets` | `pose_capture_sets` |
| Upload/replace pose | `pose_capture_sets` (status check) | `pose_images` |
| Remove pose | `pose_capture_sets`, `pose_images` | `pose_images` |
| Start Analysis | `pose_capture_sets`, `pose_images` | `pose_capture_sets` (freeze), `facial_analyses` |
| Get analysis status | `facial_analyses` | — |
| Get report | `facial_analyses`, `questionnaire_responses` | — |
| Get visual evidence | `pose_images`, `analysis_derived_assets` | — |
| Get/retry Before/After | `before_after_assets` | `before_after_assets` (retry only) |
| Download PDF | `facial_analyses`, `report_files` | `report_files` (on generate) |
| Dashboard list | `facial_analyses` | — |
| Payment webhook | `payments`, `facial_analyses` | `payments`, `facial_analyses.is_unlocked` |

This is traceability only — no database implementation detail (raw `storage_reference`, internal enum values) is exposed in the actual external API responses merely because it appears in this table.

---

## 39. API → Requirements Traceability

| Requirement | Endpoint(s) |
|---|---|
| P2-01 / P2-FR-001 (seven mandatory poses) | §5, §12.2 (`ALL_POSES_REQUIRED` gate) |
| P2-02 / P2-FR-002 (camera + upload) | §6 (`capture_source` field, single contract) |
| P2-03 / P2-FR-003 (any order) | §6 — **superseded 2026-08-11**, fixed order now enforced, see §6.2's order guard |
| P2-04 / P2-FR-004, 005 (progress + per-pose state) | §4.4, §11 |
| P2-05 / P2-FR-006 (pose correctness validation) | §7 (`pose_correctness` key) |
| P2-06 / P2-FR-007 (image-quality validation) | §7 (remaining `validation` keys) |
| P2-07 / P2-FR-008–010, 024 (replace/remove/recapture; immutability) | §6, §9, §10 |
| P2-08 / P2-FR-011 (resumable capture) | §4.3 |
| P2-09 / P2-FR-012 (unchanged questionnaire) | §1.A (unmodified endpoints) |
| §9 / P2-FR-013 (multi-pose combined evidence) | §14 (internal orchestrator boundary; no public endpoint needed) |
| P2-10 / P2-FR-014, 021–023 (enriched report, crops, traceability) | §18, §19 |
| P2-11 / P2-FR-015–017 (scoring + chart) | §15, §16, §17 |
| P2-12 / P2-FR-018 (Before/After) | §20, §21 |
| P2-13 / P2-FR-019 (non-clinical boundary) | Enforced in content (`analysis_content`, Before/After `label`), not an API-structural concern |
| P2-14 / P2-FR-020 (Phase 1 system preservation) | §1.A, §22, §23, §26 |

No Phase 2 capability from `PHASE2_PRD.md` §8/§30 is left without at least one corresponding endpoint or explicit internal-boundary statement above.

---

## 40. Open Decisions / Blockers

| Decision / Gap | Why it matters | Current status | Source | Blocks API design? | Blocks implementation? | Owner / next action |
|---|---|---|---|---|---|---|
| One-active-capture-set-per-user invariant not database-enforced | `POST /capture-sets` (§4.2) and `GET /capture-sets/active` (§4.3) assume at most one `in_progress` set; currently only application-enforced, race-prone under concurrent creation | 🔴 **DATABASE/API CONSISTENCY CHANGE REQUIRED BEFORE IMPLEMENTATION** — Cross-Document Database/API Gap | This document, §4.2, §25; not present in `PHASE2_DATABASE.md` | No — API can be built against the assumed invariant | **Yes** — recommend a database-level partial unique constraint/index conceptually equivalent to `UNIQUE(user_id) WHERE status = 'in_progress'` on `pose_capture_sets`, added when `PHASE2_DATABASE.md` is next revised | Database design owner |
| Pre-payment visibility of original/derived visual evidence | §19/§22/§27 leave this unresolved — no upstream document explicitly states whether original pose thumbnails may appear pre-payment (only that scores/chart/Before-After are explicitly addressed) | 🔴 Cross-Document Product Decision Required | Not addressed in `PHASE2_REQUIREMENTS_ANALYSIS.md` §11–§12 or `PHASE2_PRD.md` §19 | No — this document conservatively treats visual evidence as payment-gated (embedded only in the unlocked report), pending confirmation | Possibly, if product wants pre-payment thumbnails | Product/client |
| Signed-asset URL TTL | Affects frontend refresh/retry UX (§19.2) | 🔴 TBD | Not addressed in any Phase 2 document; carried from Phase 1's own open storage-access item | No — every asset descriptor includes `expires_at` regardless of value | Yes, before implementation | Technical |
| Pose-validation sync/async thresholds (latency) | Confirms whether polling cadence/UX assumptions in §8 hold | 🔴 REQUIRES VALIDATION | `PHASE2_REQUIREMENTS_ANALYSIS.md` §19 | No — async contract works regardless of actual latency | Implementation/calibration only | Technical |
| Stale validation race | Confirmed closed by DB CAS + API `409` rule (§9, §31) | ✅ Resolved | `PHASE2_DATABASE.md` §17 | No | No | — |
| Per-feature numeric scorability (RV-15) | Determines which `feature_scores` entries realistically carry a score | 🔴 Open | `PHASE2_SCORING_SPEC.md` §26 | No — API shape already supports either outcome per feature | Implementation/calibration only | Technical + Product |
| Overall-score relevance (RV-16) | Determines realistic contents of `overall_score_contributing_features` | 🔴 Open | `PHASE2_SCORING_SPEC.md` §13, §26 | No | Implementation/calibration only | Technical + Product |
| `scoring_status`/`confidence` exact enum strings | Cosmetic — affects only literal string values in §15.2/§16 | 🔵 Proposed here, not finalized | `PHASE2_DATABASE.md` §19 | No | Yes, before implementation | Technical |
| Image-generation provider | Affects `before_after_assets.provider`/`provider_model_version` content only | 🔴 Open | `PHASE2_ARCHITECTURE.md` §15.2 | No — API shape absorbs any provider | Yes | Technical |
| Before/After retry payment-gating (§20.3) | Whether retry should require unlock is a design choice, not explicitly confirmed upstream | 🔵 Proposed (no unlock required) | This document | No | Low — easy to flip if product disagrees | Product confirmation recommended |
| Image/data retention & deletion lifecycle | Affects whether `DELETE .../poses/{poseType}` (§10) eventually needs to trigger physical R2 deletion | 🔴 Open | `PHASE2_REQUIREMENTS_ANALYSIS.md` §18 | No — logical removal is fully specified regardless | Yes | Product/legal |
| AI-service client alignment | Affects nothing in this API's *shape*, only which backend eventually serves it | 🔴 Open | `PHASE2_REQUIREMENTS_ANALYSIS.md` §18 | No | Yes, for LLM-hosting-dependent implementation | Client communication |
| Rate-limit thresholds | §32 | 🔴 TBD | `API_SPEC.md` §16 item 3 (inherited) | No | Yes | Technical |
| Max pose file size / accepted formats | §33 | 🔴 TBD | `API_SPEC.md` §16 item 2 (inherited) | No | Yes | Technical/Product |

**API CONTRACT BLOCKER vs. IMPLEMENTATION/CALIBRATION BLOCKER:** consistent with the required distinction — the only item above that could plausibly reshape this contract if resolved unfavorably is the **one-active-capture-set invariant** (a database-level fix would be additive, not contract-breaking, so even this is low-risk). Every other open item affects *content*, *thresholds*, or *implementation choices* the API's shape already accommodates without a future breaking change.

---

## 41. Cross-Document Conflict Handling

A dedicated pass against `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, and `PHASE2_DATABASE.md` found **no contradiction** this API design relies on. Two genuine **gaps** (not contradictions between documents disagreeing with each other, but silences neither addresses) were identified and are recorded, not silently resolved:

1. **One-active-capture-set enforcement** — `PHASE2_DATABASE.md` does not enforce what this API's resume flow (§4.3, §25) assumes. Recorded in §40, not fixed by modifying `PHASE2_DATABASE.md`.
2. **Pre-payment visual-evidence visibility** — no upstream document states this either way. Recorded in §40 as a **Cross-Document Product Decision Required**, resolved conservatively (payment-gated) rather than guessed permissively.

No instance was found where `PHASE2_DATABASE.md` conflicts with `PHASE2_ARCHITECTURE.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_PRD.md`, or `PHASE2_REQUIREMENTS_ANALYSIS.md` on any point this API design relies on — consistent with `PHASE2_DATABASE.md`'s own "Final Consistency Pass" finding (its own document, final section) of no unescalated contradiction.

---

## 42. ADR-like API Decisions

| ID | Decision | Status | Reason | Source | Impact |
|---|---|---|---|---|---|
| API-P2-01 | `POST/GET /capture-sets`, `GET /capture-sets/active` — dedicated capture-set resource, one response serves both metadata and progress | PROPOSED | Resumability requires ID-less lookup; single response avoids a duplicate `/progress` endpoint | §4 | Capture UI |
| API-P2-02 | Pose slot is `PUT`-upsert, not `POST`-append | PROPOSED | Slot has exactly one current image (unique constraint); PUT expresses replace semantics directly | §6 | Upload/replace/recapture UI |
| API-P2-03 | No `/replace`, `/reupload`, `/recapture` endpoints | PROPOSED (rejection) | All three are the same underlying operation as PUT-upsert | §6.3 | Avoids endpoint proliferation |
| API-P2-04 | Async (create-then-poll) pose validation, no WebSocket/SSE | PROPOSED | Matches Phase 1's own anticipated async evolution; simplest sufficient design | §8 | Capture UI polling behavior |
| API-P2-05 | Stale-validation race closed for Phase 2 v1 by DB CAS + API `409`-while-`VALIDATING` rule on both `PUT` and `DELETE`; no version token introduced | PROPOSED (Phase 2 v1 tradeoff, not the only possible long-term solution) | Verified against `PHASE2_DATABASE.md` §17's actual mechanism; blocks replace/remove during validation instead of adding revisioning | §9, §31 | Pose upload/replace/remove contract; revisit if future UX requires replacement during in-flight validation |
| API-P2-06 | Extend `POST /api/v1/analysis` for Start Analysis, not a new `/capture-sets/{id}/start-analysis` | PROPOSED | Mirrors `facial_analyses`' own mutually-exclusive input design; avoids duplicate endpoint for one business action | §12 | Analysis creation contract |
| API-P2-07 | No dedicated scores endpoint — overall score in `GET /analysis/{id}`, full scores in `GET /reports/{id}` | PROPOSED | Matches existing pre/post-payment resource split; avoids re-implementing gating logic twice | §15 | Report/analysis response shape |
| API-P2-08 | No dedicated chart endpoint — frontend builds the chart from `feature_scores` | PROPOSED | Avoids a second, redundant scoring representation; chart is a pure UI concern over existing data | §17 | Report response shape |
| API-P2-09 | No per-asset URL-renewal endpoint — re-fetch parent report | PROPOSED | Re-fetching re-verifies ownership/unlock as a side effect; avoids a narrower, duplicative endpoint | §19.3 | Asset-access pattern |
| API-P2-10 | Before/After generation is automatic (orchestrator-triggered); only status + retry are public endpoints | PROPOSED | Matches `PHASE2_ARCHITECTURE.md` §15's branch-off-the-orchestrator design; avoids a client-triggered generation endpoint not called for by architecture | §20 | Before/After API surface |
| API-P2-11 | No `/v2` namespace introduced for Phase 2 | CONFIRMED (continuation of Phase 1 policy) | Every Phase 2 change is additive; Phase 1's own versioning policy already covers this case | §34 | Overall API surface |
| API-P2-12 | No public CV/fusion/scoring/image-generation endpoints | CONFIRMED | Explicit requirement; internal orchestration is not automatically a REST resource | §14, §37 | Internal/public boundary |

---

## 43. Downstream Document Impact

Not modified now — impact assessment only.

| Document | What it will eventually need from this API spec |
|---|---|
| `REPORT_DATA_MAPPING.md` (Phase 2 update) | Field-path entries mapping this document's `scoring`, `visual_evidence`, and `before_after` response shapes into report content fields, following its existing origin→transformation→consumption→fallback pattern |
| `REPORT_TEMPLATE.md` (Phase 2 update) | Content-logic rules keyed to `scoring_status` presence/absence per feature (§15.2, §16) and to `capture_model` (§18.1) for legacy-vs-Phase-2 conditional rendering |
| `REPORT_DESIGN_SPEC.md` (Phase 2 update) | Visual treatment for locked/blurred chart and Before/After previews (§17, §20.2), and for the crop/annotation asset shapes in §19 |
| `TASKS.md` (Phase 2 update, not created here) | Task breakdown reflecting this endpoint set: capture-set/pose endpoints, extended analysis/report endpoints, Before/After status+retry endpoints |
| `TESTING_PLAN.md` (Phase 2 update, not created here) | Coverage for: the stale-validation-race closure (§9, §31), Start-Analysis idempotent replay (§12.2), freeze-boundary rejection (§9, §10), Before/After failure isolation (§21), and payment-field-visibility gating (§22) |

---

## 44. Implementation Readiness

| Area | Status | Notes |
|---|---|---|
| Capture-set API | READY FOR CONTRACT BUT IMPLEMENTATION BLOCKED | Contract fully specified (§4); blocked only by the one-active-set database gap (§40) recommended, not required, before implementation |
| Pose upload | READY TO IMPLEMENT | Fully specified (§6); file-size/format limits TBD (§33) but do not block the contract shape |
| Pose validation | READY TO IMPLEMENT | Response shape fully specified (§7); underlying thresholds are calibration work, not an API blocker |
| Replace/remove | READY TO IMPLEMENT | §9, §10 fully specified, including the concurrency guard |
| Progress/resume | READY TO IMPLEMENT | §4.4, §11 fully specified |
| Start Analysis | READY TO IMPLEMENT | §12 fully specified, including idempotent replay behavior |
| Analysis status | READY TO IMPLEMENT | §13 fully specified |
| Scoring retrieval | READY FOR CONTRACT BUT IMPLEMENTATION BLOCKED | Shape fully specified (§15); populated values depend on scoring-spec Research/Validation Register items, unrelated to the contract itself |
| Radar/chart | READY TO IMPLEMENT | §17 — no separate endpoint; frontend-only work once §15 data exists |
| Enriched report | READY TO IMPLEMENT | §18 fully specified |
| Asset access | READY FOR CONTRACT BUT IMPLEMENTATION BLOCKED | Shape fully specified (§19); blocked on signed-URL TTL decision (§40) |
| Before/After | READY FOR CONTRACT BUT IMPLEMENTATION BLOCKED | Shape fully specified (§20–§21); blocked on image-generation provider selection (§40), which affects only internal implementation, not this contract |
| Payment gating | READY TO IMPLEMENT | §22–§23 — no changes to the payment mechanism itself |
| Dashboard | READY TO IMPLEMENT | §24 fully specified |
| PDF | READY TO IMPLEMENT | §26 — unchanged endpoint |

**No API area is blocked on this document's own design decisions** — every "IMPLEMENTATION BLOCKED" area above is blocked on an upstream product/technical decision this document does not own (retention policy, signed-URL TTL, image-generation provider, database constraint addition), exactly mirroring `PHASE2_DATABASE.md` §28's own "no database area is BLOCKED" finding at the API layer.

---

## Final Consistency Pass

Re-verified against `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, and `API_SPEC.md`:

1. ✅ Exactly seven required poses are represented (§5).
2. ✅ Camera and upload use the identical backend contract (§6, §5).
3. ~~✅ Poses can be completed in any order — no ordering validation exists anywhere in §6–§10.~~ **Superseded 2026-08-11:** a fixed capture order is now enforced (§6.2's order guard, `409 POSE_OUT_OF_ORDER`).
4. ✅ Capture is resumable (§4.3).
5. ✅ Progress is derived, not persisted independently, and the API never returns a stored counter (§4.4, §11).
6. ✅ Pose correctness and image-quality validation are represented as separate concepts within one result (§7).
7. ✅ Replace/remove are blocked after freeze (§9, §10.1).
8. ✅ All seven must be `VALID` before Start Analysis (§12.2 validation rules).
9. ✅ Start Analysis freezes capture and creates exactly one `facial_analyses` row, transactionally (§12.2).
10. ✅ Concurrent Start Analysis cannot create duplicates — closed by database uniqueness, surfaced as idempotent replay (§12.2, §31).
11. ✅ Multi-pose CV/fusion/scoring remain internal operations — no public endpoint (§14, §37).
12. ✅ Scoring is presented as deterministic, versioned output (`scoring_version`) — no formula appears anywhere in this document.
13. ✅ LLM does not calculate scores — no endpoint accepts a score as narrative-generation output; `analysis_content` and `scoring` are structurally separate fields with no write path between them.
14. ✅ Score and confidence remain separate fields throughout (§15.2, §16).
15. ✅ Missing scores are `null`, never `0`, everywhere in this document (§15.2, §16).
16. ✅ Structurally non-scorable differs from insufficient evidence — both distinct `scoring_status` values preserved end-to-end (§15.2).
17. ✅ Radar/chart derives from the same `feature_scores` object as the report — no second calculation (§17).
18. ✅ `facial_analyses` remains the sole content-bearing source — no new Report resource/endpoint introduced (§18, §36).
19. ✅ No independent Report table/resource was invented — `GET /reports/{id}` remains one extended resource.
20. ✅ Original/derived/generated assets remain structurally distinguishable in every response (§19.2, §20.2).
21. ✅ R2 keys are never exposed — every asset is a signed-URL descriptor (§19.2, §15.3 of `PHASE2_DATABASE.md` mirrored).
22. ✅ Signed URLs are not persisted — generated fresh per request (§19.2).
23. ✅ Before/After failure does not fail facial analysis — no shared status field, no propagating write path (§21).
24. ✅ Before/After remains independent of scoring — no endpoint response merges the two, no shared key (§15.2 vs. §20.2 are disjoint objects).
25. ✅ Stripe webhook remains the only authoritative unlock path — verified explicitly for every new/extended endpoint (§23).
26. ✅ No client API can directly unlock a report — confirmed absence of any `is_unlocked` write path outside `POST /payments/webhook`.
27. ✅ Phase 1 report/dashboard behavior remains backward compatible — every Phase 1 field/endpoint preserved unchanged (§1.A, §34).
28. ✅ No scoring formula was invented — every example score value is explicitly illustrative (§15.2, §35).
29. ✅ No CV threshold was invented — §7 contains only pass/fail booleans, no numeric threshold.
30. ✅ No image-generation provider was invented — `provider`/`provider_model_version` are opaque passthrough fields (§20.2).
31. ✅ No retention duration was invented — §10.1 explicitly defers R2 cleanup/retention behavior.
32. ✅ No unnecessary public CV/fusion/scoring endpoints were created — verified against §14, §37, §36's full endpoint list.
33. ✅ Stale validation-result concurrency has been explicitly analyzed and closed for Phase 2 v1, with the tradeoff and a future revisioning path documented rather than presented as the only possible solution (§9, §31, API-P2-05).
34. ✅ Database/API gaps have been surfaced, not hidden (§40 — one-active-capture-set enforcement; pre-payment visual-evidence visibility).

**No contradiction was found and silently resolved.** Two genuine gaps were identified and are explicitly flagged (§40, §41), not resolved by invention.

---

*This document is an API-contract/design artifact only. It does not implement routes, controllers, services, database migrations, CV/scoring/image-generation logic, or frontend components, and it does not modify Phase 1 `API_SPEC.md` or any other existing document. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, and `PHASE2_DATABASE.md`.*
