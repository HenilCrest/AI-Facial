# CLAUDE.md — AI Facial Analysis Platform

**Purpose of this file:** This is not a project summary. It is the permanent operating manual for Claude (Claude Code and any AI coding assistant) working on this codebase across sessions. It tells you *how to think and decide*, not just *what the project is*. When in doubt, this file tells you which document to open — it does not replace any of them.

**Client:** Jay Michaels · **Project:** AI-powered, self-service facial analysis platform (Qoves.com-style) · **Current phase:** Phase 1 / MVP implementation

**Phase 2 implementation status:** A complete, finalized Phase 2 documentation baseline exists (`PHASE2_REQUIREMENTS_ANALYSIS.md` → `PHASE2_TASKS.md`), and Phase 2 implementation is **complete: all 17 of `PHASE2_TASKS.md`'s phases are done** (§19 has the current phase-by-phase table), most recently Phase 17 (Testing/QA Handoff, 2026-08-08). This does **not** mean Phase 2 is release-ready — `PHASE2_TASKS.md` §25's blocker register still has open calibration/product/legal/infrastructure decisions gating Milestone F (§19). See §3.4 for how these documents fit into this file's authority model, and §3.4.4/§20 before inferring this completion authorizes starting any future phase beyond Phase 2.

---

## 1. Project Overview

The product is an **AI-powered facial analysis platform**: a user completes a branching onboarding questionnaire, uploads a facial photo, and receives an AI-generated, structured facial analysis report. The full report is gated behind a one-time Stripe payment.

