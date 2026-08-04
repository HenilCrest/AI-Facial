# TESTING_PLAN.md — AI Facial Analysis Platform

**Status:** Official Testing Strategy — Phase 1 (MVP) scope only
**Depends on (single source of truth, not redesigned here):** `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `TASKS.md`, Client Discussion & Meeting Notes
**Audience:** QA Engineers, Developers, Technical Leads, SDETs, Claude Code, Cursor, GitHub Copilot
**Legend:** ✅ Confirmed by source documents · 🔵 Testing-strategy recommendation (does not alter architecture/DB/API) · 🔴 Open question inherited from source documents — tested defensively, not resolved here

This document does **not** redesign the architecture, the database schema, or the API contract, and it does **not** introduce new business requirements. It defines exclusively **how** the already-approved system (Next.js/React/TypeScript frontend, FastAPI/Python/SQLAlchemy/Alembic backend, PostgreSQL, MediaPipe + OpenCV + an open-source LLM, Stripe, Replit hosting) will be tested and validated before and after release.

---

## 1. Testing Objectives

### 1.1 Why Testing Matters for This Project

This platform makes three promises that are all trust-critical and all fail silently if untested:

1. **A user's report is only visible after a real, confirmed payment.** A single missed test here is a direct revenue leak or a direct trust breach (report shown before payment).
2. **The AI-generated analysis is derived from the user's own photo and questionnaire answers**, not a generic or cached result. Any pipeline defect that mixes up records between users is both a functional bug and a privacy incident, because the payload includes a facial photo and a synthesized characterization of someone's face.
3. **The client's own team will maintain this codebase after handoff.** A test suite that is unclear, flaky, or undocumented is itself a handoff-quality defect, independent of whether the code "works."

### 1.2 What "Quality" Means for This Project

| Dimension | Definition here |
|---|---|
| **Correctness** | Every documented endpoint, status code, and DB constraint in `API_SPEC.md` / `DATABASE.md` behaves exactly as specified — no invented states, no silent deviations. |
| **Integrity** | `facial_analyses.is_unlocked` can never be `true` without a corresponding `succeeded` row in `payments`; a `report_files` row can never claim `generated` without a `storage_reference`. These invariants are treated as release blockers, not edge cases. |
| **Safety of AI output** | The LLM is never trusted blindly — every response is schema-validated before it reaches a user or the database, per `ARCHITECTURE.md` §6/§10. |
| **Security** | Every resource fetch is ownership-checked; no facial photo, measurement, or analysis is ever returned to a user who doesn't own it. |
| **Resilience** | Deterministic CV failures, generative LLM failures, Stripe outages, and storage failures each degrade gracefully per the failure table in `ARCHITECTURE.md` §10 — never as an unhandled 500 or a stuck UI. |
| **Maintainability** | Tests are the executable documentation the client's team inherits; a test that isn't understandable to a new engineer has failed at its second purpose. |

### 1.3 Testing Philosophy

- **Never trust LLM output.** Every structured JSON response returned by the open-source LLM is treated as untrusted input until it passes schema validation — the same posture applied to any external, non-deterministic system.
- **Separate deterministic from generative testing.** Per `ARCHITECTURE.md` §6, the CV stage (MediaPipe/OpenCV) is deterministic and can be tested with exact-match assertions; the LLM stage is non-deterministic and must be tested against **structural** contracts (schema, required fields, value ranges), not exact text.
- **Payment correctness is non-negotiable.** Any test touching `payments` or `is_unlocked` is treated as a P0/critical test — it fails the build, never just a warning.
- **Test the contract, not the implementation.** Tests are written against `API_SPEC.md` and `DATABASE.md` as the specification, so implementation refactors (e.g. swapping the LLM runtime) don't require rewriting unrelated tests.

### 1.4 Shift-Left Testing

Testing begins at the same time as implementation, not after it:

- Each module's task list in `TASKS.md` ends with an explicit **"Module Tests Consolidation"** task (e.g. `TASK-6.9`, `TASK-7.9`, `TASK-8.14`, `TASK-9.9`, `TASK-10.11`, `TASK-11.4`) — tests are written module-by-module, not deferred to Phase 12.
- Every new endpoint is expected to ship with request/response validation tests **before** the corresponding frontend task begins, so the frontend is built against a verified contract, not an assumed one.
- Database constraints (`DATABASE.md` §5, §8) are tested at the migration level (Phase 2), before any service code depends on them.
- 🔴 Open questions from the source documents (authentication mechanism, file storage backend, max upload size, LLM feasibility on Replit) are flagged in the relevant module's test plan as **"pending confirmation"** rather than silently tested against an invented assumption — see §22.

### 1.5 Automation-First Approach

Manual testing is reserved for what automation cannot cover well: visual/UX judgment, exploratory testing, and AI output *quality* (as opposed to AI output *structure*, which is automated). Everything else — unit, integration, API contract, and the core E2E journey — is automated and runs in CI on every pull request.

### 1.6 Risk-Based Testing

Test depth is allocated by blast radius, not by module size:

| Risk tier | Modules | Testing depth |
|---|---|---|
| **Critical** | Payment unlock logic, webhook idempotency, report authorization | 100% coverage target, mandatory security review, every failure path tested |
| **High** | AI pipeline (CV + LLM), file upload validation, PDF generation | High coverage, explicit failure-scenario tests, schema validation on every LLM call |
| **Medium** | Questionnaire branching, dashboard listing | Standard coverage, edge cases tested |
| **Lower** | Static content endpoints (`GET /questionnaire`), styling/theming | Smoke-level coverage |

### 1.7 Production Confidence

The exit bar for this project is not "tests pass" — it is: *a real user, unassisted, can complete questionnaire → upload → analysis → payment → report → PDF download, end to end, on the deployed Replit environment, and the system behaves identically to how it behaved in staging.* Every section below is ultimately in service of that one sentence.

---

## 2. Scope

### 2.1 In Scope

| Area | Covered |
|---|---|
| Frontend | Next.js/React/TypeScript UI for all seven user-journey screens (`PROJECT_OVERVIEW.md` §7) |
| Backend | All FastAPI modules: Questionnaire, Upload, Analysis, Payment, Report, Dashboard, User |
| Database | All 6 tables, constraints, indexes, and migrations (`DATABASE.md`) |
| AI Pipeline | MediaPipe landmark detection, OpenCV measurement, prompt construction, LLM invocation, response validation, retry logic |
| Payment | Stripe Checkout, webhook processing, idempotency, unlock transaction |
| PDF Generation | Report-to-PDF rendering, retry-on-failure, template versioning field |
| Security | AuthN/AuthZ posture, input validation, file validation, injection classes, secrets handling |
| Deployment | Replit deployment verification (health, connectivity, external services) |
| Performance | API latency, AI processing time, concurrent user load (MVP-appropriate scale) |
| API | All 13 endpoints defined in `API_SPEC.md` §7 |
| User Flows | The full E2E journey in `PROJECT_OVERVIEW.md` §7 |

### 2.2 Out of Scope

Explicitly deferred per `PROJECT_OVERVIEW.md` §10 and `ARCHITECTURE.md` §14 — **not tested in Phase 1**, since the functionality does not exist yet:

- AI-generated hairstyle/outfit/aging preview images
- Conversational AI chat assistant
- Admin/review panel and report-editing workflows
- PayPal (or any second payment provider)
- Automated email notifications
- Meta Pixel / GTM analytics tracking
- Multi-language / localization testing
- Native mobile app testing (responsive web only, per `PROJECT_OVERVIEW.md` §10)
- Load testing at a scale beyond MVP validation traffic (no confirmed target volume exists)
- Testing against a confirmed data-retention/deletion policy (none exists yet — see `ARCHITECTURE.md` §15 item 2)

---

## 3. Testing Levels

```mermaid
graph TD
    A[Manual QA / UAT] --> B[End-to-End Tests]
    B --> C[API / Contract Tests]
    C --> D[Integration Tests]
    D --> E[Unit Tests]
    style E fill:#2c7,color:#fff
    style D fill:#5a8,color:#fff
    style C fill:#89b,color:#fff
    style B fill:#a7c,color:#fff
    style A fill:#c8d,color:#fff
