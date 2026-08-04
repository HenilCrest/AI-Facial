# API Specification — AI Facial Analysis Platform

**Status:** Draft for implementation — Phase 1 (MVP) scope only
**Depends on:** `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`, `DATABASE.md`
**Legend:** ✅ Confirmed by source documents · 🔵 Design recommendation (not client-specified, follows confirmed tech direction) · 🔴 Open question / unresolved

This document does not redefine business requirements, redesign the system architecture, or redesign the database schema. Those are treated as fixed, approved inputs. Every endpoint, field, and status code below is traceable back to a specific statement in one of the four source documents; where the source material is silent, this is called out explicitly rather than resolved by invention.

---

## 1. Purpose

`PROJECT_OVERVIEW.md` defines **what** is being built and **why**. `ARCHITECTURE.md` defines **how the system is structured internally** — modules, data flow, component responsibilities. `DATABASE.md` defines **how the underlying data is modeled** — tables, columns, relationships, constraints.

None of those three documents specify the actual **wire contract** between the Next.js frontend, the FastAPI backend, and (indirectly, via the backend) Stripe and the AI pipeline. That is the gap this document closes.

`API_SPEC.md` defines:

- The exact HTTP endpoints that exist in the MVP.
- The request and response shape for each endpoint (headers, body, query/path parameters).
- The validation rules enforced at the API boundary.
- The standard success/error response envelope and status codes used across the API.
- How the API surfaces the architectural decisions already made — e.g., how the deterministic CV stage and generative AI stage are represented as a single polled resource, how payment-gated report unlock is exposed to the client, and how Stripe webhook idempotency is handled at the HTTP layer.

This document is the direct input for FastAPI routers, Pydantic request/response models, validation schemas, the service layer, and the corresponding Next.js API client — but it contains no implementation code, no FastAPI code, and no SQLAlemy/SQL. It describes *contract*, not *implementation*.

---

## 2. API Design Goals

| Goal | How it's applied here |
|---|---|
| **Simplicity** | One resource per architectural module (questionnaire, image, analysis, payment, report); no endpoint exists that isn't traceable to a confirmed feature. |
| **Consistency** | Every endpoint uses the same success/error envelope, the same pagination shape, and the same naming conventions (plural nouns, snake_case JSON fields). |
| **Security** | Every user-owned resource is scoped by an authenticated identity; ownership is re-verified server-side on every read, matching `ARCHITECTURE.md` §9. |
| **Predictability** | Resource lifecycles map 1:1 onto the database `status` enums already defined in `DATABASE.md` — the API never invents a state the schema doesn't already represent. |
| **Maintainability** | Endpoint boundaries mirror module boundaries (`ARCHITECTURE.md` §4), so a future change to one module (e.g., swapping the AI layer) doesn't ripple across unrelated endpoints. |
| **Scalability** | Long-running work (CV + LLM analysis, PDF generation) is modeled as asynchronous create-then-poll, not a single blocking request, so the API is compatible with the background-processing/queue evolution already anticipated in `ARCHITECTURE.md` §12. |
| **Versioning** | All endpoints are namespaced under `/api/v1`, isolating the Phase 1 contract from any breaking change Phase 2 might require. |
| **Clear contracts** | Every endpoint below documents its validation rules and business rules explicitly, so frontend, backend, QA, and AI coding assistants share one unambiguous reference. |

---

## 3. High-Level API Flow

The following sequence diagram traces one full MVP journey — from questionnaire submission through to a downloaded PDF — using only the components confirmed in `ARCHITECTURE.md` §3.

```mermaid
sequenceDiagram
    actor User
    participant FE as Next.js Frontend
    participant BE as FastAPI Backend
    participant DB as PostgreSQL
    participant CV as MediaPipe + OpenCV
    participant LLM as Open-source LLM
    participant Stripe as Stripe

    User->>FE: Complete questionnaire
    FE->>BE: POST /api/v1/questionnaire/responses
    BE->>DB: Persist questionnaire_responses
    BE-->>FE: 201 Created (questionnaire_response_id)

    User->>FE: Upload photo
    FE->>BE: POST /api/v1/images/upload (multipart)
    BE->>DB: Persist uploaded_images (validation_status)
    BE-->>FE: 201 Created (uploaded_image_id)

    FE->>BE: POST /api/v1/analysis (questionnaire_response_id, uploaded_image_id)
    BE->>DB: Create facial_analyses (status: pending)
    BE-->>FE: 202 Accepted (analysis_id, status: pending)
    BE->>CV: Landmark detection + measurements
    CV-->>BE: Facial measurements
    BE->>LLM: Prompt (measurements + questionnaire context)
    LLM-->>BE: Structured analysis content
    BE->>DB: Update facial_analyses (status: completed)

    FE->>BE: GET /api/v1/analysis/{id} (poll)
    BE-->>FE: 200 OK (status: completed, preview)

    FE->>BE: POST /api/v1/payments/checkout (analysis_id)
    BE->>Stripe: Create Checkout Session
    Stripe-->>BE: session_url
    BE->>DB: Persist payments (status: pending)
    BE-->>FE: 200 OK (checkout_url)
    User->>Stripe: Complete payment on Stripe-hosted page
    Stripe->>BE: POST /api/v1/payments/webhook (payment succeeded)
    BE->>DB: Update payments.status=succeeded + facial_analyses.is_unlocked=true (single transaction)

    FE->>BE: GET /api/v1/reports/{id}
    BE->>DB: Fetch facial_analyses (ownership + unlock check)
    BE-->>FE: 200 OK (full analysis_content)

    FE->>BE: GET /api/v1/reports/{id}/download
    BE->>DB: Fetch/generate report_files
    BE-->>FE: 200 OK (PDF binary / signed URL)
```

Notes on this flow, all traceable to `ARCHITECTURE.md`:

- The CV stage and the LLM stage are **not** separately exposed as endpoints — they are internal pipeline steps behind the single `POST /api/v1/analysis` → `GET /api/v1/analysis/{id}` create-then-poll pair, per `ARCHITECTURE.md` §5 ("D → G is entirely deterministic... H (the LLM call) is the only generative, non-deterministic stage... should be isolated so its latency or failure does not affect the earlier deterministic stages"). The API hides this internal separation behind one polled resource; the *status* field is what changes, not the endpoint.
- The report's content and the report's PDF file are two different resources (`GET /api/v1/reports/{id}` vs. `GET /api/v1/reports/{id}/download`), mirroring the deliberate separation of `facial_analyses` and `report_files` in `DATABASE.md` §5.4/§5.6.
- The webhook is the **only** path that can flip `is_unlocked` to `true` — no endpoint accepts a client-asserted "payment succeeded" claim, per `ARCHITECTURE.md` §10.

---

## 4. Authentication

✅ **Confirmed.** `ARCHITECTURE.md` §4.2a/§9 and `DATABASE.md` §5.1/§13 (formerly Open Question 1) confirm account-based, session-cookie authentication. This section replaces the prior "mechanism-agnostic" placeholder with the confirmed contract.

**What is confirmed:**

- A user must sign up or sign in before calling any endpoint other than `GET /api/v1/questionnaire` (static content) and the authentication endpoints themselves (§7.0). There is no guest/anonymous identity anywhere in this API.
- `users.email` is required and unique (`DATABASE.md` §5.1) — every authenticated identity corresponds to a real account with a hashed password, not an anonymous session.
- Every endpoint that reads or writes a resource owned by a specific user rejects requests where the authenticated identity does not match the resource's `user_id`, per `ARCHITECTURE.md` §9 ("no access via a guessed or shared identifier"). No endpoint accepts or trusts a client-supplied `user_id` for ownership — the backend always resolves the current user from the session.

**Request shape:**

Every authenticated request carries the session identity via an HttpOnly, Secure session cookie set by `POST /api/v1/auth/signin` or `POST /api/v1/auth/signup` on success:

```
Cookie: session=<opaque session token>
```

No `Authorization: Bearer` header scheme is used in Phase 1 — the frontend and backend are same-origin (Next.js + FastAPI on Replit), so a cookie avoids exposing the token to JavaScript (XSS-resistant) and avoids client-side token management entirely.

**Endpoints requiring authentication:** All endpoints in §7 except:

- `GET /api/v1/questionnaire` (static configuration content, per §8.1)
- `POST /api/v1/auth/signup`
- `POST /api/v1/auth/signin`
- `POST /api/v1/payments/webhook` (authenticated instead via `Stripe-Signature`, per §12)

Every other endpoint — including `POST /api/v1/questionnaire/responses`, `POST /api/v1/images/upload`, `POST /api/v1/analysis`, and `POST /api/v1/payments/checkout` — now requires an authenticated session. This supersedes the prior "guest-compatible" designation on those four endpoints.

---

## 5. Standard Request Format

### Headers

| Header | Required | Notes |
|---|---|---|
| `Cookie: session=...` | Yes, on all endpoints requiring authentication (see §4) | HttpOnly, Secure session cookie set by `POST /api/v1/auth/signin` or `POST /api/v1/auth/signup`; sent automatically by the browser on same-origin requests |
| `Content-Type` | Yes | `application/json` for JSON bodies; `multipart/form-data` for image upload |
| `Stripe-Signature` | Yes, on the webhook endpoint only | Used to verify the payload originated from Stripe — see §12 |
| `Idempotency-Key` | 🔵 Recommended | Not confirmed by source docs; recommended on `POST /api/v1/payments/checkout` and `POST /api/v1/analysis` to safely handle client-side retry on network failure |

### Content Types

- **JSON bodies** — used by every endpoint except image upload. Body must be valid JSON; unknown fields are ignored, not rejected, to keep the contract forward-compatible.
- **Multipart uploads** — used only by `POST /api/v1/images/upload`. The image file is sent as a single `file` field; no other multipart fields are required.

### Path & Query Parameters

- Path parameters identify a specific resource (`{id}`) and are always a UUID, matching the primary key type used throughout `DATABASE.md`.
- Query parameters are used only for list filtering/pagination (see `GET /api/v1/reports`) — no endpoint uses query parameters to pass data that mutates state.

---

## 6. Standard Response Format

Every endpoint in this API returns the same envelope, regardless of module.

**Success:**

```json
{
  "success": true,
  "message": "Analysis created successfully.",
  "data": {}
}
```

**Error:**

```json
{
  "success": false,
  "message": "The uploaded file exceeds the maximum allowed size.",
  "errors": [
    {
      "field": "file",
      "code": "FILE_TOO_LARGE"
    }
  ]
}
```

- `data` is always an object (or `null` for endpoints with no payload, e.g., an accepted webhook). It is never a bare array — list endpoints wrap their array under a named key (see `GET /api/v1/reports`).
- `errors` is always an array, even when there is exactly one error, so client-side error handling doesn't need to branch on cardinality.
- `message` is a human-readable summary suitable for direct display; `errors[].code` is a stable machine-readable code for programmatic handling.

---

## 7. API Endpoints

### Authentication

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/signup` | Create a new account (email + password) |
| `POST` | `/api/v1/auth/signin` | Sign in with email + password, issuing the session cookie |
| `POST` | `/api/v1/auth/signout` | Clear the session cookie |
| `GET` | `/api/v1/auth/me` | Resolve the current authenticated user (used by the frontend to bootstrap session state) |

### Questionnaire

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/questionnaire` | Fetch the current questionnaire structure (questions + branching rules) |
| `POST` | `/api/v1/questionnaire/responses` | Submit questionnaire answers |
| `GET` | `/api/v1/questionnaire/responses/{id}` | Retrieve a previously submitted (or in-progress) response set |

### Images

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/images/upload` | Upload and validate a facial photo |
| `GET` | `/api/v1/images/{id}` | Check upload validation status |

### Analysis

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/analysis` | Start the CV + AI analysis pipeline for a questionnaire response + image pair |
| `GET` | `/api/v1/analysis/{id}` | Poll pipeline status and retrieve a pre-payment preview |

### Payments

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/payments/checkout` | Create a Stripe Checkout Session for a completed analysis |
| `POST` | `/api/v1/payments/webhook` | Receive and process Stripe payment events |
| `GET` | `/api/v1/payments/{id}` | Poll payment status after checkout redirect |

### Reports

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/reports` | List the authenticated user's reports (dashboard) |
| `GET` | `/api/v1/reports/{id}` | Retrieve full report content (unlocked) or locked state |
| `GET` | `/api/v1/reports/{id}/download` | Download the generated PDF for a report |