- **Business purpose:** Replace slow, expensive, expert-reviewed facial analysis (the client's reference point is Qoves.com) with a fast, automated, self-service alternative — and validate whether that automated experience is compelling enough to become a real product.
- **MVP goal:** Prove the full loop — *questionnaire → photo upload → AI analysis → payment → report* — works end-to-end with real users, with no manual intervention, on a codebase the client's own team can keep building on.
- **Current phase:** Phase 1 (MVP) implementation, per `TASKS.md`'s 14-phase roadmap, with Phase 2 — confirmed as seven-pose guided capture, a deterministic scoring engine, an enriched 11-feature report, and AI-generated Before/After visualization (§3.4) — **implementation now complete: all 17 of `PHASE2_TASKS.md`'s phases are done** (§19), each started only on an explicit human go-ahead (§3.4.4), never inferred from the documentation baseline or a prior phase's completion alone. Completion is not the same as release readiness — `PHASE2_TASKS.md` §25's blocker register still gates launch (§19). Note this confirmed Phase 2 scope is narrower than earlier informal Phase 2 discussion: admin panel, a conversational assistant, a second payment provider, and email remain out of scope for Phase 2 too (`PHASE2_REQUIREMENTS_ANALYSIS.md` §16) — they're a hypothetical later phase, not part of Phase 2's documented scope.
- **Full narrative:** `PROJECT_OVERVIEW.md`, `BRD.md`, `PRD.md`. Do not re-read this section as a substitute for those — this is an index, not a replacement.

---

## 2. Project Vision

- **Current MVP objective:** Ship the confirmed Phase 1 feature set (questionnaire, upload, AI analysis, payment gate, report + PDF, basic dashboard) on Replit, with Next.js + FastAPI + PostgreSQL + MediaPipe/OpenCV + a self-hosted open-source LLM + Stripe.
- **Confirmed Phase 2 objective (implementation complete):** seven-pose guided capture (camera + upload) replacing the single-photo flow, a deterministic CV/scoring engine producing explainable numeric feature/overall scores, an enriched 11-feature report with per-feature visual evidence and radar/harmony visualization, and AI-generated Before/After visualization — fully specified across the Phase 2 document set (§3.4.1), all 17 `PHASE2_TASKS.md` phases implemented (§19). Release readiness is separately gated by the Phase 2 blocker register (§3.4.3, §25) — implementation completion does not resolve those items, and does not by itself authorize starting any future phase beyond Phase 2 (§3.4.4).
- **Longer-term vision (beyond Phase 2, still not current scope):** a conversational assistant over a user's own report, an internal admin review/edit capability, an additional payment provider, automated email, and analytics/conversion tracking. `PHASE2_REQUIREMENTS_ANALYSIS.md` §16 explicitly keeps these out of Phase 2 as well as Phase 1 — they remain **attachment points** documented in `PROJECT_OVERVIEW.md` §3/§15 and `ARCHITECTURE.md` §14/`DATABASE.md` §11, not work to start now.
- **Do not pull Phase 2 items into Phase 1 code**, even opportunistically ("since I'm already in this file..."). This has already been flagged as a live risk in `BRD.md` §14 and `PROJECT_OVERVIEW.md` §13. The same discipline applies to pulling longer-term-vision items into Phase 2 planning or code now that Phase 2 is underway.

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

### 3.3 Coding standards

`CODING_STANDARDS.md` — referenced by the original planning brief for this file and by `TASKS.md` §0 as an expected input — **now exists** (`docs/CODING_STANDARDS.md`, status: Approved, applies to all Phase 1 and Phase 2 work). It sits below `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` in authority (§3.2) — on conflict, those documents win, per its own opening note. Treat it as the answer to "how should this be written/organized/reviewed," not as a scope or design authority.
- Follow it for anything at the coding-standards level (naming, import ordering, docstring format, module organization) instead of inventing ad hoc precedent.
- Genuinely new coding-standards-level ambiguity it doesn't cover is still worth flagging as a question rather than silently establishing precedent — the document existing doesn't mean it's exhaustive.

### 3.4 Phase 2 Document Set

Phase 2 has its own complete, finalized documentation baseline — ten specification documents plus an implementation task breakdown, each opening with its own internal authority statement, all extending (never redesigning) the Phase 1 baseline in §3.2. **This baseline was a planning artifact; Phase 2 implementation is now in progress**, one `PHASE2_TASKS.md` phase at a time, each started only on an explicit human go-ahead (§3.4.4) — and nothing here supersedes §3.2's Phase 1 authority order or any other rule in this file.

#### 3.4.1 Phase 2 authority order (internal to Phase 2 planning)

| Order | Document | Governs |
|---|---|---|
| 1 | `PHASE2_REQUIREMENTS_ANALYSIS.md` | Finalized Phase 2 requirements baseline — the input every other Phase 2 document is built from |
| 2 | `PHASE2_BRD.md` | Confirmed Phase 2 business scope and objectives |
| 3 | `PHASE2_PRD.md` | Confirmed Phase 2 product behavior and user journey |
| 4 | `PHASE2_SCORING_SPEC.md` | Scoring methodology — authoritative for everything scoring-related in every downstream Phase 2 document |
| 5 | `PHASE2_ARCHITECTURE.md` | Phase 2 technical architecture and Phase 1 attachment points |
| 6 | `PHASE2_DATABASE.md` | Phase 2 persistence design |
| 7 | `PHASE2_API_SPEC.md` | Phase 2 API contract |
| 8 | `PHASE2_REPORT_DESIGN_SPEC.md` | Phase 2 report visual/structural/UX design |
| 9 | `PHASE2_REPORT_TEMPLATE.md` | Phase 2 report content/narrative rules for the LLM layer |
| 10 | `PHASE2_REPORT_DATA_MAPPING.md` | Phase 2 field-by-field data-mapping bridge |
| — | `PHASE2_TASKS.md` | **Not a design/requirements authority.** The execution plan derived from 1–10 — consult it for build order, task IDs, and the blocker register (§3.4.3), never to settle a requirement or design question. |

This mirrors the internal authority order each Phase 2 document already states about itself — don't reorder it per-task.

#### 3.4.2 Relationship to Phase 1 (continuity rule)

- **Phase 1 stays authoritative for Phase 1 behavior.** `BRD.md` / `PRD.md` / `ARCHITECTURE.md` / `DATABASE.md` / `API_SPEC.md` / `TASKS.md` / `TESTING_PLAN.md` (§3.2) are not modified, reinterpreted, or overridden by any Phase 2 document — every Phase 2 document says this of itself.
- **`capture_model` is the seam.** Phase 2's design keeps `capture_model = legacy` (Phase 1's single-photo flow) working unchanged, alongside `capture_model = phase2` (the seven-pose flow) — this is the mechanism that lets both coexist rather than Phase 2 replacing Phase 1 in place (`PHASE2_DATABASE.md` §21.1/§23, `PHASE2_API_SPEC.md` §18.1, `PHASE2_TASKS.md` §3 items 2–3). Never design or implement Phase 2 work in a way that requires migrating or breaking existing Phase 1 single-photo records.
- **No hybrid report model.** A given analysis is either a legacy Phase 1 report or a Phase 2 enriched report — never a blend (`PHASE2_TASKS.md` §3 item 4).
- **Extension, not redesign.** Every Phase 2 document explicitly disclaims modifying Phase 1 code, schema, or documentation. If a Phase 2 task ever seems to require changing existing Phase 1 behavior beyond an additive attachment point, that's a signal to stop and flag it — not a green light inferred from "Phase 2 needs it."
- **Questionnaire, authentication, and Stripe integration are unchanged** in Phase 2 (`PHASE2_REQUIREMENTS_ANALYSIS.md` P2-09; `PHASE2_TASKS.md` §1). Phase 2 tasks only extend these systems where an approved Phase 2 document explicitly requires it.

