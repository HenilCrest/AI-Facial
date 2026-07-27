# Coding Standards — AI Facial Analysis Platform

**Status:** Approved — applies to all Phase 1 (MVP) implementation and all Phase 2 additions
**Depends on:** `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `CLIENT_DISCUSSION_QA`
**Audience:** Frontend Engineers, Backend Engineers, AI Engineers, Technical Leads, QA Engineers, and AI coding assistants (Claude Code, Cursor, GitHub Copilot)

---

## 0. How to Use This Document

This document does **not** redesign the architecture, the database, or the API. Those are fixed, approved inputs:

- **What we're building and why** → `PROJECT_OVERVIEW.md`
- **How the system is structured** (modules, data flow, components) → `ARCHITECTURE.md`
- **How data is modeled** (tables, relationships) → `DATABASE.md`
- **The wire contract** (endpoints, request/response shapes) → `API_SPEC.md`

This document answers a fourth, narrower question: **how code implementing those decisions should be written, organized, reviewed, and maintained.** Every rule below exists to keep the codebase consistent, safe, and legible enough that the client's own team — and AI coding assistants — can extend it without deep onboarding, per the "AI-friendly code organization" and "Maintainability" goals in `ARCHITECTURE.md` §2.

If a rule here ever appears to conflict with `ARCHITECTURE.md` or `DATABASE.md`, those documents win — file an issue instead of improvising.

---

## 1. Coding Philosophy

| Principle | What it means in this codebase |
|---|---|
| **Readability over cleverness** | Code is read far more often than written. A junior engineer or an AI assistant seeing a file for the first time should understand its purpose within a minute. |
| **Explicit over implicit** | No hidden side effects, no "magic" auto-wiring beyond FastAPI's own dependency injection, no implicit type coercion. Say what you mean in the code itself. |
| **Small, reusable modules** | Every module (questionnaire, image, analysis, payment, report, user) is independently understandable and independently testable. |
| **Feature-first architecture** | Code is organized by business capability, not by technical layer. See §2. |
| **SOLID** | Especially Single Responsibility and Dependency Inversion — see §3–§5 for concrete application. |
| **DRY (Don't Repeat Yourself)** | Shared logic (validation, response envelope, error mapping) lives in `core`/`shared`, never copy-pasted across modules. |
| **KISS (Keep It Simple)** | Prefer the boring, obvious solution. This is a lean MVP (`PROJECT_OVERVIEW.md` §2) — do not build for hypothetical scale not called for in `ARCHITECTURE.md` §12. |
| **YAGNI (You Aren't Gonna Need It)** | Do not implement Phase 2 features (admin panel, chat assistant, PayPal, email, image generation) ahead of schedule. Build the seam, not the feature — per `ARCHITECTURE.md` §14. |
| **Composition over inheritance** | Favor small composable functions/classes and dependency injection over deep class hierarchies. |
| **Dependency Injection** | Services depend on abstractions (repository interfaces, AI client interfaces), injected via FastAPI's `Depends()` — never instantiated ad hoc inside business logic. |

---

## 2. Project Folder Structure

### 2.1 Why Feature-Level (Module-First), Not Layer-First

The backend and frontend are both organized **by business capability**, not by technical layer. This is a deliberate architectural choice, not a stylistic preference, for four reasons directly traceable to `ARCHITECTURE.md`:

1. **Mirrors the module boundaries already defined in `ARCHITECTURE.md` §4.** Questionnaire, Upload, Computer Vision + AI (Analysis), Payment, Report, Dashboard/User are already specified as independent modules with their own responsibilities and dependencies. A layer-first structure (`routes/`, `services/`, `models/`) would scatter each module's code across three or four top-level folders, actively fighting the architecture instead of expressing it.
2. **Supports independent evolution and extraction.** `ARCHITECTURE.md` §2 states any one module — "most likely the AI layer or the computer vision layer" — should be extractable into its own service later without disturbing the rest of the system. That is only realistic if a module's router, service, repository, schema, and model already live together, not spread across shared layer folders alongside twenty other features' code.
3. **Matches the Phase 2 "attach, don't restructure" principle.** `ARCHITECTURE.md` §14 and `DATABASE.md` §11 describe every deferred feature (admin panel, chat assistant, image generation, PayPal, email) as a new module or additive table. A feature-first layout means Phase 2 work is "add a new folder," not "touch five existing layer folders."
4. **AI-assistant friendliness.** `ARCHITECTURE.md` §2 explicitly calls out "AI-friendly code organization... easier for AI coding assistants to reason about and extend safely." A feature folder is a self-contained context window: an AI assistant (or a new engineer) can be pointed at `modules/payment/` and reasonably understand the whole payment flow without needing to open unrelated files scattered across `routes/`, `services/`, and `models/`.

A layer-first structure optimizes for "I want to see all routers at once." A feature-first structure optimizes for "I want to change/extend one capability at a time" — which is the actual, repeated task on this project, both for the client's team post-handoff and for Phase 2 delivery.

### 2.2 Backend Structure (FastAPI)

```
app/
├── core/                      # Cross-cutting technical concerns (no business logic)
│   ├── config.py              # Settings (env vars), loaded once via pydantic-settings
│   ├── database.py            # SQLAlchemy engine/session factory
│   ├── security.py            # Auth dependency, token/session verification
│   ├── logging.py             # Structured logging setup
│   ├── exceptions.py          # Base exception classes, global exception handler
│   ├── response.py            # Standard success/error envelope (API_SPEC.md §6)
│   └── rate_limit.py          # Rate limiting dependency (ARCHITECTURE.md §9)
│
├── shared/                    # Reusable, business-agnostic utilities
│   ├── pagination.py          # Shared pagination schema/helpers
│   ├── validators.py          # Cross-module validation helpers
│   └── enums.py               # Shared enums (e.g. status enums mirrored from DATABASE.md)
│
├── infrastructure/            # Concrete adapters for external systems
│   ├── storage/                # File storage adapter (Replit-native or object store)
│   ├── stripe_client.py       # Stripe SDK wrapper
│   ├── llm_client.py          # Open-source LLM runtime client
│   └── cv_engine.py           # MediaPipe + OpenCV wrapper
│
├── modules/
│   ├── user/
│   │   ├── router.py
│   │   ├── service.py
│   │   ├── repository.py
│   │   ├── schema.py
│   │   ├── model.py
│   │   └── exceptions.py
│   │
│   ├── questionnaire/
│   │   ├── router.py
│   │   ├── service.py
│   │   ├── repository.py
│   │   ├── schema.py
│   │   ├── model.py
│   │   ├── validator.py       # Branching-logic validation (ARCHITECTURE.md §4.3)
│   │   └── exceptions.py
│   │
│   ├── image/
│   │   ├── router.py
│   │   ├── service.py
│   │   ├── repository.py
│   │   ├── schema.py
│   │   ├── model.py
│   │   ├── validator.py       # File type/size/content checks (DATABASE.md §5.3)
│   │   └── exceptions.py
│   │
│   ├── analysis/
│   │   ├── router.py
│   │   ├── service.py         # Orchestrates CV → AI pipeline (ARCHITECTURE.md §6)
│   │   ├── repository.py
│   │   ├── schema.py
│   │   ├── model.py
│   │   ├── mapper.py          # Measurements + questionnaire context → LLM prompt
│   │   └── exceptions.py
│   │
│   ├── payment/
│   │   ├── router.py          # Includes checkout + webhook endpoints
│   │   ├── service.py
│   │   ├── repository.py
│   │   ├── schema.py
│   │   ├── model.py
│   │   └── exceptions.py
│   │
│   └── report/
│       ├── router.py
│       ├── service.py
│       ├── repository.py
│       ├── schema.py
│       ├── model.py           # report_files model; facial_analyses content is owned by `analysis`
│       └── exceptions.py
│
├── main.py                    # FastAPI app factory, router registration, middleware
└── __init__.py