No endpoint exists for the computer vision or LLM stages individually — per `ARCHITECTURE.md` §5, these are internal pipeline steps behind the `analysis` resource, not independently addressable APIs. No admin, chat, image-generation, PayPal, or email endpoints are included, per the confirmed Phase 1 exclusions in `PROJECT_OVERVIEW.md` §10. The four Authentication endpoints above are the only addition introduced by the confirmed authentication requirement — no other new endpoint, table, or module boundary is introduced.

---

## 8. Endpoint Details

### 8.0.1 `POST /api/v1/auth/signup`

**Purpose:** Creates a new account. Confirmed requirement: the entire analysis workflow requires a real account, not a guest session.

**Authentication Required:** No.

**Request Headers:** `Content-Type: application/json`.

**Request Body:**

```json
{
  "email": "user@example.com",
  "password": "a-sufficiently-strong-password"
}
```

**Validation Rules:**
- `email` — required, valid email format, must not already exist (unique per `DATABASE.md` §5.1).
- `password` — required; minimum length/complexity enforced server-side (specific policy is an implementation detail, not fixed by this contract).

**Success Response — `201 Created`:** Sets the session cookie (see §4) and returns the created user.

```json
{
  "success": true,
  "message": "Account created.",
  "data": { "id": "3f1a...-user", "email": "user@example.com", "created_at": "2026-08-03T10:00:00Z" }
}
```

**Error Responses:** `409 Conflict` (email already registered), `422 Unprocessable Entity` (invalid email/weak password).

**HTTP Status Codes:** `201`, `409`, `422`, `500`.

**Business Rules:** On success, the user is immediately authenticated (session cookie set) — no separate sign-in step is required after sign-up.

---

### 8.0.2 `POST /api/v1/auth/signin`

**Purpose:** Authenticates an existing account and issues the session cookie.

**Authentication Required:** No.

**Request Body:**

```json
{ "email": "user@example.com", "password": "a-sufficiently-strong-password" }
```

**Success Response — `200 OK`:** Sets the session cookie; returns the authenticated user, matching the shape of §8.0.1.

**Error Responses:** `401 Unauthorized` (invalid email/password — the response never distinguishes "no such email" from "wrong password," to avoid account enumeration).

**HTTP Status Codes:** `200`, `401`, `422`, `500`.

---

### 8.0.3 `POST /api/v1/auth/signout`

**Purpose:** Clears the session cookie.

**Authentication Required:** Yes.

**Success Response — `200 OK`:** `{ "success": true, "message": "Signed out.", "data": null }`. Session cookie is cleared via response header.

**HTTP Status Codes:** `200`, `401`.

---

### 8.0.4 `GET /api/v1/auth/me`

**Purpose:** Resolves the current authenticated user from the session cookie — used by the frontend on load to bootstrap session state and decide whether to show authenticated or public UI.

**Authentication Required:** Yes.

**Success Response — `200 OK`:** Same user shape as §8.0.1.

**Error Responses:** `401 Unauthorized` — no valid session; the frontend treats this as "signed out," not an application error.

**HTTP Status Codes:** `200`, `401`.

---

### 8.1 `GET /api/v1/questionnaire`

**Purpose:** Returns the current questionnaire definition (questions, options, branching rules) for the frontend to render. This is served from application configuration, not a database table, per `DATABASE.md` §5.2 Notes ("the structure/branching logic of the questionnaire itself... is treated as application-level configuration, not a database-driven entity").

**Authentication Required:** No — static, non-user-specific content, per §4.

**Request Headers:** `Content-Type` not applicable (no body).

**Request Body:** None.

**Path Parameters:** None.

**Query Parameters:** None.

**Validation Rules:** None (read-only, no input).

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "version": "1.0",
    "questions": [
      {
        "id": "q_skin_concerns",
        "type": "single_select",
        "text": "What is your primary concern?",
        "options": ["Skin texture", "Facial symmetry", "Aging", "Other"],
        "next": {
          "Aging": "q_aging_timeline",
          "default": "q_lifestyle"
        }
      }
    ]
  }
}
```

**Error Responses:** `500` (config load failure).

**HTTP Status Codes:** `200`, `500`.

**Business Rules:** The exact number and content of questions is not specified in the API contract layer — the negotiated scope references a 23-question branching set, but the question text/order is application-configuration content, not something this endpoint's contract fixes.

---

### 8.2 `POST /api/v1/questionnaire/responses`

**Purpose:** Persists a user's questionnaire answers, which become the personalization context for the AI analysis stage (`ARCHITECTURE.md` §4.3).

**Authentication Required:** Yes — account-based session required, per §4.

**Request Headers:** `Content-Type: application/json`.

**Request Body:**

```json
{
  "responses": {
    "q_skin_concerns": "Aging",
    "q_aging_timeline": "10+ years",
    "q_lifestyle": ["Smoker", "High sun exposure"]
  },
  "completed": true
}
```

**Path Parameters:** None.

**Query Parameters:** None.

**Validation Rules:**

- `responses` — required; must be a non-empty JSON object, matching the check constraint on `questionnaire_responses.responses` (`DATABASE.md` §5.2).
- `completed` — optional boolean; when `true`, the server sets `completed_at`. Supports the "resume an in-progress questionnaire" behavior noted in `ARCHITECTURE.md` §10.
- Required-branch completeness (i.e., that every branch the user's answers led into has been answered) is enforced server-side, per `ARCHITECTURE.md` §10 ("Server-side validation blocks progression to upload").

**Success Response — `201 Created`:**

```json
{
  "success": true,
  "message": "Questionnaire response saved.",
  "data": {
    "id": "9c3e1a2e-...-questionnaire",
    "completed_at": "2026-07-27T10:15:00Z",
    "created_at": "2026-07-27T10:14:40Z"
  }
}
```

**Error Responses:**

- `422 Unprocessable Entity` — missing required branch answers, or `responses` is empty/malformed.
- `401 Unauthorized` — no valid identity.

**HTTP Status Codes:** `201`, `401`, `422`, `500`.

**Business Rules:** A user may submit more than one response set over time (e.g., after a failed analysis attempt), per the one-to-many `users → questionnaire_responses` relationship in `DATABASE.md` §6 — this endpoint does not overwrite a prior response set, it always creates a new one.

---

### 8.3 `GET /api/v1/questionnaire/responses/{id}`

**Purpose:** Retrieves a previously saved response set, to support resuming an in-progress questionnaire.

**Authentication Required:** Yes.

**Path Parameters:** `id` (UUID, required) — the `questionnaire_responses.id`.

**Query Parameters:** None.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "9c3e1a2e-...-questionnaire",
    "responses": { "q_skin_concerns": "Aging" },
    "completed_at": null,
    "created_at": "2026-07-27T10:14:40Z"
  }
}
```