```

*Testing pyramid: the bulk of automated coverage sits in Unit and Integration; API/Contract tests validate the wire format; E2E covers the full user journey sparingly; manual/UAT is the thinnest, most expensive layer, reserved for judgment calls.*

### 3.1 Unit Testing

**Backend (pytest)**

| Target | Acceptance Criteria |
|---|---|
| Pydantic request/response schemas | Valid payloads parse; invalid payloads raise the documented `422` with correct `errors[].code` |
| Questionnaire branch-validation logic | Every branch path in the 23-question set resolves correctly; incomplete branches are rejected |
| CV measurement functions (pure logic) | Deterministic — same input measurements always produce the same derived output |
| Prompt Builder | Constructs a prompt containing all required context (measurements + questionnaire answers) for each of the 11 feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) |
| LLM response schema validator | Accepts a valid structured response; rejects missing fields, wrong types, and out-of-range values |
| Payment status transition logic | Only permits documented status transitions (`pending → succeeded/failed/refunded`) |
| Report unlock logic | Never returns `is_unlocked = true` without a paired `webhook_confirmed_at` |
| PDF template renderer (unit level) | Renders a given structured analysis JSON into the expected document structure without invoking storage |

**Frontend (Vitest / Jest)**

| Target | Acceptance Criteria |
|---|---|
| Questionnaire branching components | Correct next-question resolution for every branch defined by `GET /api/v1/questionnaire` |
| Upload validation checklist UI | Correct pass/fail state per validation rule shown to the user |
| Analysis polling hook | Transitions UI state correctly across `pending → processing → completed/failed` |
| Checkout redirect handling | Correctly initiates and resumes Stripe Checkout redirect flow |
| Report/PDF view components | Renders locked vs. unlocked state correctly based on `is_unlocked` |

**Coverage Goals:** Backend ≥ 80%, Frontend ≥ 80%, with 100% enforced on payment status logic, webhook handling, and unlock logic (see §17).

**Tools:** pytest, pytest-cov, pytest-mock, Vitest/Jest, React Testing Library.

**Responsibilities:** Module owner writes unit tests as part of the same task/PR that implements the module (per `TASKS.md` "Module Tests Consolidation" tasks); reviewer verifies coverage before merge.

### 3.2 Integration Testing

| Integration point | What is verified | Acceptance Criteria |
|---|---|---|
| **Database** | SQLAlchemy models ↔ actual PostgreSQL schema | Alembic migrations apply cleanly on a fresh database; models match `DATABASE.md` §5 column-for-column |
| **Repositories** | Repository layer ↔ database | CRUD operations respect foreign keys, unique constraints, and check constraints exactly as defined in `DATABASE.md` §5 |
| **Services** | Service layer orchestration across repositories | e.g., the Analysis Pipeline Orchestration Service correctly sequences CV → AI → persistence without skipping the "locked before payment" rule (`ARCHITECTURE.md` §5) |
| **MediaPipe** | Landmark detection integration | Returns landmark coordinates for a valid face image; returns a deterministic "no face detected" failure for a non-face image |
| **LLM** | Prompt → LLM client → response parsing | A live (or test-double) LLM call round-trips through the retry and validation logic without bypassing schema checks |
| **Stripe** | Checkout session creation, webhook signature verification | Test-mode Stripe Checkout session is created and a signed test webhook event is correctly verified and processed |
| **Storage** | File storage read/write for images and PDFs | Upload persists a retrievable `storage_reference`; PDF generation writes and later re-reads the same reference |

**Acceptance Criteria (integration level, overall):** No integration test may use a mocked database — integration tests run against a real (containerized/test) PostgreSQL instance to catch constraint-level bugs unit tests cannot.

### 3.3 API Testing

Every endpoint defined in `API_SPEC.md` §7 is tested for:

| Dimension | What is checked |
|---|---|
| **Request** | Required fields enforced; optional fields default correctly; unknown fields are ignored, not rejected (per `API_SPEC.md` §5) |
| **Response** | Response body matches the documented envelope exactly: `{success, message, data}` or `{success, message, errors[]}` |
| **Status Codes** | Every status code listed per endpoint in `API_SPEC.md` §8 is reproducible by a corresponding test case |
| **Headers** | `Content-Type` enforcement; `Stripe-Signature` required and verified only on the webhook endpoint |
| **Validation** | Every validation rule listed per endpoint (e.g. non-empty `responses`, `file_size_bytes > 0`) has a positive and a negative test |
| **Authentication** | Every endpoint outside the confirmed exception list (`GET /questionnaire`, `POST /auth/signup`, `POST /auth/signin`, the Stripe webhook) rejects an unauthenticated request with `401`; `POST /questionnaire/responses`, `POST /images/upload`, `POST /analysis`, and `POST /payments/checkout` all now require an authenticated session (no guest-compatible endpoints remain) |
| **Authorization** | A second authenticated user can never fetch, by ID, a resource owned by the first user — verified for every ID-scoped endpoint |
| **Rate Limiting** | `POST /api/v1/analysis` and `POST /api/v1/payments/checkout` reject excess requests with the documented rate-limit behavior once a threshold is confirmed (🔴 threshold itself is an open item, see §22) |
| **Error Responses** | `errors[]` is always an array (never a bare object) even for a single error, per `API_SPEC.md` §6 |
| **Pagination** | `GET /api/v1/reports` returns a consistent, stable page shape (🔴 default/max page size unconfirmed — tested against whatever default is implemented, flagged in §22) |

**Tools:** pytest + httpx (backend contract tests), Postman/Newman collection mirroring `API_SPEC.md` §8 exactly for cross-checking outside the codebase.

### 3.4 End-to-End Testing

Covers complete user journeys using Playwright against a running frontend + backend + test-mode Stripe:

| Journey | Steps covered |
|---|---|
| **New user full happy path** | Landing → Start My Analysis → Sign Up → Questionnaire → Upload → Analysis (poll to completion) → Checkout → Stripe test payment → Webhook-driven unlock → Report view → PDF download |
| **Existing user full happy path** | Landing → Start My Analysis → Sign In → Questionnaire → Upload → Analysis → Checkout → Stripe test payment → Webhook-driven unlock → Report view → PDF download |
| **Direct sign-in** | Landing → Sign In (nav) → Dashboard (never dropped directly into a new analysis) |
| **Direct sign-up** | Landing → Sign Up (nav) → Dashboard |
| **Dashboard with existing reports** | Sign In → Dashboard → report list shown, locked/unlocked distinguished → View → Download |
| **Dashboard with no reports** | Sign In → Dashboard → empty state ("No reports available yet.") → Start New Analysis → Questionnaire |
| **Cross-user ownership** | User A signed in attempts, via direct URL, to view/list/download User B's report, analysis, image, or questionnaire response — every attempt rejected identically to a nonexistent resource |
| **Questionnaire resume** | Abandon mid-questionnaire → return → resume from the last answered branch |
| **Analysis failure recovery** | Upload an image with no detectable face → verify the clear-guidance failure state → re-upload a valid image → analysis proceeds |
| **Abandoned checkout retry** | Start checkout → abandon → return → re-initiate checkout successfully against the same analysis |
| **Locked report access** | Attempt to view/download a report before payment completes → verify `analysis_content: null` and `403` on download, per `API_SPEC.md` §13 |
| **Dashboard re-access** | Return after report generation → view and re-download a previously generated report from the dashboard |
| **Unauthenticated access attempt** | A signed-out visitor attempting direct navigation to `/questionnaire`, `/upload`, `/analysis/{id}`, `/dashboard`, or `/reports/{id}` is redirected to Sign In/Sign Up, never shown the underlying page or data |

### 3.5 Smoke Testing

Run immediately after every deployment (staging and production) — a fast (< 5 minute), minimal subset confirming the system is *alive*, not that every feature is fully correct:

- Frontend loads and renders the landing page.
- `GET /api/v1/questionnaire` returns `200`.
- `POST /api/v1/auth/signup` (or sign-in with a fixed smoke-test account) succeeds and sets a session cookie.
- Database connectivity check passes.
- A single synthetic sign-in → questionnaire → upload → analysis request completes (using a fixed test image) within an acceptable time bound.
- Stripe test-mode checkout session can be created.
- Health check endpoint (`TASK-3.10`) returns healthy status.

### 3.6 Regression Testing

Re-run in full on every release candidate, and triggered automatically by CI on every merge to the main branch:

- The entire automated suite (unit + integration + API + E2E) — no subset is skipped for a release build.
- Specific regression focus areas that have historically high defect density in systems of this shape: webhook idempotency, unlock-transaction atomicity, and LLM response schema validation. These three are re-verified explicitly, by name, in every regression pass — not assumed covered by "the suite passed."

---

## 4. Module-wise Testing

Each module below follows the same five-part structure: Unit, Integration, API, Manual, and Edge/Failure cases. Module boundaries match `ARCHITECTURE.md` §4 exactly.

### 4.1 User Module (Authentication)

| Test type | Coverage |
|---|---|
| Unit | Password hashing/verification round-trip; session token issuance/verification; `last_seen_at` debounce logic; `get_current_user` resolves the correct user for a valid session and raises `401` otherwise |
| Integration | Sign-up creates a `users` row and issues a session cookie; sign-in against correct/incorrect credentials; sign-out invalidates the session; a spoofed `user_id` in a request body is ignored in favor of the session-resolved identity |
| API | `POST /api/v1/auth/signup`, `POST /api/v1/auth/signin`, `POST /api/v1/auth/signout`, `GET /api/v1/auth/me` — full contract per `API_SPEC.md` §8.0.1–8.0.4; duplicate-email `409`; invalid-credentials `401` (identical response whether the email exists or not, to prevent account enumeration) |
| Manual | Verify a brand-new visitor can browse the landing page without an account, but is redirected to Sign In/Sign Up on any attempt to start the analysis workflow, per `PRD.md` §7 (Authentication functional requirements) |
| Edge/Failure | Expired/tampered session cookie is rejected, not silently treated as signed-out-then-passed-through; concurrent sign-ins from two browsers for the same account both remain valid independently; sign-up with an already-registered email fails cleanly without partial account creation |

### 4.1a Navigation & Redirect-Intent

| Test type | Coverage |
|---|---|
| Unit | Redirect-intent utility (`TASKS.md` TASK-4.9) only ever resolves to an allow-listed internal path; a non-allow-listed or externally-supplied target is rejected (open-redirect prevention) |
| Integration | "Start My Analysis" while signed out → Sign In/Sign Up → success → Questionnaire; direct Sign In/Sign Up from the nav → success → Dashboard |
| E2E | All six navigation/ownership scenarios in `TASKS.md` TASK-12.6a (new user, existing user, direct sign-in, existing reports, no reports, cross-user ownership) |
| Manual | Confirm the landing-page nav shows How It Works / Sign In / Sign Up with no Pricing entry |
| Edge/Failure | A user who abandons the auth flow mid-way and returns later via a fresh "Start My Analysis" click still lands in the questionnaire on success (stale/lost intent does not strand them on an unrelated page) |

### 4.2 Questionnaire Module

| Test type | Coverage |
|---|---|
| Unit | Branch-resolution logic for all 23 questions; required-field completeness check |
| Integration | `questionnaire_responses.responses` persists as valid, non-empty JSONB; repeated submissions create new rows, never overwrite (`DATABASE.md` §5.2) |
| API | `GET /questionnaire`, `POST /questionnaire/responses`, `GET /questionnaire/responses/{id}` — full contract per §3.3 above |
| Manual | Walk every branch path manually at least once per release, confirming question wording/flow makes sense end-to-end |
| Edge/Failure | Submitting with an unanswered required branch → `422`; submitting an empty `responses` object → `422`; fetching another user's response set → `403`/`404` |

### 4.3 Upload Module

| Test type | Coverage |
|---|---|
| Unit | File validation rules (type, size, non-empty); rejection-reason mapping |
| Integration | `uploaded_images.validation_status` transitions `pending → valid/rejected` correctly; storage reference is retrievable after write |
| API | `POST /images/upload` (multipart), `GET /images/{id}` — full contract per §3.3 |
| Manual | Upload via the guided validation checklist UI on both desktop and mobile viewports |
| Edge/Failure | See dedicated §9 (File Upload Testing) — no face, multiple faces, corrupted file, oversized file, wrong MIME type, EXIF-laden image |

### 4.4 Analysis Module (CV + AI)

| Test type | Coverage |
|---|---|
| Unit | Prompt Builder output structure; LLM response schema validator; retry-count logic |
| Integration | MediaPipe/OpenCV pipeline against fixture images; LLM client against a test double and (separately, tagged) against the real runtime |
| API | `POST /analysis`, `GET /analysis/{id}` — full contract per §3.3, including the `pending → processing → completed/failed` status contract |
| Manual | Review AI-generated report *content quality* (tone, coherence, personalization against questionnaire answers) — this is a judgment call automation cannot make |
| Edge/Failure | See dedicated §7 (AI Testing) |

### 4.5 Payment Module

| Test type | Coverage |
|---|---|
| Unit | Status-transition rules; idempotency-key handling (if implemented, 🔵 recommended) |
| Integration | Stripe test-mode checkout session creation; signed webhook verification and processing |
| API | `POST /payments/checkout`, `POST /payments/webhook`, `GET /payments/{id}` — full contract per §3.3 |
| Manual | Complete a real test-mode Stripe payment through the actual UI at least once per release |
| Edge/Failure | See dedicated §10 (Payment Testing) |

### 4.6 Report Module

| Test type | Coverage |
|---|---|
| Unit | PDF template renderer (given a fixed analysis JSON, produces the expected structure) |
| Integration | Report generation reads the persisted `facial_analyses.analysis_content`; `report_files` retry-without-regenerating-analysis behavior |
| API | `GET /reports`, `GET /reports/{id}`, `GET /reports/{id}/download` — full contract per §3.3, including the locked/unlocked matrix in `API_SPEC.md` §13 |
| Manual | Visually inspect the rendered PDF for branding/layout correctness each release |
| Edge/Failure | PDF generation failure does not block the on-screen report; re-download after a prior failed generation succeeds without re-running CV/LLM |

### 4.7 Dashboard Module

| Test type | Coverage |
|---|---|
| Unit | Report-list aggregation/filter logic (locked vs. unlocked) |
| Integration | Listing reflects real `facial_analyses`/`payments` state without a stale cache |
| API | `GET /reports` pagination and filtering (🔴 default page size unconfirmed, see §22) |
| Manual | Confirm dashboard reflects a report immediately after unlock, without requiring a manual refresh workaround |
| Edge/Failure | A user with zero reports sees a correct empty state, not an error |

---

## 5. AI Testing

The AI pipeline is deliberately split into a **deterministic stage** and a **generative stage**, per `ARCHITECTURE.md` §6, and is tested with two different philosophies accordingly.

```mermaid
flowchart LR
    IMG[Image] --> VAL[Validation]
    VAL --> MP[MediaPipe Landmarks]
    MP --> CV[OpenCV Measurements]
    CV --> PB[Prompt Builder]
    PB --> LLM[Open-source LLM]
    LLM --> JV[JSON Schema Validation]
    JV -->|valid| STORE[(Persist Analysis)]
    JV -->|invalid| RETRY[Retry Once]
    RETRY -->|still invalid| FAIL[Failed State]
    style MP fill:#2c7,color:#fff
    style CV fill:#2c7,color:#fff
    style LLM fill:#c85,color:#fff
    style JV fill:#c85,color:#fff