#### 3.4.3 Blocker / open-decision handling

`PHASE2_TASKS.md` §25 maintains a **Blocked / Open-Decision Register** (BLK-01 through BLK-27) — the Phase 2 counterpart to this file's §19 Open Items table — and it gets the same discipline:

- **Never resolve a `BLK-*` item by assumption.** Treat encountering one mid-implementation exactly like a §19 item: flag it, don't silently proceed and don't invent an answer beyond whatever conservative default the source document itself already documents.
- **Cite the register ID**, not just a restated ambiguity, when flagging a blocked item in code comments, commit messages, or task status — e.g., a `# TODO` blocked on scoring thresholds should reference `BLK-10`.
- **The register mixes categories — check "Current Status" before assuming a blocker stops work.** It spans genuinely open product/legal decisions (BLK-01 retention policy, BLK-23 disclaimer copy — need product/legal sign-off), calibration/research items with a resolution path already named in `PHASE2_TASKS.md` (BLK-06 pose-validation thresholds → `P2-VAL-CAL-001`, BLK-09 score scale → `P2-SCORE-CAL-003`), and low-risk proposed defaults awaiting confirmation (BLK-22, BLK-24, BLK-26). Not all 27 block a given task equally.
- **BLK-02 (AI-service client alignment)** is the same unresolved item as §19 item 8 in this file, not a newly discovered problem — Phase 2's larger generative workload just raises its stakes.
- **Do not add new Phase 2 blockers to this file.** This file indexes the register; it doesn't duplicate it. A genuinely new gap belongs in `PHASE2_TASKS.md` §25 — update this file only to note the register changed, not to restate its contents (same "flag, don't resolve" and "additive cross-referencing over rewrites" conventions used throughout this project).

#### 3.4.4 When Phase 2 authority applies

The Phase 2 authority order (§3.4.1) and continuity rules (§3.4.2) govern Phase 2 work now that implementation is underway (§1, §19) — the same rule that gated *starting* Phase 2 continues to gate **starting each next phase**: a complete documentation baseline, or a prior phase's completion, is not itself authorization to begin the next one. Do not instantiate a not-yet-started `PHASE2_TASKS.md` phase's tasks, migrations, or endpoints without an explicit human instruction to start that phase.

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
| **DRY** | The structured analysis JSON is the single source of truth for a report — consumed identically by the on-screen view, the PDF generator, and (Phase 2, once started) the enriched report UI and scoring/data-mapping pipeline (`ARCHITECTURE.md` §6, §13; Phase 2 counterpart in §3.4). Never create a second copy of report content. |
| **KISS** | Favor the deliberately lean six-table schema (`DATABASE.md` §4) over speculative normalization. Don't add tables for hypothetical future needs — Phase 2 evolution is designed to attach additively (`DATABASE.md` §11, `PHASE2_DATABASE.md` §1). |
| **YAGNI** | Do not build Phase 2 features (seven-pose capture, scoring engine, enriched report, Before/After) "for later" while Phase 1 is current — they are explicitly deferred until an explicit go-ahead (§3.4.4); building them now creates unreviewed, unbudgeted scope (`BRD.md` §14 scope-creep risk). The same applies, with even more force, to the longer-term items beyond Phase 2 (admin edit, chat, a second payment provider, email, analytics — §2). |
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