**Error Responses:** `403` (not the owner), `404` (no such response set).

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

**Business Rules:** Ownership is checked against the authenticated identity before returning any data — this endpoint never returns another user's answers, per `ARCHITECTURE.md` §9.

---

### 8.4 `POST /api/v1/images/upload`

**Purpose:** Accepts the user's facial photo, applies validation, and stores a reference for downstream CV processing (`ARCHITECTURE.md` §4.4).

**Authentication Required:** Yes — account-based session required, per §4.

**Request Headers:** `Content-Type: multipart/form-data`.

**Request Body (multipart fields):**

| Field | Type | Required |
|---|---|---|
| `file` | binary (image) | Yes |

**Path Parameters:** None. **Query Parameters:** None.

**Validation Rules:**

- File must be present and non-empty — matches the `file_size_bytes > 0` check constraint (`DATABASE.md` §5.3).
- File must pass a server-side "basic content sanity check" (e.g., a face-detectable image), per `REQUIREMENT_ENGINEERING.md` §3 — specific detection logic is internal to the Upload/CV modules, not part of this contract.
- Accepted MIME types and maximum file size: 🔴 not specified by any source document — see §16.

**Success Response — `201 Created`:**

```json
{
  "success": true,
  "message": "Image uploaded.",
  "data": {
    "id": "5b1e9f0a-...-image",
    "validation_status": "pending",
    "mime_type": "image/jpeg",
    "file_size_bytes": 2_431_200,
    "created_at": "2026-07-27T10:16:00Z"
  }
}
```

Once validation completes (synchronously or as a fast background step, per `ARCHITECTURE.md` §5), `validation_status` transitions to `valid` or `rejected`; the client polls `GET /api/v1/images/{id}` to observe this.

**Error Responses:**

- `413 Payload Too Large` — file exceeds the (to-be-confirmed) size limit.
- `415 Unsupported Media Type` — file is not an accepted image format.
- `422 Unprocessable Entity` — file is unreadable or fails the content sanity check outright at upload time.

**HTTP Status Codes:** `201`, `401`, `413`, `415`, `422`, `500`.

**Business Rules:** Rejected images are still persisted (with `validation_status = 'rejected'` and `rejection_reason` populated), not silently discarded, per `DATABASE.md` §5.3 — this lets the frontend show a specific reason and lets the user re-upload without losing the audit trail of the failed attempt.

---

### 8.5 `GET /api/v1/images/{id}`

**Purpose:** Checks the validation outcome of a previously uploaded image.

**Authentication Required:** Yes.

**Path Parameters:** `id` (UUID, required) — the `uploaded_images.id`.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "5b1e9f0a-...-image",
    "validation_status": "rejected",
    "rejection_reason": "No face detected in the uploaded image."
  }
}
```

**Error Responses:** `403`, `404`.

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

**Business Rules:** Ownership-scoped, same as §8.3.

---

### 8.6 `POST /api/v1/analysis`

**Purpose:** Starts the CV + AI pipeline for a specific questionnaire response and uploaded image, producing a `facial_analyses` record (`ARCHITECTURE.md` §4.5, §4.6).

**Authentication Required:** Yes — account-based session required, per §4.

**Request Headers:** `Content-Type: application/json`.

**Request Body:**

```json
{
  "questionnaire_response_id": "9c3e1a2e-...-questionnaire",
  "uploaded_image_id": "5b1e9f0a-...-image"
}
```

**Validation Rules:**

- Both IDs are required and must reference records owned by the authenticated identity.
- `questionnaire_response_id` must reference a response with `completed_at` set (an incomplete questionnaire cannot start analysis), per the user journey's ordering in `PROJECT_OVERVIEW.md` §7.
- `uploaded_image_id` must reference an image with `validation_status = 'valid'` — an image still `pending` or already `rejected` cannot start analysis.

**Success Response — `202 Accepted`:**

```json
{
  "success": true,
  "message": "Analysis started.",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "status": "pending",
    "created_at": "2026-07-27T10:17:00Z"
  }
}
```

`202 Accepted` (rather than `201 Created`) is used deliberately: the resource is created immediately, but the meaningful content (`measurements`, `analysis_content`) is not yet available — the client must poll `GET /api/v1/analysis/{id}` for completion, consistent with the asynchronous, non-deterministic LLM stage described in `ARCHITECTURE.md` §6.

**Error Responses:**

- `404 Not Found` — either referenced ID doesn't exist or doesn't belong to the caller.
- `409 Conflict` — questionnaire incomplete, or image not validated.
- `429 Too Many Requests` — analysis/LLM-invocation rate limit exceeded (`ARCHITECTURE.md` §9: "Rate limiting... applied to the LLM invocation path").

**HTTP Status Codes:** `202`, `401`, `404`, `409`, `422`, `429`, `500`.

**Business Rules:**

- Calling this endpoint again with the same `questionnaire_response_id`/`uploaded_image_id` pair creates a **new** `facial_analyses` row rather than erroring, per `DATABASE.md` §5.4 Notes, which deliberately allows retries against the same inputs. Whether the product intends this as a user-facing "regenerate" action is unconfirmed — see §16.
- Once a `facial_analyses` row reaches `status = 'completed'`, it is treated as locked/read-only — no endpoint mutates `measurements` or `analysis_content` after creation, per `ARCHITECTURE.md` §5 ("the structured analysis is persisted in a locked state so checkout retries never re-trigger computer vision or LLM processing").

---

### 8.7 `GET /api/v1/analysis/{id}`

**Purpose:** Polls pipeline status and returns a pre-payment preview once complete.

**Authentication Required:** Yes.

**Path Parameters:** `id` (UUID, required) — the `facial_analyses.id`.

**Success Response — `200 OK` (in progress):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "status": "processing"
  }
}
```

