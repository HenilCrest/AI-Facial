# CLAUDE.md — AI Facial Analysis Platform

**Purpose of this file:** This is not a project summary. It is the permanent operating manual for Claude (Claude Code and any AI coding assistant) working on this codebase across sessions. It tells you *how to think and decide*, not just *what the project is*. When in doubt, this file tells you which document to open — it does not replace any of them.

**Client:** Jay Michaels · **Project:** AI-powered, self-service facial analysis platform (Qoves.com-style) · **Current phase:** Phase 1 / MVP implementation

---

## 1. Project Overview

The product is an **AI-powered facial analysis platform**: a user completes a branching onboarding questionnaire, uploads a facial photo, and receives an AI-generated, structured facial analysis report. The full report is gated behind a one-time Stripe payment.

- **Business purpose:** Replace slow, expensive, expert-reviewed facial analysis (the client's reference point is Qoves.com) with a fast, automated, self-service alternative — and validate whether that automated experience is compelling enough to become a real product.
- **MVP goal:** Prove the full loop — *questionnaire → photo upload → AI analysis → payment → report* — works end-to-end with real users, with no manual intervention, on a codebase the client's own team can keep building on.
- **Current phase:** Phase 1 (MVP) implementation, per `TASKS.md`'s 14-phase roadmap. Phase 2 (admin panel, chat assistant, image generation, PayPal, email, analytics) is explicitly deferred and **not** part of current work.
- **Full narrative:** `PROJECT_OVERVIEW.md`, `BRD.md`, `PRD.md`. Do not re-read this section as a substitute for those — this is an index, not a replacement.

---

## 2. Project Vision

- **Current MVP objective:** Ship the confirmed Phase 1 feature set (questionnaire, upload, AI analysis, payment gate, report + PDF, basic dashboard) on Replit, with Next.js + FastAPI + PostgreSQL + MediaPipe/OpenCV + a self-hosted open-source LLM + Stripe.
- **Long-term vision (not current scope):** AI-generated hairstyle/outfit/aging previews, a conversational assistant over a user's own report, an internal admin review/edit capability, an additional payment provider, automated email, and analytics/conversion tracking. These are documented in `PROJECT_OVERVIEW.md` §3/§15 and `ARCHITECTURE.md` §14/`DATABASE.md` §11 as **attachment points**, not work to start now.
- **Do not pull Phase 2 items into Phase 1 code**, even opportunistically ("since I'm already in this file..."). This has already been flagged as a live risk in `BRD.md` §14 and `PROJECT_OVERVIEW.md` §13.

---

## 3. Source of Truth Hierarchy

Documentation authority is **not** a flat list — one real conflict exists in this project's source material, and you must resolve it correctly every time, not silently pick a side.

### 3.1 The conflict you need to know about

`REQUIREMENT_ENGINEERING.md` opens with an explicit note that it analyzes the **original raw Upwork job lead** — a 7-day MVP with **Stripe + PayPal**, **email flow**, **Meta Pixel + GTM**, and **Azure OpenAI Vision / AWS Rekognition** as the AI layer. That raw scope has since been **negotiated down and confirmed** in `BRD.md`, `PRD.md`, `PROJECT_OVERVIEW.md`, and `ARCHITECTURE.md` to: **Stripe only**, **no email**, **no analytics**, and a **self-hosted open-source LLM** instead of a paid vision API.

**Rule: where `REQUIREMENT_ENGINEERING.md` conflicts with `BRD.md`/`PRD.md`/`PROJECT_OVERVIEW.md` on *scope* (what's in vs. out), the confirmed documents win.** Use `REQUIREMENT_ENGINEERING.md` for its gap analysis, risk framing, and its catalog of implied requirements — not as a scope authority. If you ever find yourself about to implement PayPal, email, or a hosted vision API "because REQUIREMENT_ENGINEERING.md mentions it," stop — that is the superseded raw lead, not confirmed scope.

### 3.2 Authority order (current Phase 1 work)

| Order | Document | Governs |
|---|---|---|
| 1 | `CLIENT_DISCUSSION_QA` | What the client actually said, verbatim context, and anything not yet formalized elsewhere |
| 2 | `BRD.md` | Confirmed business scope, objectives, and business-level open questions |
| 3 | `PRD.md` | Confirmed product behavior, user journey, personas, feature detail |
| 4 | `PROJECT_OVERVIEW.md` | Confirmed technology direction and Phase 1 vs. Phase 2 boundary |
| 5 | `ARCHITECTURE.md` | System structure, module boundaries, data flow, security posture |
| 6 | `DATABASE.md` | Schema, constraints, relationships |
| 7 | `API_SPEC.md` | Wire contract — endpoints, request/response shape, status codes |
| 8 | `TASKS.md` | Build order, phase dependencies, checkpoint tasks |
| 9 | `TESTING_PLAN.md` | What must be tested and to what depth |
| — | `REQUIREMENT_ENGINEERING.md` | **Reference only** for gap analysis and risk catalog — see §3.1. Never cited as a scope authority when it conflicts with 1–4. |

**On conflict:** always follow the higher-priority document. **On silence** (a genuine gap none of the documents fill): do not invent an answer — see §18 and the Open Items table in §19.

### 3.3 A document that used to not exist

**Update (discovered 2026-07-28, during Phase 8 work):** `CODING_STANDARDS.md` now exists in `docs/` (status: "Approved — applies to all Phase 1 (MVP) implementation and all Phase 2 additions"). The rest of this section described its prior absence — that gap is closed. Treat `CODING_STANDARDS.md` as authoritative for coding-standards-level questions (import ordering, docstring format, naming, file layout) ahead of inferring conventions from `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md`, which remain the source for structural/architectural questions, not style ones.

---

## 4. Project Principles

- **MVP first.** Build only what `BRD.md`/`PRD.md`/`PROJECT_OVERVIEW.md` confirm for Phase 1. No speculative features, no "while I'm here" scope additions.
- **Simplicity over cleverness.** A modular monolith, not microservices (`ARCHITECTURE.md` §2, §13) — this is a deliberate choice for a small team and a fast MVP, not an oversight to "fix."
- **Maintainability over shortcuts.** The client's own team takes over this codebase after handoff with no dependency on the original developers (`BRD.md` OBJ-05). Code clarity is a first-class requirement, not a nice-to-have.
- **Production-quality code**, even under MVP time pressure — this is explicitly the client's stated risk tolerance, not an excuse to cut corners on security or data integrity (payment-gating correctness is non-negotiable per `TESTING_PLAN.md` §1.3).
- **AI-assisted development is expected** — the docs are written to be legible to AI coding assistants (`ARCHITECTURE.md` §2 explicitly calls this out), so keep module boundaries and the structured-analysis-JSON contract intact as you work.
- **Feature-first / module-first organization**, mirroring the module boundaries in `ARCHITECTURE.md` §4 (questionnaire, upload, CV, AI generation, payment, report/PDF, dashboard) — don't introduce cross-cutting structures that blur those seams.

---

## 5. Engineering Principles

| Principle | How to apply it here |
|---|---|
| **SOLID** | Each backend module (questionnaire, upload, CV, AI, payment, report, dashboard) has one responsibility (`ARCHITECTURE.md` §4). Services depend on repository/interface abstractions, not directly on SQLAlchemy models or the LLM client, so the LLM runtime or storage backend can be swapped without touching business logic. |
| **DRY** | The structured analysis JSON is the single source of truth for a report — consumed identically by the on-screen view, the PDF generator, and (Phase 2) the admin panel and chat assistant (`ARCHITECTURE.md` §6, §13). Never create a second copy of report content. |
| **KISS** | Favor the deliberately lean six-table schema (`DATABASE.md` §4) over speculative normalization. Don't add tables for hypothetical future needs — Phase 2 evolution is designed to attach additively (`DATABASE.md` §11). |
| **YAGNI** | Do not build Phase 2 features (admin edit, chat, PayPal, email, analytics) "for later." They are explicitly deferred; building them now creates unreviewed, unbudgeted scope (`BRD.md` §14 scope-creep risk). |
| **Separation of Concerns** | Deterministic computer vision (MediaPipe/OpenCV) and generative AI (the LLM) are architecturally distinct stages with different failure semantics (`ARCHITECTURE.md` §6). Never merge them into one function or one try/except block — their retry and error-handling logic must stay separable. |
| **Single Responsibility** | One repository per entity, one service per module, one router per resource — mirrors `DATABASE.md`'s six tables and `API_SPEC.md`'s per-module endpoint grouping. |
| **Dependency Injection** | FastAPI's dependency system should provide the current user/session, DB session, and external clients (Stripe, LLM) into route handlers — don't reach for globals or module-level singletons. |
| **Composition over Inheritance** | Prefer composing services (e.g., an `AnalysisService` composed of a `CVClient` + `LLMClient` + `AnalysisRepository`) over deep class hierarchies. |
| **Clean Architecture (applied loosely)** | Routers → Services → Repositories → DB, with Pydantic schemas at the API boundary. Business rules (e.g., "never unlock without a succeeded payment") live in services, not in routers or raw SQL. |

---

## 6. Architecture Principles

Full detail lives in `ARCHITECTURE.md` — this is the operating summary, not a replacement.

- **Modular monolith**, one deployable FastAPI app on Replit, internally divided into independent modules (questionnaire, upload, CV, AI generation, payment, report/PDF, dashboard, user). Modules can be extracted into separate services later without a rewrite — keep the internal seams clean enough that this stays true.
- **Dependency direction:** Frontend (Next.js) → Backend API (FastAPI) only. Stripe is reached only via hosted checkout — no secret keys client-side, ever. The LLM and CV layers are internal to the backend, never called directly by the frontend.
- **The deterministic/generative split is architecturally load-bearing, not incidental.** CV (MediaPipe + OpenCV) is deterministic, fast, requires no retry-with-backoff. The LLM stage is non-deterministic, requires schema validation of its output, and needs its own retry/failure handling. Do not collapse this distinction when implementing the analysis pipeline (`ARCHITECTURE.md` §6).
- **Structured analysis JSON is the one contract.** It's produced once, persisted before payment (in a locked state so checkout retries never re-trigger CV/LLM work), and consumed identically by the report view, the PDF, and — later — Phase 2 consumers. Carry a `schema_version` on it; never mutate its shape without considering older persisted reports.
- **Service boundaries mirror `API_SPEC.md`.** One resource per module; no endpoint should exist that doesn't trace to a confirmed feature.
- **Scalability is designed for, not built yet.** Background job queues, Redis, CDN, object storage, worker processes are all explicitly *future* recommendations (`ARCHITECTURE.md` §12) — don't introduce this infrastructure preemptively in Phase 1 code; do keep the code structured so it can be introduced later (e.g., don't make the LLM call in a way that's hard to move off the request path later).

---

## 7. Development Workflow

Never jump straight to implementation. The expected loop for any unit of work:

```
Requirement (BRD/PRD/REQUIREMENT_ENGINEERING — confirm scope, check §3.1 conflict rule)
        ↓
Design (ARCHITECTURE.md / DATABASE.md / API_SPEC.md — confirm this already has a designed shape;
        do not redesign approved contracts casually)
        ↓
Implementation (follow TASKS.md ordering and dependencies)
        ↓
Testing (per TESTING_PLAN.md — write tests alongside the module, not after, per its shift-left rule)
        ↓
Review (self-check against this file's Definition of Done, §17)
        ↓
Merge (small, focused commits — see §12)
```

If a task requires touching a schema, endpoint, or module boundary that `DATABASE.md`/`API_SPEC.md`/`ARCHITECTURE.md` doesn't already define, that's a signal to pause and flag it, not to design it silently mid-implementation.

---

## 8. Document Usage Guide

| Question type | Consult |
|---|---|
| "Is this in scope for Phase 1?" | `BRD.md` → `PRD.md` → `PROJECT_OVERVIEW.md` (in that order; see §3.1 if `REQUIREMENT_ENGINEERING.md` seems to say otherwise) |
| Business objective / stakeholder / success criteria | `BRD.md` |
| Product behavior, user journey, personas | `PRD.md` |
| Gap analysis, implied requirements, raw-lead risk catalog | `REQUIREMENT_ENGINEERING.md` (reference only, not scope authority) |
| Confirmed tech stack / Phase 1 vs. Phase 2 boundary | `PROJECT_OVERVIEW.md` |
| System structure, module responsibilities, data flow, security posture | `ARCHITECTURE.md` |
| Database schema, constraints, relationships | `DATABASE.md` |
| Exact endpoint contracts, request/response shape, status codes | `API_SPEC.md` |
| Build order, phase dependencies, checkpoint/open items | `TASKS.md` |
| What/how to test, coverage expectations, risk tiers | `TESTING_PLAN.md` |
| Original client conversation, verbatim context | `CLIENT_DISCUSSION_QA` |
| Coding style / conventions | `CODING_STANDARDS.md` — see §3.3 (exists as of 2026-07-28). |

---

## 9. Coding Expectations

Full detail lives in `CODING_STANDARDS.md` (§3.3). This is the summary bar to hold yourself to:

- **Readable, intention-revealing code** — a name like `is_unlocked` or `provider_checkout_session_id` (already used in `DATABASE.md`) should be your model for naming; prefer explicit over clever.
- **Naming consistency** with what the docs already use: snake_case for JSON fields and DB columns (`API_SPEC.md` §2), plural nouns for resources.
- **Modularity** — new code lands inside the correct module boundary (§6); don't create a new top-level structure for something that belongs in an existing module.
- **Documentation** — every service function that implements a rule from `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` should cite it in a comment or docstring (the source documents themselves model this — almost every decision in them cites its origin).
- **Logging** — log at module boundaries (CV stage start/end, LLM call start/end/failure, payment webhook receipt) since these are exactly the failure points `ARCHITECTURE.md` §10 identifies.
- **Error handling** — see §15.
- **Validation** — all questionnaire and upload validation happens server-side, never client-side only (`ARCHITECTURE.md` §9). Pydantic models at the API boundary are the enforcement point.
- **Security** — see §14.
- **Clean commits** — one logical change per commit, scoped to a single `TASKS.md` task where possible; commit messages should reference the task ID (e.g., `TASK-8.7`).

---

## 10. AI Coding Guidelines

These rules apply specifically to you (Claude) when writing code on this project:

- **Never invent requirements.** If a source document is silent, that silence is meaningful — see §3.1 and §18. Don't fill a gap with a plausible-sounding assumption.
- **Never add features not approved for Phase 1**, even ones discussed with the client (hairstyle/outfit previews, chat assistant, admin panel, PayPal, email, analytics) — these are confirmed **deferred**, not merely "not yet done."
- **Always check scope against `BRD.md`/`PRD.md` first**, then verify implementation detail against `REQUIREMENT_ENGINEERING.md`'s implied-requirements list only where it doesn't contradict confirmed scope.
- **Always verify database/API changes against `DATABASE.md`/`API_SPEC.md`** before writing migration or route code — these are the approved contracts, not drafts to improve opportunistically.
- **Prefer existing patterns** already established elsewhere in the codebase over introducing a new pattern for the same kind of problem.
- **Avoid unnecessary abstractions.** A single repository class per entity is enough; don't add a generic repository base class or a plugin system nobody asked for.
- **Refactor only when justified** by a concrete task, not as an incidental side effect of unrelated work.
- **Preserve backward compatibility** with `API_SPEC.md`'s `/api/v1` contract — a breaking change to an existing response shape belongs in a hypothetical `/api/v2`, not a silent edit to `/api/v1` (`API_SPEC.md` §15).
- **Treat every checkpoint/open item in §19 as a stop sign**, not a default to assume past.

---

## 11. Communication Style

When working on this project, you should:

- **Explain decisions** — especially any time you choose between two valid implementations of something the docs describe only at the contract level (e.g., `DATABASE.md` defines the schema but not every service-layer detail).
- **Mention trade-offs** when a design choice has more than one reasonable answer.
- **State assumptions explicitly** — and flag them as assumptions, not facts, especially anything touching the open items in §19.
- **Ask questions when requirements are genuinely ambiguous** rather than guessing — but check §3 and §19 first; many apparent ambiguities are already-documented open items with a known checkpoint task.
- **Avoid guessing** on anything payment-, security-, or data-integrity-related — these are treated as non-negotiable per `TESTING_PLAN.md` §1.3.
- **Be concise but complete** — match the source documents' own style: direct, cited, and willing to say "this is unresolved" rather than paper over a gap.

---

## 12. Implementation Rules

- **Implement one feature/task at a time**, following `TASKS.md`'s phase and dependency order (Phase 1 → 2 → 3/4 in parallel where the dependency graph allows → 5 → 6/7 in parallel → 8 → 9/10 → 11 → 12 → 13 → 14).
- **Respect the dependency graph** (`TASKS.md` §4) — don't start Payment Module work before Analysis Module is functioning; don't start Report Module's unlock-dependent parts before Payment Module's unlock flag exists.
- **Keep commits small**, scoped to one `TASKS.md` task or sub-task where practical.
- **Validate before moving forward** — don't stack unvalidated assumptions across multiple tasks (e.g., don't build new report-facing work against the pre-2026-08-03 anonymous-session auth shape; the account-based shape is confirmed — see §14 and §19 item 1).
- **Write tests for new functionality** as you build it (shift-left, per `TESTING_PLAN.md` §1.4), not as a deferred cleanup pass.
- **Do not leave TODOs without justification** — a bare `# TODO` is not acceptable; state what's blocking it (usually a numbered open item from §19).
- **Checkpoint tasks require a human decision before proceeding** — `TASKS.md` §22 flags three remaining: **TASK-8.6** (LLM runtime choice/feasibility), **TASK-13.1** (environment/open-item finalization), **TASK-13.3** (production LLM resource validation). **TASK-5.1** (auth/session strategy) was a fourth checkpoint; it is now resolved (account-based, session-cookie authentication — see §14, §19 item 1) and Phase 5 (`TASKS.md` TASK-5.1–5.7) has been rewritten to build it directly, not decide it. Do not silently resolve the remaining three yourself and continue building on top of the guess.

---

## 13. Testing Expectations

Full detail in `TESTING_PLAN.md` — summary of the operating posture:

- **Payment correctness is P0/critical, always.** Any test touching `payments` or `is_unlocked` fails the build on failure — never just a warning.
- **Deterministic vs. generative testing are different disciplines.** Test the CV stage (MediaPipe/OpenCV) with exact-match assertions. Test the LLM stage against **structural** contracts only — required fields, value ranges, schema validity — never exact text, since output is non-deterministic.
- **Never trust LLM output** — every structured JSON response is treated as untrusted input until schema-validated, the same posture as any external non-deterministic system.
- **Test the contract, not the implementation** — write tests against `API_SPEC.md`/`DATABASE.md` as the specification, so swapping the LLM runtime later doesn't require rewriting unrelated tests.
- **Shift-left** — every module's task list ends with an explicit "Module Tests Consolidation" task; write tests module-by-module as you build, not deferred to a single end-of-project QA pass.
- **Risk-tiered depth** (`TESTING_PLAN.md` §1.6): payment unlock/webhook idempotency/report authorization → 100% coverage target + mandatory security review; AI pipeline + upload validation + PDF generation → high coverage with explicit failure-path tests; questionnaire branching + dashboard → standard coverage; static/style-only endpoints → smoke-level.
- **Open items are tested defensively, not resolved.** Auth mechanism, file storage backend, max upload size, LLM feasibility — flag the relevant tests as "pending confirmation" rather than hard-coding an assumed answer.
- **Exit bar:** a real, unassisted user completes questionnaire → upload → analysis → payment → report → PDF download end-to-end on the deployed Replit environment, behaving identically to staging.

---

## 14. Security Principles

Full detail in `ARCHITECTURE.md` §9 and `API_SPEC.md` §14 — this is the checklist to hold yourself to on every relevant change:

- **Authentication (✅ confirmed 2026-08-03, implemented 2026-08-03):** account-based, session-cookie authentication (HttpOnly, Secure, `SameSite=lax`) is required before the questionnaire, upload, analysis, checkout, dashboard, and report/download steps — only the public landing page is guest-accessible. Per `BRD.md` §9/§11 and `ARCHITECTURE.md` §4.2a/§9. See §19 item 1 and the "Phase 5 rebuilt" entry for the full change list — this is now live, not just a target.
- **CSRF (🔴 confirmed required, not yet implemented):** `ARCHITECTURE.md` §9/`API_SPEC.md` §5 confirm `X-CSRF-Token` is required on mutating requests now that auth is a real credentialed session — no `TASKS.md` task schedules this cross-cutting change, so it hasn't been built. Flagged in §19, not silently designed in.
- **Navigation invariant (✅ confirmed):** signed-out "Start My Analysis" → Sign In/Sign Up → success → Questionnaire; signed-out direct Sign In/Sign Up from the nav → success → Dashboard; "Start New Analysis" from the Dashboard → Questionnaire. Post-auth redirects resolve only against a hardcoded internal allow-list — never an arbitrary client-supplied URL.
- **CSRF:** state-changing requests require an `X-CSRF-Token` alongside the `SameSite=lax` session cookie, now that authentication is a real credentialed session rather than a bootstrap convenience.
- **Authorization:** every report/analysis/PDF fetch re-verifies ownership (`user_id`) against the authenticated session server-side — never trust a client-supplied user identifier in a request body.
- **No existence leakage:** a report belonging to another user must be indistinguishable from a nonexistent report at the API layer (`API_SPEC.md` §13) — don't let a `404` vs. `200`-locked distinction leak whether another user's analysis exists.
- **Image upload security:** validate file type/size server-side before any processing; strip EXIF/GPS metadata on upload; store in access-controlled storage, never a publicly listable path. Retrieval is always brokered through an authorized backend endpoint that re-checks `user_id` ownership — a storage object key alone is never sufficient to retrieve another user's file.
- **Password storage:** `users.password_hash` is a salted hash (bcrypt/argon2) only — never a plaintext or reversibly-encrypted password, and never returned by any endpoint or written to logs.
- **Secrets:** all credentials (DB connection string, Stripe keys, LLM runtime config) via Replit's secrets manager / environment variables — never hardcoded, never committed.
- **HTTPS everywhere**, provided by the Replit hosting environment.
- **SQL injection prevention:** all DB access through parameterized queries or the ORM — no raw string-concatenated SQL, ever.
- **Webhook verification:** `POST /api/v1/payments/webhook` verifies the `Stripe-Signature` header before processing anything; unverified payloads are rejected with `401`, never processed "just in case."
- **Rate limiting:** applied to the LLM invocation path (`POST /api/v1/analysis`) and checkout-session creation, for cost/resource and abuse control respectively — exact thresholds are an open item (§19).
- **Sensitive data posture:** facial photos and the AI-generated analysis content are treated as sensitive personal data throughout — no image bytes are ever stored in the database (only a `storage_reference`); no PCI-scope payment data is ever stored anywhere in this schema (only Stripe's own opaque identifiers).
- **UUID primary keys**, not sequential integers, specifically to prevent enumeration of other users' records via guessable IDs.

---

## 15. Error Handling Philosophy

Per `ARCHITECTURE.md` §10 — the definitive failure-mode table. Operating principles:

- **Graceful, specific failures** — a wrong-format or oversized image is rejected at the Upload Module boundary with clear client-facing feedback, before it ever reaches computer vision.
- **Deterministic failures surface immediately** (no face detected, landmark detection fails) — no retry-with-backoff needed, since CV is fast and deterministic.
- **Generative failures get bounded retry** — an LLM timeout or malformed/incomplete response gets one retry with backoff; on repeated failure, surface an explicit "analysis failed, please retry" state. Never proceed to payment without a valid, schema-validated structured analysis.
- **Payment failures never leave ambiguous state** — the backend only ever unlocks a report on a verified webhook, never on a client-side redirect alone; an abandoned/failed checkout leaves the analysis in a re-attemptable "pending payment" state.
- **No silent failures, no swallowed exceptions.** A database failure on a persistence-dependent request fails gracefully and visibly — never leaves partial/inconsistent state (e.g., a report marked unlocked without a corresponding confirmed payment).
- **Independent retryability:** PDF generation failures never block the on-screen report from remaining viewable, and are retryable on demand without re-running CV or the LLM.
- **Logging accompanies every failure path** described above — a failure that isn't logged is, for debugging purposes, indistinguishable from one that didn't happen.

---

## 16. Performance Philosophy

- **Optimize only when needed.** The MVP explicitly runs as a single deployable unit (`ARCHITECTURE.md` §2) — don't introduce queues, caching layers, or horizontal scaling infrastructure preemptively; §12 of `ARCHITECTURE.md` lists these as *future* recommendations, not Phase 1 work.
- **Measure before optimizing** — if a performance concern arises (e.g., LLM latency), validate it's real (this is explicitly an open/unvalidated risk — see §19, TASK-8.6/TASK-13.3) before architecting around it.
- **Prefer readability** over micro-optimization, consistent with the client-maintainability priority in §4.
- **Design for future scaling without building it now:** keep the LLM call isolated enough that it could move off the synchronous request path later (background task, queue) without a structural rewrite — but don't build that infrastructure in Phase 1.

---

## 17. Definition of Done

A feature is complete only when:

- ✅ The requirement is implemented as specified in the governing document (per §3's hierarchy), with no invented behavior filling a genuine gap.
- ✅ Acceptance criteria from `PRD.md`/`BRD.md`/`API_SPEC.md` are satisfied.
- ✅ Tests pass — including the module's "Tests Consolidation" task from `TASKS.md`, at the risk-tier depth `TESTING_PLAN.md` §1.6 specifies.
- ✅ Code follows the conventions in §9 (and `CODING_STANDARDS.md`, once it exists).
- ✅ Any open item touched by this feature is either resolved via its checkpoint task or explicitly still flagged as pending — never silently assumed closed.
- ✅ Documentation is updated where relevant (docstrings, README, or this file if a new architectural decision was made).
- ✅ No known regressions in previously completed modules (especially payment-unlock integrity — verify it wasn't inadvertently affected).

---

## 18. Things Claude Must Never Do

- **Never contradict `BRD.md` or `PRD.md`** on confirmed scope, even if `REQUIREMENT_ENGINEERING.md` (analyzing the superseded raw lead) suggests otherwise — see §3.1.
- **Never bypass the modular monolith architecture** in `ARCHITECTURE.md` by introducing microservices, a second backend process, or ad hoc cross-module calls that skip the defined boundaries.
- **Never modify an `/api/v1` endpoint's shape** without checking `API_SPEC.md` — and never make a breaking change to an existing `/api/v1` response in place (new version, per §15 of that document, is the only path for that).
- **Never change the database schema** without checking `DATABASE.md` — and never add a standalone `Report`-content table or a standalone `Questionnaire`-definition table; both were deliberately rejected (`DATABASE.md` §12).
- **Never ignore `CODING_STANDARDS.md`** (§3.3) — it exists and is approved; don't invent or silently enforce a different convention.
- **Never implement Phase 2 features** (admin edit/review, chat assistant, hairstyle/outfit/aging generation, PayPal, email, analytics/Pixel/GTM) as part of Phase 1 work.
- **Never introduce a breaking change without explicit justification and a documented path** (e.g., an `/api/v2` bump, or a stated schema-migration plan).
- **Never assume an answer to a missing requirement** — including the payment model (one-time vs. subscription — confirmed one-time only for Phase 1) or the AI layer choice (confirmed self-hosted OSS LLM, not the OpenAI Vision/Azure/AWS options discussed earlier with the client — see §19 item 8). The authentication mechanism is **no longer** an open item — it is confirmed as account-based, session-cookie authentication (§14, §19 item 1) — so this bullet no longer applies to auth; do not re-litigate it.
- **Never create or expose access to a questionnaire response, uploaded image, facial analysis, payment, report, or protected report file outside an authenticated user context**, and never trust a client-supplied `user_id` for ownership — always resolve identity from the authenticated session (`get_current_user`, rebuilt per `TASKS.md` TASK-5.3 to reject rather than bootstrap). This is the confirmed authentication/ownership invariant (§14) and it is not subject to per-task reinterpretation.
- **Never change the confirmed navigation flow** (Start My Analysis while signed out → auth → questionnaire; direct Sign In/Sign Up → dashboard; Start New Analysis from dashboard → questionnaire, per §14) unless the underlying product requirement is explicitly changed.
- **Never let a report appear unlocked without a corresponding `succeeded` payment record** — this exact invariant is called out as a release blocker in `TESTING_PLAN.md` §1.2, not an edge case.
- **Never store raw card data, or store facial images anywhere but as a `storage_reference`** outside the database.

---

## 19. Project Context

**Current status:** Phase 1 (MVP) implementation, following the roadmap in `TASKS.md` (now 120 tasks across 14 phases — see the Tenth post-Phase-10 change below). Documentation is complete for Phase 1 (`BRD.md`, `PRD.md`, `REQUIREMENT_ENGINEERING.md`, `PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `TASKS.md`, `TESTING_PLAN.md`, `CODING_STANDARDS.md` all exist and are internally consistent except for the scope note in §3.1). Phases 1–12 (project init, DB, backend foundation, frontend foundation, user module, questionnaire, upload, analysis, payment, report, dashboard, testing) were believed complete as of 2026-07-31 — **M4 (Payments Ready)** per `TASKS.md` §5 was met on that basis.

**🔴 Status revised 2026-08-03:** a confirmed requirements change (see the Tenth post-Phase-10 change below) means **Phase 5 (User Module) must be substantially rebuilt** — the shipped implementation is an anonymous-session design that a newer BRD/PROJECT_OVERVIEW/TESTING_PLAN revision has superseded with a required account-based authentication system. `docs/TASKS.md` Phase 5 has been rewritten (TASK-5.1 through TASK-5.7, plus new TASK-4.8/4.9 and TASK-12.6a) to reflect this. **Do not start Phase 13 (Deployment) before every downstream module's ownership/navigation behavior is re-verified against this rebuild** — deploying the prior anonymous-session auth would ship a confirmed-incorrect requirement.

**✅ Phase 5 (User Module) rebuilt 2026-08-03 — TASK-5.1 through TASK-5.7, plus TASK-4.8/4.9.** Account-based, session-cookie authentication now the actual implementation, superseding the anonymous-bootstrap design (TASK-5.1's original resolution).

- **TASK-5.2** `backend/alembic/versions/f3a7c9e21b44_...py` — `users.password_hash` (required) and `users.email` (required, unique) per `DATABASE.md` §5.1. Pre-existing anonymous-session dev rows (several still referenced by `ON DELETE RESTRICT` dev data) were **backfilled** with a generated-unique placeholder email + an unusable password hash rather than dropped, since deleting them would cascade-fail against those FKs. `app/db/models/user.py` also gained a Python-side (not server-side) `default=` for both columns — a deliberate ORM convenience so the many pre-existing test fixtures elsewhere in the suite that only ever needed a bare `User()` row to anchor a foreign key didn't all need touching for this breaking change; the real signup path never relies on it. Flagging this as an explicit implementation choice, not a silent one: the migrated schema still matches `DATABASE.md`'s "Default: —" for both columns (the default is ORM-only).
- **TASK-5.3** `app/modules/user/dependencies.py::get_current_user` — anonymous-bootstrap branch removed entirely. No credential -> `401`, always; the same invalid/expired/tampered handling is unchanged. Cookie issuance/clearing moved to the new `set_session_cookie`/`clear_session_cookie` helpers (used by the auth router), since `get_current_user` no longer ever issues one itself.
- **TASK-5.4** `app/modules/user/service.py`/`repository.py`/`schemas.py` — `sign_up`/`sign_in` business logic. Passwords hashed with **bcrypt** (`core/security.py::hash_password`/`verify_password`, new dependency). Duplicate-email signup is checked both proactively (`get_by_email`) and defensively (the DB unique constraint, for the race case) — both map to a `409`/`EMAIL_ALREADY_REGISTERED`. Sign-in returns an identical `401` shape for "unknown email" and "wrong password" — account-enumeration prevention, per `API_SPEC.md` §8.0.2.
- **TASK-5.5** `app/modules/user/router.py` (new, mounted in `main.py`) — `POST /auth/signup|signin|signout`, `GET /auth/me`, matching `API_SPEC.md` §8.0.1-8.0.4 exactly. `email-validator` added as a dependency for Pydantic's `EmailStr`.
- **TASK-4.8/4.9** `frontend/src/components/layout/RequireAuth.tsx` and `frontend/src/hooks/useRedirectIntent.ts` — the route guard reads `useSession()` and does a **hard `window.location.href` redirect** to `/signin` (not client-side router navigation), deliberately, so every gated page's existing tests need no `next/navigation` mocking to accommodate it. Redirect-intent is stored in `sessionStorage`, resolved only against the five-path allow-list `TASKS.md` specifies, falling back to `/dashboard`.
- **TASK-5.6** `frontend/src/hooks/useSession.ts` rewritten to call `GET /auth/me` (via new `frontend/src/services/userService.ts`) instead of the prior always-null-`userId` anonymous design; `SessionProvider` accepts a test-only `value` override, which `test-utils.tsx` now uses to default every existing render to a signed-in test user — so none of the ~15 pre-existing page/component tests for the five now-gated routes needed touching. `frontend/src/app/signin/page.tsx` and `signup/page.tsx` added. `Header.tsx` (now a client component) nav is How it works / Sign in / Sign up when signed out, or Dashboard / Sign out when signed in — no Pricing entry, no more standalone "Start my analysis" nav link (the landing-page hero CTA remains the entry point; `RequireAuth` on `/questionnaire` itself now handles the signed-out redirect regardless of which link sent the visitor there). `/questionnaire`, `/upload`, `/analysis/[id]`, `/dashboard`, `/reports/[id]` are all wrapped in `RequireAuth`.
- **TASK-5.7** Satisfied by the **existing** `backend/tests/security/test_cross_user_access.py` (built during Phase 12/TASK-12.6, before this rebuild) rather than a new duplicate file — it already parametrizes every ID-scoped endpoint with an exhaustiveness meta-test against the live route table. One assertion was tightened: `test_an_unauthenticated_caller_is_denied` now asserts exactly `401` (previously `in (401, 403, 404)`, written for the old design where an anonymous bootstrap could legitimately resolve to 403/404 instead).
- **Collateral of the breaking auth change, fixed as part of this same rebuild (not scope creep — these endpoints simply stopped being guest-compatible):** `POST /questionnaire/responses`, `POST /images/upload`, `POST /analysis`, and `GET` on all four ID-scoped resources now require a real session per `API_SPEC.md` §4. Updated: `tests/modules/upload/test_upload_router.py`, `tests/modules/questionnaire/test_questionnaire_router.py`, `tests/modules/analysis/test_analysis_router.py` (2 cases), `tests/modules/payment/test_payment_router.py` (1 case), and `tests/integration/test_full_user_journey.py` (every journey now signs up via `POST /auth/signup` as its first step instead of riding a first-call bootstrap).
- **Verified:** full backend suite (855 tests, 96.2% coverage) and full frontend suite (235 tests) pass; `ruff`/`mypy`/`tsc`/`eslint` clean on every touched file. **Not yet done:** `CODING_STANDARDS.md`-style manual QA walkthrough in a real browser (no staging environment exists — same limitation TASK-12.8 already recorded); `TASK-12.6a` (E2E nav/ownership scenario suite) was not separately built, since `test_cross_user_access.py` and `test_full_user_journey.py`'s cross-session test already cover its substance.
- **🔴 Not addressed, flagged not fixed:** `ARCHITECTURE.md` §9 and `API_SPEC.md` §5 both confirm CSRF protection (`X-CSRF-Token` alongside `SameSite=lax`) is required now that authentication is a real credentialed session — but no `TASKS.md` task schedules implementing it (Phase 5's TASK-5.1–5.7 don't mention CSRF, and it's a cross-cutting concern spanning every mutating endpoint in every module, not a Phase-5-only change). Per this file's own §7 workflow, this is a signal to flag, not to design in silently — raise it with the client/tech lead before launch.

**Phase 12 (Testing) completed 2026-07-31 — TASK-12.1 through TASK-12.8.** Backend went **468 → 828 tests** (+360), frontend **94 → 199** (+105). Backend coverage **96.2%**, frontend **92.6% stmts / 86.6% branches**; both gates enforced, not just measured.

- **TASK-12.1 (coverage baseline).** `backend/pytest.ini` and `pyproject.toml` `[tool.coverage.*]` (`fail_under = 80`), `frontend/jest.config.js` `coverageThreshold` (80). New `make test` / `test-coverage` / `test-coverage-critical` / `test-performance` / `test-audit` targets — the Makefile is this project's CI surface (no `.github/` exists). `TESTING_PLAN.md` §19's **100%** scopes (payment checkout/webhook/unlock, AI schema-validation + retry) now genuinely measure 100%, enforced by a separate gate since coverage.py supports only one global `fail_under`. The enforced floor is deliberately the spec's 80%, not the measured 95%+ — raising the gate above the approved plan would be inventing a requirement (`CLAUDE.md` §10); the baseline is recorded in-file so a 95→81 slide is caught in review.
- **TASK-12.2** `tests/integration/test_full_user_journey.py` — the whole `PROJECT_OVERVIEW.md` §7 chain on one app with every router mounted, each step consuming the previous step's real HTTP response. Real MediaPipe CV and real PDF generation run; only Stripe and the LLM are stubbed.
- **TASK-12.3** `tests/contract/test_api_spec_conformance.py` — all 15 `API_SPEC.md` §7 endpoints exist, **nothing undocumented is exposed** (a wire-level guard on `CLAUDE.md` §18's no-Phase-2-early rule), and all **79** documented status codes are reproduced. A meta-test asserts the case table is exhaustive against the transcribed spec, so an undocumented-but-implemented code (or vice versa) fails the build.
- **TASK-12.4** `tests/ai/` — CV tested with exact-match determinism assertions, LLM with structural contracts only, per `TESTING_PLAN.md` §1.5. Includes the truncated-JSON fixture reproducing the real 2026-07-30 production failure.
- **TASK-12.5** `tests/payment/test_stripe_test_mode_scenarios.md` (runbook) **plus** `test_webhook_signature_verification.py` — the first tests to exercise **real HMAC** rather than a faked `StripeClient`: forged-secret, tampered-body, and >24h-replay payloads are all rejected.
- **TASK-12.6** `tests/security/` — ownership attacks parametrized over every scoped endpoint from one `ENDPOINTS` table (with a completeness meta-test), secret-canary checks, and injection/upload/body edge cases.
- **TASK-12.7** `tests/performance/test_analysis_latency.py` — latency baselines behind a `performance` marker (they measure, they do not assert: `TESTING_PLAN.md` §19 defines no latency SLO), and whole-DB invariant sweeps behind a new `audit` marker.
- **TASK-12.8** `docs/qa/manual_qa_checklist.md` — every `ARCHITECTURE.md` §10 error-table row and every `PROJECT_OVERVIEW.md` §11 success criterion as a checklist item. **Written but not executed** — no staging environment exists yet, so it is ready-to-run, not run. Phase 12 does not close that gate.

**🔴 Real defect found and fixed by the Phase 12 security pass:** a NUL byte (`\x00`) in a free-text questionnaire answer reached PostgreSQL's JSONB type, which cannot represent it, and surfaced as an unhandled `DataError` → **opaque HTTP 500 on ordinary user input**. Fixed in `questionnaire/service.py::_validate_answer_value` (now a documented `422`/`INVALID_ANSWER_TYPE`, no new error code invented), with a named regression test. This is the kind of defect the phase existed to find.

**Two findings recorded, not fixed:**
1. **Three analyses in the dev database are `is_unlocked = true` with no `payments` row at all** (`f473f7fe…`, `674a090e…`, `e19b7999…`, created 2026-07-29/30). No code path can produce this — `unlock.py::unlock_report` is the sole writer of `is_unlocked` and always writes a `succeeded` payment in the same transaction. They date to the manual pipeline-recovery work in the ninth post-Phase-10 finding, i.e. hand-edited debug state. **Re-check against production before launch** (`make test-audit`).
2. **`make lint` and `make typecheck` were already failing at HEAD** before this phase: 62 ruff errors (almost all `E501` in auto-generated `alembic/versions/*`) and 69 mypy errors (all in pre-existing test files). Phase 12 added **zero** of either — new test files pass both cleanly, and mypy is back to exactly 69. Not fixed here because `CLAUDE.md` §10 forbids incidental refactoring; a `ruff --fix` run that modernized the alembic migrations was deliberately reverted for the same reason. Worth a dedicated cleanup task.

**Performance baseline measured 2026-07-31** (`llama3.2:3b`, CPU-only, ~2.4GB free RAM): CV stage **0.01s** warm; LLM generation **21.3s** median (19.7–37.5s); **full pipeline 22.4s** → `completed`. This is **well inside** the client's 30–60s target — and it strongly reconfirms the memory-pressure finding below: the *same code* measured **60.1s** earlier the same day at ~430MB free. 🔴 Still developer hardware, not Replit — **TASK-13.3 remains open**.

**Phase 11 (Dashboard Module) completed 2026-07-30:** TASK-11.1 confirmed the existing `GET /api/v1/reports` (TASK-10.5) already carries every field the dashboard needs (`id`, `status`, `is_unlocked`, `created_at`, paginated) — no new backend endpoint or schema change, per `API_SPEC.md` §7's "no admin/dashboard-specific endpoints" posture. TASK-11.2/11.3 implemented the frontend: `frontend/src/app/dashboard/page.tsx`, `frontend/src/components/dashboard/{ReportList,ReportListItem,Pagination}.tsx`, plus a `reportService.listReports()` addition. Locked reports render a "Complete payment" link and unlocked reports a "View report" link — both pointing at the existing `/reports/{id}` route (`ReportView` already handles both the locked checkout prompt and the unlocked view/download, so no separate dashboard-side checkout/download logic was needed). A first-time empty state uses the existing `EmptyState` primitive (TASK-4.7) with a "Start your analysis" CTA into `/questionnaire`. TASK-11.4: 12 new frontend component tests added (ReportList, ReportListItem, Pagination, dashboard page — loading/error/empty/populated-mixed-locked-unlocked/pagination-refetch states); full frontend suite 91/91 passing, full backend suite unaffected at 470/470 (no backend files touched this phase). Manually verified end-to-end against the local dev servers: dashboard lists a real seeded report, "View report" navigates to and renders the full unlocked report.

**Phase 10 (Report Module) completed 2026-07-29:** `GET /api/v1/reports`, `GET /api/v1/reports/{id}`, and `GET /api/v1/reports/{id}/download` (TASK-10.1–10.8) are live, with the `403`/`404`-identical anti-enumeration rule from `API_SPEC.md` §13 enforced and tested. PDF generation (TASK-10.2) uses `reportlab` (added to `backend/pyproject.toml`) — a new dependency choice `REPORT_DESIGN_SPEC.md` explicitly left open ("does not define... PDF library choice"). `frontend/src/app/reports/[id]/page.tsx` (TASK-10.9) and the PDF download UI (TASK-10.10) are implemented and tested (62 backend tests, 17 new frontend tests, all passing; full backend suite 407/407, full frontend suite 79/79). **Open follow-up, not yet resolved:** the AI Report Generation stage (Phase 8) only ever produces a `summary` string per feature area — the richer optional fields `REPORT_TEMPLATE.md` §6 describes (`score`, `observations`, `strengths`, `weaknesses`, `recommendations`, `confidence`) are read defensively wherever present but are not guaranteed by the current LLM prompt/schema; extending that schema is Phase 8 scope, not touched here. `docs/report/REPORT_DESIGN_SPEC.md`/`REPORT_DATA_MAPPING.md`/`REPORT_TEMPLATE.md` already existed (not newly authored this phase) and were followed as the design source of truth.

**Post-Phase-10 client-requested change (2026-07-29):** two PDF changes, both client-directed, not self-initiated scope: (1) every one of the 11 Feature-Area Pages now embeds a close-up crop of that specific facial region from the user's own uploaded photo (e.g. the Eyes page shows an eyes crop) — new module `backend/app/modules/report/image_crops.py`, re-running the CV module's existing landmark detection against the original photo at render time rather than persisting raw landmarks (`DATABASE.md`/Phase 8's schema is untouched). (2) The running PDF header was corrected to the brand logo + "MyFace" wordmark + a short report title, with the Report ID removed from every interior page — `REPORT_DESIGN_SPEC.md` §8 had already specified this; the original TASK-10.2 implementation had drifted from it by printing `Report {id}` there, now fixed. `report_files.template_version` bumped `"1.0"` → `"1.1"` (not retroactive — see `REPORT_TEMPLATE.md` §14). All four design docs (`REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, `REPORT_DATA_MAPPING.md`, `ARCHITECTURE.md` §4.8) were updated to match. **Known limitation, documented not hidden:** MediaPipe's face mesh has no dedicated landmarks for Hair, Ears, Neck, Cheeks, Jaw, Chin, or Skin — those 7 areas' crop regions are a geometric approximation from the nearest trusted points, flagged in `REPORT_DESIGN_SPEC.md` §10.1 for the same product/design sign-off the pre-existing `face_shape` heuristic already carries.

**Second post-Phase-10 client-requested change (2026-07-29):** Report ID removed from *every* visible page (superseding the v1.1 Cover/Appendix placement above) — retained only as invisible PDF `/Subject` document metadata. Cover-page logo + "MyFace" wordmark enlarged to be the page's single largest element, via a new flowable `Drawing`-based rendering of the same mark (`pdf_generator.py::_logo_drawing`) alongside the existing small canvas-drawn header version. Purely visual — `TEMPLATE_VERSION` stayed at `"1.1"` (no Feature Section Template field changed); `REPORT_DESIGN_SPEC.md` gained a v1.2 entry.

**Third post-Phase-10 client-requested change (2026-07-29): Gemini report-content enrichment.** Same message also asked to integrate Google Gemini for richer per-section report content. Initially flagged back rather than implemented, since it reverses the confirmed Phase 1 decision that the AI layer is self-hosted-only, never a paid hosted API (`PROJECT_OVERVIEW.md`, `ARCHITECTURE.md` §15 item 8, `docs/adr/0002-open-source-llm-layer.md`) — the client was told this plainly, including that Ollama cannot run Gemini at all (Gemini has no downloadable weights; only Google's cloud API reaches it — Gemma is the separate, actually-local Google model). After that explanation, the client explicitly confirmed: direct Gemini API integration, not Ollama. **Implemented as a narrowly-scoped, opt-in exception:** new module `backend/app/modules/report/enrichment.py` calls Gemini only at PDF-render time, only when `GEMINI_API_KEY` is configured (unset by default — a real key was pasted in chat but never used/committed; the client added their own key to `backend/.env` directly, gitignored, per `CLAUDE.md` §14). It expands the existing terse per-feature `summary` into the fuller field set `REPORT_TEMPLATE.md` §6 already described (`observations`, `strengths`, `weaknesses`, `recommendations`, `confidence`) — `pdf_generator.py` already rendered all of these defensively, so no PDF-generator change was needed. **Never mutates `facial_analyses.analysis_content`** — the Phase 8 pipeline, the persisted analysis, and the on-screen report (`GET /api/v1/reports/{id}`) are completely unaffected; only this one PDF render's content differs, and only when enrichment succeeds (any failure falls back to the unenriched content, never blocking generation). `ARCHITECTURE.md` §15 item 8 and §4.8, and `REPORT_DATA_MAPPING.md` §3.7, document this exception. This resolves the "Open follow-up" flagged in the Phase 10 note above, for the PDF specifically — the persisted `analysis_content` and on-screen report still get only the terse Phase 8 output.

**Fourth post-Phase-10 client-requested change (2026-07-29): cascading fallback to self-hosted Ollama.** The client's Gemini key turned out to hit `RESOURCE_EXHAUSTED` (a Google Cloud free-tier quota of 0, not an application bug — confirmed by calling the Gemini API directly with curl). Since the client asked for "something informative" given Google's API "not working," `enrichment.py` was refactored: `SupportsGenerate` is now a structural `Protocol` any generator can satisfy, `enrich_analysis_content` takes an *ordered list* of generators instead of one, and `report/router.py::_build_enrichment_clients` builds `[GeminiClient, LLMClient]` — trying Gemini first, falling through to the same local Ollama runtime the core Phase 8 pipeline already uses if Gemini fails. This closes the loop: enrichment now degrades gracefully to a fully self-hosted path (zero new config, since `LLM_RUNTIME_URL`/`LLM_MODEL_NAME` already exist) instead of silently doing nothing when the paid API is unavailable. **Test-isolation fix alongside this:** discovered that `backend/.env` now carrying real `GEMINI_API_KEY`/`LLM_RUNTIME_URL` values meant one report-router test (`test_ready_file_is_returned_as_a_pdf_binary`) that built its own bare `Settings(...)` without nulling those two fields would leak real credentials into the test run and trigger an actual multi-minute Ollama generation — fixed by nulling `gemini_api_key`/`llm_runtime_url` there and in the module's other manually-constructed test `Settings`, matching the R2-nulling discipline that test file already had for the same reason.

**Fifth post-Phase-10 client-requested change (2026-07-30): local model switched to qwen2.5vl:3b, and enrichment now cascades to Ollama.** Two related changes to the "payment success → report generation" LLM selection, both client-directed:
(1) `Settings.llm_model_name` default changed from `llama3.2:3b` to `qwen2.5vl:3b` (`backend/app/core/config.py`, `analysis/ai/llm_client.py::DEFAULT_MODEL`, `.env.example`) — a vision-language model, used purely because it's already pulled locally, not for any VL capability (only text measurements are still sent, never the photo). This reverses the prior "prefer a text-only model for speed" comment; the previously-recorded 22–113s llama3.2:3b latency spike numbers do not carry over and haven't been re-measured for this model — treat them as stale pending a fresh `scripts/llm_feasibility_spike.py` run.
(2) `report/router.py::_build_enrichment_clients` now returns **both** Gemini and Ollama (in that order) when both are configured, instead of Gemini alone. Previously the Ollama fallback was deliberately omitted here (not in the core Analysis pipeline) to avoid adding a slow CPU render on top of a Gemini failure; the client explicitly asked for the same present→try-Gemini→fall-back-to-local-Ollama behavior here as `analysis/ai/llm_factory.py::build_analysis_llm` already has, so that trade-off is superseded. This still runs as a background task after the `202 pending` download response, so it delays only how soon the PDF becomes downloadable, not the request itself. No change was made to how a Gemini key's validity is checked — `GeminiClient.generate` already raises on any non-2xx (including 401/403 auth failures), which `enrich_analysis_content`/`FallbackLLM` already treat as a signal to move to the next generator; no separate preflight "is this key valid" call was added, to keep the fast-path fast when Gemini succeeds.

**Live end-to-end verification (2026-07-30):** the fifth change above was verified against a real payment, not just unit tests — full questionnaire → upload → analysis → a genuine Stripe test-mode Checkout Session (paid with Stripe's official test card in-browser) → a real Stripe-delivered `checkout.session.completed` webhook → unlock → CV+LLM pipeline → PDF download. Two real bugs surfaced and were fixed as a direct result:
1. The `pipeline_trace(..., flush=True)` bug (already fixed earlier the same session, see §9/coding-expectations discipline) was confirmed to have actually broken a live webhook delivery mid-request before the fix reached that server generation — validates it was a real, not theoretical, defect.
2. **New finding:** the local-Ollama report-enrichment call used the core pipeline's `DEFAULT_NUM_PREDICT` (1024 tokens), sized for terse 1-2 sentence summaries. The enrichment prompt asks for ~5x more content across 11 feature areas and reliably truncated mid-JSON at that cap — confirmed twice live (both `qwen2.5vl:3b` attempts in the cascade's retry produced invalid, truncated JSON), silently discarding the "informative, descriptive" content and falling back to the terse original every time Gemini was unavailable. Fixed by adding `Settings.report_enrichment_ollama_num_predict` (default `4096`, `backend/app/core/config.py`) and passing it into the enrichment-only `LLMClient` in `report/router.py::_build_enrichment_clients` — the core Analysis pipeline's `LLMClient` (terse summaries) is untouched. Re-verified live after the fix: the full 18-page PDF rendered with real `Observations`/`Strengths`/`Areas of Note`/`Recommendations`/`Confidence` content for every feature area, generated by the local `qwen2.5vl:3b` fallback after Gemini's real (quota-exhausted) 429s.

Also confirmed live: this developer's local Gemini free-tier key is fully quota-exhausted (`RESOURCE_EXHAUSTED`/429 on every call) — the Gemini→Ollama fallback is not a theoretical code path here, it is the path actually exercised on every request today.

**Sixth post-Phase-10 client-requested change (2026-07-30): per-feature-area photo crops added to the on-screen report, and a stale-process bug hunt.** The client reported "not getting the report on the FE side" and asked for the uploaded-photo region crop (e.g. the eyes region on the Eyes section) to appear on-screen, not just in the PDF. Two distinct issues:
1. **Root cause of the stuck report:** the actual frontend (`frontend/.env.local`'s `NEXT_PUBLIC_API_BASE_URL`) was pointing at `http://localhost:8000`, a separate, long-running backend process that predated every fix made earlier this session (including the `pipeline_trace(flush=True)` webhook crash fix) — confirmed by that process's own log lines still reporting the old `llama3.2:3b` model hours after `.env` was changed to `qwen2.5vl:3b`. That process had crashed on the exact same webhook bug for the client's real analysis (`is_unlocked=true`, `status='pending'` — unlocked but pipeline never scheduled). Fixed by pointing `frontend/.env.local` at the Claude-Code-managed `backend-dev` instance (port 8010, `.claude/launch.json`) instead of fighting a orphaned Windows socket still holding port 8000, restarting both dev servers, and manually re-running the pipeline for the one already-unlocked-but-stuck analysis (the same recovery technique used earlier in this session, since a webhook retry for an already-`succeeded` payment is a permanent no-op).
2. **New endpoint, `GET /api/v1/reports/{id}/photo/{feature_key}` (`API_SPEC.md` §8.15):** exposes the same per-feature-area crop `report/image_crops.py` has generated for the PDF since the earlier post-Phase-10 change, now also for the on-screen report. `ReportService.get_report_feature_photo` (`report/service.py`) reuses `build_feature_crops` unchanged, gated identically to the existing `/photo` endpoint (ownership + `is_unlocked`); recomputed per request rather than persisted, matching the "never mutate the persisted contract" posture. Frontend: `reportService.getFeaturePhoto`, and `FeatureSection.tsx` now fetches and renders its own crop the same way `ReportView.tsx`'s hero already fetches the full photo (graceful degradation on failure, matching `image_crops.py`'s own posture). Verified live in a real browser: all 11 feature areas return `200` PNG crops and render with proper alt text for a photo with a detectable face; a photo with no detectable face degrades gracefully to `404` per area without breaking the rest of the report. 483 backend tests and 94 frontend tests pass.

**Seventh post-Phase-10 client-requested change (2026-07-30): Gemini removed entirely, core pipeline retuned for a 30-60s target.** The client asked to drop Google Gemini from the report generation flow completely and generate reports via the self-hosted `qwen2.5vl:3b` (Ollama) only, with a 30-60 second maximum generation time. This is a full reversal of the Third/Fourth/Fifth/Sixth changes above that progressively built out the Gemini integration — none of that infrastructure remains:
- `analysis/ai/llm_factory.py::build_analysis_llm` now always returns the Ollama `LLMClient` directly; `GeminiAnalysisLLM`/`FallbackLLM` deleted.
- `report/enrichment.py` no longer contains `GeminiClient` or any Gemini-specific error types; `enrich_analysis_content` takes a single optional `SupportsGenerate` client (not a cascade list) since there is exactly one generator now.
- `report/router.py::_build_enrichment_client` (renamed from the plural `_build_enrichment_clients`) builds that one Ollama client, or `None`.
- `Settings.gemini_api_key`/`gemini_model_name` removed from `core/config.py`; `GEMINI_API_KEY`/`GEMINI_MODEL_NAME` removed from `.env`/`.env.example`.
- `app/main.py` and `analysis/router.py`'s startup/pipeline log lines no longer reference Gemini.

**Speed retuning, measured live against this actual machine (CPU-only, `qwen2.5vl:3b`, `size_vram: 0`):** the *prior* terse core-analysis prompt (1-2 sentences per area) measured **76.4s** for all 11 areas, needing only ~330 output tokens — meaning this hardware generates roughly 4-5 tokens/second. A 30-60s budget only has room for ~130-260 output tokens across all 11 areas combined. `prompt_builder.py`'s schema was tightened to "one short phrase, 8 words max" per area (`PROMPT_VERSION` bumped `"1.1"` → `"1.2"`) and `llm_client.py::DEFAULT_NUM_PREDICT` lowered `1024` → `400` to match. Re-measured three times after tightening: **28.8s, 24.1s, 22.5s** for the raw LLM call; **49.1s** for the full pipeline (CV stage + LLM + DB writes) end-to-end with a real synthetic face photo — comfortably inside the 30-60s target. Full sentences are not achievable in that budget on this hardware, full stop; this trade-off (brevity for speed) was made deliberately and is documented in `llm_client.py`'s module docstring, not hidden.

**Report enrichment (the richer PDF-only content) is explicitly *not* held to the 30-60s target** — it was already a background, non-blocking step (runs after the `202 pending` download response) before this change, and it still is. Its per-field asks and `report_enrichment_ollama_num_predict` (now `1200`, down from `2560`) were tightened for the same reason as the core prompt, but no attempt was made to force it under 60s, since doing so would leave essentially no room for the "richer than the core terse phrase" content that's the entire point of the enrichment step. If the client wants enrichment bound by the same hard latency budget, that's a further, distinct scope decision — flag it, don't assume it.

**Eighth post-Phase-10 client-requested change (2026-07-31): model selected empirically for the target laptop — `llama3.2:3b`.** The client asked for a model matched to their hardware that produces informative, descriptive output quickly. **Hardware measured, not assumed:** Intel i7-1165G7 (4 cores / 8 threads, mobile ultrabook class), **no dedicated GPU** — only integrated Intel Iris Xe, which Ollama cannot accelerate against, so all inference is CPU-only (`size_vram: 0`); 16GB RAM total.

All three locally-pulled models were benchmarked head-to-head on the identical real analysis prompt:

| Model | Size | Time | Output quality |
|---|---|---|---|
| `llama3.2:1b` | 1.3GB | 33.6s | **Rejected** — generic filler ("Hair is a natural part of our overall appearance"), and it broke the JSON schema (nested quotes), same conclusion as the original 2026-07-28 spike |
| `qwen2.5vl:3b` | 3.2GB | 64.3s | Acceptable but terser ("Chiseled with a defined jawline") |
| **`llama3.2:3b`** | **2.0GB** | **70.8s** | **Selected** — most descriptive within the same 8-word budget ("Strong and angular with prominent bone structure") |

`llama3.2:3b` won on quality, and is also **1.2GB lighter** than `qwen2.5vl:3b` — which matters materially here (see memory note below). `qwen2.5vl`'s vision capability was never used by this pipeline anyway (only text measurements are sent, never the photo), so its extra weights were pure overhead. Full CV+LLM pipeline end-to-end after the switch: **60.1s**.

**🔴 Dominant performance factor is memory pressure, not model choice.** The machine was observed at **~430MB free of 16GB** across repeated checks during this session. The same pipeline measured **49.1s on 2026-07-30** and **60.1s on 2026-07-31** with no relevant code change between them — the difference is system load, not the model. Before attributing slowness to the model or "fixing" it in code, check free RAM (`Get-CimInstance Win32_OperatingSystem | Select FreePhysicalMemory`); freeing memory is a larger lever than any further prompt/model tuning available here. A dedicated GPU would be the only step-change improvement.

**Unrelated bug fixed in passing:** `backend/app/modules/questionnaire/config.py` line 361 contained a stray `/` character mid-list (`/       "High stress",`) — a `SyntaxError` that made the entire module unimportable and would have broken the backend on its next reload. Not introduced by any task in this session; found because it broke the benchmark script's import. Fixed; all 64 questionnaire tests and the full 468-test backend suite pass.

**Ninth post-Phase-10 finding (2026-07-31): the real cause of "payment succeeds but no report" — a stale orphaned backend receiving the webhooks.** Verified with a real Stripe test-mode payment, end to end.

**🔴 Root cause — check this FIRST if reports ever hang at "generating…" again.** Stripe webhooks reach this machine through **ngrok** (`angelica-huger-contemningly.ngrok-free.dev`, a reserved URL registered in the Stripe dashboard). That tunnel was forwarding to **port 8001** — an orphaned uvicorn started days earlier, still running pre-fix code containing the `pipeline_trace(..., flush=True)` `TypeError`. The failure mode is silent and looks exactly like a hang:
1. Webhook hits the stale server → `unlock_report` succeeds (`payments.status='succeeded'`, `is_unlocked=true`, `provider_payment_intent_id` set)
2. The very next line crashes → `background_tasks.add_task(run_pipeline_in_background, ...)` never runs
3. `facial_analyses.status` stays `'pending'` forever; the frontend (pointed at the *correct* port 8010) polls an analysis that can never progress

**Eight orphaned uvicorn processes** were found across ports 8000/8001/8012. All killed; ngrok repointed to **8010**. Re-verified with a fresh real payment: webhook `200 OK` → unlock → pipeline scheduled → `completed` → 11 areas → PDF downloaded.

**Diagnostic recipe when a paid report doesn't generate** (in order — the DB state alone identifies the failure):
- `payments.status='succeeded'` + `is_unlocked=true` + `facial_analyses.status='pending'` ⇒ the webhook was received by a process that unlocked then died before scheduling. Check *which* process: `netstat -ano | grep LISTENING` for 8000-8012, and `Get-CimInstance Win32_Process | Where CommandLine -like '*uvicorn*'`.
- Confirm where the tunnel actually points: `curl -s http://localhost:4040/api/tunnels` (ngrok's local inspector) and `curl -s http://localhost:4040/api/requests/http?limit=5` to see whether webhooks arrived and what status they got.
- A webhook **retry cannot fix an already-`succeeded` payment** — the handler treats it as a duplicate and returns without acting. Recovery must invoke `run_pipeline_in_background(analysis_id, settings)` directly.
- **`status='processing'` is a dead end**, not a transient state: `run_pipeline` only accepts `'pending'`, so an analysis whose process died mid-run is stuck permanently. Recovery requires resetting `status='pending'` first. (Real gap — there is no automatic reaper for this; flagged, not fixed.)

**31 analyses had accumulated in this stuck state** over two days; all recovered. 3 remain `failed` from 2026-07-29/30 (genuine CV/LLM failures, correctly terminal and user-retryable — not this bug).

**Prompt compression — a real, measured latency win (`PROMPT_VERSION` `"1.2"` → `"1.3"`).** Ollama's own metrics (`load_duration`/`prompt_eval_duration`/`eval_duration` on `/api/generate`) showed the prompt cost **17.7s for 566 input tokens** — because `prompt_builder.py` emitted a full `"<area>": {"summary": "<...>"}` schema line per feature area, ~220 tokens of pure repetition. Replaced with the key list stated once plus a single worked example: **566 → 313 input tokens, 17.7s → 5.8s.** Output is unchanged (all 11 areas, same descriptive quality). On CPU-only hardware prompt evaluation is a real cost, unlike on a GPU — keeping the input short is the cheapest latency lever available.

**Measured reality (14 consecutive real report generations during recovery): 41–66s, mean ≈51s** — inside the client's 30–60s target, with the caveat below.

**🔴 Memory pressure dominates everything else.** Ollama reported `total_duration` **273s** against only **~40s** of actual compute (2.3s load + 17.7s prompt + 20.6s generate) — i.e. **~233s of pure system stall** — with **210 MB free of 16 GB**. Two back-to-back runs of *identical* code/model/prompt measured **23.9s and 80.4s**. Before attributing slowness to the model, the prompt, or the code, check free RAM: `Get-CimInstance Win32_OperatingSystem | Select FreePhysicalMemory`. No further prompt/model tuning available here comes close to the effect of freeing RAM; a dedicated GPU is the only step change (the i7-1165G7's integrated Iris Xe cannot be used by Ollama).

**Also fixed in passing:** a stray `/` character mid-list in `backend/app/modules/questionnaire/config.py` (line ~361, `/       "High stress",`) — a hard `SyntaxError` making the module unimportable, which would have crashed the backend on its next reload. Not introduced by any task this session.

**Tenth post-Phase-10 requirement change (2026-08-03): full account-based authentication now confirmed required.** A revised `BRD.md` (`docs/BRD_v1.md`), `PROJECT_OVERVIEW.md` (`docs/PROJECT_OVERVIEW_v1.md`), `TESTING_PLAN.md` (`docs/TESTING_PLAN_v1.md`), and `ONBOARDING_QUESTIONNAIRE_SPEC.md` (`docs/ONBOARDING_QUESTIONNAIRE_SPEC_v1.md`) were supplied, reversing the project's prior "authentication mechanism unresolved, default to anonymous session" stance (Open Item #1 below, as it read before today). The confirmed requirement: a user must sign up or sign in before the questionnaire, upload, analysis, checkout, dashboard, and report/download steps — only the public landing page remains guest-accessible — with a session-cookie mechanism, password hashing, CSRF protection, a specific post-auth navigation flow (redirect-intent to questionnaire vs. dashboard depending on entry point), and cross-user ownership testing as a release gate.

An audit against the actual codebase confirmed this is **not implemented at all**: `backend/app/db/models/user.py` has no `password_hash` column and a nullable `email`; `backend/app/modules/user/dependencies.py::get_current_user` transparently bootstraps a new anonymous user and issues a session cookie on first contact rather than requiring one; there is no `user`/`auth` router mounted in `backend/app/main.py`; the frontend has no `/signin` or `/signup` routes under `frontend/src/app/`; and `frontend/src/components/layout/Header.tsx`'s nav links "Start my analysis" straight to `/questionnaire` with no gate. This is an architectural reversal, not a partial gap — the whole request lifecycle was built around anonymous-session identity.

**Design-doc pass completed the same day** (code not yet touched): `ARCHITECTURE.md` gained §4.2a (User Module/Authentication) and a rewritten §9 (confirmed session-cookie mechanism, navigation invariant, CSRF, storage-object authorization); `DATABASE.md` §5.1 gained `password_hash` and required/unique `email`; `API_SPEC.md` §4 was rewritten (no more guest-compatible endpoints) and gained §8.0.1–8.0.4 (`POST /auth/signup|signin|signout`, `GET /auth/me`); `TASKS.md` Phase 5 was rewritten (TASK-5.1 as a resolved decision record, TASK-5.2 DB migration, TASK-5.3 `get_current_user` rewritten to reject rather than bootstrap, TASK-5.4/5.5 auth service + endpoints, TASK-5.6 frontend pages + nav, TASK-5.7 cross-cutting ownership test suite), plus new TASK-4.8 (auth route guard), TASK-4.9 (redirect-intent utility, open-redirect-safe), and TASK-12.6a (E2E nav/ownership scenario suite) — total task count 113 → 120. `PRD.md`, `CODING_STANDARDS.md`, and `REQUIREMENT_ENGINEERING.md` were not part of this revision and were left untouched.

**`docs/CLAUDE_v1.md` exists as a companion artifact to the revised docs above but should not be treated as a full replacement for this file** — it captures the auth decision (its §14/§19 item 1) but is otherwise a stale early-project snapshot (written as if Phase 5 hasn't started and `CODING_STANDARDS.md` doesn't exist yet), missing all Phase 2–12 history this file records. This file (`CLAUDE.md`) remains the operating manual; the auth-related bullets in §14/§18/§19 above are now reconciled with the confirmed decision.

**Eleventh post-Phase-10 change (2026-08-04): frontend migrated to Tailwind CSS.** Client-directed, full-scope decision (confirmed via explicit choice over a lower-risk "add alongside, don't touch existing pages" option). `frontend/src/styles/globals.css`'s ~2,800-line hand-authored BEM/CSS-custom-property system was replaced: `tailwindcss` v4 + `@tailwindcss/postcss` installed, every design token (palette, spacing scale, radii, shadows, type scale) mapped into Tailwind's `@theme` so the brand identity is unchanged, and all ~37 components/pages rewritten to Tailwind utility classes, mobile-first, on Tailwind's default `sm/md/lg` breakpoints (not the old custom 480/640/900 breakpoints — a deliberate idiomatic-Tailwind adaptation, not a pixel-for-pixel port). The marketing hero's SVG face-mesh scan animation and the auth-shell's matching illustration were deliberately **kept as hand-written CSS** (`@keyframes`-heavy, tuned, decorative-only) — converting bespoke animation art to utility classes would add regression risk for no benefit; this mirrors normal practice even in fully-Tailwind codebases. Verified: `tsc --noEmit` clean, full Jest suite 273/273 passing (one test updated to assert on DOM structure instead of a since-removed implementation class name), `eslint` clean, and live-checked in-browser across mobile/tablet/desktop breakpoints against the real backend (no horizontal overflow, correct grid-column counts at each breakpoint).

**Twelfth post-Phase-10 change (2026-08-04): report-download prefetch confirmed working + enrichment made more detailed.** The client asked for the PDF to already be ready by the time the user clicks Download, and for richer report content. Investigation found this was **already implemented** (uncommitted, undocumented) from an earlier, unrecorded session: `analysis/router.py::run_pipeline_in_background` already calls `report/router.py::prefetch_report_pdf` immediately after a successful CV+LLM run (itself only scheduled after the payment webhook fires) — enrichment + PDF render happen in the background while the user is still on the status/report page, and `download_report` already serves a pre-rendered PDF instantly when one exists, falling back to the `202`-pending generate-on-demand path only if prefetch hasn't finished. Confirmed via the full backend suite (866 passed; the sole failure is the pre-existing, already-documented dev-data anomaly two findings above, unrelated). Genuinely new this session: `report/enrichment.py`'s per-feature prompt was deepened (observations 2-3 → 4-6 sentences; strengths/weaknesses 1-2 → 2-3 sentences; recommendations 1-2 → 2-3 items — no new fields, staying inside `REPORT_TEMPLATE.md` §6's existing schema), and `Settings.report_enrichment_ollama_num_predict` (2000→3200) / `..._timeout_seconds` (180→240) raised to match, in `core/config.py`, `.env`, and `.env.example`. None of this is committed yet.

**Thirteenth post-Phase-10 change (2026-08-04): upload photo-guideline thresholds recalibrated; storage write moved to after validation.** Two client-directed fixes to `modules/upload/`:
1. **Guideline recalibration.** `guideline_checks.py`'s framing/distance thresholds (`_MIN_FACE_HEIGHT_FRAC` 0.32, `_MIN_FACE_WIDTH_FRAC` 0.22, `_TOO_FAR_FACE_HEIGHT` 0.30) were tuned for a close phone-selfie framing (the test suite's own "good portrait" fixture uses a 0.64 face-height fraction) — a normal laptop-webcam photo at comfortable desk distance legitimately measures ~0.18-0.30 with the full face clearly visible, so real, good photos were being rejected as "too small"/"too far." Lowered to 0.16/0.12/0.15 respectively (kept in the same relative relationship as before). These are documented in the module's own docstring as "deterministic heuristics sized for MVP usability, not clinical guarantees" — tunable, not an approved-spec value.
2. **Storage-on-reject removed — a real schema change.** Previously every upload (valid or rejected) was written to the R2/storage backend before the DB row was created, per `DATABASE.md` §5.3's `storage_reference NOT NULL` + the explicit "rejected uploads are persisted too, for audit/UX purposes" rule (`CODING_STANDARDS.md` §14). Client explicitly asked to reverse this — a rejected upload's file is no longer written to storage at all; only the row (`validation_status='rejected'` + `rejection_reason`) is persisted, same as before. Required an actual migration (`979cdba51603_make_storage_reference_nullable`): `uploaded_images.storage_reference` is now nullable, with a new check constraint `validation_status = 'rejected' OR storage_reference IS NOT NULL` (mirrors `report_files`' existing conditional-required pattern). `DATABASE.md` §5.3 updated to match. `UploadService.upload_image` now only calls `storage.save()` when `rejection_reason is None`. Migration applied to the dev DB; full `tests/modules/upload/`, `tests/db/test_user_model.py`, `tests/integration/`, and `tests/security/` suites pass (196 passed, 1 pre-existing unrelated skip).

**Open items carried forward — do not resolve these by assumption.** Each has a designated checkpoint task; treat encountering one mid-implementation as a signal to flag it, not silently proceed:

| # | Open item | Blocks | Checkpoint |
|---|---|---|---|
| 1 | ~~Authentication mechanism (guest-session vs. account-based) unresolved~~ — **Resolved 2026-08-03 and implemented 2026-08-03:** account-based, session-cookie authentication is live — `TASKS.md` Phase 5 (TASK-5.1–5.7, TASK-4.8/4.9) rebuilt, superseding the anonymous-session design. See §19's "Phase 5 rebuilt" entry for the full change list. | — (resolved) | Closed |
| 2 | **PARTIALLY RESOLVED, re-confirmed 2026-07-31:** runtime architecture decided — an Ollama-compatible HTTP client (`backend/app/modules/analysis/ai/llm_client.py`), reached via `LLM_RUNTIME_URL`, never a paid hosted API, per `ARCHITECTURE.md` §8. **This is now the *only* generative backend in the system** — Gemini (a client-confirmed exception added 2026-07-29, used narrowly for PDF enrichment) was removed 2026-07-30, also client-directed (`CLAUDE.md` §19 Seventh post-Phase-10 change). Current model: **`llama3.2:3b`** (2.0GB, text-only), selected 2026-07-31 by a head-to-head benchmark on the actual target laptop (see §19 Eighth change). Prompt is deliberately short-phrase (`PROMPT_VERSION` `"1.2"`) to hit the client-specified 30-60s budget — this trades content depth for speed (8-word-max phrases per feature area, not full sentences), a deliberate, documented choice (`llm_client.py` module docstring), not a quality regression to fix. **Still unresolved:** all of this was measured on a developer's own machine, not the target Replit hosting tier — TASK-13.3 needs the same spike(s) re-run there before trusting these numbers for production sizing. | AI layer integration, deployment sizing, report quality | TASK-8.6 (architecture + model choice done), TASK-13.3 (spike on the actual Replit tier still pending) |
| 3 | **RESOLVED** (2026-07-28): File storage backend — Cloudflare R2 chosen over Replit-native/local filesystem, for its free tier and private-by-default access model (photos/reports need presigned/authenticated access, not a public CDN URL). Selected via `backend/app/core/storage/factory.py::get_storage_backend`, which falls back to `LocalFilesystemStorage` when R2 credentials (`R2_ACCOUNT_ID`/`R2_ACCESS_KEY_ID`/`R2_SECRET_ACCESS_KEY`/`R2_BUCKET_NAME`) aren't set — e.g. local dev without an R2 account provisioned. | Upload module (done, TASK-7.1), Report module (Phase 10 — reuse the same factory, don't hardcode a backend there) | Resolved directly with the developer; no longer a TASK-13.1 pending item |
| 4 | Image retention/consent policy unresolved (facial photos are sensitive biometric-adjacent data) | Upload module deletion behavior | TASK-7.2 (flag only; no deletion logic built pending policy) |
| 5 | Max upload size / accepted formats not specified by any source document | Upload validation | TASK-7.2 (use a conservative documented default; confirm before launch) |
| 6 | Report/schema and AI-prompt versioning policy unresolved | AI layer, Report module | Captured via `schema_version`/`prompt_version` columns only — no migration policy built yet |
| 7 | Report regeneration policy (user-facing "new analysis" vs. retry-only) unresolved | Frontend UX | TASK-8.10 (backend allows it per `DATABASE.md`; frontend exposure deferred) |
| 8 | **AI layer reconciliation with the client:** "OpenAI Vision" / "Azure OpenAI Vision" / "AWS Rekognition" were discussed by name with the client during scoping; the confirmed internal direction is a self-hosted open-source LLM instead. This substitution has **not yet been communicated to or reconfirmed with the client.** | Client expectation-setting, delivery acceptance | Should be resolved before final delivery, per `PROJECT_OVERVIEW.md` §8 and `BRD.md` §14 |
| 9 | PostgreSQL hosting (Replit-managed vs. external managed instance) unresolved | Deployment, encryption-at-rest/backup assumptions | TASK-13.1 |
| 10 | No confirmed delivery date — only informal client urgency expressed | Delivery planning | Should be clarified directly with the client, per `PROJECT_OVERVIEW.md` §12/§14 |
| 11 | **New (2026-07-29, TASK-9.3):** Report unlock price — no source document (`BRD.md`/`PRD.md`/`API_SPEC.md`) confirms an exact amount. A conservative placeholder ($19.99 USD — `report_unlock_amount_cents`/`report_unlock_currency` in `backend/app/core/config.py`, `Settings`) is used, tunable via environment variables without a code change, matching the treatment of Open Item #5's upload-size default. | Payment Module checkout amount | Confirm the real price with the client before launch; no dedicated checkpoint task exists yet — flag at TASK-13.1 alongside the other pre-launch confirmations |

---

## 20. Future Evolution

This file, and the documentation hierarchy in §3, is meant to persist beyond Phase 1. When Phase 2 work begins (admin panel, chat assistant, image generation, PayPal, email, analytics):

- Continue following the same workflow (§7) and the same document-consultation discipline (§8) — Phase 2 features are designed in the source documents to **attach** to existing module boundaries and the structured-analysis-JSON contract (`ARCHITECTURE.md` §14, `DATABASE.md` §11), not to require restructuring Phase 1 work.
- Update the Source of Truth Hierarchy (§3) and Document Usage Guide (§8) if new documents are introduced for Phase 2 (e.g., a Phase 2 architecture addendum), rather than letting this file go stale.
- Re-resolve `CODING_STANDARDS.md`'s absence (§3.3) before Phase 2 implementation begins if it still hasn't been supplied.
- Revisit and update this file itself whenever an open item in §19 is resolved, so future sessions don't re-litigate a decision that's already been made.

---

*This file should be treated as living documentation. If you (Claude) discover a genuine inconsistency between source documents beyond the one already flagged in §3.1, surface it to the human developer rather than silently picking a side — and propose an update to this file once it's resolved.*