**For Phase 2 work (now underway, §3.4.4 still gates starting each next phase):** run the same loop, but substitute the Phase 2 authority order (§3.4.1) for the Requirement and Design steps, while still checking the Phase 1 documents each Phase 2 document is built on top of (§3.4.2) — most Phase 2 tasks touch both. Check `PHASE2_TASKS.md` §25 for a `BLK-*` blocker before implementing anything the register flags (§3.4.3).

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
| Coding style / conventions | `CODING_STANDARDS.md` (§3.3) — subordinate to `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` on conflict; flag genuine ambiguity it doesn't cover. |
| "Is this in scope for Phase 2?" / Phase 2 requirements, scope, business objectives | `PHASE2_REQUIREMENTS_ANALYSIS.md` → `PHASE2_BRD.md` → `PHASE2_PRD.md` (§3.4.1) |
| Phase 2 scoring methodology | `PHASE2_SCORING_SPEC.md` |
| Phase 2 system structure, module responsibilities, Phase 1 attachment points | `PHASE2_ARCHITECTURE.md` |
| Phase 2 database schema, API contract | `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md` |
| Phase 2 report visual design / content rules / data mapping | `PHASE2_REPORT_DESIGN_SPEC.md` / `PHASE2_REPORT_TEMPLATE.md` / `PHASE2_REPORT_DATA_MAPPING.md` |
| Phase 2 build order, task IDs, open blockers | `PHASE2_TASKS.md` (§25 for the blocker register — see §3.4.3) |

---

## 9. Coding Expectations

Full detail lives in `CODING_STANDARDS.md` (§3.3) — this is the operating summary, not a replacement. Hold this bar:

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
- **Validate before moving forward** — don't stack unvalidated assumptions across multiple tasks (e.g., don't build the Report Module against a guessed auth shape — the shape is confirmed; use `get_current_user` from TASK-5.3 directly).
- **Write tests for new functionality** as you build it (shift-left, per `TESTING_PLAN.md` §1.4), not as a deferred cleanup pass.
- **Do not leave TODOs without justification** — a bare `# TODO` is not acceptable; state what's blocking it (usually a numbered open item from §19).
- **Checkpoint tasks require a human decision before proceeding** — `TASKS.md` §22 flags three remaining: **TASK-8.6** (LLM runtime choice/feasibility), **TASK-13.1** (environment/open-item finalization), **TASK-13.3** (production LLM resource validation). Authentication (formerly a fourth checkpoint, TASK-5.1) is now a confirmed, direct build — see §14 and §19.

---

## 13. Testing Expectations

Full detail in `TESTING_PLAN.md` — summary of the operating posture:

- **Payment correctness is P0/critical, always.** Any test touching `payments` or `is_unlocked` fails the build on failure — never just a warning.
- **Deterministic vs. generative testing are different disciplines.** Test the CV stage (MediaPipe/OpenCV) with exact-match assertions. Test the LLM stage against **structural** contracts only — required fields, value ranges, schema validity — never exact text, since output is non-deterministic.
- **Never trust LLM output** — every structured JSON response is treated as untrusted input until schema-validated, the same posture as any external non-deterministic system.
- **Test the contract, not the implementation** — write tests against `API_SPEC.md`/`DATABASE.md` as the specification, so swapping the LLM runtime later doesn't require rewriting unrelated tests.
- **Shift-left** — every module's task list ends with an explicit "Module Tests Consolidation" task; write tests module-by-module as you build, not deferred to a single end-of-project QA pass.
- **Risk-tiered depth** (`TESTING_PLAN.md` §1.6): payment unlock/webhook idempotency/report authorization → 100% coverage target + mandatory security review; AI pipeline + upload validation + PDF generation → high coverage with explicit failure-path tests; questionnaire branching + dashboard → standard coverage; static/style-only endpoints → smoke-level.
- **Open items are tested defensively, not resolved.** File storage backend and auth mechanism are now confirmed (Cloudflare R2; session-cookie account auth) and tested against directly. Genuinely remaining items — max upload size, LLM feasibility, analysis-stuck timeout, rate-limit thresholds — are flagged as "pending confirmation" rather than hard-coding an assumed answer.
- **Exit bar:** a real, unassisted user completes questionnaire → upload → analysis → payment → report → PDF download end-to-end on the deployed Replit environment, behaving identically to staging.

---

## 14. Security Principles

Full detail in `ARCHITECTURE.md` §9 and `API_SPEC.md` §14 — this is the checklist to hold yourself to on every relevant change:

- **AUTHENTICATION & OWNERSHIP INVARIANT (confirmed, non-negotiable):** No questionnaire response, uploaded image, facial analysis, payment, report, or protected report file may be created or accessed outside an authenticated user context. Authentication is required before the questionnaire, upload, analysis, checkout, dashboard, report viewing, and report download steps — only the public landing page is guest-accessible. Never trust a client-supplied `user_id` for ownership under any circumstance; always resolve the current user from the authenticated session (`get_current_user`, TASK-5.3) and enforce authorization on the backend, not the frontend.
- **Confirmed mechanism:** session-cookie, account-based authentication (HttpOnly, Secure cookie issued on sign up/sign in) — see `ARCHITECTURE.md` §4.2a/§9. This is no longer an open item; do not re-litigate or invent an alternative mechanism.
- **Navigation invariant (confirmed, do not change without an explicit product-requirement change):**
  - Signed-out "Start My Analysis" → Sign In/Sign Up → success → Questionnaire.
  - Signed-out direct "Sign In" or "Sign Up" (from the landing-page nav) → success → Dashboard.
  - "Start New Analysis" from the Dashboard → Questionnaire.
  - Post-authentication redirects only ever resolve to a small, hardcoded allow-list of internal paths (TASK-4.9) — never an arbitrary client-supplied URL.