**Success Response — `200 OK` (completed):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "status": "completed",
    "is_unlocked": false,
    "preview": {
      "overall_summary": "Your analysis is ready. Unlock your full report to see detailed results across all 11 feature areas."
    }
  }
}
```

**Success Response — `200 OK` (failed):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "status": "failed",
    "failure_reason": "Analysis could not be completed. Please try again."
  }
}
```

**Error Responses:** `403`, `404`.

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

**Business Rules:**

- Full `measurements` and `analysis_content` are **never** returned by this endpoint, even after completion — only a `preview` object. Full content is only available via `GET /api/v1/reports/{id}` once `is_unlocked = true`, enforcing the payment gate described in `ARCHITECTURE.md` §4.7 at the API boundary, not just at the database boundary.
- The exact shape/fields of `preview` are 🔴 not specified by any source document (only that "a preview/teaser may be shown beforehand," per `PROJECT_OVERVIEW.md` §7) — see §16.
- On `status = 'failed'`, `ARCHITECTURE.md` §10's retry-once-with-backoff behavior has already been exhausted internally before the client observes `failed`; the client's only recourse is to call `POST /api/v1/analysis` again.

---

### 8.8 `POST /api/v1/payments/checkout`

**Purpose:** Creates a Stripe Checkout Session to gate access to a completed analysis (`ARCHITECTURE.md` §4.7).

**Authentication Required:** Yes — account-based session required, per §4.

**Request Body:**

```json
{
  "facial_analysis_id": "1a2b3c4d-...-analysis"
}
```

**Validation Rules:**

- `facial_analysis_id` is required, must belong to the caller, and must have `status = 'completed'` — checkout cannot be initiated against an in-progress or failed analysis, per `ARCHITECTURE.md` §10 ("do not proceed to payment until a valid structured analysis exists").
- If a `succeeded` payment already exists for this analysis, the request is rejected — matches the "at most one succeeded payment per `facial_analysis_id`" partial-unique rule in `DATABASE.md` §5.5.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "payment_id": "7f8e9d0c-...-payment",
    "checkout_url": "https://checkout.stripe.com/c/pay/cs_test_...",
    "status": "pending"
  }
}
```

**Error Responses:**

- `409 Conflict` — analysis not yet completed, or already paid/unlocked.
- `429 Too Many Requests` — checkout-session-creation rate limit exceeded (`ARCHITECTURE.md` §9).

**HTTP Status Codes:** `200`, `401`, `403`, `404`, `409`, `429`, `500`.

**Business Rules:** A new `payments` row is created in `pending` status on every call to this endpoint (even if an earlier `pending`/`failed` attempt already exists for the same analysis) — abandoned checkouts remain re-attemptable rather than blocking future attempts, per `ARCHITECTURE.md` §10 and `DATABASE.md` §5.5 Notes.

---

### 8.9 `POST /api/v1/payments/webhook`

**Purpose:** Receives asynchronous payment events from Stripe and is the **sole** trigger for unlocking a report.

**Authentication Required:** No user identity — authenticated instead via Stripe signature verification.

**Request Headers:** `Stripe-Signature` (required) — used to verify the payload originated from Stripe and was not tampered with, per `ARCHITECTURE.md` §9.

**Request Body:** Raw Stripe event payload (shape defined by Stripe, not this system) — not reproduced here as it is third-party-owned content, not part of this platform's contract.

**Validation Rules:**

- Signature must verify against the configured webhook signing secret; unverifiable payloads are rejected outright.
- The event's checkout session ID must match an existing `payments.provider_checkout_session_id`; unmatched events are logged and acknowledged (not retried by Stripe) rather than erroring loudly, since Stripe will resend on non-2xx.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "Webhook processed.",
  "data": null
}
```

**Error Responses:**

- `400 Bad Request` — malformed payload.
- `401 Unauthorized` — signature verification failed.

**HTTP Status Codes:** `200`, `400`, `401`.

**Business Rules — idempotency (critical):**

- This endpoint must be safe to call multiple times with the same event (Stripe explicitly may deliver a given event more than once). Idempotency is enforced via the unique constraints on `payments.provider_checkout_session_id` / `provider_payment_intent_id` (`DATABASE.md` §5.5) — a duplicate event that has already been applied returns `200 OK` without reapplying the state change.
- On a genuine `checkout.session.completed` / payment-succeeded event: `payments.status` is set to `succeeded`, `webhook_confirmed_at` is set, and `facial_analyses.is_unlocked` is set to `true` **in a single transaction** — this pairing must never be split across two commits, per `ARCHITECTURE.md` §10 and `DATABASE.md` §8, to prevent a report ever appearing unlocked without a corresponding confirmed payment.
- No endpoint other than this webhook is permitted to set `is_unlocked = true`.

---

### 8.10 `GET /api/v1/payments/{id}`

**Purpose:** Lets the frontend poll payment status after the user is redirected back from Stripe's hosted checkout page, before the webhook has necessarily arrived.

**Authentication Required:** Yes.

**Path Parameters:** `id` (UUID, required) — the `payments.id`.

**Success Response — `200 OK`:**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "7f8e9d0c-...-payment",
    "status": "pending",
    "facial_analysis_id": "1a2b3c4d-...-analysis"
  }
}
```

**Error Responses:** `403`, `404`.

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

**Business Rules:** This endpoint reflects the current database state only — it never queries Stripe directly on the client's behalf and never itself flips `is_unlocked`. It exists purely so the frontend can show a "confirming your payment..." state while waiting for the webhook in §8.9 to land.

---

### 8.11 `GET /api/v1/reports`

**Purpose:** Lists the authenticated user's reports for the dashboard (`ARCHITECTURE.md` §4.9).

**Authentication Required:** Yes.

**Query Parameters:**

| Parameter | Type | Required | Notes |
|---|---|---|---|
| `page` | integer | No | Default `1` |
| `page_size` | integer | No | Default `20`; 🔵 exact default/max not specified by source docs |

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
        "created_at": "2026-07-27T10:17:00Z"
      },
      {
        "id": "2b3c4d5e-...-analysis",
        "status": "completed",
        "is_unlocked": false,
        "created_at": "2026-07-20T09:00:00Z"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 2
  }
}
```