```

### 5.1 MediaPipe (Landmark Detection)

- **Expected Input:** A validated image containing at least one detectable face.
- **Expected Output:** A set of facial landmark coordinates.
- **Validation Rules:** Landmark count matches the model's expected output shape; coordinates fall within image bounds.
- **Failure Scenarios:** No face detected; multiple faces detected; face partially out of frame; extreme angle/occlusion.
- **Acceptance Criteria:** A fixed fixture set of known-good and known-bad images produces the same detection result on every run (deterministic).

### 5.2 OpenCV (Measurement/Processing)

- **Expected Input:** Landmark coordinates from MediaPipe.
- **Expected Output:** Derived geometric measurements per facial feature area.
- **Validation Rules:** Measurement values are within physically plausible numeric ranges; no `NaN`/`null` values propagate downstream.
- **Failure Scenarios:** Malformed/incomplete landmark input; image normalization failure.
- **Acceptance Criteria:** Given identical landmark input, measurement output is byte-for-byte reproducible.

### 5.3 Prompt Builder

- **Expected Input:** CV measurements + questionnaire response context.
- **Expected Output:** A constructed prompt string/object containing both inputs.
- **Validation Rules:** Prompt always includes context for all 11 confirmed feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears); no field silently omitted when present in the input.
- **Failure Scenarios:** Missing questionnaire context; missing/partial measurement set.
- **Acceptance Criteria:** Prompt construction never throws on a partially-complete but valid input — it degrades to omitting only the specific missing field, not the entire prompt.

### 5.4 Open-Source LLM (Generative Stage)

- **Expected Input:** The constructed prompt.
- **Expected Output:** A structured JSON response matching the platform's report schema.
- **Validation Rules:** Every required field present; correct types; no field exceeds any documented length/range constraint.
- **Failure Scenarios:** Timeout, model unavailability, malformed JSON, partial JSON, hallucinated fields outside the schema, empty response.
- **Acceptance Criteria:** *Never trust LLM output.* No response reaches persistence or the user without passing schema validation first — no exceptions, including "looks mostly fine."

### 5.5 JSON Validation

- Every field in the LLM's structured response is validated against an explicit schema before being written to `facial_analyses.analysis_content`.
- A response missing a required feature-area section is rejected outright, not partially accepted.
- `schema_version` is stamped on every successful validation, matching `DATABASE.md` §5.4, so future schema changes don't silently reinterpret old data.

### 5.6 Retry Logic

- On a malformed/incomplete LLM response: retry exactly once with backoff, per `ARCHITECTURE.md` §10.
- On a second failure: surface a "analysis failed, please retry" state; do not proceed to payment.
- Retry logic is tested to confirm it does **not** re-run the deterministic CV stage — only the LLM call is retried, per the architecture's separation of concerns.

### 5.7 Pipeline (End-to-End AI Test)

- **Acceptance Criteria:** For a fixed, versioned set of fixture images and questionnaire responses, the pipeline reliably reaches a `completed` status with a schema-valid `analysis_content`, run repeatedly in CI without flake, even though the LLM's exact wording may vary between runs.

---

## 6. Database Testing

| Area | What is tested |
|---|---|
| **Tables** | Every column, type, nullability, and default in `DATABASE.md` §5 is verified against the actual migrated schema |
| **Indexes** | Every index listed in `DATABASE.md` §9 exists (`EXPLAIN ANALYZE` on the two documented critical access patterns: "user's reports, most recent first" and "webhook lookup by `provider_checkout_session_id`") |
| **Constraints** | Every check constraint fires correctly: `amount_cents > 0`; `status <> 'succeeded' OR webhook_confirmed_at IS NOT NULL`; `status <> 'generated' OR storage_reference IS NOT NULL`; non-empty `responses` JSONB |
| **Relationships** | Every foreign key in `DATABASE.md` §4 ERD is enforced — an orphaned child insert fails |
| **Transactions** | The `payments.status = 'succeeded'` + `facial_analyses.is_unlocked = true` pairing (`DATABASE.md` §8) is verified to commit atomically — a forced mid-transaction failure leaves **neither** field updated, never one without the other |
| **Rollback** | A failing multi-step operation (e.g. analysis creation failing partway) leaves no partial row in an inconsistent state |
| **Concurrency** | Two simultaneous webhook deliveries for the same `provider_checkout_session_id` result in exactly one `succeeded` payment row and one unlock — not two, not zero |
| **Migration Testing (Alembic)** | Every migration applies cleanly on an empty database and is reversible (`alembic downgrade` tested, not just `upgrade`); migrations are tested against a copy of representative seed data, not only an empty database |

**Acceptance Criteria:** A report can never exist in a state where `is_unlocked = true` and no `payments` row with `status = 'succeeded'` exists for the same `facial_analysis_id` — this single invariant is the highest-priority database test in the entire suite.

---

## 7. Payment Testing

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend
    participant Stripe as Stripe
    participant DB as PostgreSQL

    FE->>BE: POST /payments/checkout
    BE->>DB: INSERT payments (pending)
    BE->>Stripe: Create Checkout Session
    Stripe-->>BE: checkout_url
    Note over BE,Stripe: TEST: duplicate webhook delivery
    Stripe->>BE: POST /payments/webhook (event)
    BE->>BE: Verify Stripe-Signature
    BE->>DB: UPDATE payments + is_unlocked (one transaction)
    Stripe->>BE: POST /payments/webhook (same event, redelivered)
    BE-->>Stripe: 200 OK (no-op, not reapplied)
```