tests/
├── unit/
│   └── modules/<module>/
├── integration/
│   └── modules/<module>/
└── conftest.py

docs/
├── adr/                       # Architecture Decision Records for implementation-level choices
└── runbooks/
```

**Module boundary rule:** a module may import from `core`, `shared`, and `infrastructure` freely. A module may **never** import another module's `repository.py` or `model.py` directly. Cross-module data access happens only through the other module's `service.py` (its public interface), injected via `Depends()`. This is what keeps the modules genuinely independent rather than superficially separated.

### 2.3 Frontend Structure (Next.js)

```
src/
├── app/                        # Next.js App Router — routing/page composition only
│   ├── (public)/
│   ├── questionnaire/
│   ├── upload/
│   ├── analysis/
│   ├── checkout/
│   ├── reports/
│   └── dashboard/
│
├── modules/
│   ├── questionnaire/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── services/          # API client calls for this module only
│   │   ├── types/
│   │   └── validations/       # Zod schemas
│   │
│   ├── upload/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── types/
│   │   └── validations/
│   │
│   ├── analysis/
│   │   └── ...
│   │
│   ├── payment/
│   │   └── ...
│   │
│   ├── report/
│   │   └── ...
│   │
│   └── dashboard/
│       └── ...
│
└── shared/
    ├── components/             # Generic, business-agnostic UI (Button, Modal, Spinner)
    ├── hooks/                  # useDebounce, usePolling, etc.
    ├── services/                # Base API client (fetch wrapper, envelope unwrapping)
    ├── utils/
    ├── constants/
    ├── lib/                    # Third-party client setup (query client, etc.)
    └── types/