**Error Responses:** `401`.

**HTTP Status Codes:** `200`, `401`.

**Business Rules:** Results are scoped strictly to the authenticated user's `facial_analyses` rows, ordered most-recent-first — directly backed by the `(user_id, created_at DESC)` composite index defined in `DATABASE.md` §9. Both locked and unlocked reports appear in this list; only the detail/download endpoints enforce the payment gate.

---

### 8.12 `GET /api/v1/reports/{id}`

**Purpose:** Retrieves the full report content once unlocked, or a locked-state response otherwise.

**Authentication Required:** Yes.

**Path Parameters:** `id` (UUID, required) — the `facial_analyses.id`.

**Success Response — `200 OK` (unlocked):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "is_unlocked": true,
    "unlocked_at": "2026-07-27T10:25:00Z",
    "schema_version": "1.0",
    "analysis_content": {
      "hair": { "summary": "..." },
      "brows": { "summary": "..." },
      "eyes": { "summary": "..." },
      "nose": { "summary": "..." },
      "cheeks": { "summary": "..." },
      "jaw": { "summary": "..." },
      "lips": { "summary": "..." },
      "chin": { "summary": "..." },
      "skin": { "summary": "..." },
      "neck": { "summary": "..." },
      "ears": { "summary": "..." }
    }
  }
}
```

The eleven feature areas above (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) reflect the structured report content confirmed in the negotiated Phase 1 scope (`CLIENT_DISCUSSION_QA`). The internal shape of each feature's content beyond this is defined by the AI Report Generation Module's schema, not by this API contract.

**Success Response — `200 OK` (locked):**

```json
{
  "success": true,
  "message": "",
  "data": {
    "id": "1a2b3c4d-...-analysis",
    "is_unlocked": false,
    "analysis_content": null
  }
}
```

**Error Responses:** `403` (not owner), `404` (no such analysis).

**HTTP Status Codes:** `200`, `401`, `403`, `404`.

**Business Rules:** This is the single enforcement point at the API layer for "no report content is served without a confirmed payment" (`ARCHITECTURE.md` §4.7) — the locked response is a normal `200 OK`, not an error, since the resource legitimately exists in a locked state.

---

### 8.13 `GET /api/v1/reports/{id}/download`

**Purpose:** Returns the branded PDF for an unlocked report (`ARCHITECTURE.md` §4.8).

**Authentication Required:** Yes.

**Path Parameters:** `id` (UUID, required) — the `facial_analyses.id`.

**Success Response — `200 OK` (file ready):**

Returns either the PDF binary directly (`Content-Type: application/pdf`) or a signed URL, depending on the file-storage strategy — which is itself an open question in `ARCHITECTURE.md` §15 (item 3):

```json
{
  "success": true,
  "message": "",
  "data": {
    "report_file_id": "3d4e5f60-...-file",
    "status": "generated",
    "download_url": "https://storage.example.com/reports/....pdf?signature=...",
    "generated_at": "2026-07-27T10:26:00Z"
  }
}
```

**Success Response — `202 Accepted` (generation in progress):**

```json
{
  "success": true,
  "message": "Your PDF is being generated. Please try again shortly.",
  "data": {
    "status": "pending"
  }
}
```

**Error Responses:**

- `403 Forbidden` — analysis is not unlocked (payment not confirmed). Distinct from the locked-state `200 OK` on §8.12: a download attempt on unpaid content is a denied action, not a valid read of a locked resource.
- `404 Not Found` — no such report.

**HTTP Status Codes:** `200`, `202`, `401`, `403`, `404`, `500`.

**Business Rules:** If no `report_files` row exists yet for this analysis, this endpoint triggers generation on demand rather than requiring a separate "generate" call — consistent with `ARCHITECTURE.md` §10 ("PDF generation is retryable on demand without re-running computer vision or the LLM"). Generation always renders from the same persisted `analysis_content` used by §8.12 — never a separately regenerated analysis.

---

## 9. Validation Rules

| Field / Input | Rule | Source |
|---|---|---|
| `email` (where collected) | Optional; when present, must be a valid email format; unique across `users` | `DATABASE.md` §5.1 |
| Image file | Must be non-empty; must pass basic content/face-detectability sanity check | `REQUIREMENT_ENGINEERING.md` §3 |
| Image file size limit | 🔴 Not specified — see §16 | — |
| Image accepted formats | 🔴 Not specified — see §16 | — |
| `questionnaire_responses.responses` | Required; non-empty JSON object; all required branches answered | `DATABASE.md` §5.2; `ARCHITECTURE.md` §10 |
| `facial_analyses` creation inputs | Both referenced IDs must exist, belong to caller, and be in the correct upstream state (`completed_at` set / `validation_status = 'valid'`) | `ARCHITECTURE.md` §4.5–4.6 |
| Payment checkout request | Referenced analysis must be `completed` and not already have a `succeeded` payment | `ARCHITECTURE.md` §10; `DATABASE.md` §5.5 |
| Report/download requests | Caller must own the resource; download additionally requires `is_unlocked = true` | `ARCHITECTURE.md` §9 |

Only validations explicitly supported by the source requirement/architecture/database documents are listed as confirmed above; anything else (e.g., numeric size limits) is deferred to §16 rather than invented.

---

## 10. Error Handling

| Code | Meaning | When it occurs | Response Body Shape | Client Action |
|---|---|---|---|---|
| `400` | Bad Request | Malformed JSON or webhook payload | Standard error envelope | Fix request shape; not user-retriable as-is |
| `401` | Unauthorized | Missing/invalid identity credential | Standard error envelope | Re-authenticate / re-establish session |
| `403` | Forbidden | Authenticated but not the resource owner, or unpaid download attempt | Standard error envelope | Do not retry with same identity; may prompt payment for §8.13 case |
| `404` | Not Found | Resource ID doesn't exist (or, per ownership rules, is treated as not found for other users) | Standard error envelope | Verify ID; do not retry blindly |
| `409` | Conflict | Action attempted against a resource in the wrong state (e.g., checkout on an incomplete analysis, duplicate succeeded payment) | Standard error envelope | Re-fetch resource state before retrying |
| `413` | Payload Too Large | Uploaded image exceeds size limit | Standard error envelope | Compress/resize and re-upload |
| `415` | Unsupported Media Type | Uploaded file is not an accepted image format | Standard error envelope | Convert and re-upload |
| `422` | Unprocessable Entity | Body is well-formed JSON but fails field-level/business validation (e.g., incomplete questionnaire branches) | Standard error envelope with `errors[]` detailing each field | Correct the specific field(s) listed |
| `429` | Too Many Requests | Rate limit exceeded on the LLM-invocation or checkout-creation paths | Standard error envelope | Back off and retry after a delay |
| `202` | Accepted | Async processing started/still in progress (analysis pipeline, PDF generation) | Standard success envelope with `status` field | Poll the corresponding `GET` endpoint |
| `500` | Internal Server Error | Unhandled failure in any downstream dependency (DB, CV, LLM, Stripe, PDF renderer) | Standard error envelope | Retry later; do not assume any state change occurred |

`202` is included here alongside the error codes because it is load-bearing for this API's async design (analysis creation, PDF generation) even though it is not itself an error.

---

## 11. AI Pipeline APIs

The AI pipeline (deterministic CV + generative LLM, `ARCHITECTURE.md` §6) is exposed through exactly two endpoints, deliberately hiding the internal two-stage separation from the client:

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend
    participant CV as MediaPipe + OpenCV
    participant LLM as Open-source LLM

    FE->>BE: POST /api/v1/analysis
    BE-->>FE: 202 Accepted (status: pending)
    BE->>CV: Landmark detection + measurement (deterministic)
    CV-->>BE: measurements
    BE->>LLM: Prompt (measurements + questionnaire context)
    LLM-->>BE: analysis_content
    BE->>BE: Validate against report schema

    loop Client polling
        FE->>BE: GET /api/v1/analysis/{id}
        BE-->>FE: status: pending | processing | completed | failed
    end
```