| Test area | Cases |
|---|---|
| **Checkout** | Valid session creation; session creation against an analysis that isn't yet `completed` (should be rejected); session creation against an already-unlocked analysis |
| **Webhook** | Valid signed event processed correctly; unsigned/invalid-signature event rejected with `401` and never processed; malformed payload rejected without crashing the handler |
| **Unlock Logic** | Unlock only occurs on a `succeeded` event, never on any other event type; unlock and payment-status update commit in a single transaction |
| **Duplicate Webhooks** | Same event delivered twice (Stripe's documented at-least-once delivery behavior) results in exactly one state change, acknowledged both times with `200 OK` |
| **Payment Failure** | A `failed` webhook event leaves the analysis in a re-attemptable "pending payment" state, not a dead end |
| **Network Failure** | Client-side network failure mid-checkout does not create a duplicate `payments` row on client retry (governed by the 🔵 recommended `Idempotency-Key`, tested if implemented) |
| **Stripe Retry** | Stripe's own retry behavior for undelivered webhooks is simulated and confirmed to be handled identically to a first delivery |
| **Idempotency** | Unique constraints on `provider_checkout_session_id` / `provider_payment_intent_id` are exercised directly with a forced duplicate insert attempt, confirming the database itself — not just application logic — rejects it |

**Acceptance Criteria:** No test may treat "the frontend redirected back from Stripe" as proof of payment. Every test asserting unlock **must** originate the unlock from a webhook event, matching `ARCHITECTURE.md` §10's rule that a report is never unlocked on client-side redirect alone.

---

## 8. Security Testing

| Area | Test approach |
|---|---|
| **Authentication** | Every endpoint's documented auth requirement (`API_SPEC.md` §4/§7, per-endpoint) is verified; every endpoint outside the confirmed exception list (`GET /questionnaire`, `POST /auth/signup`, `POST /auth/signin`, the Stripe webhook) rejects a missing/invalid session with `401` — there are no guest-compatible endpoints in the confirmed scope |
| **Authorization** | For every ID-scoped resource (`questionnaire_responses`, `uploaded_images`, `facial_analyses`, `payments`, `report_files`), a test authenticates as User B and attempts to fetch a resource owned by User A — every such attempt must fail identically whether the resource exists or not, per `API_SPEC.md` §13 |
| **R2 Object Authorization** | A signed-in user cannot retrieve another user's R2-stored image or PDF by object key alone — every retrieval is brokered through an authorized backend endpoint that re-checks `user_id` ownership, per `ARCHITECTURE.md` §11 |
| **Input Validation** | Server-side validation is tested directly against the API (bypassing the frontend entirely) to confirm nothing relies on client-side validation alone, per `ARCHITECTURE.md` §9 |
| **SQL Injection** | Parameterized-query/ORM usage is confirmed via targeted injection-payload tests against every text/JSON input field; no raw string-concatenated SQL exists anywhere in the codebase (static review + targeted tests) |
| **XSS** | Any user-supplied or LLM-generated text ultimately rendered in the frontend (report content, error messages) is tested for proper escaping/sanitization before render |
| **CSRF** | The confirmed session-cookie authentication mechanism (`ARCHITECTURE.md` §4.2a) requires CSRF protection on state-changing requests (SameSite cookie attribute plus, if needed, a CSRF token on mutating endpoints) — tested explicitly, since the prior "assess once the mechanism is confirmed" placeholder is now resolved. |
| **CORS** | Only the confirmed frontend origin(s) are permitted; a request from an arbitrary origin is rejected |
| **Secrets** | No API key, Stripe secret, database credential, or session-signing secret appears in logs, error responses, or client-visible payloads — verified by grep-style test against captured logs/responses in CI |
| **File Upload Validation** | Type/size checks cannot be bypassed by a spoofed `Content-Type` header (server verifies actual file content, not just the declared MIME type) |
| **Rate Limiting** | `POST /analysis` and `POST /payments/checkout` reject excess requests once a threshold exists; documented as pending until §22 item is resolved |
| **Password Storage** | `users.password_hash` is confirmed to be a salted hash (bcrypt/argon2) — a test asserts no plaintext password ever appears in the database, logs, or API responses |

---

## 9. File Upload Testing

| Category | Cases |
|---|---|
| **Supported Formats** | JPEG, PNG (🔵 recommended defaults — exact allowlist is 🔴 unconfirmed by any source document, see §22 item 2; tests use the implemented default and flag it explicitly) |
| **Unsupported Formats** | Non-image files (e.g. `.pdf`, `.exe` renamed to `.jpg`), unsupported image formats (e.g. `.bmp`, `.tiff` if excluded) |
| **Large Files** | A file just above the implemented size limit is rejected with a clear, documented error code; a file just below is accepted |
| **Corrupted Images** | A truncated/corrupted image file is rejected at validation, not passed through to MediaPipe to fail unpredictably |
| **No Face** | A valid image with no detectable face is rejected with a specific, user-facing reason distinct from "corrupted file" |
| **Multiple Faces** | A valid image with more than one face is handled per the implemented rule (reject, or select primary face) — behavior is pinned by a test either way, so it cannot silently change |
| **Invalid Metadata** | An image with unusual/malformed EXIF data does not crash the validation or CV pipeline |
| **EXIF Removal** | Uploaded images have EXIF (including GPS) metadata stripped before persistence, per the security posture in `ARCHITECTURE.md` §9 — verified by inspecting the stored file directly |

---

## 10. Error Handling Testing

Directly mirrors the failure table in `ARCHITECTURE.md` §10 — every row in that table has at least one corresponding automated test:

| Failure scenario | Test verifies |
|---|---|
| Invalid image | Rejected at Upload Module boundary, never reaches CV |
| Corrupted image | Rejected at CV Module boundary with a re-upload prompt |
| CV failure (no face / landmark failure) | Fails fast, no retry-with-backoff attempted (per architecture, this stage is deterministic and fast) |
| LLM failure (timeout / malformed response) | Retried exactly once with backoff, then surfaces a clear failed state; payment is never reachable from a failed analysis |
| Payment failure | Report remains in a re-attemptable pending state; no partial unlock |
| Database failure | Dependent requests fail gracefully with a retryable error; no partial/inconsistent state is ever visible |
| Network failure (client ↔ backend) | Client-side retry with visible messaging during upload, polling, and checkout |
| Invalid questionnaire (incomplete branch) | Server-side block on progression to upload; resumable |
| PDF failure | On-screen report remains viewable; PDF is independently retryable without re-running CV/LLM |
| Stripe down | Checkout creation fails gracefully with a user-facing retry option, not an unhandled exception |
| LLM runtime down | Analysis fails clearly rather than hanging indefinitely; the “stuck processing” timeout behavior is tested once a threshold is confirmed (🔴 see `API_SPEC.md` §16 item 4) |
| Storage down | Upload and PDF-retrieval both fail with a clear, retryable error rather than a silent partial success |

---

## 11. Performance Testing

| Area | What is measured | Target approach |
|---|---|---|
| **API Response Times** | p50/p95 latency for every endpoint under normal load | Baseline established in staging; regressions flagged relative to baseline, since no formal SLA exists in source documents |
| **Database Performance** | Query latency for the two documented critical access patterns (`DATABASE.md` §9) | Confirm indexed queries stay sub-100ms at MVP-representative data volumes |
| **Large File Uploads** | Upload latency and memory behavior at the maximum accepted file size | No memory spike or timeout at the implemented size ceiling |
| **Concurrent Users** | Multiple simultaneous questionnaire/upload/analysis/checkout flows | MVP-scale concurrency test (🔵 exact target undefined by source docs — tested at a conservative default, e.g. tens of concurrent sessions, and flagged as a §22 open item for a confirmed target) |
| **AI Processing Time** | End-to-end CV+LLM latency per analysis | Tracked explicitly given `ARCHITECTURE.md`'s flagged risk that local LLM inference on Replit may be resource-constrained — this metric directly informs `TASK-13.3` |
| **Memory Usage** | Backend process memory during CV and LLM stages | No unbounded growth across repeated analysis runs |
| **CPU Usage** | Backend CPU during LLM inference specifically | Establishes whether Replit's standard tier is viable — feeds directly into the open technical risk in `ARCHITECTURE.md` §13 |
| **PDF Generation** | Time to render and store a PDF | No noticeable regression as report content size grows across the 11 feature areas |

---

## 12. Compatibility Testing

| Category | Coverage |
|---|---|
| **Desktop** | Latest two versions of Chrome, Firefox, Safari, Edge |
| **Mobile** | Latest iOS Safari, latest Android Chrome — photo upload is the highest-risk flow on mobile (camera access, file picker behavior) |
| **Browsers** | Cross-browser rendering of the questionnaire, upload checklist, report view, and PDF download trigger |
| **Responsive Design** | Every screen in the user journey (`PROJECT_OVERVIEW.md` §7) tested at common breakpoints (mobile, tablet, desktop) |

---

## 13. Accessibility Testing

| Category | Coverage |
|---|---|
| **Keyboard Navigation** | Full questionnaire, upload, checkout handoff, and dashboard are operable without a mouse |
| **ARIA** | Form controls, status/loading states, and error messages expose correct roles and labels |
| **Color Contrast** | Meets WCAG AA contrast minimums across the report view, teaser, and locked-state UI |
| **Screen Readers** | Questionnaire branching and analysis-status polling announce state changes correctly (not just visually) |
| **Focus Management** | Focus moves predictably between questionnaire steps and after async state changes (e.g. analysis completing while the user is on that screen) |

---

## 14. Manual QA Checklist

- [ ] Questionnaire loads and every branch of all 23 questions can be completed
- [ ] Upload accepts a valid photo and shows the guided validation checklist correctly
- [ ] Upload correctly rejects an invalid photo with a clear, specific reason
- [ ] Analysis reaches a completed state and a pre-payment preview is shown
- [ ] Checkout redirects to Stripe correctly and back again
- [ ] A real Stripe test-mode payment succeeds and the webhook fires
- [ ] Report unlocks only after the webhook is processed, never before
- [ ] Full report displays all 11 feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears)
- [ ] PDF downloads successfully and matches the on-screen report content
- [ ] Dashboard shows the new report immediately, correctly marked unlocked
- [ ] Returning to the dashboard later still shows and allows re-download of the report
- [ ] Abandoning checkout and retrying does not create a broken or duplicate state
- [ ] Attempting to view another (test) user's report fails cleanly
- [ ] All of the above repeated once on a mobile device end-to-end

