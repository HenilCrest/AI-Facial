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
- **Validate before moving forward** — don't stack unvalidated assumptions across multiple tasks (e.g., don't build the Report Module against a guessed auth shape before TASK-5.1 is actually resolved).
- **Write tests for new functionality** as you build it (shift-left, per `TESTING_PLAN.md` §1.4), not as a deferred cleanup pass.
- **Do not leave TODOs without justification** — a bare `# TODO` is not acceptable; state what's blocking it (usually a numbered open item from §19).
- **Checkpoint tasks require a human decision before proceeding** — `TASKS.md` §22 flags four: **TASK-5.1** (auth/session strategy), **TASK-8.6** (LLM runtime choice/feasibility), **TASK-13.1** (environment/open-item finalization), **TASK-13.3** (production LLM resource validation). Do not silently resolve these yourself and continue building on top of the guess.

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

- **Authentication** is required at minimum to scope the dashboard to "my reports" — exact mechanism is an open item (§19, TASK-5.1). Don't invent one; implement whichever is confirmed at that checkpoint.
- **Authorization:** every report/analysis/PDF fetch re-verifies ownership (`user_id`) against the authenticated session server-side — never trust a client-supplied user identifier in a request body.
- **No existence leakage:** a report belonging to another user must be indistinguishable from a nonexistent report at the API layer (`API_SPEC.md` §13) — don't let a `404` vs. `200`-locked distinction leak whether another user's analysis exists.
- **Image upload security:** validate file type/size server-side before any processing; strip EXIF/GPS metadata on upload; store in access-controlled storage, never a publicly listable path.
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
- **Never assume an answer to a missing requirement** — including the payment model (one-time vs. subscription — confirmed one-time only for Phase 1), the AI layer choice (confirmed self-hosted OSS LLM, not the OpenAI Vision/Azure/AWS options discussed earlier with the client — see §19 item 8), or the authentication mechanism (unresolved — checkpoint task TASK-5.1).
- **Never let a report appear unlocked without a corresponding `succeeded` payment record** — this exact invariant is called out as a release blocker in `TESTING_PLAN.md` §1.2, not an edge case.
- **Never store raw card data, or store facial images anywhere but as a `storage_reference`** outside the database.

---

## 19. Project Context

**Current status:** Phase 1 (MVP) implementation, following the 113-task, 14-phase roadmap in `TASKS.md`. Documentation is complete for Phase 1 (`BRD.md`, `PRD.md`, `REQUIREMENT_ENGINEERING.md`, `PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `TASKS.md`, `TESTING_PLAN.md`, `CODING_STANDARDS.md` all exist and are internally consistent except for the scope note in §3.1). Phases 1–10 (project init, DB, backend foundation, frontend foundation, user module, questionnaire, upload, analysis, payment, report) are complete as of 2026-07-29 — **M4 (Payments Ready)** per `TASKS.md` §5 is now met.

**Phase 10 (Report Module) completed 2026-07-29:** `GET /api/v1/reports`, `GET /api/v1/reports/{id}`, and `GET /api/v1/reports/{id}/download` (TASK-10.1–10.8) are live, with the `403`/`404`-identical anti-enumeration rule from `API_SPEC.md` §13 enforced and tested. PDF generation (TASK-10.2) uses `reportlab` (added to `backend/pyproject.toml`) — a new dependency choice `REPORT_DESIGN_SPEC.md` explicitly left open ("does not define... PDF library choice"). `frontend/src/app/reports/[id]/page.tsx` (TASK-10.9) and the PDF download UI (TASK-10.10) are implemented and tested (62 backend tests, 17 new frontend tests, all passing; full backend suite 407/407, full frontend suite 79/79). **Open follow-up, not yet resolved:** the AI Report Generation stage (Phase 8) only ever produces a `summary` string per feature area — the richer optional fields `REPORT_TEMPLATE.md` §6 describes (`score`, `observations`, `strengths`, `weaknesses`, `recommendations`, `confidence`) are read defensively wherever present but are not guaranteed by the current LLM prompt/schema; extending that schema is Phase 8 scope, not touched here. `docs/report/REPORT_DESIGN_SPEC.md`/`REPORT_DATA_MAPPING.md`/`REPORT_TEMPLATE.md` already existed (not newly authored this phase) and were followed as the design source of truth.

**Post-Phase-10 client-requested change (2026-07-29):** two PDF changes, both client-directed, not self-initiated scope: (1) every one of the 11 Feature-Area Pages now embeds a close-up crop of that specific facial region from the user's own uploaded photo (e.g. the Eyes page shows an eyes crop) — new module `backend/app/modules/report/image_crops.py`, re-running the CV module's existing landmark detection against the original photo at render time rather than persisting raw landmarks (`DATABASE.md`/Phase 8's schema is untouched). (2) The running PDF header was corrected to the brand logo + "MyFace" wordmark + a short report title, with the Report ID removed from every interior page — `REPORT_DESIGN_SPEC.md` §8 had already specified this; the original TASK-10.2 implementation had drifted from it by printing `Report {id}` there, now fixed. `report_files.template_version` bumped `"1.0"` → `"1.1"` (not retroactive — see `REPORT_TEMPLATE.md` §14). All four design docs (`REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, `REPORT_DATA_MAPPING.md`, `ARCHITECTURE.md` §4.8) were updated to match. **Known limitation, documented not hidden:** MediaPipe's face mesh has no dedicated landmarks for Hair, Ears, Neck, Cheeks, Jaw, Chin, or Skin — those 7 areas' crop regions are a geometric approximation from the nearest trusted points, flagged in `REPORT_DESIGN_SPEC.md` §10.1 for the same product/design sign-off the pre-existing `face_shape` heuristic already carries.