- **Image Upload** — `POST /api/v1/images/upload` (§8.4). This is a prerequisite to analysis, not part of the analysis resource itself.
- **Analysis Request** — `POST /api/v1/analysis` (§8.6). Creates the pipeline run; returns immediately with `202 Accepted`.
- **Analysis Status** — `GET /api/v1/analysis/{id}` (§8.7). The client polls this until `status` reaches a terminal value (`completed` or `failed`).
- **Result Retrieval** — deliberately **not** part of the analysis endpoints. Full results are retrieved only via `GET /api/v1/reports/{id}` (§8.12), after payment, per the architectural payment gate.

No endpoint accepts raw measurements or prompts from the client, and no endpoint exposes intermediate CV output directly — the CV and LLM stages are internal implementation detail of the `analysis` resource's status transitions, consistent with `ARCHITECTURE.md` §6's framing of the structured analysis JSON as the single external-facing contract.

---

## 12. Payment APIs

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend
    participant Stripe as Stripe
    participant DB as PostgreSQL

    FE->>BE: POST /api/v1/payments/checkout
    BE->>DB: INSERT payments (status: pending)
    BE->>Stripe: Create Checkout Session
    Stripe-->>BE: checkout_url
    BE-->>FE: 200 OK (checkout_url)
    FE->>Stripe: Redirect user to checkout_url

    Stripe->>BE: POST /api/v1/payments/webhook (event)
    BE->>BE: Verify Stripe-Signature
    alt Event already processed
        BE-->>Stripe: 200 OK (no-op)
    else New succeeded event
        BE->>DB: UPDATE payments.status=succeeded,\nfacial_analyses.is_unlocked=true\n(single transaction)
        BE-->>Stripe: 200 OK
    end

    FE->>BE: GET /api/v1/payments/{id} (poll)
    BE-->>FE: status: pending | succeeded | failed