---

## 15. User Acceptance Testing (UAT)

### 15.1 Business Validation

| Scenario | Acceptance criteria |
|---|---|
| Core loop validation | A real, non-technical user can complete questionnaire → payment → report without any developer assistance, per `PROJECT_OVERVIEW.md` §11 success criteria |
| Report depth | The delivered report covers all 11 confirmed feature areas at the depth negotiated with the client (`CLIENT_DISCUSSION_QA`) |
| Payment gating | Report content is confirmed, by direct observation, to be inaccessible before payment on a real (non-API) attempt |

### 15.2 Client Validation

- The client (or a designated reviewer) walks the full flow on the deployed Replit environment and signs off that the experience matches what was scoped in the July 6 agreement (23-question questionnaire, 11 feature areas, PDF download, Stripe-gated dashboard).
- 🔴 Because `PROJECT_OVERVIEW.md` §15/Open Question 8 notes that "OpenAI Vision" was discussed by name with the client while the implementation uses a self-hosted open-source LLM, UAT explicitly includes a client-facing conversation confirming the AI-layer substitution is acceptable — this is a business sign-off item, not a technical one, but it belongs in UAT because it affects whether the client accepts the delivered report quality.

### 15.3 Acceptance Criteria (UAT exit)

All items in §15.1 and §15.2 are checked off, with explicit client sign-off recorded, before the release is considered UAT-complete.

