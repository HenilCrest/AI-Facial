# Architecture

## 1. Purpose

`PROJECT_OVERVIEW.md` and `REQUIREMENT_ENGINEERING.md` establish **what** is being built and **why** — the business objective, features, user journey, and confirmed scope. This document does not restate any of that.

`ARCHITECTURE.md` exists to answer a different question: **how the system is organized and implemented** so that engineers, technical leads, and AI coding assistants (Claude Code, Cursor, etc.) can build, extend, and maintain it consistently. It is the intended foundation for the downstream documents that will follow — `DATABASE.md`, `API_SPEC.md`, `TASKS.md`, `IMPLEMENTATION_PLAN.md`, `TESTING_PLAN.md`, and `DEPLOYMENT.md` — each of which should inherit the component boundaries, data flow, and decisions defined here rather than re-deriving them.

Two categories of statement appear throughout:

- **Confirmed** — stated directly in the source documents, or fixed by the technology direction supplied for this document (Next.js, FastAPI, PostgreSQL, MediaPipe, OpenCV, an open-source LLM, Stripe, Replit, Git + GitHub).
- **Open Question** — genuinely unresolved in the source material. These are never answered by assumption here; they are listed in [Section 15](#15-open-questions).

---

## 2. Architecture Goals

| Goal | Application to this system |
|---|---|
| **Modularity** | Computer vision, AI generation, payment, and reporting are distinct modules behind clear boundaries, so any one can be modified or replaced independently. |
| **Maintainability** | The client's own team continues development after handoff — components must be understandable without deep onboarding into the original implementation. |
| **Extensibility** | Phase 2 (admin panel, chat assistant, image generation, PayPal, email, analytics) must attach onto existing module boundaries rather than requiring structural rework. |
| **Scalability** | The MVP runs as a single deployable unit, but internal boundaries are drawn so background processing, queues, and horizontal scaling can be introduced later without a rewrite. |
| **Security** | Facial photos are sensitive personal data; payment integrity and data access control are first-class architectural concerns, not add-ons. |
| **Rapid MVP delivery** | A modular monolith is favored over microservices — one deployable Replit project, internally well-separated. |
| **AI-friendly code organization** | Clear module boundaries and a single structured data contract (the analysis result) make the codebase easier for AI coding assistants to reason about and extend safely. |

---

## 3. High-Level Architecture

```mermaid
flowchart TB
    User["User (Browser)"]

    subgraph Replit["Replit Deployment"]
        FE["Next.js Frontend"]
        BE["FastAPI Backend"]
        CV["Computer Vision Layer
(MediaPipe + OpenCV)"]
        AI["AI Layer
(Open-source LLM)"]
        PDF["PDF Generator"]
    end

    DB[("PostgreSQL")]
    Stripe["Stripe"]

    User -->|"HTTPS"| FE
    FE -->|"API requests"| BE
    BE --> CV
    CV --> AI
    AI --> BE
    BE --> DB
    BE --> PDF
    PDF --> DB
    BE -->|"Checkout + Webhooks"| Stripe
    Stripe -->|"Payment confirmation"| BE
```

The backend is organized as a **modular monolith**: one deployable FastAPI application internally divided into independent modules (questionnaire, upload, computer vision, AI generation, payment, report/PDF, dashboard). This gives the fast, low-overhead delivery a fixed-scope MVP needs, while keeping the internal seams clean enough that any module — most likely the AI layer or the computer vision layer — can later be extracted into its own service without disturbing the rest of the system.

The **computer vision layer (MediaPipe + OpenCV)** and the **AI layer (open-source LLM)** are deliberately drawn as separate stages: the former performs deterministic geometric measurement, the latter performs generative interpretation. This separation is elaborated in [Section 6](#6-ai-analysis-pipeline).

---

## 4. System Components

### 4.1 Frontend (Next.js)

- **Purpose:** Client-facing UI for the entire user journey.
- **Responsibilities:** Renders the questionnaire, photo upload and validation checklist UI, processing/loading states, teaser and full report views, Stripe checkout handoff, and the dashboard.
- **Inputs:** User interaction, backend API responses.
- **Outputs:** Questionnaire payloads, image upload requests, checkout initiation requests, report/PDF fetch requests.
- **Dependencies:** Backend API only. Stripe is only reached via its hosted checkout redirect/embed — no secret keys are ever present client-side.

### 4.2 Backend API (FastAPI)

- **Purpose:** Single orchestration point for all business logic.
- **Responsibilities:** Validates all incoming data, coordinates the computer vision, AI, payment, and report modules, and enforces that report content is only released once payment is confirmed.
- **Inputs:** HTTP requests from the frontend, Stripe webhook events.
- **Outputs:** JSON responses, generated PDFs, persisted records.
- **Dependencies:** PostgreSQL, the computer vision layer, the AI layer, Stripe, file storage.

### 4.2a User Module (Authentication)

- **Purpose:** Anchors identity and enforces the authentication/ownership invariant every other module depends on.
- **Responsibilities:** Account creation (sign up) with hashed password storage; credential verification (sign in); session-cookie issuance and verification; session invalidation (sign out); resolving the current authenticated user for every downstream module's ownership checks (`get_current_user`); post-authentication redirect-intent resolution against a hardcoded internal allow-list.
- **Inputs:** Sign-up/sign-in credentials, the session cookie on every subsequent request.
- **Outputs:** A signed, HttpOnly session cookie; the resolved `users.id` for the authenticated request.
- **Dependencies:** Database.
- **✅ Confirmed (supersedes the prior open assumption in this section):** Account-based, session-cookie authentication is required before the questionnaire, upload, analysis, checkout, dashboard, and report steps — only the public landing page is accessible without an account. This resolves Open Question 1 in §15. See §9 for the full security posture and the confirmed navigation invariant.

### 4.3 Questionnaire Module

- **Purpose:** Captures and validates the branching onboarding questionnaire.
- **Responsibilities:** Enforces branching logic and required-field completion; persists responses; supplies the completed context to the AI layer.
- **Inputs:** User answers.
- **Outputs:** Validated questionnaire response record.
- **Dependencies:** Database.

### 4.4 Upload Module

- **Purpose:** Accepts and validates the facial photo.
- **Responsibilities:** File-type/size validation, basic content sanity checks, handoff to the computer vision layer.
- **Inputs:** Uploaded image file.
- **Outputs:** Validated image reference for downstream processing.
- **Dependencies:** File storage, database (metadata).

### 4.5 Computer Vision Module (MediaPipe + OpenCV)

- **Purpose:** Deterministic facial landmark detection and measurement — the precision layer underlying "detailed" analysis.
- **Responsibilities:** Detects facial landmarks (MediaPipe), performs image preprocessing/normalization and geometric measurement (OpenCV), and outputs a structured measurement set.
- **Inputs:** Validated image.
- **Outputs:** Landmark coordinates and derived measurements per facial feature area.
- **Dependencies:** Upload module (input), AI Report Generation Module (consumer of output).

### 4.6 AI Report Generation Module (Open-source LLM)

- **Purpose:** Generative interpretation layer — turns geometric measurements and questionnaire context into human-readable analysis content.
- **Responsibilities:** Constructs a prompt from computer vision output plus questionnaire context, invokes the open-source LLM, parses and validates the response against the platform's structured report schema.
- **Inputs:** Facial measurements (from the Computer Vision Module), questionnaire context.
- **Outputs:** Structured analysis JSON (see [Section 6](#6-ai-analysis-pipeline)).
- **Dependencies:** Computer Vision Module, Questionnaire Module, database.

### 4.7 Payment Module (Stripe)

- **Purpose:** Gates report access behind successful payment.
- **Responsibilities:** Creates Stripe Checkout sessions; verifies payment via webhook; unlocks the report only on a verified event, never on client-side redirect alone.
- **Inputs:** Report/session identifier.
- **Outputs:** Checkout URL, unlock status.
- **Dependencies:** Stripe, database.

### 4.8 Report Generator (PDF)

- **Purpose:** Renders the structured analysis JSON into user-facing output.
- **Responsibilities:** Produces both the on-screen report view and a branded downloadable PDF from the same underlying data.
- **Inputs:** Structured analysis JSON, branding template, and (v1.1, `docs/report/REPORT_DESIGN_SPEC.md` §10.1) the user's original uploaded photo — re-read from file storage at PDF-generation time to derive a per-feature-area close-up crop, via a re-run of the same deterministic landmark detection the Analysis module's CV stage uses. This is a read-only dependency on the Upload module's stored file, not a new write path. Optionally, the persisted measurements and questionnaire responses are also sent to the self-hosted Ollama runtime to produce a richer version of the report text for the PDF only, when `LLM_RUNTIME_URL` is configured — the same runtime the core Analysis pipeline uses (§15 item 8: the Google Gemini exception this module briefly used was removed 2026-07-30, client-directed; enrichment is self-hosted-only again, same as the core pipeline always was).
- **Outputs:** Rendered report view, PDF file.
- **Dependencies:** Database, file storage, a PDF rendering library, the CV module's landmark-detection function (`analysis/cv/mediapipe_service.py`, reused rather than duplicated), and the same self-hosted Ollama runtime the Analysis module uses (`app/modules/report/enrichment.py`) — no paid, hosted, third-party AI dependency remains anywhere in this system.

### 4.9 Dashboard Module

- **Purpose:** Lets a user view and re-download their own past reports.
- **Responsibilities:** Lists report metadata scoped to the authenticated user/session; serves download links.
- **Inputs:** Authenticated session/user identity.
- **Outputs:** Report list, download links.
- **Dependencies:** Database, file storage, authentication.

### 4.10 Database (PostgreSQL)

- **Purpose:** System of record.
- **Responsibilities:** Persists questionnaire responses, image metadata, structured analysis results, payment status, and report/PDF references.
- **Dependencies:** None (foundational).

### 4.11 File Storage

- **Purpose:** Stores uploaded photos and generated PDFs outside the database.
- **Responsibilities:** Durable storage and controlled retrieval of binary assets.
- **Dependencies:** None (foundational). Exact storage location (Replit-native vs. external object store) is an open question — see [Section 15](#15-open-questions).

---

## 5. User Flow

```mermaid
flowchart TD
    A["Landing Page"] --> B["Questionnaire"]
    B --> C["Photo Upload"]
    C --> D["Image Validation"]
    D --> E["MediaPipe Landmark Detection"]
    E --> F["OpenCV Measurements"]
    F --> G["Prompt Construction"]
    G --> H["Open-source LLM"]
    H --> I["Structured Analysis"]
    I --> J[("Database")]
    J --> K["Stripe Payment"]
    K --> L["PDF Generation"]
    L --> M["Dashboard"]
```

Implementation notes:

- **D → G** is entirely deterministic computer vision and requires no external AI call — it can and should run synchronously or in a fast background step, independent of LLM latency.
- **H** (the LLM call) is the only generative, non-deterministic stage in the pipeline and should be isolated so its latency or failure does not affect the earlier deterministic stages.
- **I → J** happens before payment: the structured analysis is persisted in a locked state so checkout retries never re-trigger computer vision or LLM processing.
- **K → L**: PDF generation is derived from the same persisted structured analysis used for the on-screen report — not a separate generation path.

---

## 6. AI Analysis Pipeline

```mermaid
flowchart LR
    IMG["Image Upload"] --> VAL["Image Validation"]
    VAL --> LAND["Facial Landmark Detection
(MediaPipe)"]
    LAND --> CVPROC["Image Processing
(OpenCV)"]
    CVPROC --> MEAS["Facial Measurements"]

    Q["Questionnaire Context"] --> CTX["Context Assembly"]
    MEAS --> CTX

    CTX --> PROMPT["Prompt Construction"]
    PROMPT --> LLM["Open-source LLM"]
    LLM --> JSONP["Structured JSON Response"]
    JSONP --> RPTGEN["Report Generation"]
    RPTGEN --> PDFGEN["PDF Generation"]
    JSONP --> DBSTORE[("Database Storage")]
```

**Deterministic vs. generative stages** — this distinction is architecturally significant and should be preserved in implementation:

| Stage | Nature | Characteristics |
|---|---|---|
| Image Validation, Landmark Detection (MediaPipe), Image Processing (OpenCV), Facial Measurements | **Deterministic computer vision** | Same input image always produces the same output; no external API call; fast; failures are typically clear-cut (no face detected, poor image quality) |
| Prompt Construction, Open-source LLM, Structured JSON Response | **Generative AI** | Output can vary between runs on identical input; requires response validation against the report schema; failures include malformed output, missing fields, or model unavailability |

The **structured analysis JSON** produced at the end of this pipeline is the single source of truth consumed by the on-screen report, the PDF generator, and — in Phase 2 — the admin editing panel and the chat assistant. It should carry a schema version identifier so that reports generated under an earlier prompt or schema remain renderable after future changes (see Open Questions on report/prompt versioning).

---

## 7. Data Flow

```mermaid
sequenceDiagram
    participant FE as Next.js Frontend
    participant BE as FastAPI Backend
    participant CV as Computer Vision Layer
    participant AI as Open-source LLM
    participant DB as PostgreSQL

    FE->>BE: Submit questionnaire answers
    BE->>DB: Persist questionnaire response
    FE->>BE: Upload photo
    BE->>DB: Persist image metadata
    BE->>CV: Run landmark detection + measurement
    CV-->>BE: Facial measurements
    BE->>AI: Prompt (measurements + questionnaire context)
    AI-->>BE: Generated analysis content
    BE->>DB: Persist structured analysis (payment-gated)
    FE->>BE: Initiate Stripe checkout
    BE->>DB: Confirm payment status (post-webhook)
    FE->>BE: Request full report
    BE->>DB: Fetch unlocked analysis
    BE-->>FE: Return report data
```

---

## 8. External Integrations

| Integration | Purpose | Responsibility in system | Failure handling | Alternative strategy |
|---|---|---|---|---|
| **Stripe** | Payment processing, gates report access | Checkout session creation; webhook-driven unlock | Idempotent webhook handling to survive duplicate/delayed delivery; a status-verification fallback against Stripe's API if a webhook is missed | None — Stripe is the client-confirmed payment provider for Phase 1 |
| **Open-source LLM runtime** | Generative interpretation of computer-vision measurements + questionnaire context into report content | Receives constructed prompts, returns structured content for validation | Timeout/unavailability handling with retry; response schema validation with a defined fallback (retry once, then a user-facing "analysis failed" state) | If self-hosting the model within Replit proves resource-infeasible (see Open Questions), the fallback is a smaller/quantized open-source model or deferred/queued processing — **not** a paid hosted AI API, per the confirmed technology direction |
| **Replit** | Hosting and runtime | Runs frontend, backend, and (if self-hosted) the LLM runtime; provides secrets management and HTTPS | Platform resource limits under load, particularly for LLM inference (flagged as a technical risk) | None currently — Replit is the client-confirmed hosting platform |
| **PDF Generation Library** | Produces the downloadable branded report | Renders structured analysis JSON into a styled PDF | Rendering failures must not block the on-screen report from remaining viewable; PDF generation is retryable independently of the AI pipeline | N/A |
| **Git + GitHub** | Version control | Source history and collaboration for the client's team post-handoff | N/A | N/A |

---

## 9. Security Architecture

- **Authentication strategy (✅ confirmed, supersedes the prior Open Question):** Account-based, session-cookie authentication (HttpOnly, Secure, `SameSite=lax`), per `BRD.md` §9/§11 and `docs/CLAUDE_v1.md` §14. A user must sign up or sign in before the questionnaire, upload, analysis, checkout, dashboard, and report/download steps — only the public landing page is guest-accessible. Every module's `get_current_user` dependency (§4.2a) resolves the authenticated identity from this cookie and rejects a missing or invalid one with `401`; no endpoint transparently bootstraps an anonymous identity. This resolves Open Question 1 in §15.
- **Navigation invariant (✅ confirmed):** A signed-out visitor who clicks "Start My Analysis" is routed to Sign In/Sign Up first, then into the questionnaire on success. A signed-out visitor who clicks "Sign In"/"Sign Up" directly from the landing-page nav lands on the Dashboard on success, not the questionnaire. "Start New Analysis" from the Dashboard goes to the questionnaire. Post-authentication redirects resolve only against a small, hardcoded allow-list of internal paths — never an arbitrary client-supplied URL (open-redirect prevention).
- **CSRF protection (✅ confirmed):** Because authentication is now a real, credentialed session rather than a bootstrap convenience, state-changing requests (POST/PUT/DELETE) require CSRF protection — the `SameSite=lax` cookie attribute plus a CSRF token on mutating endpoints.
- **Authorization:** Every report, analysis, or PDF fetch must verify ownership against the authenticated session/user before returning data, preventing access via a guessed or shared identifier. Never trust a client-supplied `user_id`.
- **Image upload security:** Validate file type and size before any processing; strip metadata (e.g. EXIF/GPS) on upload; store in access-controlled storage (§4.11 — Cloudflare R2 in the actual implementation, per `backend/app/core/storage/factory.py`; this section's storage-backend Open Question has not yet been updated to reflect that decision) rather than a publicly listable path. Retrieval is always brokered through an authorized backend endpoint that re-checks `user_id` ownership — a valid storage object key alone is never sufficient to retrieve another user's file.
- **API key management:** Any credentials required by the LLM runtime, Stripe, and the database must be stored via Replit's secrets mechanism, never committed to source or exposed to the client.
- **Environment variables:** Configuration such as database connection strings, Stripe keys, and LLM runtime configuration are injected via environment variables, not hardcoded.
- **HTTPS:** All traffic served over HTTPS; provided by Replit's hosting environment.
- **Input validation:** Questionnaire answers and uploaded files are validated server-side, not merely client-side, before being used in downstream processing.
- **Sensitive data handling:** Facial photos are sensitive personal data. In the absence of a client-confirmed retention/consent policy, the architecture defaults to minimal retention and restricted access until instructed otherwise.
- **SQL injection prevention:** All database access goes through parameterized queries or an ORM/query builder — no raw string-concatenated SQL.
- **File validation:** Enforced at the Upload Module boundary — type, size, and basic content checks — before a file is passed to the Computer Vision Module.
- **Rate limiting:** Applied to the LLM invocation path (cost and resource control) and to checkout-session creation (abuse prevention).

This section is architecture-level only; no implementation code is included.

---

## 10. Error Handling Strategy

| Failure scenario | Handling approach |
|---|---|
| **Invalid image** (wrong format, oversized, fails basic content check) | Rejected at the Upload Module before reaching computer vision; specific client-facing feedback |
| **Corrupted image** (unreadable by MediaPipe/OpenCV) | Treated as a validation failure at the Computer Vision Module boundary; user is prompted to re-upload |
| **AI failure — computer vision stage** (no face detected, landmark detection fails) | Deterministic failure; surfaced immediately with clear guidance, since this stage is fast and requires no retry-with-backoff |
| **AI failure — LLM stage** (timeout, malformed/incomplete structured response) | Retry once with backoff; on repeated failure, surface a "analysis failed, please retry" state; do not proceed to payment until a valid structured analysis exists |
| **Payment failure** | Stripe Checkout handles its own failure UI; the backend never unlocks a report without a verified webhook; abandoned checkouts leave the report in a re-attemptable "pending payment" state |
| **Database failure** | Requests dependent on persistence fail gracefully with a retryable error; no partial/inconsistent state should be visible to the user (e.g. a report marked unlocked without a corresponding confirmed payment record) |
| **Network failure** (client ↔ backend) | Client-side retry with visible messaging during upload, analysis polling, and checkout |
| **Invalid questionnaire** (incomplete required branch) | Server-side validation blocks progression to upload; the user can resume an in-progress questionnaire |
| **PDF failure** | On-screen report remains viewable independent of PDF export; PDF generation is retryable on demand without re-running computer vision or the LLM |

---

## 11. Deployment Architecture

```mermaid
flowchart TB
    subgraph Replit["Replit Deployment"]
        FE["Next.js Frontend
(build/static + SSR as applicable)"]
        BE["FastAPI Backend
(ASGI process)"]
        LLM["Open-source LLM Runtime
(if self-hosted within Replit)"]
        Secrets["Secrets / Environment Variables"]
        Static["Static Assets"]
    end

    DB[("PostgreSQL
Replit-managed or external — see Open Questions")]
    Storage[("File Storage
Uploaded photos + generated PDFs")]
    StripeEx["Stripe"]

    Users["End Users (Browser)"] -->|"HTTPS"| FE
    FE --> BE
    BE --> Secrets
    BE --> DB
    BE --> Storage
    BE --> LLM
    BE -->|"Checkout + Webhooks"| StripeEx
    FE --> Static
```

- **Frontend:** Next.js application, built and served from the same Replit project.
- **Backend:** FastAPI application running as the ASGI process handling all API traffic and orchestration.
- **PostgreSQL:** Confirmed as the database engine; whether it runs as a Replit-managed database or an external managed Postgres instance is not confirmed (see Open Questions).
- **Environment variables:** Database connection string, Stripe secret and webhook signing keys, LLM runtime configuration, and any session/auth secret — all via Replit's secrets manager.
- **File storage:** Location for uploaded photos and generated PDFs is not confirmed — Replit-native storage vs. an external object store (see Open Questions).
- **Static assets:** Served as part of the Next.js build output.
- **External services:** Stripe only, per the confirmed Phase 1 scope. The LLM runtime may be self-hosted within Replit or run as a separate process depending on resource feasibility — a risk explicitly noted in the requirement engineering analysis.

---

## 12. Scalability Considerations

Future recommendations only — none of these are part of the current MVP implementation:

- **Background processing:** Move the LLM invocation off the synchronous request path into a background task so upload requests return immediately.
- **Job queue:** Introduce a queue (e.g. for LLM analysis requests and PDF generation) to absorb bursts and support retries without blocking user-facing requests.
- **Redis:** Candidate for queue backing, session storage, or caching once introduced.
- **CDN:** Serve generated PDFs and static assets through a CDN once traffic volume justifies it.
- **Object storage:** Migrate uploaded photos and PDFs to a dedicated object store if not already using one, for durability and CDN compatibility.
- **Worker processes:** Separate computer vision and LLM processing into dedicated worker processes once load justifies decoupling from the main API process.
- **AI queue:** A dedicated queue specifically for LLM requests, allowing independent scaling and rate control separate from the deterministic computer vision path.
- **Caching:** Cache generated PDFs and relatively static content (questionnaire structure, branding template).
- **Horizontal scaling:** Once the backend is stateless with respect to in-process data (all state in PostgreSQL/object storage), multiple backend instances can run behind a load balancer — most relevant if hosting moves beyond Replit's MVP-scale environment.

---

## 13. Architecture Decisions

| Decision | Reason |
|---|---|
| **Modular monolith** (not microservices) | Matches fast MVP delivery with a small team, while internal module boundaries (CV, AI, payment, reporting) keep future extraction possible without a rewrite |
| **FastAPI** for the backend | Lightweight, well-suited to a small, fast-moving Python codebase; async support fits the I/O-heavy nature of image processing and LLM calls |
| **PostgreSQL** as the database | Mature, reliable relational store suitable for structured records (questionnaire responses, payment status, analysis results) with clear relationships between them |
| **MediaPipe + OpenCV** for facial measurement | Provides deterministic, precise landmark detection and geometric measurement as the factual basis for "detailed" analysis, separate from generative interpretation |
| **Open-source LLM** for report generation | Confirmed technology direction; avoids dependency on a paid, third-party-hosted AI API for the generative interpretation layer |
| **Stripe only** for payments | Confirmed for Phase 1; PayPal is explicitly deferred |
| **Structured JSON as the single source of truth for a report** | Keeps the on-screen report, PDF, and future Phase 2 consumers (admin panel, chat assistant) consistent from one data model |
| **Separation of deterministic CV from generative AI** | Improves reliability and debuggability — measurement failures and generation failures have different causes and different retry semantics |
| **Modular folder/module structure** (not detailed here) | Supports clean separation of responsibilities and makes the codebase easier for both human developers and AI coding assistants to navigate and extend safely |
| **Replit** as the deployment target | Explicit client requirement, enabling the client's team to continue development directly |

---

## 14. Future Architecture (Phase 2)

The module boundaries defined in Section 4, and the structured analysis JSON as a stable contract, are designed so each Phase 2 feature attaches without restructuring the MVP:

- **Admin panel:** Adds an authenticated admin role and edit capability over the same structured analysis JSON consumed by the report/PDF renderer — edits flow through the identical rendering path a user sees.
- **AI chat assistant:** A new module that uses the existing structured analysis JSON as conversational context for the open-source LLM (or another model) — no change to the computer vision or existing generation pipeline.
- **Hairstyle generation / outfit recommendation:** Additional generative modules producing image assets linked to the existing report record, modeled as extra fields/media references rather than a new report type.
- **Aging simulation:** Same pattern — an image-generation module producing additional linked assets (present, +10 years, +20 years).
- **Email notifications:** A notification module subscribing to events already present in the flow (upload complete, payment confirmed) — no new events need to be introduced.
- **Analytics:** Frontend instrumentation (e.g. Meta Pixel/GTM) triggered by existing flow milestones — no backend architecture change required.
- **Additional payment providers (e.g. PayPal):** Implemented behind the same payment-module abstraction already used for Stripe, so report-unlock logic is unaffected — only the checkout adapter changes.
- **Mobile application:** The FastAPI backend already exposes the same API surface the Next.js frontend consumes; a mobile client can integrate against it directly without backend changes, assuming authentication is designed to support non-browser clients.

---

## 15. Open Questions

The following are genuinely unresolved in the source documents and are not answered by assumption in this document:

1. ~~**Authentication approach:** A dashboard requiring per-user report access is confirmed, but the specific authentication method (email/password, magic link, anonymous-session-upgrade, etc.) is not specified.~~ **Resolved (see §4.2a, §9):** account-based, session-cookie authentication (email + hashed password) is required before the questionnaire, upload, analysis, checkout, dashboard, and report/download steps, per `BRD.md` §9/§11. The current implementation (`backend/app/modules/user/`) still reflects the prior anonymous-session default and needs to be rebuilt against this confirmed direction — see `TASKS.md` Phase 5.
2. **Image retention and deletion policy:** No consent or retention policy for uploaded facial photos has been defined, despite the biometric/privacy sensitivity noted in the requirement engineering analysis.
3. **Image storage strategy:** Whether uploaded photos and generated PDFs live in Replit-native storage or an external object store is not confirmed.
4. **Report/schema versioning:** No policy exists for how older reports remain renderable if the structured analysis schema changes.
5. **AI prompt versioning:** No policy exists for tracking or reproducing which prompt version produced a given report as prompts evolve over time.
6. **PDF template versioning:** No policy exists for how branded PDF templates are versioned as the design changes post-launch.
7. **Local LLM feasibility on Replit:** The requirement engineering analysis explicitly flags that self-hosting an LLM (e.g. via Ollama) is resource-intensive and may not be feasible within Replit's standard hosting tiers — this has not been validated or resolved.
8. **AI layer reconciliation with the client:** `PROJECT_OVERVIEW.md` notes that "OpenAI Vision" was discussed by name with the client during scoping, while the internal technical direction confirmed for this document uses a self-hosted open-source LLM instead — this substitution has not yet been communicated to or reconfirmed with the client. **Resolved, then reversed (2026-07-29 → 2026-07-30):** the Report Module's PDF generator briefly called the Google Gemini API to enrich report content beyond the self-hosted stage's terse output (`app/modules/report/enrichment.py`), as an explicit, direct, client-confirmed exception — see `CLAUDE.md` §19 for the full history of that change and its cascading-fallback follow-up. On 2026-07-30 the client explicitly directed that Gemini be removed entirely, in favor of the self-hosted Ollama runtime (`qwen2.5vl:3b`) only, prioritizing a bounded, predictable local generation time over Gemini's occasional availability. The self-hosted-only posture this item originally flagged as unreconciled is therefore true again, without exception, for every AI call site in the system — core Analysis pipeline and Report enrichment alike.
9. **PostgreSQL hosting:** Whether the database runs as a Replit-managed instance or an external managed Postgres service is not specified.
10. **Delivery timeline:** No confirmed delivery date exists for the current scope; only informal urgency has been expressed by the client.
11. **Report regeneration policy:** Whether a user may resubmit a new photo/questionnaire to regenerate a report, or whether one report per session/purchase is final.
12. **Content moderation for uploaded photos:** No policy has been defined for handling inappropriate, non-facial, or abusive uploads.

---

*This document should be revisited as the Open Questions above are resolved, and again before Phase 2 implementation begins.*