**Second post-Phase-10 client-requested change (2026-07-29):** Report ID removed from *every* visible page (superseding the v1.1 Cover/Appendix placement above) — retained only as invisible PDF `/Subject` document metadata. Cover-page logo + "MyFace" wordmark enlarged to be the page's single largest element, via a new flowable `Drawing`-based rendering of the same mark (`pdf_generator.py::_logo_drawing`) alongside the existing small canvas-drawn header version. Purely visual — `TEMPLATE_VERSION` stayed at `"1.1"` (no Feature Section Template field changed); `REPORT_DESIGN_SPEC.md` gained a v1.2 entry.

**Third post-Phase-10 client-requested change (2026-07-29): Gemini report-content enrichment.** Same message also asked to integrate Google Gemini for richer per-section report content. Initially flagged back rather than implemented, since it reverses the confirmed Phase 1 decision that the AI layer is self-hosted-only, never a paid hosted API (`PROJECT_OVERVIEW.md`, `ARCHITECTURE.md` §15 item 8, `docs/adr/0002-open-source-llm-layer.md`) — the client was told this plainly, including that Ollama cannot run Gemini at all (Gemini has no downloadable weights; only Google's cloud API reaches it — Gemma is the separate, actually-local Google model). After that explanation, the client explicitly confirmed: direct Gemini API integration, not Ollama. **Implemented as a narrowly-scoped, opt-in exception:** new module `backend/app/modules/report/enrichment.py` calls Gemini only at PDF-render time, only when `GEMINI_API_KEY` is configured (unset by default — a real key was pasted in chat but never used/committed; the client added their own key to `backend/.env` directly, gitignored, per `CLAUDE.md` §14). It expands the existing terse per-feature `summary` into the fuller field set `REPORT_TEMPLATE.md` §6 already described (`observations`, `strengths`, `weaknesses`, `recommendations`, `confidence`) — `pdf_generator.py` already rendered all of these defensively, so no PDF-generator change was needed. **Never mutates `facial_analyses.analysis_content`** — the Phase 8 pipeline, the persisted analysis, and the on-screen report (`GET /api/v1/reports/{id}`) are completely unaffected; only this one PDF render's content differs, and only when enrichment succeeds (any failure falls back to the unenriched content, never blocking generation). `ARCHITECTURE.md` §15 item 8 and §4.8, and `REPORT_DATA_MAPPING.md` §3.7, document this exception. This resolves the "Open follow-up" flagged in the Phase 10 note above, for the PDF specifically — the persisted `analysis_content` and on-screen report still get only the terse Phase 8 output.

**Open items carried forward — do not resolve these by assumption.** Each has a designated checkpoint task; treat encountering one mid-implementation as a signal to flag it, not silently proceed:

| # | Open item | Blocks | Checkpoint |
|---|---|---|---|
| 1 | Authentication mechanism (guest-session vs. account-based) unresolved | User module, all ownership-scoped endpoints | TASK-5.1 |
| 2 | **PARTIALLY RESOLVED** (2026-07-28, TASK-8.6): runtime architecture decided — an Ollama-compatible HTTP client (`backend/app/modules/analysis/ai/llm_client.py`), reached via `LLM_RUNTIME_URL`, never a paid hosted API, per `ARCHITECTURE.md` §8. Two real spikes run against local Ollama (CPU-only, no GPU, `size_vram: 0`): `llama3.2:1b` (~1.45GB resident) took 57–68s per generation but produced weak, generic output; `llama3.2:3b` (~2.56GB resident) took a more variable 22–113s but produced coherent, complete, schema-valid output on first try — **promoted to `DEFAULT_MODEL`/`LLM_MODEL_NAME` default** after that comparison. `DEFAULT_TIMEOUT_SECONDS` raised to 180s (headroom above the slowest observed run). **Still unresolved:** all of this was measured on a developer's own machine, not the target Replit hosting tier — TASK-13.3 needs the same spike(s) re-run there before trusting these numbers for production sizing; if Replit is slower, `llama3.2:1b` is the tested fallback, or move to deferred/queued processing — never a paid hosted API. | AI layer integration, deployment sizing, report quality | TASK-8.6 (architecture + model choice + two real spikes done), TASK-13.3 (spike on the actual Replit tier still pending) |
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