---

## 16. Test Environment

| Environment | Purpose | Notes |
|---|---|---|
| **Development** | Local development, fastest feedback loop | Test-mode Stripe keys; a lightweight/mocked LLM double is acceptable here to keep iteration fast |
| **QA** | Dedicated environment for the full automated + manual suite | Real (test-mode) Stripe, real MediaPipe/OpenCV, real (or representative) LLM runtime — no mocks in this tier |
| **Staging** | Replit-hosted, production-equivalent | Mirrors production configuration exactly; this is where performance and LLM-feasibility validation (`TASK-13.3`) happens before go-live |
| **Production** | Live Replit deployment | Smoke + production validation checklist only (§20) — no destructive testing |

**Configuration:** Database connection string, Stripe secret/webhook signing keys, and LLM runtime configuration are injected via environment variables/Replit secrets in every tier, never hardcoded — matching `ARCHITECTURE.md` §9.

**Environment Variables (test-relevant):** A dedicated Stripe **test-mode** key pair is used in every environment except production; production tests never touch live Stripe keys.

---

## 17. Test Data Strategy

| Data category | Strategy |
|---|---|
| **Users** | Synthetic, email-registered test accounts (at least two, to support cross-user ownership testing); no real end-user data is ever used in QA/staging |
| **Questionnaire Responses** | A fixture set covering every branch path through the 23-question set, so branch coverage is provable rather than incidental |
| **Images** | A versioned fixture library: valid single-face images (varied lighting/angle), no-face images, multi-face images, corrupted files, oversized files, and a range of MIME types — reused consistently across unit, integration, and E2E tests so results are comparable over time |
| **Payments** | Stripe test-mode card numbers (Stripe's own documented test cards) for success, decline, and specific failure-mode simulation |
| **Reports** | Snapshots of previously generated valid `analysis_content` payloads, used to test the Report/PDF Module in isolation without re-running the AI pipeline for every test |
| **Cleanup** | Test data created in QA/staging is truncated between full suite runs via a dedicated reset script/fixture teardown — no test may depend on residual state from a previous run |
| **Seed Data** | A minimal, versioned seed set (one questionnaire fixture, one image fixture, one completed analysis) is committed alongside the test suite so any engineer or AI coding assistant can run the full suite from a clean checkout without manual setup |

**No production biometric data is ever used in any non-production environment**, independent of whatever retention policy is eventually confirmed (`ARCHITECTURE.md` §15 item 2) — this is treated as a firm testing-data rule regardless of how that open question resolves.

---

## 18. Automation Strategy

| Layer | Tooling |
|---|---|
| **Backend** | pytest (unit + integration), pytest-cov (coverage reporting) |
| **Frontend** | Vitest or Jest + React Testing Library |
| **API** | pytest + httpx for in-repo contract tests; a Postman collection mirroring `API_SPEC.md` §8 for Newman-based CI cross-checks and manual exploratory use |
| **E2E** | Playwright (preferred for multi-browser support) or Cypress |
| **CI Integration** | Every pull request runs unit + integration + API contract tests; E2E runs on merge to main and before every release tag |
| **Coverage Reports** | Generated on every CI run; a coverage regression (drop below the thresholds in §17 below... see §19) fails the build |

```mermaid
flowchart LR
    PR[Pull Request] --> Lint[Lint + Static Checks]
    Lint --> Unit[Unit Tests]
    Unit --> Integ[Integration Tests]
    Integ --> API[API Contract Tests]
    API --> Cov{Coverage Threshold Met?}
    Cov -->|No| Fail[Build Fails]
    Cov -->|Yes| Merge[Merge to Main]
    Merge --> E2E[E2E Suite]
    E2E --> Stage[Deploy to Staging]
    Stage --> Smoke1[Smoke Tests]
    Smoke1 --> Manual[Manual QA + UAT]
    Manual --> Prod[Deploy to Production]
    Prod --> Smoke2[Production Smoke Tests]
```

---

## 19. Coverage Goals

| Scope | Target |
|---|---|
| Backend overall | ≥ 80% |
| Frontend overall | ≥ 80% |
| Payment module (checkout, webhook, unlock logic) | 100% |
| AI pipeline validation (schema validation + retry logic specifically) | 100% |
| All other critical-tier modules (§1.6) | High coverage, no numeric ceiling below 80% |

Coverage is measured per-module in CI, not only as a single repo-wide number, so a well-tested large module cannot mask an under-tested critical one.

---

## 20. Defect Management

| Severity | Definition | Example |
|---|---|---|
| **Critical** | Data integrity or payment-gating violation; security breach | Report unlocked without a succeeded payment; user can view another user's analysis |
| **High** | Core journey blocked | Upload always fails; analysis never completes |
| **Medium** | Feature degraded but workaround exists | PDF download slow but eventually succeeds |
| **Low** | Cosmetic / non-blocking | Minor UI misalignment |

| Priority | Response expectation |
|---|---|
| **P0** | Fixed before any further release activity; blocks deployment |
| **P1** | Fixed before the current release ships |
| **P2** | Scheduled for the next release |
| **P3** | Backlog, addressed opportunistically |

**Bug Lifecycle:** New → Triaged (severity + priority assigned) → In Progress → Fixed → Retest → Closed (or Reopened if retest fails).

**Regression Verification:** Every fixed defect gets a corresponding automated test added to the suite before closure, so the same defect cannot silently reappear — this is a closure requirement, not optional follow-up.

**Retesting:** Manual retest for UI/UX defects; automated retest (the new regression test itself) for functional/logic defects.

---

## 21. Release Readiness Checklist

- [ ] All automated tests passing (unit, integration, API, E2E)
- [ ] Coverage targets met per §19 (overall and per-module)
- [ ] Performance targets validated in staging, including AI processing time on the actual Replit-equivalent environment
- [ ] Security test pass complete (§8) with no open Critical/High findings
- [ ] Documentation updated (README, API docs, deployment notes) per `TASKS.md` Phase 14
- [ ] All open Critical/High-severity bugs resolved or explicitly accepted by the client with sign-off
- [ ] Deployment verified in staging with a full manual QA + UAT pass (§14, §15)
- [ ] All 🔴 open items in §22 either resolved or explicitly accepted as known limitations for this release, with client visibility

---

## 22. Testing Constraints Inherited from Open Questions

These are not answered here — they are restated from `ARCHITECTURE.md` §15, `DATABASE.md` §13, and `API_SPEC.md` §16 because they directly constrain what "fully tested" can mean until resolved. Each is tested defensively (against whatever default is implemented) and explicitly flagged as provisional.

| # | Open item | Testing impact |
|---|---|---|
| 1 | ~~Authentication mechanism unresolved~~ — **Resolved:** session-cookie, account-based authentication. Auth/authz tests are written against the confirmed mechanism (`ARCHITECTURE.md` §4.2a, `TASKS.md` Phase 5) and are no longer provisional. | N/A — resolved |
| 2 | Max upload size / accepted formats unconfirmed | File upload tests (§9) use the implemented default; the exact boundary values must be re-confirmed once a limit is formally set |
| 3 | Local LLM feasibility on Replit unvalidated | Performance testing (§11) treats this as the single highest-risk metric in the entire plan; `TASK-13.3` is a release gate, not a nice-to-have |
| 4 | ~~File storage backend unresolved~~ — **Resolved:** Cloudflare R2. Storage integration tests are written against the interface (`TASKS.md` TASK-3.4) and run against R2 directly, including the R2 object-authorization test in §8. | N/A — resolved |
| 5 | Analysis-stuck timeout threshold unconfirmed | "Stuck processing" test uses a placeholder threshold pending confirmation; flagged for update |
| 6 | Rate-limiting thresholds unconfirmed | Rate-limit tests confirm *that* limiting exists and blocks excess requests, not a specific numeric threshold, until one is set |
| 7 | Pagination defaults unconfirmed | `GET /reports` pagination tests assert internal consistency (stable shape, no duplicate/skipped items across pages) rather than a specific page size |
| 8 | Report/schema/prompt versioning policy unresolved | Versioning columns (`schema_version`, `prompt_version`) are tested for presence and correctness on write; no migration-of-old-reports test exists because no such policy exists yet |
| 9 | Image retention/consent policy unresolved | No deletion/TTL tests exist because no such behavior is implemented; test data hygiene (§17) is enforced independently of this open question |
| 10 | Password reset scope unconfirmed | No password-reset tests exist because no such endpoint is in Phase 1 scope (`API_SPEC.md` §16 item 11); revisit if the client confirms it |

---

## 23. Production Validation Checklist

Run immediately after every production deployment:

- [ ] Health check endpoint returns healthy
- [ ] Database connectivity confirmed from the deployed backend
- [ ] `GET /api/v1/questionnaire` and other core API endpoints reachable and returning `200`
- [ ] Frontend loads correctly at the production URL
- [ ] Stripe (test transaction, if a safe mechanism exists, or configuration check otherwise) confirmed reachable
- [ ] LLM runtime confirmed reachable and responding within an acceptable time bound
- [ ] File storage confirmed reachable (read + write check)
- [ ] Logs are being emitted and are readable
- [ ] Monitoring/alerting (if configured) is receiving signal
- [ ] Error rate is at baseline (no spike) in the minutes immediately following deployment

---

## 24. Risk Matrix

| Feature/Area | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|
| Payment unlock logic | Report unlocked without confirmed payment | Low (if tested per §7) | Critical (revenue + trust) | 100% coverage target; transactional-atomicity test as a release gate |
| Local LLM on Replit | Resource/latency infeasibility | Medium–High (explicitly flagged as unvalidated in `ARCHITECTURE.md` §13) | High (blocks the entire analysis pipeline) | Performance testing (§11) treated as a release gate via `TASK-13.3`; fallback plan (smaller/quantized model) tested if triggered |
| Cross-user ownership | An ownership check is missed on a new endpoint, exposing one user's data to another | Low (if TASK-5.7's cross-cutting enforcement test is maintained) | Critical (data exposure across users, directly named in the confirmed requirement) | Dedicated cross-user authorization suite (§8) exercised against every ID-scoped resource, plus TASK-12.6a's E2E ownership scenario as a release gate |
| R2 object authorization | A predictable/guessable object key allows retrieval of another user's file without going through the application's authorization check | Low–Medium | High (biometric/personal data exposure) | R2 object-authorization test (§8) confirms key-alone access is never sufficient |
| Webhook idempotency | Duplicate Stripe events cause double-processing or missed unlock | Low (if tested per §7) | High | Dedicated duplicate-delivery test as a required regression case |
| AI output quality | LLM narrative diverges from client's quality bar (Qoves reference) | Medium (explicitly flagged as unvalidated in `PROJECT_OVERVIEW.md` §13) | Medium (business/expectation risk, not a defect in the technical sense) | UAT client validation (§15.2); schema validation (§5) prevents *structural* failure, but content quality remains a manual judgment call |
| File upload edge cases | Malicious or malformed file crashes the CV pipeline | Low–Medium | Medium | Dedicated file upload test matrix (§9); server-side content validation, not MIME-header trust |
| PDF generation | Rendering failure blocks report delivery | Low | Medium | Independent retry tested explicitly (§10); on-screen report unaffected by PDF failure |