```

- **Checkout** — `POST /api/v1/payments/checkout` (§8.8). One-time payment per analysis; no subscription/recurring model, since none was confirmed (`REQUIREMENT_ENGINEERING.md` §9).
- **Webhook** — `POST /api/v1/payments/webhook` (§8.9). Stripe-signed, idempotent, and the sole writer of `is_unlocked`.
- **Payment Status** — `GET /api/v1/payments/{id}` (§8.10). Read-only reflection of database state; does not call Stripe live.
- **Report Unlock** — not a separate endpoint; it is a side effect of the webhook, surfaced to the client via `is_unlocked` on `GET /api/v1/reports/{id}` and `GET /api/v1/reports`.
- **Webhook Idempotency** — enforced via unique constraints on `provider_checkout_session_id` / `provider_payment_intent_id` (`DATABASE.md` §5.5); a repeated event is acknowledged with `200 OK` without reapplying any state change.
- **Failure Handling** — a `failed` payment leaves the analysis in a re-attemptable state; the user can call `POST /api/v1/payments/checkout` again against the same `facial_analysis_id`, per `ARCHITECTURE.md` §10 ("abandoned checkouts leave the report in a re-attemptable 'pending payment' state").
- **Retry Behavior** — the checkout endpoint always creates a new `payments` row rather than reusing a stale `pending`/`failed` one, avoiding ambiguity about which Stripe session a given webhook event refers to.

---

## 13. Report APIs

- **List Reports** — `GET /api/v1/reports` (§8.11). Returns all of the caller's reports, locked and unlocked alike, for dashboard display.
- **Get Report** — `GET /api/v1/reports/{id}` (§8.12). Returns full `analysis_content` only when `is_unlocked = true`; otherwise returns a locked-state response with `analysis_content: null`.
- **Download PDF** — `GET /api/v1/reports/{id}/download` (§8.13). Requires `is_unlocked = true`; generates the PDF on demand if it doesn't already exist, per `report_files`' independent retry lifecycle (`DATABASE.md` §5.6).
- **Locked vs. Unlocked Reports:**

  | State | `GET /reports/{id}` behavior | `GET /reports/{id}/download` behavior |
  |---|---|---|
  | Locked (`is_unlocked = false`) | `200 OK`, `analysis_content: null` | `403 Forbidden` |
  | Unlocked (`is_unlocked = true`) | `200 OK`, full `analysis_content` | `200 OK` (or `202` if PDF still generating) |

- **Authorization Rules:** Every report endpoint verifies the authenticated identity matches `facial_analyses.user_id` before returning anything — including before revealing whether a report in the *locked* state exists, to avoid leaking the existence of another user's analysis via a `404` vs. `200`-locked distinction. A report belonging to another user returns `403`/`404` identically to a nonexistent report (implementation detail deferred to backend, not distinguished in the API contract for security reasons).

---

## 14. API Security

- **Authentication** — required on every endpoint except `GET /api/v1/questionnaire`, `POST /api/v1/auth/signup`, `POST /api/v1/auth/signin`, and the Stripe webhook (§4). Session-cookie based, resolved via `ARCHITECTURE.md` §4.2a's confirmed mechanism.
- **Authorization** — every resource fetch re-verifies `user_id` ownership server-side; no endpoint trusts a client-supplied user identifier in the body, only the authenticated identity from the request context, per `ARCHITECTURE.md` §9.
- **Input Validation** — all questionnaire and upload validation happens server-side, never client-side only, per `ARCHITECTURE.md` §9 ("Questionnaire answers and uploaded files are validated server-side, not merely client-side").
- **File Upload Validation** — type, size, and basic content checks are enforced at the API boundary before a file reaches the CV module, per `ARCHITECTURE.md` §9 and §10.
- **Ownership Validation** — enforced uniformly across `questionnaire_responses`, `uploaded_images`, `facial_analyses`, `payments`, and `report_files` — every one of these resources carries a traceable path back to `user_id` (`DATABASE.md` §10), and every corresponding endpoint checks it.
- **Rate Limiting** — applied specifically to the LLM-invocation path (`POST /api/v1/analysis`) and checkout-session creation (`POST /api/v1/payments/checkout`), per `ARCHITECTURE.md` §9. Exact thresholds are unresolved (§16).
- **Webhook Signature Verification** — `POST /api/v1/payments/webhook` verifies `Stripe-Signature` before processing any event; unverified payloads are rejected with `401`, never processed "just in case."
- **Sensitive Data Handling** — facial photos and `analysis_content` are treated as sensitive personal data at the API layer: no endpoint returns another user's image, measurements, or analysis content under any circumstance, and no endpoint accepts or returns raw payment card data — only Stripe's own opaque identifiers pass through this API, per `DATABASE.md` §10.

---

## 15. API Versioning

- All endpoints are namespaced under `/api/v1`, per the confirmed technology direction and API design principles.
- **Future compatibility:** Phase 2 features (admin edits, chat assistant, hairstyle/aging generation, PayPal, email, analytics) are expected to introduce **new** endpoints (e.g., `/api/v1/reports/{id}/chat`, `/api/v1/admin/...`) rather than breaking changes to existing Phase 1 endpoints, mirroring the additive extensibility already designed into `ARCHITECTURE.md` §14 and `DATABASE.md` §11.
- **Backward compatibility strategy:** Any change that would alter the shape of an existing `/api/v1` response (e.g., a new required field, a renamed field) should be introduced as `/api/v2` rather than modifying `/api/v1` in place, so the client and backend can be deployed independently during a transition. No such breaking change is anticipated within the current Phase 1 scope.
- Additive, non-breaking changes (new optional fields, new endpoints) may be introduced within `/api/v1` without a version bump.

---

## 16. Open Questions

Only genuine, unresolved API-level questions are listed here — consistent with the Open Questions sections already maintained in `ARCHITECTURE.md` §15 and `DATABASE.md` §13. None are answered by assumption above.

1. ~~**Authentication strategy**~~ — **Resolved:** session-cookie, account-based authentication (§4, §7 Authentication endpoints).
2. **Maximum upload size and accepted image formats** — no numeric limit or format allowlist is specified in any source document (§8.4, §9).
3. **Rate limiting policy** — `ARCHITECTURE.md` §9 confirms rate limiting exists on the LLM and checkout paths, but no threshold (requests per minute/hour, per-user vs. per-IP) is specified.
4. **Request timeout for the analysis pipeline** — no maximum wait time is defined for how long a client should poll `GET /api/v1/analysis/{id}` before the system itself treats a `processing` analysis as stuck/failed.
5. **Concurrent analysis requests** — whether a user may have more than one `facial_analyses` row in `pending`/`processing` state simultaneously is not addressed by any source document.
6. **Report regeneration policy** — `DATABASE.md` §13 (item 7) leaves open whether resubmitting a new photo/questionnaire to produce a new report is an intended user-facing action (vs. an internal retry-only mechanism); this directly affects whether `POST /api/v1/analysis` should be exposed to the user as a repeatable "new report" action in the frontend, or hidden as failure-recovery only.
7. **Pagination defaults** — default and maximum `page_size` for `GET /api/v1/reports` are not specified by any source document.
8. **Preview/teaser content shape** — `PROJECT_OVERVIEW.md` §7 confirms a pre-payment preview may be shown, but no source document specifies which fields belong in it.
9. **Idempotency-Key support** — recommended in §5 for safe client retries on `POST /api/v1/analysis` and `POST /api/v1/payments/checkout`, but not confirmed as a requirement by any source document.
10. ~~**File storage response format**~~ — **Resolved as Cloudflare R2** (`ARCHITECTURE.md` §11); `GET /api/v1/reports/{id}/download` returns an R2 signed URL, brokered through an authorized backend endpoint rather than a public bucket path.
11. **Password reset** — not confirmed as Phase 1 scope by any source document; no `POST /api/v1/auth/password-reset`-style endpoint is included here. Flagged for explicit client confirmation before treating it as in or out of scope.

---

*This document should be revisited once the Open Questions above are resolved, and again before Phase 2 endpoints are designed — consistent with the review cadence already established in `ARCHITECTURE.md` and `DATABASE.md`.*