- **Authorization:** every questionnaire response, image, analysis, payment, report, or PDF fetch re-verifies ownership (`user_id`) against the authenticated session server-side — never trust a client-supplied user identifier in a request body.
- **No existence leakage:** a report belonging to another user must be indistinguishable from a nonexistent report at the API layer (`API_SPEC.md` §13) — don't let a `404` vs. `200`-locked distinction leak whether another user's analysis exists.
- **Image upload security:** validate file type/size server-side before any processing; strip EXIF/GPS metadata on upload; store in Cloudflare R2 (confirmed storage backend, `ARCHITECTURE.md` §11), never a publicly listable path — retrieval always goes through an authorized backend endpoint, never a bare object key.
- **Secrets:** all credentials (DB connection string, Stripe keys, LLM runtime config, session-signing secret, R2 credentials) via Replit's secrets manager / environment variables — never hardcoded, never committed.
- **HTTPS everywhere**, provided by the Replit hosting environment.
- **SQL injection prevention:** all DB access through parameterized queries or the ORM — no raw string-concatenated SQL, ever.
- **Webhook verification:** `POST /api/v1/payments/webhook` verifies the `Stripe-Signature` header before processing anything; unverified payloads are rejected with `401`, never processed "just in case."
- **Rate limiting:** applied to the LLM invocation path (`POST /api/v1/analysis`) and checkout-session creation, for cost/resource and abuse control respectively — exact thresholds are an open item (§19).
- **Sensitive data posture:** facial photos and the AI-generated analysis content are treated as sensitive personal data throughout — no image bytes are ever stored in the database (only a `storage_reference` R2 key); no PCI-scope payment data is ever stored anywhere in this schema (only Stripe's own opaque identifiers); no plaintext or reversibly-encrypted password is ever stored (`users.password_hash` is a salted hash only).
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
- ✅ Code follows the conventions in §9 and `CODING_STANDARDS.md`.
- ✅ Any open item touched by this feature is either resolved via its checkpoint task or explicitly still flagged as pending — never silently assumed closed.
- ✅ Documentation is updated where relevant (docstrings, README, or this file if a new architectural decision was made).
- ✅ No known regressions in previously completed modules (especially payment-unlock integrity — verify it wasn't inadvertently affected).

---

## 18. Things Claude Must Never Do

- **Never contradict `BRD.md` or `PRD.md`** on confirmed scope, even if `REQUIREMENT_ENGINEERING.md` (analyzing the superseded raw lead) suggests otherwise — see §3.1.
- **Never bypass the modular monolith architecture** in `ARCHITECTURE.md` by introducing microservices, a second backend process, or ad hoc cross-module calls that skip the defined boundaries.
- **Never modify an `/api/v1` endpoint's shape** without checking `API_SPEC.md` — and never make a breaking change to an existing `/api/v1` response in place (new version, per §15 of that document, is the only path for that).
- **Never change the database schema** without checking `DATABASE.md` — and never add a standalone `Report`-content table or a standalone `Questionnaire`-definition table; both were deliberately rejected (`DATABASE.md` §12).
- **Never ignore `CODING_STANDARDS.md`** (§3.3) — and never invent and silently enforce your own standard where it's genuinely silent, as if that were settled.
- **Never implement Phase 2 features** (seven-pose capture, scoring engine, enriched report, Before/After) as part of Phase 1 work, and never begin the next not-yet-started `PHASE2_TASKS.md` phase's tasks without an explicit human instruction to start that phase — a finished Phase 2 documentation baseline, or a prior phase's completion, is not that instruction (§3.4.4).
- **Never resolve a Phase 2 `BLK-*` register item by assumption**, and never treat a documented 🔵 proposed default as equivalent to a confirmed answer (§3.4.3) — same discipline as §19's Phase 1 open items.
- **Never implement the longer-term, beyond-Phase-2 features** (admin edit/review, chat assistant, PayPal, email, analytics/Pixel/GTM) as part of Phase 1 or Phase 2 work — `PHASE2_REQUIREMENTS_ANALYSIS.md` §16 keeps these out of Phase 2's confirmed scope too.
- **Never introduce a breaking change without explicit justification and a documented path** (e.g., an `/api/v2` bump, or a stated schema-migration plan).
- **Never create or expose access to a questionnaire response, uploaded image, facial analysis, payment, report, or protected report file outside an authenticated user context**, and never trust a client-supplied `user_id` for ownership — always resolve identity from the authenticated session (`get_current_user`). This is the confirmed authentication/ownership invariant (§14) and it is not subject to per-task reinterpretation.
- **Never change the confirmed navigation flow** (Start My Analysis while signed out → auth → questionnaire; direct Sign In/Sign Up → dashboard; Start New Analysis from dashboard → questionnaire, per §14) unless the underlying product requirement is explicitly changed.
- **Never assume an answer to a missing requirement** — including the payment model (one-time vs. subscription — confirmed one-time only for Phase 1) or the AI layer choice (confirmed self-hosted OSS LLM, not the OpenAI Vision/Azure/AWS options discussed earlier with the client — see §19 item 8). The authentication mechanism is **no longer** an open item — it is confirmed (§14) — so this bullet no longer applies to auth.
- **Never let a report appear unlocked without a corresponding `succeeded` payment record** — this exact invariant is called out as a release blocker in `TESTING_PLAN.md` §1.2, not an edge case.
- **Never store raw card data, or store facial images anywhere but as a `storage_reference`** outside the database.

---

## 19. Project Context

**Current status:** Phase 1 (MVP) implementation, following the 113-task, 14-phase roadmap in `TASKS.md`. Documentation is complete for Phase 1 (`BRD.md`, `PRD.md`, `REQUIREMENT_ENGINEERING.md`, `PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `TASKS.md`, `TESTING_PLAN.md` all exist and are internally consistent except for the scope note in §3.1). `CODING_STANDARDS.md` now exists and is Approved (§3.3).

**Phase 2 implementation status (as of 2026-08-08):** the full Phase 2 spec suite is complete and internally finalized — `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, `PHASE2_REPORT_DESIGN_SPEC.md`, `PHASE2_REPORT_TEMPLATE.md`, `PHASE2_REPORT_DATA_MAPPING.md`, and `PHASE2_TASKS.md` all exist (§3.4) — and implementation is in progress, one `PHASE2_TASKS.md` phase at a time, each started only on an explicit human instruction (§3.4.4), never inferred from the documentation baseline or a prior phase's completion alone:

| `PHASE2_TASKS.md` phase | Status |
|---|---|
| 0 — Pre-Implementation / Baseline | ✅ Complete |
| 1 — Database / Persistence Foundation | ✅ Complete |
| 2 — Seven-Pose Backend API | ✅ Complete |
| 3 — Seven-Pose Capture UI | ✅ Complete |
| 4 — Pose / Image Validation | ✅ Complete except one calibration item (P2-VAL-CAL-001 — 🔴 Decision Required) |
| 5 — Multi-Pose Analysis Pipeline | ✅ Complete except one calibration item (P2-CV-CAL-001 — 🔴 Decision Required) |
| 6 — Scoring Engine | 🟡 Partial — a provisional symmetry-only scoring path is wired in; the general per-feature formulas/weights/thresholds remain ⛔ Blocked pending BLK-08/09/10/11/12/14 (§3.4.3) |
| 7 — Report Generation Data Pipeline | ✅ Complete |
| 8 — Enriched Report UI | ✅ Complete |
| 9 — Derived Evidence | ✅ Complete |
| 10 — AI Before/After | ✅ Complete (generation mechanism only — BLK-07 stub; no image-generation provider selected) |
| 11 — Payment / Visibility Integration | ✅ Complete |
| 12 — Dashboard / Report History | ✅ Complete |
| 13 — PDF Generation | ✅ Complete |
| 14 — Error / Failure / Recovery | ✅ Complete |
| 15 — Security / Privacy | ✅ Complete (2026-08-07) — all 8 tasks (P2-SEC-001–008) done; BLK-01/BLK-05 remain 🔴 Open per the register but didn't block this phase's own scope (§25) |
| 16 — Observability / Performance | ✅ Complete (2026-08-07) — 5 of 6 tasks fully done; P2-OBS-004 (Before/After timing) is mechanism-complete, blocked on BLK-07 for meaningful data, same posture as Phase 10 |
| 17 — Testing / QA Handoff | ✅ Complete (2026-08-08) — all 11 tasks (P2-QA-001–011) done; P2-QA-008 is 🟡 mechanism-complete (both non-numeric scoring states verified end-to-end) but blocked on P2-SCORE-CAL-002/BLK-11 for the "realistic" seeded scenario its own Testing Notes call for, same "flag, don't resolve" posture as Phases 10/16 |

This table reflects `PHASE2_TASKS.md`'s own per-task status markers, not a separate tracking mechanism — treat that file as authoritative if the two ever drift, and update this table (not the blocker register) when a phase's status changes. The 27-item blocker register (`PHASE2_TASKS.md` §25) is unaffected by this progress and continues to gate exactly what it already gated — most items are calibration/research items or low-risk proposed defaults, not hard implementation blockers (§3.4.3).

**All 17 `PHASE2_TASKS.md` phases are now implemented.** `docs/PHASE2_TESTING_PLAN.md` (authored 2026-08-08, P2-QA-011) is the durable testing-plan deliverable Phase 17 exists to produce. What remains before Phase 2 is release-ready is not further phase implementation but the still-open items in `PHASE2_TASKS.md` §25's blocker register (calibration decisions: BLK-06/08/09/10/11/12/14; provider selection: BLK-07; product/legal: BLK-01/BLK-05; infrastructure: BLK-26/BLK-27) — per §25's own Milestone F exit criteria. Do not infer a green light to start any *future*, not-yet-scoped phase (beyond Phase 2) from this completion (§3.4.4/§20 still govern that).

**Next milestone:** Complete Phase 1 (Project Initialization) and build out Phase 5 (Authentication) before assigning downstream module work — nearly every subsequent endpoint depends on a working `get_current_user` dependency (TASK-5.3), per `TASKS.md` §23. Authentication is a confirmed, direct build in Phase 5, not a checkpoint decision.

**Open items carried forward — do not resolve these by assumption.** Each has a designated checkpoint task; treat encountering one mid-implementation as a signal to flag it, not silently proceed:

| # | Open item | Blocks | Checkpoint |
|---|---|---|---|
| 1 | ~~Authentication mechanism unresolved~~ — **Resolved:** account-based, session-cookie authentication is required before the entire analysis workflow (§14). Phase 5 (`TASKS.md`) builds this directly. | — (resolved) | Superseded — see Phase 5 |
| 2 | Local open-source LLM feasibility on Replit's hosting tier unvalidated — flagged as a real resource-constraint risk (Ollama-class inference is CPU/RAM-heavy; Replit's standard tiers may not support it) | AI layer integration, deployment sizing | TASK-8.6, TASK-13.3 |
| 3 | ~~File storage backend unresolved~~ — **Resolved:** Cloudflare R2 (§14, `ARCHITECTURE.md` §11). | — (resolved) | TASK-3.4, TASK-7.1 (implement against R2) |
| 4 | Image retention/consent policy unresolved (facial photos are sensitive biometric-adjacent data) | Upload module deletion behavior | TASK-7.2 (flag only; no deletion logic built pending policy) |
| 5 | Max upload size / accepted formats not specified by any source document | Upload validation | TASK-7.2 (use a conservative documented default; confirm before launch) |
| 6 | Report/schema and AI-prompt versioning policy unresolved | AI layer, Report module | Captured via `schema_version`/`prompt_version` columns only — no migration policy built yet |
| 7 | Report regeneration policy (user-facing "new analysis" vs. retry-only) unresolved | Frontend UX | TASK-8.10 (backend allows it per `DATABASE.md`; frontend exposure deferred) |
| 8 | **AI layer reconciliation with the client:** "OpenAI Vision" / "Azure OpenAI Vision" / "AWS Rekognition" were discussed by name with the client during scoping; the confirmed internal direction is a self-hosted open-source LLM instead. This substitution has **not yet been communicated to or reconfirmed with the client.** 2026-08-06: an optional, config-gated hosted-API backend (`analysis/ai/hosted_llm_client.py`, toggled via `Settings.llm_use_hosted_api`, default `false`) was added so a deployment can opt into a hosted provider (DeepSeek configured locally) without a code change. This is a mechanism only — Ollama/self-hosted remains the code-level default for every deployment that doesn't explicitly opt in, and this does **not** resolve this open item; it makes the reconciliation more urgent if the toggle is ever left on in a delivered environment. | Client expectation-setting, delivery acceptance | Should be resolved before final delivery, per `PROJECT_OVERVIEW.md` §8 and `BRD.md` §14 |
| 9 | PostgreSQL hosting (Replit-managed vs. external managed instance) unresolved | Deployment, encryption-at-rest/backup assumptions | TASK-13.1 |
| 10 | No confirmed delivery date — only informal client urgency expressed | Delivery planning | Should be clarified directly with the client, per `PROJECT_OVERVIEW.md` §12/§14 |
| 11 | Password reset scope unconfirmed | User Module frontend exposure | Not built in Phase 1 unless separately confirmed by the client (`API_SPEC.md` §16 item 11) |

---

## 20. Future Evolution

This file, and the documentation hierarchy in §3, is meant to persist beyond Phase 1. The Phase 2 document set (§3.4) already exists, so this section now governs **starting Phase 2 implementation**, not introducing its documents for the first time.

- **Confirm the trigger before starting each phase.** Phase 2 implementation is underway (§19), but neither a complete documentation baseline nor a prior phase's completion is itself authorization to begin the next phase's `PHASE2_TASKS.md` work (§3.4.4) — wait for an explicit instruction naming the next phase.
- **Continue following the same workflow (§7) and document-consultation discipline (§8)**, substituting the Phase 2 authority order (§3.4.1) for Phase 2-scoped decisions and the Phase 1 order (§3.2) for anything touching existing Phase 1 modules — most Phase 2 work touches both.
- **Phase 2 attaches, it doesn't restructure.** It's designed to attach to existing module boundaries and the structured-analysis-JSON contract via the `capture_model` seam (§3.4.2), not to require rewriting Phase 1 work — treat any apparent need to modify Phase 1 code/schema/docs as a stop-and-flag signal, not a Phase 2 requirement.
- **Work the blocker register down, don't route around it.** As `BLK-*` items in `PHASE2_TASKS.md` §25 get resolved, that resolution should show up as a status change in the register itself — this file should only be updated to reflect that Phase 2's overall readiness changed, not to re-host the register's contents (§3.4.3).
- **`CODING_STANDARDS.md` is now supplied and Approved** (§3.3) — the gap this bullet used to track before Phase 2 implementation started is closed; hold Phase 2 work to it going forward the same as Phase 1 work.
- **Revisit and update this file** whenever an open item in §19 (Phase 1) is resolved, or Phase 2's phase-by-phase table (§19) changes as further phases complete, so future sessions don't re-litigate a decision that's already been made.
- **If a future phase beyond Phase 2 is scoped** — admin panel, chat assistant, a second payment provider, email, analytics/conversion tracking, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §16's non-goals — give it the same treatment §3.4 gives Phase 2: its own document set, its own authority order added as a new §3.x, and its own blocker register referenced (not duplicated) from this file.

---

*This file should be treated as living documentation. If you (Claude) discover a genuine inconsistency between source documents beyond the one already flagged in §3.1, surface it to the human developer rather than silently picking a side — and propose an update to this file once it's resolved.*