---

## 25. Exit Criteria

Testing for this phase is considered complete when **all** of the following hold:

- [ ] No Critical-severity open defects
- [ ] No High-severity open defects (or explicit, documented client acceptance of any exception)
- [ ] Coverage targets met per §19
- [ ] Performance targets validated on the actual Replit deployment target, including the AI-latency risk in §24
- [ ] Security validation complete (§8) with no open Critical/High findings
- [ ] UAT approved with recorded client sign-off (§15)
- [ ] Documentation updated (§21)
- [ ] Deployment verified via the production validation checklist (§23)
- [ ] Every open item in §22 is either resolved or explicitly and visibly accepted as a known limitation for this release

---

## 26. AI-Assisted Testing Guidelines

For Claude Code, Cursor, GitHub Copilot, and any other AI coding assistant contributing to this test suite:

- **Generate one test suite at a time**, scoped to a single module from `TASKS.md`'s phase breakdown — do not generate cross-module test files in one pass, since this makes review and traceability harder.
- **Review every generated test before merging it.** A generated test that passes trivially (e.g., asserting a mock returns what the mock was told to return) provides no real coverage and must be rewritten.
- **Never skip edge cases** listed explicitly in this document (§9, §10, §24) — if a generated suite omits one, treat that as an incomplete deliverable, not an acceptable simplification.
- **Never mock critical business rules unnecessarily.** The payment-unlock transaction, webhook signature verification, and LLM schema validation must be exercised against real logic in at least the integration-level tests — mocking these away at every level defeats the purpose of §1.6's risk-based allocation.
- **Always test failure scenarios**, not only the happy path — every module section in §4 lists explicit Edge/Failure cases; a generated suite missing them is not "done."
- **Do not invent behavior for any 🔴 open item in §22.** If a test needs a concrete value that is genuinely unresolved (e.g., a max upload size), use a clearly-labeled placeholder constant and reference the relevant §22 row in a comment, rather than silently assuming a number.
- **Match this document's terminology exactly** (`is_unlocked`, `analysis_content`, `validation_status`, endpoint paths) — it is the same vocabulary used in `DATABASE.md` and `API_SPEC.md`, and drifting from it makes tests harder to trace back to the spec.

---

## 27. Mermaid Diagrams Index

For quick reference, this document includes:

- **Testing Pyramid** — §3
- **AI Pipeline Test Flow** — §5
- **Payment Webhook/Idempotency Test Flow** — §7
- **CI / Test Workflow** — §18

---

*This document should be revisited whenever any Open Question in §22 is resolved, whenever `API_SPEC.md`/`DATABASE.md`/`ARCHITECTURE.md` change, and again before Phase 2 (admin panel, chat assistant, image generation, PayPal, email, analytics) testing begins — consistent with the review cadence already established across the source documents.*