```

`app/` pages are thin composition shells: they import components/hooks from the matching `modules/*` folder and arrange them on a route. Business logic, data fetching, and form state live in the module, not in the page file — this keeps pages trivial to skim and keeps module code testable in isolation from Next.js routing.

---

## 3. Naming Conventions

| Category | Convention | Example |
|---|---|---|
| Python variables/functions | `snake_case` | `uploaded_image_id`, `get_analysis_by_id()` |
| Python classes | `PascalCase` | `FacialAnalysisService`, `PaymentRepository` |
| Python interfaces/protocols | `PascalCase`, suffix `Protocol` or `Interface` | `StorageClientProtocol` |
| Python enums | `PascalCase` class, `UPPER_SNAKE_CASE` members | `class AnalysisStatus: PENDING = "pending"` |
| Python constants | `UPPER_SNAKE_CASE` | `MAX_UPLOAD_SIZE_BYTES` |
| TypeScript variables/functions | `camelCase` | `analysisId`, `fetchReportById()` |
| TypeScript types/interfaces | `PascalCase` | `FacialAnalysis`, `PaymentStatus` |
| TypeScript enums | `PascalCase` type, `PascalCase` or `UPPER_SNAKE_CASE` members | `enum AnalysisStatus { Pending = "pending" }` |
| React components | `PascalCase` file + export | `PhotoUploadForm.tsx` |
| React hooks | `camelCase`, prefixed `use` | `useAnalysisPolling.ts` |
| Database tables | `snake_case`, plural | `facial_analyses`, `report_files` (already fixed in `DATABASE.md` §5) |
| Database columns | `snake_case` | `is_unlocked`, `webhook_confirmed_at` (already fixed in `DATABASE.md` §5) |
| API routes | `snake_case`/`kebab-case` plural nouns under `/api/v1` | `/api/v1/questionnaire/responses` (already fixed in `API_SPEC.md` §7) |
| Backend files | `snake_case.py` | `repository.py`, `llm_client.py` |
| Frontend files | `PascalCase.tsx` for components, `camelCase.ts` otherwise | `ReportViewer.tsx`, `useReportQuery.ts` |
| Folders | `snake_case` (backend), `kebab-case` or `camelCase` (frontend, consistent within the repo) | `modules/facial_analysis/`, `modules/report/` |
| Environment variables | `UPPER_SNAKE_CASE`, prefixed by concern | `STRIPE_SECRET_KEY`, `DATABASE_URL`, `LLM_RUNTIME_URL` |
| Git branches | `type/short-description` | `feature/payment-webhook`, `fix/image-validation-bug` |
| Git tags | `vMAJOR.MINOR.PATCH` (SemVer) | `v1.2.0` |

Naming must never contradict the schema already fixed in `DATABASE.md` §5 or the routes already fixed in `API_SPEC.md` §7 — those are the source of truth for table, column, and endpoint names.

---

## 4. Python Standards

| Area | Rule |
|---|---|
| **Type hints** | Mandatory on every function signature (parameters and return type), every class attribute, and every module-level variable holding non-trivial state. `Any` is disallowed except at genuine external-boundary points (e.g., raw Stripe webhook payload before parsing). |
| **Docstrings** | Every public function/class gets a docstring: purpose, `Args`, `Returns`, `Raises`. Google-style docstrings, consistently. Private helpers (`_prefixed`) may skip a full docstring if the name is self-explanatory. |
| **Dependency Injection** | Services receive their dependencies (repositories, infrastructure clients) via constructor injection, wired through FastAPI's `Depends()` at the router boundary. No service reaches into a global singleton or imports another module's concrete implementation directly. |
| **Exception handling** | Never use a bare `except:`. Catch specific exceptions. Business-rule failures raise custom exceptions from the module's `exceptions.py` (see §9), never a raw `HTTPException` from inside a service. |
| **Async/await** | All I/O-bound code (DB queries, HTTP calls to Stripe/LLM/storage) is `async`. Never call a blocking library from an `async def` route without `run_in_executor`/`asyncio.to_thread` — this matters especially for the CV pipeline (`ARCHITECTURE.md` §13: "async support fits the I/O-heavy nature of image processing and LLM calls"). |
| **Imports** | Absolute imports only (`from app.modules.payment.service import ...`), never relative (`from ..payment import ...`). Imports ordered: standard library → third-party → local, each group alphabetized (enforced via `isort`/`ruff`). |
| **File size** | Soft limit 300 lines, hard limit 500 lines per file. A file exceeding this is a signal the module needs an internal sub-split (e.g., `service.py` → `service.py` + `service_helpers.py`), not a reason to merge into another module. |
| **Function size** | Soft limit 30 lines, hard limit 50 lines. A longer function should be decomposed into named helper functions. |
| **Class size** | A class with more than ~7 public methods or clearly more than one responsibility should be split (SRP). |
| **Global state** | Disallowed outside `core/config.py` (settings, loaded once) and the DB engine/session factory in `core/database.py`. No module-level mutable dictionaries/lists used as ad hoc caches or registries. |
| **Circular dependencies** | Disallowed by construction: modules depend only on `core`/`shared`/`infrastructure` and on other modules' `service.py` public interface — never on each other's internals, and never on each other bidirectionally. |

```python
# Good: explicit typing, docstring, DI, specific exception
async def create_analysis(
    self,
    user_id: UUID,
    questionnaire_response_id: UUID,
    uploaded_image_id: UUID,
) -> FacialAnalysis:
    """Start a new facial analysis pipeline run.

    Args:
        user_id: Owner of the analysis, from the authenticated identity.
        questionnaire_response_id: Must reference a completed response.
        uploaded_image_id: Must reference a validated image.

    Returns:
        The newly created FacialAnalysis in `pending` status.

    Raises:
        QuestionnaireNotCompletedError: If the response is not marked complete.
        ImageNotValidatedError: If the image failed or has not completed validation.
    """
    ...
```

---

## 5. FastAPI Standards

| Concern | Rule |
|---|---|
| **Routers** | Thin. A router function parses/validates the request (via Pydantic), calls exactly one service method, and maps the result to the standard envelope (`core/response.py`). No business logic, no direct DB/session access in a router. |
| **Services** | Own all business logic and orchestration (e.g., `analysis/service.py` coordinates the CV client, the LLM client, and the repository). Services depend on repository interfaces, not on SQLAlchemy sessions directly where avoidable. |
| **Repositories** | The only place raw SQLAlchemy queries are written. One repository per aggregate root table (e.g., `FacialAnalysisRepository`, `PaymentRepository`), matching the six tables in `DATABASE.md` §5. |
| **Schemas** | Pydantic models split by direction: `*RequestSchema` (input) and `*ResponseSchema` (output), never a single shared schema reused for both. Field names match the API contract in `API_SPEC.md` §8 exactly. |
| **Dependency Injection** | `Depends()` is used for: DB session, authenticated identity (`core/security.py`), and service instances. Services are constructed via a `get_<name>_service()` provider function per module, not instantiated inline in the router. |
| **Validation** | All validation from `API_SPEC.md` §9 is enforced at the Pydantic schema level where possible (field presence, format) and in the service/validator layer for business rules (e.g., "questionnaire must be completed before analysis can start"). |
| **Response models** | Every route declares `response_model=` matching the documented success shape in `API_SPEC.md` §6/§8. Never return a bare ORM model instance directly from a router. |
| **Status codes** | Match `API_SPEC.md` §8 exactly per endpoint (e.g., `202 Accepted` for `POST /api/v1/analysis`, not `201`). Do not introduce undocumented status codes. |
| **Error handling** | Business exceptions raised in services are translated to HTTP responses by a single global exception handler (`core/exceptions.py`), not by scattered `try/except HTTPException` blocks in every router. |
| **Background tasks** | FastAPI `BackgroundTasks` (or a task queue, once introduced per `ARCHITECTURE.md` §12) is used for the LLM invocation and PDF generation stages, keeping the request/response cycle fast and matching the async create-then-poll design in `API_SPEC.md` §3. |

```python
# router.py — thin, delegates to service, matches documented status code
@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SuccessEnvelope[AnalysisResponseSchema],
)
async def start_analysis(
    payload: StartAnalysisRequestSchema,
    user: AuthenticatedUser = Depends(get_current_user),
    service: AnalysisService = Depends(get_analysis_service),
) -> SuccessEnvelope[AnalysisResponseSchema]:
    analysis = await service.create_analysis(
        user_id=user.id,
        questionnaire_response_id=payload.questionnaire_response_id,
        uploaded_image_id=payload.uploaded_image_id,
    )
    return success_envelope(AnalysisResponseSchema.from_model(analysis), message="Analysis started.")
```

---

## 6. SQLAlchemy Standards

| Concern | Rule |
|---|---|
| **ORM models** | One model class per table defined in `DATABASE.md` §5, living in that table's owning module (e.g., `Payment` model lives in `modules/payment/model.py`). Column names and types match `DATABASE.md` exactly — this document does not redefine the schema. |
| **Transactions** | Any operation that must be atomic per `DATABASE.md` §8 (most critically: `payments.status = 'succeeded'` + `facial_analyses.is_unlocked = true`) is wrapped in a single explicit transaction/`session.begin()` block in the service layer — never split across two separate commits. |
| **Repository pattern** | Repositories expose intention-revealing methods (`get_by_id`, `get_unlocked_reports_for_user`, `mark_payment_succeeded_and_unlock`), not a generic leaky `query()` method that lets callers build arbitrary SQL. |
| **Session handling** | One request-scoped `AsyncSession` per request, provided via `Depends(get_db_session)`. Sessions are never held open across an external I/O call to Stripe or the LLM — fetch what's needed, release, call out, then re-open a session to persist the result. |
| **Relationships** | Declared explicitly with `relationship()` only where the codebase actually navigates the relationship (e.g., `FacialAnalysis.payments`). Avoid `lazy="joined"` by default; be explicit about eager vs. lazy loading per query to prevent N+1 issues (see §16). |
| **UUID usage** | All primary keys are UUIDs generated via `gen_random_uuid()` at the database level (per `DATABASE.md` §12), never generated in application code, to avoid PK collisions across concurrent requests. |
| **Indexes** | Indexes are defined in Alembic migrations exactly as specified in `DATABASE.md` §9 — no ad hoc indexes added outside a migration, and no index in `DATABASE.md` §9 is skipped. |
| **Soft delete** | Not implemented in Phase 1. `DATABASE.md` §13 (item 9) explicitly leaves retention/soft-delete as an open question — do not add `deleted_at` columns or soft-delete query filters preemptively. If introduced later, it must be a deliberate, documented migration, not an incidental addition. |

```python
# Repository method: intention-revealing, transactional where required
async def mark_payment_succeeded_and_unlock(
    self, payment_id: UUID, webhook_confirmed_at: datetime
) -> None:
    """Atomically confirms a payment and unlocks its analysis.

    Must never be split into two separate commits — see DATABASE.md §8.
    """
    async with self._session.begin():
        payment = await self._get_for_update(payment_id)
        payment.status = PaymentStatus.SUCCEEDED
        payment.webhook_confirmed_at = webhook_confirmed_at
        payment.facial_analysis.is_unlocked = True
        payment.facial_analysis.unlocked_at = webhook_confirmed_at
```

---

## 7. Next.js / Frontend Standards

| Concern | Rule |
|---|---|
| **Server Components** | Default choice for anything that doesn't need interactivity (static page shells, initial report content before client-side unlock checks). Fetch initial data server-side where it doesn't depend on client-only state. |
| **Client Components** | Used only where interactivity, browser APIs, or local state are required (upload dropzone, questionnaire form, checkout button, polling hooks). Marked explicitly with `"use client"` at the smallest possible component boundary, not hoisted to an entire page. |
| **Custom hooks** | All data-fetching and polling logic (e.g., `useAnalysisPolling`, `usePaymentStatus`) is extracted into a hook in the module's `hooks/` folder — components render UI, hooks own state/data logic. |
| **API layer** | Each module's `services/` folder wraps calls to its own endpoints only (e.g., `modules/payment/services/paymentApi.ts` calls only `/api/v1/payments/*`). All requests go through the shared base client in `shared/services/` that unwraps the standard envelope (`API_SPEC.md` §6) and maps errors consistently. |
| **React Query** | Used for all server-state (fetching analysis status, report content, payment status) — never re-implemented ad hoc with `useEffect` + `useState`. Polling endpoints (`GET /api/v1/analysis/{id}`, `GET /api/v1/payments/{id}`) use React Query's `refetchInterval`, not manual `setInterval`. |
| **State management** | Local component/form state via `useState`/`useReducer`. Cross-cutting client state (e.g., current session identity) via React Context, scoped narrowly — no global ad hoc state library unless a genuine cross-module need emerges. |
| **Reusable components** | Anything with no module-specific business meaning (Button, Modal, Spinner, FormField) lives in `shared/components/`. A component with business meaning tied to one module (e.g., `PhotoValidationChecklist`) lives in that module. |
| **Lazy loading** | Route-level code splitting is automatic via the App Router; additionally lazy-load heavy, rarely-needed UI (e.g., the PDF viewer) via `next/dynamic`. |
| **Code splitting** | Avoid importing an entire module's barrel file when only one component is needed — import directly from the specific file to keep bundles lean. |

---

## 8. API Standards

These restate, for implementation clarity, the contract already fixed in `API_SPEC.md`. This section does not redefine any endpoint, field, or status code — see `API_SPEC.md` §7–§13 for the authoritative contract.

| Concern | Rule (per `API_SPEC.md`) |
|---|---|
| RESTful naming | Plural nouns, resource-oriented (`/reports`, `/payments`), already fixed in `API_SPEC.md` §7 |
| HTTP methods | `POST` to create, `GET` to read — no endpoint uses `GET` for a state-mutating action |
| Response envelope | Every response — success or error — uses the exact `{success, message, data}` / `{success, message, errors}` shape from `API_SPEC.md` §6. Implementing this is centralized once in `core/response.py`, never reconstructed per-route |
| Pagination | `page` / `page_size` query params, wrapped list responses (`API_SPEC.md` §8.11) — implemented once in `shared/pagination.py` and reused |
| Filtering/sorting | Only where `API_SPEC.md` defines it; no undocumented filter/sort query params are added ad hoc |
| Validation | Enforced server-side per `API_SPEC.md` §9, never trusted from client-side validation alone |
| Error codes | Machine-readable `errors[].code` values are defined once per exception type (see §9) and reused consistently — never a freeform string that varies by call site |
| Versioning | All routes registered under `/api/v1` prefix at the router-inclusion level in `main.py`, per `API_SPEC.md` §15 |

---

## 9. Validation Standards

- **Never trust client input.** Every field validated server-side regardless of what the frontend already checked — per `ARCHITECTURE.md` §9 and `API_SPEC.md` §14.
- **Backend validation** is layered:
  1. **Schema-level** (Pydantic): type, format, required/optional, basic constraints (e.g., non-empty `responses` object per `DATABASE.md` §5.2's check constraint).
  2. **Business-rule level** (service/validator): cross-field or cross-record rules that a Pydantic schema can't express alone (e.g., "questionnaire must have `completed_at` set," "image must be `validation_status = 'valid'`" — both from `API_SPEC.md` §8.6).
- **Frontend validation** (Zod schemas colocated in each module's `validations/` folder) exists purely for UX responsiveness — it must never be the only validation for anything that reaches the backend.
- **Pydantic** is the single source of truth for backend request/response shapes; do not hand-validate a dict when a Pydantic model can express the same rule declaratively.
- **Zod** schemas on the frontend should mirror the backend's Pydantic rules where both exist, to avoid a form that "passes" client-side and then fails server-side with a confusing round trip.

---

## 10. Error Handling Standards

- **Custom exceptions** per module, defined in that module's `exceptions.py`, inheriting from a shared `AppException` base in `core/exceptions.py`. Example: `QuestionnaireNotCompletedError`, `ImageValidationFailedError`, `PaymentAlreadySucceededError`.
- **Global exception handler**, registered once in `main.py`, catches `AppException` subclasses and maps them to the correct HTTP status + error envelope (per the table in `API_SPEC.md` §10). Unhandled exceptions are caught by a final fallback handler that logs full detail internally and returns a generic `500` envelope — never a raw stack trace to the client.
- **Business exceptions** carry a stable `error_code` attribute used to populate `errors[].code` in the response envelope — this is what lets `API_SPEC.md` §10's codes stay consistent across the whole API.
- **Logging** — every exception handled by the global handler is logged with request context (route, user id if available, exception type) before the client response is sent.
- **User-facing messages** (`message` field in the envelope) are always safe, human-readable, and free of internal detail (no stack traces, no SQL, no internal file paths).
- **Internal error messages/logs** may contain full detail (query, payload, stack trace) but must never contain values excluded per §11 (secrets, raw payment data, raw image bytes).

---

## 11. Logging Standards

| Level | Usage |
|---|---|
| `INFO` | Normal lifecycle events: analysis started/completed, payment checkout created, webhook processed, report downloaded. |
| `WARNING` | Recoverable/expected failure paths: image rejected at validation, payment abandoned, LLM retry triggered. |
| `ERROR` | Unexpected failures requiring investigation: LLM call failed after retry, DB transaction rolled back, Stripe signature verification failed. |
| `CRITICAL` | System-level failures affecting availability: DB connection pool exhausted, LLM runtime unreachable across retries. |

**Audit logging:** Payment state transitions (`pending → succeeded`/`failed`) and report unlock events are always logged at `INFO` with the `facial_analysis_id`/`payment_id`, supporting the auditability goal in `DATABASE.md` §2 and §7.

**Never log sensitive data:**
- No raw image bytes or EXIF data.
- No full `analysis_content` (personal facial characterization) in logs — log the `facial_analysis_id` and status, not the content.
- No Stripe secret keys, webhook signing secrets, session tokens, or raw card/payment data (none of which this system stores per `DATABASE.md` §10, but logging must not introduce it incidentally via a careless `str(payload)`).
- No `users.email` in bulk/aggregate logs; reference by `user_id` instead.

---

## 12. Security Standards

| Concern | Rule |
|---|---|
| **Authentication** | Implemented behind a single `core/security.py` dependency (`get_current_user`) so the eventual confirmed mechanism (per `ARCHITECTURE.md`/`API_SPEC.md` §4, currently an open question) is swapped in one place, not scattered across routers. |
| **Authorization** | Every service method that touches a `user_id`-scoped resource takes the authenticated `user_id` as an explicit parameter and the repository query filters by it — ownership is never checked only in the router and then "trusted" downstream. |
| **Input validation** | See §9. Applied at both the schema and business-rule layer, server-side always. |
| **File upload validation** | Enforced in `modules/image/validator.py` before the file reaches the CV module: type allowlist, size limit, and a basic content sanity check, per `ARCHITECTURE.md` §9. EXIF/GPS metadata is stripped at this same boundary before persistence. |
| **Secrets** | Never hardcoded, never committed. All secrets (Stripe keys, LLM runtime config, DB connection string, session/auth secret) are read from environment variables via `core/config.py`, backed by Replit's secrets manager, per `ARCHITECTURE.md` §9/§11. |
| **Environment variables** | Every config value that differs between environments (local/staging/prod) is an environment variable with a documented `.env.example` entry — never a conditional `if environment == "prod"` branch hardcoding a value. |
| **SQL injection prevention** | All queries go through SQLAlchemy's parameterized query building — no raw string-concatenated SQL anywhere in the codebase, per `DATABASE.md` §8. |
| **XSS** | User-supplied text (e.g., any free-text questionnaire answer echoed back) is always rendered through React's default escaping — never injected via `dangerouslySetInnerHTML` without explicit sanitization. |
| **CSRF** | If cookie-based session auth is the mechanism ultimately confirmed (`API_SPEC.md` §4), CSRF tokens are required on state-changing requests; if a bearer-token scheme is chosen instead, standard CSRF protection is not applicable but token storage must avoid `localStorage` for anything security-sensitive — to be finalized once auth is confirmed. |
| **CORS** | Restricted to the known frontend origin(s) only — no wildcard `*` origin in any environment, including local development against a deployed backend. |
| **Rate limiting** | Applied via `core/rate_limit.py` specifically on `POST /api/v1/analysis` (LLM invocation cost/abuse control) and `POST /api/v1/payments/checkout` (checkout abuse prevention), per `ARCHITECTURE.md` §9. Thresholds are configurable, not hardcoded magic numbers. |
| **Webhook verification** | `POST /api/v1/payments/webhook` verifies `Stripe-Signature` before any processing; verification failure returns `401` and the payload is discarded, never processed "just in case" — per `API_SPEC.md` §8.9. |

---

## 13. AI Module Standards

The AI pipeline is architecturally split into a deterministic stage (MediaPipe + OpenCV) and a generative stage (the open-source LLM) per `ARCHITECTURE.md` §6 — this split must be visible and enforced in the code, not just conceptually true.

- **Separate AI pipeline.** All CV logic lives in `infrastructure/cv_engine.py`; all LLM invocation lives in `infrastructure/llm_client.py`. Neither is called directly from a router — only from `modules/analysis/service.py`, which orchestrates both stages in order.
- **Never mix prompt logic with controllers.** Prompt construction lives in `modules/analysis/mapper.py`, taking structured measurements + questionnaire context as input and returning a fully-formed prompt. Routers never see a prompt string.
- **Prompt templates.** Stored as versioned template files/constants (not inline f-strings scattered through the service), tagged with the `prompt_version` value persisted on `facial_analyses` (`DATABASE.md` §5.4), so a given report's exact prompt version is always traceable per `ARCHITECTURE.md` §15 (item 5).
- **Structured JSON output.** The LLM is always prompted to return the report content in the fixed structured schema (the eleven feature areas defined in `API_SPEC.md` §8.12) — free-form prose output is never accepted as final report content.
- **Retry logic.** One retry with backoff on LLM timeout or malformed response, per `ARCHITECTURE.md` §10. After the second failure, the analysis is marked `failed` and surfaced to the client as such — no silent infinite retry loop, no partial/garbled content ever persisted as if it were valid.
- **Validation of AI output.** Every LLM response is parsed and validated against the report schema (via a Pydantic model) before being persisted to `facial_analyses.analysis_content`. A response that fails schema validation is treated as a pipeline failure, not "close enough."
- **Never trust LLM output directly.** No LLM output is ever interpolated into a subsequent prompt, a file path, a database query, or rendered as raw HTML without validation/escaping. Treat LLM output with the same suspicion as any other untrusted external input.

---

## 14. File Upload Standards

- **Validation** happens at the `modules/image` boundary before any file reaches storage or the CV module: MIME type allowlist, size limit (bounds to be confirmed per `API_SPEC.md` §16 item 2, but always enforced once set), and a basic content/face-detectability sanity check.
- **Temporary files.** Any file written to local/ephemeral disk during processing is written to a dedicated temp directory and explicitly deleted in a `finally` block — never left to accumulate.
- **Storage.** All persisted files (uploaded images, generated PDFs) go through the `infrastructure/storage/` adapter, never written directly to an ad hoc path from inside a module. This keeps the Replit-native-vs-object-store decision (`ARCHITECTURE.md` §15 item 3) a one-file change when resolved.
- **Cleanup.** Rejected uploads are still persisted with `validation_status = 'rejected'` per `DATABASE.md` §5.3 (for audit/UX purposes) — "cleanup" here means temp/working files, not the persisted record itself, which is never silently deleted.
- **Image validation.** EXIF/GPS metadata stripped at upload time, before persistence, per `ARCHITECTURE.md` §9. No raw image bytes are ever logged (§11) or returned in an API error message.

---

## 15. Testing Standards

| Test type | Scope | Location |
|---|---|---|
| **Unit tests** | A single service/repository/validator method in isolation, with all dependencies mocked. | `tests/unit/modules/<module>/` |
| **Integration tests** | A module's service + repository against a real (test) database, verifying the transactional/integrity rules in `DATABASE.md` §8 (e.g., payment success + unlock in one transaction). | `tests/integration/modules/<module>/` |
| **API tests** | Full request → response cycle through the FastAPI test client, verifying status codes and envelope shape match `API_SPEC.md` §8 exactly. | `tests/integration/modules/<module>/test_router.py` |
| **Repository tests** | Query correctness against a test database — especially the ownership-scoping and unique-constraint behavior in `DATABASE.md` §5. | `tests/integration/modules/<module>/test_repository.py` |
| **Service tests** | Business-rule enforcement (e.g., "cannot start analysis on an incomplete questionnaire") with repositories mocked. | `tests/unit/modules/<module>/test_service.py` |

**Naming convention:** `test_<unit_of_work>_<condition>_<expected_outcome>`, e.g. `test_create_analysis_incomplete_questionnaire_raises_error`.

**Coverage goals:** Minimum 80% line coverage on `modules/` and `core/`; 100% coverage on the payment-webhook idempotency path and the report-unlock transaction specifically, given their integrity criticality per `DATABASE.md` §8. Coverage on `infrastructure/` adapters is lower-priority relative to correctness-critical business logic, but external calls (Stripe, LLM, storage) must always be tested via mocks/fakes, never live calls in CI.

---

## 16. Performance Standards

- **Pagination** on every list endpoint (`GET /api/v1/reports`) per `API_SPEC.md` §8.11 — never return an unbounded result set.
- **Caching** applied to genuinely static content only (the questionnaire structure served by `GET /api/v1/questionnaire`) — never cache anything containing `analysis_content` or payment state, where staleness would violate the payment-gate invariant.
- **N+1 query prevention.** Any list endpoint that includes related data (e.g., a future report list showing payment status) must use explicit eager loading (`selectinload`/`joinedload`) rather than triggering a query per row.
- **Lazy loading (frontend).** Heavy, rarely-used UI (PDF viewer, any future admin/chat UI) is code-split via `next/dynamic`.
- **Streaming.** Large downloads (the generated PDF, if returned as a binary rather than a signed URL — see `API_SPEC.md` §16 item 10) are streamed, not loaded fully into memory before responding.
- **Background jobs / async processing.** The LLM invocation and PDF generation are the two stages explicitly flagged in `ARCHITECTURE.md` §12 as candidates to move off the synchronous request path — implemented today via `BackgroundTasks`/polling, structured so a future queue (Redis-backed, per `ARCHITECTURE.md` §12) can be substituted without changing the public API contract.

---

## 17. Code Review Checklist

Before approving any PR, confirm:

- [ ] Code lives in the correct module/folder per §2 — no layer-first leakage.
- [ ] Naming matches §3 and matches the fixed names in `DATABASE.md`/`API_SPEC.md` exactly where applicable.
- [ ] No duplicated logic — shared behavior extracted to `core`/`shared`.
- [ ] Unit + integration tests included and passing, meeting the coverage bar in §15.
- [ ] Server-side validation present for every new input (§9) — not just a frontend check.
- [ ] Logging present at the correct level (§11), with no sensitive data logged.
- [ ] Error handling uses custom exceptions + the global handler (§10) — no raw `HTTPException` scattered in services.
- [ ] Security checklist reviewed (§12): ownership checks, secrets handling, input validation, rate limiting where applicable.
- [ ] Any transactional invariant from `DATABASE.md` §8 (e.g., payment + unlock) is provably atomic in the diff.
- [ ] Documentation updated — docstrings, README, or an ADR if an implementation-level decision was made (§18).
- [ ] No endpoint, field, or table was invented, renamed, or redesigned outside what `API_SPEC.md`/`DATABASE.md` already define — if a gap was found, it's flagged as an open question, not silently resolved by the PR.

---

## 18. Documentation Standards

- **Docstrings** on every public function/class per §4 — this is the primary documentation mechanism for business logic, kept next to the code it describes.
- **README** per module is optional but encouraged for any module with non-obvious orchestration (e.g., `modules/analysis/README.md` briefly describing the CV → LLM handoff) — kept short, pointing back to `ARCHITECTURE.md` §6 rather than re-explaining it.
- **Architecture comments** are used sparingly, only to explain *why* a piece of code exists in a non-obvious form (e.g., "// transaction wraps both writes — see DATABASE.md §8, must not be split"). They cite the source document rather than restating business rationale inline.
- **API documentation** is generated from FastAPI's OpenAPI schema (via the Pydantic response/request models already required in §5) — this must stay in sync with `API_SPEC.md` by construction, since the schemas are the same objects used to build the contract.
- **Avoid unnecessary comments.** A comment restating what the code obviously does ("# increment counter") is not documentation and should be removed in review.
- **Self-documenting code** is the default expectation — clear names and small functions (§4) should make most comments unnecessary; comments exist for the *why*, not the *what*.

---

## 19. Anti-Patterns (Forbidden)

The following are explicitly disallowed in this codebase. A PR exhibiting any of these should be requested for changes, not merged with a follow-up ticket.

| Anti-pattern | Why it's forbidden here |
|---|---|
| **Fat controllers / business logic inside routers** | Breaks the router/service separation in §5 and makes logic untestable without spinning up HTTP. |
| **SQL inside controllers** | Violates the repository pattern in §6; routers must never see a `Session` or raw query. |
| **Global mutable state** | Creates race conditions under concurrent requests and breaks the stateless-backend assumption needed for future horizontal scaling (`ARCHITECTURE.md` §12). |
| **Hardcoded secrets** | Direct security violation of §12; also blocks safe environment promotion (local → staging → prod). |
| **Magic numbers** | E.g. a raw `413` size threshold inline in a validator instead of a named `MAX_UPLOAD_SIZE_BYTES` constant in config. |
| **Duplicate validation logic** | The same rule (e.g., "image must be valid before analysis") re-implemented in two services instead of one shared validator/service call — creates drift risk. |
| **Large files (>500 lines)** | Signals a module boundary or single-responsibility violation — split, per §4. |
| **Large functions (>50 lines)** | Same — decompose into named helpers. |
| **Circular dependencies** | Between modules, or between `core`/`shared` and a module — breaks the independence goal in §2. |
| **Splitting an atomic DB write across two commits** | Directly violates the `DATABASE.md` §8 integrity rule for payment + unlock; the single most critical anti-pattern in this system. |
| **Trusting LLM output without schema validation** | Violates §13; can persist malformed or unsafe content as if it were a valid report. |
| **Client-asserted payment state** | No endpoint may accept "payment succeeded" from the frontend — only the verified Stripe webhook may set `is_unlocked`, per `API_SPEC.md` §8.9. |

---

## 20. Git Standards

| Concern | Rule |
|---|---|
| **Branch naming** | `type/short-description`, where `type` ∈ `feature`, `fix`, `chore`, `refactor`, `docs`, `test` — e.g., `feature/report-download-endpoint`. |
| **Commit messages** | Conventional Commits format: `type(scope): summary` — e.g., `fix(payment): prevent duplicate webhook unlock`. Scope should match the module name where applicable. |
| **Pull requests** | One feature/fix per PR, scoped to a single module where possible (matches the "one feature at a time" AI-assisted workflow in §21). PR description references the relevant section of `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` being implemented. |
| **Code reviews** | At least one approval required before merge; the checklist in §17 is the review baseline. |
| **Merge strategy** | Squash-merge to `main`, keeping history linear and each merged commit traceable to one PR/feature. |
| **Version tags** | SemVer (`vMAJOR.MINOR.PATCH`), tagged at each deployable milestone (e.g., `v1.0.0` for the Phase 1 MVP handoff). |

---

## 21. AI-Assisted Development Guidelines (Claude Code / Cursor / Copilot)

This project is explicitly expected to be developed with AI coding assistants. The following practices keep AI-generated contributions safe and consistent with the rest of this document:

- **One feature at a time.** Scope a single AI session to one module or one endpoint (e.g., "implement `POST /api/v1/payments/checkout` per API_SPEC.md §8.8") rather than "build the payment module," which invites scope drift.
- **Small, specific prompts.** Point the assistant at the exact section of `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` relevant to the task rather than the whole document set, keeping its working context focused and reducing the chance of it inventing unspecified behavior.
- **One PR per feature.** Mirrors §20 — makes AI-generated diffs reviewable at the same granularity as human-authored ones.
- **Review generated code — never blindly accept.** Every AI-generated change goes through the full checklist in §17, with particular attention to the transactional/security rules in §6/§12, which are the easiest to silently violate.
- **Keep context small and module-scoped.** Ask the assistant to work within one `modules/<name>/` folder at a time; cross-module changes should be reviewed manually for boundary violations (§2's "no cross-module repository/model imports" rule).
- **Follow module boundaries strictly.** If an AI assistant proposes a shortcut that reaches into another module's repository or model directly, reject it — regardless of how much simpler it looks — and route the interaction through that module's service instead.
- **Never let an assistant invent scope.** If a prompt would require the assistant to guess at something explicitly marked as an Open Question in `ARCHITECTURE.md` §15, `DATABASE.md` §13, or `API_SPEC.md` §16, stop and get the question resolved by a human first — do not let the assistant pick a default silently.
- **Treat AI output like junior-engineer output.** Fast, often correct, but always reviewed against this document before merge — the standards in this file apply identically regardless of who or what wrote the code.

---

*This document should be revisited whenever `ARCHITECTURE.md`, `DATABASE.md`, or `API_SPEC.md` change, and again before Phase 2 implementation begins.*
