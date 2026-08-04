# TASKS.md — Implementation Roadmap
## AI Facial Analysis Platform (Phase 1 / MVP)

**Status:** Execution-ready implementation plan
**Audience:** Developers, Technical Leads, Claude Code, Cursor, GitHub Copilot
**Source of truth (do not redesign):** `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, Client Discussion & Meeting Notes, Project Instructions

---

## 0. Document Purpose & Traceability Note

This document plans **how and in what order** the already-finalized design gets built. It does not introduce new endpoints, tables, modules, or business rules. Every task below cites the source document/section it implements. Where the source documents themselves leave something unresolved (flagged there as an Open Question), this plan does **not** invent an answer — it either:

- implements the documented **default/confirmed** behavior explicitly described in the source (e.g., the confirmed session-cookie authentication mechanism), or
- schedules an explicit **checkpoint task** to get the open item resolved before the dependent module is built.

**⚠️ Input gap:** The planning brief for this document lists `CODING_STANDARDS.md` as an available source document. It was not found among the project's finalized documents (only `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, and the client discussion transcript exist). No coding-standards-specific tasks or conventions have been invented to fill this gap. Task descriptions below rely only on the architectural conventions already established in `ARCHITECTURE.md` (modular monolith, module boundaries, structured JSON contract, security posture). **Recommendation:** produce or supply `CODING_STANDARDS.md` before Phase 3 begins, or explicitly confirm none exists and this gap should be closed by the tech lead during Phase 1.

---

## 1. Confirmed Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Backend | FastAPI, Python, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| AI / Computer Vision | MediaPipe, OpenCV, Open-source LLM |
| Payments | Stripe |
| Hosting | Replit |

---

## 2. Carried-Forward Open Items (NOT resolved in this document)

These are restated from `ARCHITECTURE.md` §15, `DATABASE.md` §13, and `API_SPEC.md` §16 because they materially affect task sequencing. They must be resolved with the client/tech lead at the point noted, not assumed away mid-implementation.

| # | Open Item | Blocks | Checkpoint Task |
|---|---|---|---|
| 1 | ~~Authentication mechanism unresolved~~ — **Resolved:** account-based, session-cookie authentication is required before the entire analysis workflow; no guest/anonymous access beyond the landing page (`ARCHITECTURE.md` §4.2a/§9). Phase 5 below now builds this directly rather than gating on a decision. | — (resolved) | Superseded — see Phase 5 |
| 2 | Local open-source LLM feasibility on Replit hosting tier unvalidated | AI Layer integration, deployment sizing | TASK-8.6, TASK-13.3 |
| 3 | ~~File storage backend unresolved~~ — **Resolved:** Cloudflare R2 (`ARCHITECTURE.md` §11). | — (resolved) | TASK-3.4, TASK-7.1 (implement against R2) |
| 4 | Image retention/consent policy unresolved | Upload Module, deletion behavior | TASK-7.2 (flag only, no deletion logic built) |
| 5 | Max upload size / accepted formats not specified | Upload Module validation | TASK-7.2 (use conservative documented default, confirm before launch) |
| 6 | Report/schema and prompt versioning policy unresolved | AI Layer, Report Module | Captured via `schema_version`/`prompt_version` columns only — no migration policy built |
| 7 | Report regeneration policy (user-facing vs. retry-only) unresolved | Frontend UX for "new analysis" action | TASK-8.10 (backend allows it per `DATABASE.md`; frontend exposure deferred) |
| 8 | PostgreSQL hosting (Replit-managed vs. external) unresolved | Deployment | TASK-13.1 |
| 9 | Password reset scope unconfirmed | User Module (frontend exposure) | Not built in Phase 1 unless separately confirmed by the client; see `API_SPEC.md` §16 item 11 |

Each affected task below explicitly references the relevant row from this table rather than silently assuming a resolution.

---

## 3. Phase Overview

| Phase | Name | Primary Output |
|---|---|---|
| 1 | Project Initialization | Runnable empty frontend + backend skeletons on Replit |
| 2 | Database | All tables, constraints, indexes migrated |
| 3 | Backend Foundation | Cross-cutting backend infrastructure |
| 4 | Frontend Foundation | Cross-cutting frontend infrastructure |
| 5 | User Module (Authentication) | Sign up, sign in, sign out, session resolution, protected-route enforcement |
| 6 | Questionnaire Module | Branching questionnaire, end-to-end |
| 7 | Image Upload Module | Photo upload + validation, end-to-end |
| 8 | Analysis Module | CV + AI pipeline, end-to-end |
| 9 | Payment Module | Stripe checkout + webhook unlock, end-to-end |
| 10 | Report Module | Report content + PDF, end-to-end |
| 11 | Dashboard Module | User-facing report list |
| 12 | Testing | Full test suite across all modules |
| 13 | Deployment | Replit production deployment |
| 14 | Documentation | Handoff-ready documentation set |

---

## 4. Dependency Graph

```mermaid
flowchart TD
    P1["Phase 1: Project Initialization"] --> P2["Phase 2: Database"]
    P2 --> P3["Phase 3: Backend Foundation"]
    P1 --> P4["Phase 4: Frontend Foundation"]
    P3 --> P5["Phase 5: User Module"]
    P4 --> P5
    P5 --> P6["Phase 6: Questionnaire Module"]
    P5 --> P7["Phase 7: Image Upload Module"]
    P6 --> P8["Phase 8: Analysis Module"]
    P7 --> P8
    P8 --> P9["Phase 9: Payment Module"]
    P8 --> P10["Phase 10: Report Module"]
    P9 --> P10
    P10 --> P11["Phase 11: Dashboard Module"]
    P9 --> P11
    P6 --> P12["Phase 12: Testing"]
    P7 --> P12
    P8 --> P12
    P9 --> P12
    P10 --> P12
    P11 --> P12
    P12 --> P13["Phase 13: Deployment"]
    P13 --> P14["Phase 14: Documentation"]
```

**Notes:**
- Phase 6 (Questionnaire) and Phase 7 (Upload) can be built in parallel by two engineers/two AI sessions since neither depends on the other — both only depend on Phase 5.
- Phase 9 (Payment) and Phase 10 (Report) both depend on Phase 8 (Analysis must exist and be "completed" before checkout or report rendering makes sense), and Phase 10's download flow additionally depends on Phase 9's unlock flag.
- Documentation (Phase 14) is scheduled last but individual module README/docstring tasks are embedded inside each module's task list — Phase 14 is the consolidation and handoff pass, not the only place documentation happens.

---

## 5. Milestones

| Milestone | Definition of Done | Phases Covered |
|---|---|---|
| **M1 — Backend Ready** | Backend boots, connects to DB, health check green, all migrations applied | 1, 2, 3 |
| **M2 — Frontend Ready** | Frontend boots, shared components/hooks/API client in place, calls health endpoint successfully | 1, 4 |
| **M3 — Core Loop Ready** | Questionnaire → Upload → Analysis pipeline runs end-to-end and produces a `completed` structured analysis | 5, 6, 7, 8 |
| **M4 — Payments Ready** | Stripe checkout + webhook reliably flips `is_unlocked`; report content/PDF gated correctly | 9, 10 |
| **M5 — MVP Complete** | Dashboard live, full test suite passing, deployed on Replit, documentation delivered | 11, 12, 13, 14 |

---

## 6. Code Review Gates

A phase may not be marked complete, and the next phase may not start against its output, until:

- [ ] All tasks in the phase have an associated PR merged to the main branch.
- [ ] All new/changed code has passing unit tests (see per-task Testing Requirements).
- [ ] Lint (backend: `ruff`/`flake8` equivalent; frontend: `eslint`) passes with zero errors.
- [ ] Type checking passes (`mypy` or equivalent for backend; `tsc --noEmit` for frontend).
- [ ] Any new/changed endpoint matches `API_SPEC.md` exactly (path, method, request/response shape, status codes) — reviewer diffs against the spec, not against memory.
- [ ] Any new/changed table/column/constraint matches `DATABASE.md` exactly.
- [ ] No task has silently resolved one of the Section 2 Open Items without an explicit checkpoint decision recorded.
- [ ] Module-level docstrings/README updated for any new module (see Phase 14 for the consolidation pass).

---

## 7. AI Coding Workflow Guidance (Claude Code / Cursor / Copilot)

- **One task per prompt/session.** Each task below is scoped to be completed, reviewed, and committed independently.
- **Never implement two modules in the same session.** E.g., do not combine Payment webhook logic with Report generation in one pass, even though they interact.
- **Load only the relevant context.** For a given task, the AI session should be given: this task's entry, the specific section(s) of `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md` it cites, and the files it will touch — not the entire document set every time.
- **Commit after each completed task**, using the Task ID in the commit message (e.g., `TASK-8.6: integrate open-source LLM client`).
- **Do not let the AI "improve" the architecture, schema, or API contract while implementing a task.** If a real gap is found, stop and raise it as a new open item rather than silently deviating from `ARCHITECTURE.md`/`DATABASE.md`/`API_SPEC.md`.
- **Re-run the relevant Code Review Gate checklist (Section 6) before merging**, not just before ending the phase.
- **Tasks marked with a 🔴 in "Notes on Open Items"** require an explicit human decision recorded in the PR description before the AI proceeds with implementation details that depend on it.

---

## 8. Phase 1 — Project Initialization

**Goal:** A runnable, empty-but-structured frontend and backend, version-controlled, running on Replit.

### TASK-1.1 — Initialize Monorepo Structure

- **Module:** Project Initialization
- **Description:** Create the top-level repository structure with `backend/` and `frontend/` as sibling directories, matching the modular-monolith backend + Next.js frontend split confirmed in `ARCHITECTURE.md` §3/§11.
- **Dependencies:** None
- **Files to Create:**
  - `README.md` (placeholder, filled in Phase 14)
  - `.gitignore`
  - `backend/` (empty dir)
  - `frontend/` (empty dir)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Repository initialized with `git init` (or confirmed existing repo).
  - [ ] `.gitignore` excludes `node_modules`, `__pycache__`, `.env`, build artifacts.
  - [ ] Folder structure matches `ARCHITECTURE.md` §3 (frontend/backend separation).
- **Testing Requirements:** Manual — repo clones and shows expected structure.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Empty, version-controlled monorepo skeleton.

---

### TASK-1.2 — Initialize Next.js Frontend Project

- **Module:** Project Initialization
- **Description:** Scaffold the Next.js + React + TypeScript project inside `frontend/`, per the confirmed frontend stack (`ARCHITECTURE.md` §4.1).
- **Dependencies:** TASK-1.1
- **Files to Create:**
  - `frontend/package.json`
  - `frontend/tsconfig.json`
  - `frontend/next.config.js`
  - `frontend/src/app/layout.tsx`
  - `frontend/src/app/page.tsx`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `npm run dev` starts the app locally without errors.
  - [ ] TypeScript strict mode enabled.
  - [ ] App Router structure used (`src/app`).
- **Testing Requirements:** Manual — dev server starts, default page renders.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Bootable Next.js app with no business logic yet.

---

### TASK-1.3 — Initialize FastAPI Backend Project

- **Module:** Project Initialization
- **Description:** Scaffold the FastAPI + Python project inside `backend/`, per `ARCHITECTURE.md` §4.2 and the confirmed modular-monolith structure (one deployable ASGI app, internally divided by module).
- **Dependencies:** TASK-1.1
- **Files to Create:**
  - `backend/pyproject.toml` (or `requirements.txt`)
  - `backend/app/__init__.py`
  - `backend/app/main.py`
  - `backend/app/modules/__init__.py`
  - `backend/app/core/__init__.py`
  - `backend/app/db/__init__.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `uvicorn app.main:app --reload` boots without errors.
  - [ ] Root endpoint returns a basic 200 response.
  - [ ] Folder layout reflects the module boundaries in `ARCHITECTURE.md` §4 (questionnaire, upload, analysis, payment, report, dashboard as future sibling packages under `app/modules/`).
- **Testing Requirements:** Manual — server boots; smoke-test root route.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Bootable FastAPI app with empty module scaffolding.

---

### TASK-1.4 — Configure Linting & Formatting

- **Module:** Project Initialization
- **Description:** Set up backend linting/formatting (e.g., `ruff`/`black`/`mypy`) and frontend linting/formatting (`eslint`/`prettier`/`tsc`), so every subsequent task is checked against a consistent baseline. Absent a supplied `CODING_STANDARDS.md` (see §0), this task uses conventional, widely-adopted defaults for each language rather than inventing a bespoke standard.
- **Dependencies:** TASK-1.2, TASK-1.3
- **Files to Create:**
  - `backend/pyproject.toml` (lint/format config sections, or `ruff.toml`)
  - `backend/mypy.ini`
  - `frontend/.eslintrc.json`
  - `frontend/.prettierrc`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `lint` and `format:check` scripts runnable on both projects.
  - [ ] Type-checking scripts runnable on both projects.
  - [ ] CI-equivalent local script (`make lint` or `npm run lint && ruff check .`) documented.
- **Testing Requirements:** Manual — run all lint/type-check commands against the empty scaffolds.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Enforceable lint/format/type-check baseline for all future PRs.

---

### TASK-1.5 — Environment Variable Scaffolding

- **Module:** Project Initialization
- **Description:** Establish `.env.example` files for both projects, enumerating every configuration value known to be required by the confirmed architecture (DB connection string, Stripe keys, LLM runtime config, session secret), without supplying real values. Directly supports `ARCHITECTURE.md` §9 ("Environment variables... injected via environment variables, not hardcoded").
- **Dependencies:** TASK-1.2, TASK-1.3
- **Files to Create:**
  - `backend/.env.example`
  - `frontend/.env.example`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `.env.example` lists every variable referenced anywhere in `ARCHITECTURE.md` §9/§11 (DB URL, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, LLM runtime endpoint/config, session/auth secret).
  - [ ] Real `.env` files are git-ignored (verified against TASK-1.1).
- **Testing Requirements:** Manual review against `ARCHITECTURE.md` §9/§11.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Documented, complete environment variable contract for both apps.

---

### TASK-1.6 — Replit Run Configuration

- **Module:** Project Initialization
- **Description:** Configure Replit-specific run configuration (`.replit`, Nix/module config) so both the frontend and backend run within a single Replit project, per the explicit client requirement and `ARCHITECTURE.md` §11 deployment diagram.
- **Dependencies:** TASK-1.2, TASK-1.3
- **Files to Create:**
  - `.replit`
  - `replit.nix` (or equivalent, depending on Replit's current configuration format)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Project runs on Replit with both frontend and backend reachable.
  - [ ] Run configuration matches the single-Replit-project deployment model in `ARCHITECTURE.md` §11.
- **Testing Requirements:** Manual — deploy scaffold to Replit, confirm both processes start.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Working Replit project shell hosting both apps.
- **Notes on Open Items:** None yet — full production configuration deferred to TASK-13.3.

---

## 9. Phase 2 — Database

**Goal:** Every table, relationship, constraint, and index from `DATABASE.md` exists in PostgreSQL via Alembic migrations, and matches the ERD exactly.

### TASK-2.1 — Configure SQLAlchemy Engine & Session Management

- **Module:** Database
- **Description:** Set up the SQLAlchemy engine, declarative base, and session factory, reading the connection string from environment configuration (TASK-1.5).
- **Dependencies:** TASK-1.3, TASK-1.5
- **Files to Create:**
  - `backend/app/db/base.py`
  - `backend/app/db/session.py`
- **Files to Modify:** `backend/app/main.py` (wire startup DB check)
- **Acceptance Criteria:**
  - [ ] Engine connects successfully to a local/dev PostgreSQL instance.
  - [ ] Session factory usable via dependency injection (wired fully in TASK-3.3).
- **Testing Requirements:** Unit test for session factory creation; manual connection smoke test.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Working SQLAlchemy connection layer.

---

### TASK-2.2 — Configure Alembic

- **Module:** Database
- **Description:** Initialize Alembic for migration management, pointed at the SQLAlchemy metadata from TASK-2.1.
- **Dependencies:** TASK-2.1
- **Files to Create:**
  - `backend/alembic.ini`
  - `backend/alembic/env.py`
  - `backend/alembic/script.py.mako`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `alembic revision --autogenerate` produces a valid (initially empty) migration.
  - [ ] `alembic upgrade head` / `alembic downgrade base` both succeed against a dev database.
- **Testing Requirements:** Manual — run upgrade/downgrade cycle.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Working migration tooling.

---

### TASK-2.3 — `users` Model & Migration

- **Module:** Database
- **Description:** Implement the `users` table exactly per `DATABASE.md` §5.1 — UUID PK, nullable-unique `email`, `created_at`, `last_seen_at`. This is the minimal identity anchor; no authentication columns are added here (see Open Item #1).
- **Dependencies:** TASK-2.2
- **Files to Create:**
  - `backend/app/db/models/user.py`
  - `backend/alembic/versions/xxxx_create_users_table.py`
- **Files to Modify:** `backend/app/db/base.py` (register model)
- **Acceptance Criteria:**
  - [ ] Columns, types, nullability, and defaults match `DATABASE.md` §5.1 exactly.
  - [ ] Unique index on `email` (nullable-unique).
  - [ ] Migration applies cleanly and is reversible.
- **Testing Requirements:** Unit test — model instantiation and constraint behavior (duplicate email rejected, null email allowed, duplicate null emails allowed).
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** `users` table live in the dev database.
- **Notes on Open Items:** 🔴 Open Item #1 — do not add password/token columns here; that is explicitly deferred until authentication is confirmed.

---

### TASK-2.4 — `questionnaire_responses` Model & Migration

- **Module:** Database
- **Description:** Implement `questionnaire_responses` exactly per `DATABASE.md` §5.2 — UUID PK, `user_id` FK (`ON DELETE RESTRICT`), JSONB `responses` with non-empty-object check constraint, `completed_at`, `created_at`.
- **Dependencies:** TASK-2.3
- **Files to Create:**
  - `backend/app/db/models/questionnaire_response.py`
  - `backend/alembic/versions/xxxx_create_questionnaire_responses_table.py`
- **Files to Modify:** `backend/app/db/base.py`
- **Acceptance Criteria:**
  - [ ] FK to `users.id` with `ON DELETE RESTRICT`.
  - [ ] Check constraint enforces non-null, non-empty JSON object.
  - [ ] Index on `user_id`.
- **Testing Requirements:** Unit test — check constraint rejects empty `{}`/`null`; FK rejects orphan `user_id`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** `questionnaire_responses` table live.

---

### TASK-2.5 — `uploaded_images` Model & Migration

- **Module:** Database
- **Description:** Implement `uploaded_images` exactly per `DATABASE.md` §5.3 — UUID PK, `user_id` FK, `storage_reference`, `mime_type`, `file_size_bytes` (>0 check), `validation_status` enum (`pending`/`valid`/`rejected`), `rejection_reason`, `created_at`.
- **Dependencies:** TASK-2.3
- **Files to Create:**
  - `backend/app/db/models/uploaded_image.py`
  - `backend/alembic/versions/xxxx_create_uploaded_images_table.py`
- **Files to Modify:** `backend/app/db/base.py`
- **Acceptance Criteria:**
  - [ ] `file_size_bytes > 0` check constraint present.
  - [ ] `validation_status` constrained to the three documented values.
  - [ ] Indexes on `user_id` and `validation_status`.
- **Testing Requirements:** Unit test — constraint violations rejected (zero/negative size, invalid status value).
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** `uploaded_images` table live.
- **Notes on Open Items:** 🔴 Open Item #3 — `storage_reference` stays an opaque `TEXT` column; no assumption about Replit-native vs. external object store is encoded here.

---

### TASK-2.6 — `facial_analyses` Model & Migration

- **Module:** Database
- **Description:** Implement `facial_analyses` exactly per `DATABASE.md` §5.4 — the central structured-analysis record with `measurements`/`analysis_content` JSONB, `schema_version`, `prompt_version`, `status` enum, `is_unlocked` + `unlocked_at` with its check constraint, and all three FKs (`user_id`, `questionnaire_response_id`, `uploaded_image_id`).
- **Dependencies:** TASK-2.4, TASK-2.5
- **Files to Create:**
  - `backend/app/db/models/facial_analysis.py`
  - `backend/alembic/versions/xxxx_create_facial_analyses_table.py`
- **Files to Modify:** `backend/app/db/base.py`
- **Acceptance Criteria:**
  - [ ] `status` constrained to `pending`/`processing`/`completed`/`failed`.
  - [ ] `is_unlocked = false OR unlocked_at IS NOT NULL` check constraint present.
  - [ ] No uniqueness constraint on `(questionnaire_response_id, uploaded_image_id)` — retries are intentionally allowed per `DATABASE.md` §5.4 Notes.
  - [ ] Composite index `(user_id, created_at DESC)`; single indexes on `is_unlocked`, `status`.
- **Testing Requirements:** Unit test — check constraint on unlock/unlocked_at pairing; verify duplicate input pairs are permitted.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** `facial_analyses` table live, matching the single-source-of-truth design in `ARCHITECTURE.md` §6.

---

### TASK-2.7 — `payments` Model & Migration

- **Module:** Database
- **Description:** Implement `payments` exactly per `DATABASE.md` §5.5 — `provider` (free text, not hardcoded to Stripe), unique `provider_checkout_session_id`, unique-when-present `provider_payment_intent_id`, `amount_cents` (>0 check), `currency`, `status` enum with the `succeeded ⇒ webhook_confirmed_at` check, and the partial-unique rule enforcing at most one `succeeded` payment per `facial_analysis_id`.
- **Dependencies:** TASK-2.6
- **Files to Create:**
  - `backend/app/db/models/payment.py`
  - `backend/alembic/versions/xxxx_create_payments_table.py`
- **Files to Modify:** `backend/app/db/base.py`
- **Acceptance Criteria:**
  - [ ] Partial unique index enforcing "at most one `succeeded` payment per `facial_analysis_id`" implemented (e.g., unique index on `facial_analysis_id` filtered `WHERE status = 'succeeded'`).
  - [ ] Unique constraints on both provider identifier columns per the documented rules.
  - [ ] Check constraints for `amount_cents` and the `succeeded`/`webhook_confirmed_at` pairing.
- **Testing Requirements:** Unit test — second `succeeded` payment on the same analysis is rejected; duplicate `provider_checkout_session_id` rejected.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** `payments` table live, ready to back idempotent webhook handling.

---

### TASK-2.8 — `report_files` Model & Migration

- **Module:** Database
- **Description:** Implement `report_files` exactly per `DATABASE.md` §5.6 — `facial_analysis_id` FK, `storage_reference`, `template_version`, `status` enum with the `generated ⇒ storage_reference` check, `file_size_bytes`, `generated_at`.
- **Dependencies:** TASK-2.6
- **Files to Create:**
  - `backend/app/db/models/report_file.py`
  - `backend/alembic/versions/xxxx_create_report_files_table.py`
- **Files to Modify:** `backend/app/db/base.py`
- **Acceptance Criteria:**
  - [ ] Check constraint: `status <> 'generated' OR storage_reference IS NOT NULL`.
  - [ ] Composite index `(facial_analysis_id, created_at DESC)`.
- **Testing Requirements:** Unit test — constraint rejects a `generated` row with null `storage_reference`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** `report_files` table live.

---

### TASK-2.9 — Full Index & Constraint Verification Pass

- **Module:** Database
- **Description:** A dedicated verification task (not new tables) that cross-checks every index and constraint listed in `DATABASE.md` §8/§9 against the actual migrated schema, closing any gap left by the per-table tasks above.
- **Dependencies:** TASK-2.3, TASK-2.4, TASK-2.5, TASK-2.6, TASK-2.7, TASK-2.8
- **Files to Create:**
  - `backend/tests/db/test_schema_matches_spec.py`
- **Files to Modify:** Any migration file where a gap is found.
- **Acceptance Criteria:**
  - [ ] Every index listed in `DATABASE.md` §9's indexing strategy table exists in the migrated schema.
  - [ ] Every FK's `ON DELETE RESTRICT` posture (§8) is verified.
  - [ ] No JSONB column has an index added (per §9, intentionally none in Phase 1).
- **Testing Requirements:** Integration test that introspects the live schema (`information_schema`) and asserts against the documented list.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Automated schema-vs-spec conformance test, runnable in CI going forward.

---

### TASK-2.10 — Seed Data Script (Development Only)

- **Module:** Database
- **Description:** Optional local-development convenience script to seed a sample user, questionnaire response, and image row for manual testing. Not a production requirement — no seed data need was confirmed by any source document.
- **Dependencies:** TASK-2.9
- **Files to Create:**
  - `backend/scripts/seed_dev_data.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Script is idempotent (safe to re-run).
  - [ ] Script is excluded from any production deployment path.
- **Testing Requirements:** Manual — run against a dev DB, verify rows created without error.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Low
- **Deliverables:** Optional dev convenience script.

---

## 10. Phase 3 — Backend Foundation

**Goal:** Cross-cutting backend infrastructure that every module depends on, built once.

### TASK-3.1 — Application Configuration

- **Module:** Backend Foundation
- **Description:** Centralized settings loader (e.g., Pydantic `BaseSettings`) reading all environment variables defined in TASK-1.5, with typed access throughout the app.
- **Dependencies:** TASK-1.5, TASK-2.1
- **Files to Create:**
  - `backend/app/core/config.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] All variables from `.env.example` are represented as typed settings fields.
  - [ ] Missing required variables fail fast at startup with a clear error.
- **Testing Requirements:** Unit tests for settings loading (valid config, missing-required-field failure).
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Single typed configuration object used app-wide.

---

### TASK-3.2 — Logging Setup

- **Module:** Backend Foundation
- **Description:** Structured application logging (request-scoped correlation IDs, log level from config), used across all modules for consistent operational visibility.
- **Dependencies:** TASK-3.1
- **Files to Create:**
  - `backend/app/core/logging.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] Log level configurable via environment.
  - [ ] Each request logs method, path, status, duration, and a correlation ID.
  - [ ] No sensitive data (image bytes, payment identifiers beyond opaque IDs, full `analysis_content`) is logged — matches the sensitive-data posture in `ARCHITECTURE.md` §9.
- **Testing Requirements:** Unit test — log formatter output; manual review that no sensitive fields are emitted.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** App-wide structured logging.

---

### TASK-3.3 — Database Session Dependency Injection

- **Module:** Backend Foundation
- **Description:** FastAPI dependency (`get_db`) providing a request-scoped SQLAlchemy session with commit/rollback lifecycle management, used by every module's repository layer.
- **Dependencies:** TASK-2.1, TASK-3.1
- **Files to Create:**
  - `backend/app/core/dependencies.py`
- **Files to Modify:** `backend/app/db/session.py`
- **Acceptance Criteria:**
  - [ ] Session closes/rolls back correctly on exception.
  - [ ] Dependency is reusable via `Depends(get_db)` in any router.
- **Testing Requirements:** Unit test — session lifecycle on success and on raised exception.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Reusable DB session dependency.

---

### TASK-3.4 — File Storage Abstraction Interface

- **Module:** Backend Foundation
- **Description:** Define a storage-backend-agnostic interface (`save`, `get_url`/`read`, `delete`) used by the Upload and Report modules, so the concrete backend (Replit-native vs. external object store) can be swapped without touching calling code. Directly addresses Open Item #3 by isolating, not resolving, the decision.
- **Dependencies:** TASK-3.1
- **Files to Create:**
  - `backend/app/core/storage/base.py` (interface)
  - `backend/app/core/storage/local_storage.py` (default concrete implementation for Replit's filesystem)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Interface defined with methods sufficient for both image and PDF storage use cases.
  - [ ] A working default implementation exists so Phases 7/10 are not blocked while Open Item #3 remains open.
  - [ ] Interface returns an opaque reference string matching the `storage_reference` column semantics in `DATABASE.md` §5.3/§5.6.
- **Testing Requirements:** Unit tests for the default implementation (save/read/delete round-trip).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Swappable storage abstraction, unblocking Upload and Report modules.
- **Notes on Open Items:** 🔴 Open Item #3 — this task deliberately does not resolve the storage backend decision; it makes the decision cheap to change later.

---

### TASK-3.5 — Standard Response Envelope

- **Module:** Backend Foundation
- **Description:** Implement the shared success/error response envelope defined in `API_SPEC.md` §6, as reusable Pydantic models/utility functions so every endpoint returns an identical shape.
- **Dependencies:** TASK-3.1
- **Files to Create:**
  - `backend/app/core/responses.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `success_response(data, message)` and `error_response(message, errors)` helpers match `API_SPEC.md` §6 exactly, including `errors[]` always being an array.
  - [ ] List endpoints wrap arrays under a named key, never a bare array (per §6).
- **Testing Requirements:** Unit tests asserting exact JSON shape for both success and error helpers.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Shared envelope helpers used by every subsequent router task.

---

### TASK-3.6 — Global Exception Handler

- **Module:** Backend Foundation
- **Description:** Central FastAPI exception handlers mapping domain exceptions (not found, forbidden, conflict, validation, rate-limited) to the correct HTTP status codes and the standard error envelope from TASK-3.5, per the status-code table in `API_SPEC.md` §10.
- **Dependencies:** TASK-3.5
- **Files to Create:**
  - `backend/app/core/exceptions.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] Custom exception classes exist for each row of `API_SPEC.md` §10 (`NotFoundError`, `ForbiddenError`, `ConflictError`, `ValidationError`, `RateLimitedError`, etc.).
  - [ ] Unhandled exceptions fall through to a generic `500` using the standard envelope, never leaking stack traces to the client.
- **Testing Requirements:** Unit tests — each exception type maps to its documented status code and envelope shape.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Consistent error handling used by every module.

---

### TASK-3.7 — Security / Session Utilities

- **Module:** Backend Foundation
- **Description:** Foundational session/cookie signing utilities (issuance and verification of the session token underlying `ARCHITECTURE.md` §4.2a's confirmed session-cookie authentication) that the User Module (Phase 5) wires into `get_current_user` and password hashing (TASK-5.1).
- **Dependencies:** TASK-3.1
- **Files to Create:**
  - `backend/app/core/security.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Utility functions exist to issue and verify a signed, opaque session identifier suitable for an HttpOnly cookie.
- **Testing Requirements:** Unit tests — issue/verify round-trip; tampered/expired token rejected.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Session primitives ready for the User Module to consume.

---

### TASK-3.8 — Rate Limiting Middleware

- **Module:** Backend Foundation
- **Description:** Generic rate-limiting middleware/dependency, configurable per-route, to be applied specifically to the LLM-invocation path (`POST /api/v1/analysis`) and checkout-session creation (`POST /api/v1/payments/checkout`) per `ARCHITECTURE.md` §9 and `API_SPEC.md` §14. Exact thresholds are unconfirmed (`API_SPEC.md` §16 item 3) — this task ships with a documented, conservative default that can be tuned without code changes.
- **Dependencies:** TASK-3.6
- **Files to Create:**
  - `backend/app/core/rate_limit.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Rate limit is configurable (per-route threshold, window) via settings from TASK-3.1.
  - [ ] Exceeding the limit returns `429` via the TASK-3.6 exception handler, matching `API_SPEC.md` §10.
- **Testing Requirements:** Unit tests — under-limit passes, over-limit returns `429` with correct envelope.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** Medium
- **Deliverables:** Reusable rate-limit dependency, applied later in TASK-8.12 and TASK-9.3.

---

### TASK-3.9 — Core Middleware (CORS, Request Logging, Correlation IDs)

- **Module:** Backend Foundation
- **Description:** Wire CORS (restricted to the frontend's origin), request-logging middleware (from TASK-3.2), and correlation-ID propagation into the FastAPI app.
- **Dependencies:** TASK-3.2
- **Files to Create:**
  - `backend/app/core/middleware.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] CORS restricts origins to the configured frontend URL(s), not `*`.
  - [ ] Every request/response pair is logged with a correlation ID.
- **Testing Requirements:** Integration test — CORS preflight behavior; correlation ID present in logs and response headers.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Hardened middleware stack.

---

### TASK-3.10 — Health Check Endpoint

- **Module:** Backend Foundation
- **Description:** `GET /health` (or `/api/v1/health`) endpoint verifying DB connectivity, used for Replit health checks and deployment validation (TASK-13.4).
- **Dependencies:** TASK-3.3
- **Files to Create:**
  - `backend/app/core/health.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] Returns `200` with DB status when healthy.
  - [ ] Returns `500`/degraded status when the DB is unreachable.
- **Testing Requirements:** Integration test — healthy and DB-down scenarios.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Working health endpoint.

---

### TASK-3.11 — OpenAPI / Swagger Configuration

- **Module:** Backend Foundation
- **Description:** Configure FastAPI's automatic OpenAPI docs (title, version `v1`, tags per module) so the generated schema stays aligned with `API_SPEC.md` as modules are added.
- **Dependencies:** TASK-3.1
- **Files to Create:** None (configuration only)
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] `/docs` and `/openapi.json` are reachable.
  - [ ] API is versioned under `/api/v1` per `API_SPEC.md` §15.
- **Testing Requirements:** Manual — visit `/docs`, confirm versioning and tag grouping.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Live, versioned Swagger UI.

---

## 11. Phase 4 — Frontend Foundation

**Goal:** Cross-cutting frontend infrastructure every page/module depends on.

### TASK-4.1 — Frontend Folder Structure & Routing Scaffold

- **Module:** Frontend Foundation
- **Description:** Establish the Next.js App Router folder convention for all planned pages (landing, sign in, sign up, questionnaire, upload, analysis status, checkout, reports, dashboard) per the user journey in `PROJECT_OVERVIEW.md` §7. Pages are stubs at this stage.
- **Dependencies:** TASK-1.2
- **Files to Create:**
  - `frontend/src/app/signin/page.tsx`
  - `frontend/src/app/signup/page.tsx`
  - `frontend/src/app/questionnaire/page.tsx`
  - `frontend/src/app/upload/page.tsx`
  - `frontend/src/app/analysis/[id]/page.tsx`
  - `frontend/src/app/reports/[id]/page.tsx`
  - `frontend/src/app/dashboard/page.tsx`
- **Files to Modify:** `frontend/src/app/page.tsx` (landing)
- **Acceptance Criteria:**
  - [ ] All routes from `PROJECT_OVERVIEW.md` §7's user journey, including sign in/sign up, exist as navigable stub pages.
- **Testing Requirements:** Manual — navigate between all stub routes.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Navigable route skeleton.

---

### TASK-4.2 — API Client

- **Module:** Frontend Foundation
- **Description:** A typed fetch wrapper matching the backend's standard response envelope (`API_SPEC.md` §6), handling base URL, auth header/cookie attachment, and error unwrapping into a consistent frontend error type.
- **Dependencies:** TASK-1.2, TASK-3.5 (envelope shape must be finalized)
- **Files to Create:**
  - `frontend/src/services/apiClient.ts`
  - `frontend/src/types/api.ts`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Successful responses unwrap `data`; error responses throw/return a typed error with `message` and `errors[]`.
  - [ ] Every module-specific service (Phases 6–11) builds on this client rather than calling `fetch` directly.
- **Testing Requirements:** Unit tests — success unwrap, error unwrap, network-failure handling.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Single typed API client used app-wide.

---

### TASK-4.3 — Shared UI Components

- **Module:** Frontend Foundation
- **Description:** Base reusable presentational components (Button, Input, Select, Card, Modal, ProgressBar) used across the questionnaire, upload, report, and dashboard UIs.
- **Dependencies:** TASK-1.2
- **Files to Create:**
  - `frontend/src/components/ui/Button.tsx`
  - `frontend/src/components/ui/Input.tsx`
  - `frontend/src/components/ui/Select.tsx`
  - `frontend/src/components/ui/Card.tsx`
  - `frontend/src/components/ui/Modal.tsx`
  - `frontend/src/components/ui/ProgressBar.tsx`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Each component is prop-driven, unstyled-logic-wise reusable across at least two future modules.
  - [ ] Components have no business logic or API calls.
- **Testing Requirements:** Unit/snapshot tests per component.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Shared component library.

---

### TASK-4.4 — Shared Hooks

- **Module:** Frontend Foundation
- **Description:** Reusable React hooks: `useApiClient` (wraps TASK-4.2 with loading/error state), `useSession` (reads/bootstraps the session identity from TASK-5.3), `usePolling` (generic interval-poll-until-terminal-status hook, reused by Analysis, Payment, and Report-download polling).
- **Dependencies:** TASK-4.2
- **Files to Create:**
  - `frontend/src/hooks/useApiClient.ts`
  - `frontend/src/hooks/useSession.ts`
  - `frontend/src/hooks/usePolling.ts`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `usePolling` supports a configurable interval and a predicate for terminal state, reused (not reimplemented) in TASK-8.13, TASK-9.8, TASK-10.9.
- **Testing Requirements:** Unit tests per hook (mocked API client).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Shared hook library.

---

### TASK-4.5 — Theming / Design Tokens

- **Module:** Frontend Foundation
- **Description:** Base visual design tokens (colors, spacing, typography) as a single theme source, so all modules share a consistent look without per-page style duplication. No branding was supplied by the client (`REQUIREMENT_ENGINEERING.md` §9 lists this as unconfirmed) — this task establishes a clean, neutral default that can be re-skinned later without structural change.
- **Dependencies:** TASK-1.2
- **Files to Create:**
  - `frontend/src/styles/theme.ts`
  - `frontend/src/styles/globals.css`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All shared components (TASK-4.3) consume the theme tokens rather than hardcoded values.
- **Testing Requirements:** Manual visual review.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** Medium
- **Deliverables:** Single theme source of truth.
- **Notes on Open Items:** Client branding/UI reference was not confirmed (`REQUIREMENT_ENGINEERING.md` §9) — revisit before final visual polish.

---

### TASK-4.6 — Layout Components

- **Module:** Frontend Foundation
- **Description:** Page shell components (header, footer, container) shared by every route from TASK-4.1.
- **Dependencies:** TASK-4.3, TASK-4.5
- **Files to Create:**
  - `frontend/src/components/layout/Header.tsx`
  - `frontend/src/components/layout/Footer.tsx`
  - `frontend/src/components/layout/PageContainer.tsx`
- **Files to Modify:** `frontend/src/app/layout.tsx`
- **Acceptance Criteria:**
  - [ ] Every route from TASK-4.1 renders inside the shared layout.
- **Testing Requirements:** Manual — visual check across all stub routes.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Consistent page shell across the app.

---

### TASK-4.7 — Loading & Error State Components

- **Module:** Frontend Foundation
- **Description:** Shared `<LoadingSpinner />`, `<ErrorMessage />`, and `<EmptyState />` components, plus a top-level error boundary, used by every async page (upload, analysis polling, payment polling, dashboard).
- **Dependencies:** TASK-4.3
- **Files to Create:**
  - `frontend/src/components/ui/LoadingSpinner.tsx`
  - `frontend/src/components/ui/ErrorMessage.tsx`
  - `frontend/src/components/ui/EmptyState.tsx`
  - `frontend/src/components/layout/ErrorBoundary.tsx`
- **Files to Modify:** `frontend/src/app/layout.tsx` (wrap with error boundary)
- **Acceptance Criteria:**
  - [ ] Error boundary catches render errors app-wide without a full white-screen crash.
  - [ ] Loading/error components accept a message prop and match the design tokens from TASK-4.5.
- **Testing Requirements:** Unit tests per component; manual test of error boundary via a forced throw.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Consistent async UI states across the app.

---

### TASK-4.8 — Landing Page Navigation

- **Module:** Frontend Foundation
- **Description:** Public landing-page header navigation: **How It Works**, **Sign In**, **Sign Up**. No Pricing entry in the MVP navigation, per the confirmed requirement. The existing "Start My Analysis" CTA is preserved. This task builds the nav shell only; the actual authentication-gate behavior on click is wired in TASK-5.9/TASK-5.10 once the auth pages exist.
- **Dependencies:** TASK-4.6
- **Files to Modify:**
  - `frontend/src/components/layout/Header.tsx`
  - `frontend/src/app/page.tsx`
- **Acceptance Criteria:**
  - [ ] Header shows How It Works, Sign In, Sign Up when signed out — no Pricing link anywhere in the MVP nav.
  - [ ] Header reflects a signed-in state (e.g., a Dashboard link / account menu) once `useSession` (TASK-4.4) resolves an authenticated user.
- **Testing Requirements:** Component tests for signed-out vs. signed-in header states.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Landing-page navigation shell, ready for auth wiring.

---

### TASK-4.9 — Redirect-Intent Utility

- **Module:** Frontend Foundation
- **Description:** A small, shared utility that captures *why* the user was sent to Sign In/Sign Up (from "Start My Analysis" vs. from the nav directly) and safely returns them to the right place after authentication succeeds, per `ARCHITECTURE.md` §9's redirect-intent handling note. The target must be a same-origin, allow-listed path (e.g., `/questionnaire` or `/dashboard`) — never an arbitrary client-supplied URL, to prevent an open redirect.
- **Dependencies:** TASK-4.1
- **Files to Create:**
  - `frontend/src/lib/redirectIntent.ts`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] "Start My Analysis" while signed out → Sign In/Sign Up → success → `/questionnaire`.
  - [ ] Direct "Sign In" or "Sign Up" from the nav → success → `/dashboard`.
  - [ ] Only a small, hardcoded allow-list of internal paths can ever be used as a redirect target — no reflection of an arbitrary query parameter into a redirect.
- **Testing Requirements:** Unit tests for both intents, plus a negative test asserting a non-allow-listed target is rejected/ignored.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Safe, reusable post-authentication redirect logic, consumed by TASK-5.9/TASK-5.10.

---

## 12. Phase 5 — User Module (Authentication)

**Goal:** Real account-based authentication — sign up, sign in, sign out, session resolution, and backend/frontend route protection — per the confirmed requirement and `ARCHITECTURE.md` §4.2a/§9, `DATABASE.md` §5.1, `API_SPEC.md` §4/§7 Authentication. This phase no longer contains an open checkpoint decision: the mechanism (session-cookie, account-based) is confirmed, so every task below is a direct build task.

### TASK-5.1 — Password Hashing & Session Utilities

- **Module:** User Module
- **Description:** Backend primitives underlying authentication: password hashing/verification (bcrypt or argon2), session token generation, and session cookie configuration (HttpOnly, Secure, SameSite). Builds on the security utilities scaffolded in TASK-3.7.
- **Dependencies:** TASK-3.7, TASK-2.3
- **Files to Create:**
  - `backend/app/modules/user/security.py` (`hash_password`, `verify_password`, `create_session_token`)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Passwords are never stored or logged in plaintext.
  - [ ] Session cookie is configured HttpOnly + Secure + SameSite, per `ARCHITECTURE.md` §9.
- **Testing Requirements:** Unit tests — hash/verify round-trip, tampered token rejected.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Reusable password/session primitives.

---

### TASK-5.2 — User Schemas & Repository

- **Module:** User Module
- **Description:** Pydantic schemas for the user resource (`id`, `email`, `created_at`) and a repository layer over `users` (create by email/password hash, fetch by id/email), plus `last_seen_at` update logic (debounced, avoiding a write per request).
- **Dependencies:** TASK-5.1
- **Files to Create:**
  - `backend/app/modules/user/schemas.py`
  - `backend/app/modules/user/repository.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Repository enforces `email` uniqueness at the query layer (in addition to the DB constraint).
  - [ ] `last_seen_at` updates at most once per a reasonable time window per user.
- **Testing Requirements:** Unit tests — create, fetch by email/id, duplicate-email rejection, `last_seen_at` debounce.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** User data-access layer.

---

### TASK-5.3 — `get_current_user` Dependency

- **Module:** User Module
- **Description:** The FastAPI dependency every ownership-scoped router (Phase 6 onward) depends on. Resolves the session cookie, validates it, and returns the corresponding `users` row — or raises `401` if missing/invalid/expired. This is the single enforcement point that a client-supplied `user_id` is never trusted (per the confirmed ownership requirement).
- **Dependencies:** TASK-5.1, TASK-5.2
- **Files to Create:**
  - `backend/app/modules/user/dependencies.py` (`get_current_user`)
  - `backend/app/modules/user/service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `get_current_user` returns a valid `users.id` for a valid session; raises `401` otherwise.
  - [ ] No code path anywhere in the codebase accepts a `user_id` from the request body/query/path for ownership purposes — only this dependency's resolved identity is used.
- **Testing Requirements:** Unit tests — valid session resolves the correct user; missing/invalid/expired session raises `401`; a request with a spoofed `user_id` in the body is ignored in favor of the session identity.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Working `get_current_user` dependency, used by every ownership-scoped router from Phase 6 onward.

---

### TASK-5.4 — `POST /api/v1/auth/signup` Endpoint

- **Module:** User Module
- **Description:** Implements `API_SPEC.md` §8.0.1 — creates a `users` row, hashes the password, and sets the session cookie on success.
- **Dependencies:** TASK-5.2, TASK-5.3, TASK-3.5, TASK-3.6
- **Files to Create:**
  - `backend/app/modules/user/router.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `409` on duplicate email; `422` on invalid email/weak password; `201` + session cookie on success.
- **Testing Requirements:** API tests for all three outcomes.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live sign-up endpoint.

---

### TASK-5.5 — `POST /api/v1/auth/signin` Endpoint

- **Module:** User Module
- **Description:** Implements `API_SPEC.md` §8.0.2 — verifies credentials and sets the session cookie. Returns a generic `401` for both "no such email" and "wrong password" to avoid account enumeration.
- **Dependencies:** TASK-5.2, TASK-5.3
- **Files to Modify:** `backend/app/modules/user/router.py`
- **Acceptance Criteria:**
  - [ ] `401` never reveals whether the email exists.
  - [ ] Successful sign-in sets an identical session cookie shape to sign-up.
- **Testing Requirements:** API tests — correct credentials, wrong password, nonexistent email (both return identical `401`).
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Live sign-in endpoint.

---

### TASK-5.6 — `POST /api/v1/auth/signout` and `GET /api/v1/auth/me` Endpoints

- **Module:** User Module
- **Description:** Implements `API_SPEC.md` §8.0.3–8.0.4. Sign-out clears the session cookie; `/auth/me` resolves the current user for frontend session bootstrap.
- **Dependencies:** TASK-5.3
- **Files to Modify:** `backend/app/modules/user/router.py`
- **Acceptance Criteria:**
  - [ ] Signed-out session cannot be reused (cookie cleared, and even if replayed, is rejected).
  - [ ] `/auth/me` returns `401` (not a crash) when signed out.
- **Testing Requirements:** API tests for both endpoints, signed-in and signed-out.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Live sign-out and current-user endpoints.

---

### TASK-5.7 — Backend Protected-Route Enforcement

- **Module:** User Module
- **Description:** Apply `get_current_user` (TASK-5.3) as a required dependency on every router from Phase 6 onward (questionnaire, upload, analysis, payment, report, dashboard) — the confirmed requirement that the entire workflow, not just the dashboard, requires authentication. Excludes only `GET /api/v1/questionnaire`, the two auth endpoints, and the Stripe webhook, per `API_SPEC.md` §4.
- **Dependencies:** TASK-5.3
- **Files to Modify:** Router files across Phases 6–11 as they're implemented (tracked here as a cross-cutting acceptance criterion, not a one-time file change).
- **Acceptance Criteria:**
  - [ ] Every endpoint in `API_SPEC.md` §7 outside the confirmed exception list returns `401` when called without a valid session.
- **Testing Requirements:** A dedicated cross-cutting test asserting every non-exempt endpoint rejects an unauthenticated request — this test should fail loudly if a future module forgets to apply the dependency.
- **Estimated Complexity:** Small (enforcement + test), ongoing (applied per-module as each router is built
- **Estimated Effort:** 2–4 hours (initial test harness) + verification per module
- **Priority:** High
- **Deliverables:** No endpoint reachable without authentication except the confirmed exceptions.

---

### TASK-5.8 — Frontend Session Bootstrap

- **Module:** User Module
- **Description:** On app load, the frontend calls `GET /api/v1/auth/me` to resolve the current session and exposes it via `useSession` (TASK-4.4). A `401` is treated as "signed out," not an error.
- **Dependencies:** TASK-5.6, TASK-4.4
- **Files to Modify:**
  - `frontend/src/hooks/useSession.ts`
  - `frontend/src/app/layout.tsx`
- **Acceptance Criteria:**
  - [ ] A signed-out visitor sees the public landing page normally, with no error state from the session check.
  - [ ] A signed-in user's identity is available to every page via `useSession` without a redundant per-page fetch.
- **Testing Requirements:** Manual — clear cookies, reload, confirm signed-out state; sign in, confirm session persists across reload.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** App-wide session awareness.

---

### TASK-5.9 — Frontend Sign Up / Sign In Pages

- **Module:** User Module
- **Description:** The actual sign-up and sign-in forms at `/signup` and `/signin` (stubbed in TASK-4.1), calling TASK-5.4/TASK-5.5, and — on success — resolving the redirect target via TASK-4.9's redirect-intent utility (Start My Analysis → `/questionnaire`; direct nav entry → `/dashboard`).
- **Dependencies:** TASK-5.4, TASK-5.5, TASK-5.8, TASK-4.9, TASK-4.3
- **Files to Modify:**
  - `frontend/src/app/signup/page.tsx`
  - `frontend/src/app/signin/page.tsx`
- **Files to Create:**
  - `frontend/src/services/authService.ts`
- **Acceptance Criteria:**
  - [ ] Successful sign-up/sign-in redirects per the recorded intent (TASK-4.9), never defaulting to an unrelated page.
  - [ ] Form-level errors (duplicate email, invalid credentials) are shown clearly, matching `API_SPEC.md` §8.0.1–8.0.2 error shapes.
- **Testing Requirements:** Component tests for both forms; manual E2E for both redirect scenarios.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1 day
- **Priority:** High
- **Deliverables:** Working sign-up and sign-in pages.

---

### TASK-5.10 — Frontend Protected-Route Guard & "Start My Analysis" Gate

- **Module:** User Module
- **Description:** A route-guard wrapper (or layout-level check) that redirects an unauthenticated visitor away from the questionnaire, upload, analysis, checkout, dashboard, and report pages toward Sign In/Sign Up — recording the "came from Start My Analysis" intent via TASK-4.9 so the user lands back in the questionnaire after authenticating. This is a UX convenience layer only; TASK-5.7's backend enforcement is the actual security boundary.
- **Dependencies:** TASK-5.8, TASK-4.9, TASK-4.8
- **Files to Create:**
  - `frontend/src/components/auth/RequireAuth.tsx`
- **Files to Modify:**
  - `frontend/src/app/page.tsx` ("Start My Analysis" click handler)
  - Route files for questionnaire, upload, analysis, checkout, dashboard, reports
- **Acceptance Criteria:**
  - [ ] Signed-out click on "Start My Analysis" → Sign In/Sign Up → success → questionnaire (never a raw 401 page).
  - [ ] Signed-out direct navigation to any protected route redirects to Sign In/Sign Up.
- **Testing Requirements:** Component tests for the guard; manual E2E for the full "Start My Analysis while signed out" journey.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Consistent, safe authentication gate across the app.

---

## 13. Phase 6 — Questionnaire Module

**Goal:** Full `GET /api/v1/questionnaire`, `POST /api/v1/questionnaire/responses`, and `GET /api/v1/questionnaire/responses/{id}` per `API_SPEC.md` §8.1–8.3.

### TASK-6.1 — Questionnaire Definition (Application Configuration)

- **Module:** Questionnaire Module
- **Description:** Define the questionnaire's questions/branching rules as versioned application configuration (not a database table), per the explicit design decision in `DATABASE.md` §5.2 Notes and §12.
- **Dependencies:** TASK-3.1
- **Files to Create:**
  - `backend/app/modules/questionnaire/config.py` (or `questionnaire_v1.json` loaded by it)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Config includes a `version` field, matching the shape in `API_SPEC.md` §8.1's example response.
  - [ ] Branching (`next` per option) is representable for arbitrary depth.
- **Testing Requirements:** Unit test — config loads and validates against its own schema (no dangling branch targets).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Loadable, versioned questionnaire definition.
- **Notes on Open Items:** The exact question set/count (23 questions per the client discussion) is content, not contract — this task builds the mechanism; populating the final question list can proceed in parallel or as a follow-up content task.

---

### TASK-6.2 — `GET /api/v1/questionnaire` Endpoint

- **Module:** Questionnaire Module
- **Description:** Serve the questionnaire definition from TASK-6.1, per `API_SPEC.md` §8.1.
- **Dependencies:** TASK-6.1, TASK-3.5, TASK-3.6
- **Files to Create:**
  - `backend/app/modules/questionnaire/router.py`
- **Files to Modify:** `backend/app/main.py` (register router)
- **Acceptance Criteria:**
  - [ ] Response shape matches `API_SPEC.md` §8.1 exactly, wrapped in the standard envelope.
  - [ ] No authentication required (static, non-user-specific content, per §8.1).
- **Testing Requirements:** API test — response shape and status code match spec.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Live, spec-matching endpoint.

---

### TASK-6.3 — Questionnaire Response Schemas

- **Module:** Questionnaire Module
- **Description:** Pydantic request/response models for `POST /api/v1/questionnaire/responses` and the two GET endpoints, matching `API_SPEC.md` §8.2/§8.3 exactly.
- **Dependencies:** TASK-6.1
- **Files to Create:**
  - `backend/app/modules/questionnaire/schemas.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Request schema requires `responses` as a non-empty object; `completed` optional boolean.
  - [ ] Response schemas match the documented examples field-for-field.
- **Testing Requirements:** Unit tests — schema validation accepts/rejects per the documented rules.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Validated request/response contracts.

---

### TASK-6.4 — Questionnaire Repository

- **Module:** Questionnaire Module
- **Description:** Data-access layer for `questionnaire_responses` (create, fetch-by-id-with-ownership-check).
- **Dependencies:** TASK-2.4, TASK-3.3
- **Files to Create:**
  - `backend/app/modules/questionnaire/repository.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Repository methods are the only code path that touches the `questionnaire_responses` table directly.
- **Testing Requirements:** Unit tests (mocked session) + integration tests (real test DB) for create/fetch.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Reusable repository.

---

### TASK-6.5 — Questionnaire Service (Branch Validation Logic)

- **Module:** Questionnaire Module
- **Description:** Business logic enforcing that every required branch reached by the user's answers has actually been answered before `completed_at` is set, per `ARCHITECTURE.md` §10 ("Server-side validation blocks progression to upload").
- **Dependencies:** TASK-6.1, TASK-6.4
- **Files to Create:**
  - `backend/app/modules/questionnaire/service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Submitting `completed: true` with an unanswered required branch returns a `422` (validated at the router level using this service).
  - [ ] A user may submit more than one response set over time — this always creates a new row, never an update (per `DATABASE.md` §6).
- **Testing Requirements:** Unit tests — complete path passes, incomplete branch fails, repeat submission creates a new row.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Branch-validation business logic, independently testable from the HTTP layer.

---

### TASK-6.6 — `POST /api/v1/questionnaire/responses` Endpoint

- **Module:** Questionnaire Module
- **Description:** Wire the router, service, and repository together per `API_SPEC.md` §8.2.
- **Dependencies:** TASK-6.3, TASK-6.5, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/questionnaire/router.py`
- **Acceptance Criteria:**
  - [ ] `201` on success with the documented response shape.
  - [ ] `422` on incomplete branches / empty `responses`.
  - [ ] `401` when no valid identity is present.
  - [ ] Matches `API_SPEC.md` §8.2 exactly.
- **Testing Requirements:** API tests covering all documented status codes (`201`, `401`, `422`, `500`).
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Live endpoint.

---

### TASK-6.7 — `GET /api/v1/questionnaire/responses/{id}` Endpoint

- **Module:** Questionnaire Module
- **Description:** Retrieve a previously saved response set with ownership enforcement, per `API_SPEC.md` §8.3.
- **Dependencies:** TASK-6.4, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/questionnaire/router.py`
- **Acceptance Criteria:**
  - [ ] `403` returned when the caller does not own the resource.
  - [ ] `404` returned for a non-existent ID.
  - [ ] Matches `API_SPEC.md` §8.3 exactly.
- **Testing Requirements:** API tests — owner success, non-owner `403`, missing `404`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Live endpoint.

---

### TASK-6.8 — Frontend Questionnaire Flow UI

- **Module:** Questionnaire Module
- **Description:** Branching questionnaire form UI consuming TASK-6.2/6.6/6.7, using shared components from TASK-4.3 and the resume-in-progress behavior implied by `ARCHITECTURE.md` §10.
- **Dependencies:** TASK-6.2, TASK-6.6, TASK-4.1, TASK-4.2, TASK-4.3
- **Files to Create:**
  - `frontend/src/services/questionnaireService.ts`
  - `frontend/src/components/questionnaire/QuestionnaireForm.tsx`
  - `frontend/src/components/questionnaire/QuestionStep.tsx`
- **Files to Modify:**
  - `frontend/src/app/questionnaire/page.tsx`
- **Acceptance Criteria:**
  - [ ] User can step through branching questions and submit a complete response.
  - [ ] Incomplete-branch server error (`422`) is surfaced clearly to the user, not a generic failure.
- **Testing Requirements:** Component tests for branching logic; manual E2E walkthrough.
- **Estimated Complexity:** Large
- **Estimated Effort:** 2–4 days
- **Priority:** High
- **Deliverables:** Working, end-to-end questionnaire experience.

---

### TASK-6.9 — Questionnaire Module Tests Consolidation

- **Module:** Questionnaire Module
- **Description:** Fill any remaining gaps across unit/integration/API tests for the module and confirm coverage against `API_SPEC.md` §8.1–8.3 and `DATABASE.md` §5.2.
- **Dependencies:** TASK-6.2 through TASK-6.8
- **Files to Create:**
  - `backend/tests/modules/questionnaire/` (full suite)
  - `frontend/src/components/questionnaire/__tests__/`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All Code Review Gate items (Section 6) pass for this module.
- **Testing Requirements:** Unit, integration, API, manual — full pass.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Module sign-off ready for M3.

---

## 14. Phase 7 — Image Upload Module

**Goal:** Full `POST /api/v1/images/upload` and `GET /api/v1/images/{id}` per `API_SPEC.md` §8.4–8.5.

### TASK-7.1 — Wire Storage Backend for Images

- **Module:** Image Upload Module
- **Description:** Connect the storage abstraction from TASK-3.4 specifically for image files (path/key naming convention, e.g., `images/{user_id}/{uploaded_image_id}.{ext}`).
- **Dependencies:** TASK-3.4
- **Files to Create:**
  - `backend/app/modules/upload/storage.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Naming convention prevents path collisions and guessable enumeration of other users' images.
- **Testing Requirements:** Unit tests — key generation uniqueness and non-guessability.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Image-specific storage wiring.
- **Notes on Open Items:** 🔴 Open Item #3 carried forward — swap-ready per TASK-3.4's abstraction.

---

### TASK-7.2 — Image Validation Rules

- **Module:** Image Upload Module
- **Description:** Implement file-type, file-size, and basic content ("face-detectable") validation at the Upload Module boundary, per `ARCHITECTURE.md` §4.4/§9 and `API_SPEC.md` §8.4. Since maximum size and accepted formats are unconfirmed (Open Item #5), this task ships a conservative, explicitly documented default (e.g., JPEG/PNG/WEBP, 10 MB max) that must be reconfirmed with the client before launch.
- **Dependencies:** TASK-7.1
- **Files to Create:**
  - `backend/app/modules/upload/validators.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Oversized files rejected with `413`; unsupported formats rejected with `415`; both per `API_SPEC.md` §8.4.
  - [ ] EXIF/GPS metadata is stripped on upload, per `ARCHITECTURE.md` §9.
  - [ ] Default size/format limits are documented in code comments and in TASK-14.5 (deployment notes) as "pending client confirmation."
- **Testing Requirements:** Unit tests — oversized file, wrong format, EXIF-stripping verification.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Server-side validation pipeline.
- **Notes on Open Items:** 🔴 Open Item #5 — documented default in place; flagged for pre-launch client confirmation (see TASK-13.1).

---

### TASK-7.3 — Image Schemas

- **Module:** Image Upload Module
- **Description:** Pydantic response schemas for upload and status-check endpoints, matching `API_SPEC.md` §8.4/§8.5 exactly.
- **Dependencies:** TASK-7.2
- **Files to Create:**
  - `backend/app/modules/upload/schemas.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Response shape matches documented examples exactly, including `rejection_reason` when applicable.
- **Testing Requirements:** Unit tests — schema serialization for both valid and rejected states.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Validated response contracts.

---

### TASK-7.4 — Image Repository

- **Module:** Image Upload Module
- **Description:** Data-access layer for `uploaded_images` (create with `pending` status, update `validation_status`/`rejection_reason`, fetch-by-id-with-ownership-check).
- **Dependencies:** TASK-2.5, TASK-3.3
- **Files to Create:**
  - `backend/app/modules/upload/repository.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Rejected images are persisted, not discarded, per `DATABASE.md` §5.3 and `API_SPEC.md` §8.4 Business Rules.
- **Testing Requirements:** Integration tests — create/update/fetch, including the rejected-but-persisted case.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Reusable repository.

---

### TASK-7.5 — Image Upload Service

- **Module:** Image Upload Module
- **Description:** Orchestrates TASK-7.2 (validation) → TASK-7.1 (storage) → TASK-7.4 (persistence), producing the `validation_status` transition described in `ARCHITECTURE.md` §5 ("D → G is entirely deterministic... can run synchronously or in a fast background step").
- **Dependencies:** TASK-7.1, TASK-7.2, TASK-7.4
- **Files to Create:**
  - `backend/app/modules/upload/service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] A valid image results in `validation_status = 'valid'`; an invalid one results in `'rejected'` with a populated `rejection_reason`; both paths persist a row.
- **Testing Requirements:** Unit tests for both outcome paths.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Orchestration service, independently testable from HTTP.

---

### TASK-7.6 — `POST /api/v1/images/upload` Endpoint

- **Module:** Image Upload Module
- **Description:** Wire the multipart upload endpoint per `API_SPEC.md` §8.4.
- **Dependencies:** TASK-7.5, TASK-7.3, TASK-5.3
- **Files to Create:**
  - `backend/app/modules/upload/router.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] Accepts `multipart/form-data` with a single `file` field.
  - [ ] Returns `201` with the documented response shape; `413`/`415`/`422` on the documented failure paths.
- **Testing Requirements:** API tests covering all documented status codes.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live endpoint.

---

### TASK-7.7 — `GET /api/v1/images/{id}` Endpoint

- **Module:** Image Upload Module
- **Description:** Check validation status of a previously uploaded image, per `API_SPEC.md` §8.5.
- **Dependencies:** TASK-7.4, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/upload/router.py`
- **Acceptance Criteria:**
  - [ ] Ownership-scoped; `403`/`404` per the documented rules.
- **Testing Requirements:** API tests — owner success, non-owner `403`, missing `404`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Live endpoint.

---

### TASK-7.8 — Frontend Upload UI with Validation Checklist

- **Module:** Image Upload Module
- **Description:** Photo upload UI with an on-screen validation checklist (lighting/angle guidance) matching the "guided validation" journey step in `PROJECT_OVERVIEW.md` §7, polling `GET /api/v1/images/{id}` until a terminal `validation_status`.
- **Dependencies:** TASK-7.6, TASK-7.7, TASK-4.4 (`usePolling`)
- **Files to Create:**
  - `frontend/src/services/uploadService.ts`
  - `frontend/src/components/upload/UploadForm.tsx`
  - `frontend/src/components/upload/ValidationChecklist.tsx`
- **Files to Modify:**
  - `frontend/src/app/upload/page.tsx`
- **Acceptance Criteria:**
  - [ ] User can select/drag-drop a photo, see upload progress, and see a clear rejection reason if invalid.
  - [ ] Successful validation transitions the user toward the Analysis step.
- **Testing Requirements:** Component tests; manual E2E walkthrough including a deliberately invalid image.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Working, end-to-end upload experience.

---

### TASK-7.9 — Image Upload Module Tests Consolidation

- **Module:** Image Upload Module
- **Description:** Close any remaining coverage gaps and confirm conformance to `API_SPEC.md` §8.4–8.5 and `DATABASE.md` §5.3.
- **Dependencies:** TASK-7.1 through TASK-7.8
- **Files to Create:**
  - `backend/tests/modules/upload/`
  - `frontend/src/components/upload/__tests__/`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All Code Review Gate items pass for this module.
- **Testing Requirements:** Unit, integration, API, manual — full pass.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Module sign-off ready for M3.

---

## 15. Phase 8 — Analysis Module

**Goal:** Full CV + AI pipeline producing a `facial_analyses` row, exposed via `POST /api/v1/analysis` and `GET /api/v1/analysis/{id}` per `API_SPEC.md` §8.6–8.7 and `ARCHITECTURE.md` §6. This phase deliberately separates deterministic CV tasks from generative AI tasks per the architecture's explicit distinction — they are never merged into one task.

### TASK-8.1 — Facial Analysis Repository

- **Module:** Analysis Module
- **Description:** Data-access layer for `facial_analyses` (create in `pending`, update `measurements`/`analysis_content`/`status`, fetch-by-id-with-ownership-check, lock-after-`completed` enforcement).
- **Dependencies:** TASK-2.6, TASK-3.3
- **Files to Create:**
  - `backend/app/modules/analysis/repository.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] No repository method allows mutating `measurements`/`analysis_content` once `status = 'completed'`, per `ARCHITECTURE.md` §5.
- **Testing Requirements:** Unit + integration tests, including the post-completion immutability guarantee.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Reusable, immutability-enforcing repository.

---

### TASK-8.2 — MediaPipe Landmark Detection Integration

- **Module:** Analysis Module (Computer Vision)
- **Description:** Integrate MediaPipe's face landmark detection as an isolated, testable service, taking a validated image reference and returning raw landmark coordinates. Purely deterministic — no AI/LLM involved (`ARCHITECTURE.md` §6 table).
- **Dependencies:** TASK-7.1 (image storage read access)
- **Files to Create:**
  - `backend/app/modules/analysis/cv/mediapipe_service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Given the same input image, output landmarks are identical across repeated runs (deterministic).
  - [ ] "No face detected" is a distinct, clearly-typed failure result, not a generic exception, per `ARCHITECTURE.md` §10.
- **Testing Requirements:** Unit tests with fixture images (clear face, no-face, multiple-faces edge case).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Standalone, testable landmark-detection service.

---

### TASK-8.3 — OpenCV Image Processing & Measurement

- **Module:** Analysis Module (Computer Vision)
- **Description:** Integrate OpenCV for image preprocessing/normalization and geometric measurement derivation from the MediaPipe landmarks (TASK-8.2), producing the structured measurement set referenced in `ARCHITECTURE.md` §4.5.
- **Dependencies:** TASK-8.2
- **Files to Create:**
  - `backend/app/modules/analysis/cv/opencv_service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Output is a structured (typed/schema'd) measurement object, not raw arrays, ready to feed the prompt builder (TASK-8.5).
- **Testing Requirements:** Unit tests with fixture landmark sets, verifying measurement calculations against known expected values.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Standalone, testable measurement service.

---

### TASK-8.4 — CV Pipeline Orchestration

- **Module:** Analysis Module (Computer Vision)
- **Description:** Compose TASK-8.2 → TASK-8.3 into a single deterministic CV pipeline function, mapping any CV-stage failure (no face, corrupted image) to the clear, immediate failure behavior described in `ARCHITECTURE.md` §10 ("Deterministic failure; surfaced immediately... requires no retry-with-backoff").
- **Dependencies:** TASK-8.2, TASK-8.3
- **Files to Create:**
  - `backend/app/modules/analysis/cv/pipeline.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] A single function call takes a validated image and returns either a structured measurement set or a typed CV failure — no partial/ambiguous state.
- **Testing Requirements:** Integration tests covering the full CV path end-to-end with fixture images.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Single entry point for the deterministic CV stage.

---

### TASK-8.5 — Prompt Builder

- **Module:** Analysis Module (AI)
- **Description:** Assemble a structured LLM prompt from the CV measurements (TASK-8.4) plus questionnaire context (Phase 6), per `ARCHITECTURE.md` §6's "Context Assembly → Prompt Construction" stages. Also tags the output with the current `prompt_version`.
- **Dependencies:** TASK-8.4, TASK-6.4 (questionnaire context)
- **Files to Create:**
  - `backend/app/modules/analysis/ai/prompt_builder.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Prompt output is deterministic given identical measurements + questionnaire input (the *prompt construction* step itself, not the LLM call, is deterministic).
  - [ ] `prompt_version` is attached to every constructed prompt, supporting the versioning column in `DATABASE.md` §5.4.
- **Testing Requirements:** Unit tests — prompt content includes expected measurement and questionnaire fields; version tagging is correct.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Standalone, testable prompt-construction function.

---

### TASK-8.6 — Open-Source LLM Client Integration 🔴 CHECKPOINT

- **Module:** Analysis Module (AI)
- **Description:** Integrate the confirmed open-source LLM runtime as the generative interpretation layer (`ARCHITECTURE.md` §4.6/§6). This task is the checkpoint for **Open Item #2** — before building against a self-hosted model on Replit, validate feasibility (latency, memory) with a minimal spike; if infeasible, the documented fallback per `ARCHITECTURE.md` §8 is a smaller/quantized open-source model or deferred/queued processing — **never** a silent switch to a paid hosted API.
- **Dependencies:** TASK-8.5
- **Files to Create:**
  - `backend/app/modules/analysis/ai/llm_client.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] A feasibility spike result is recorded in the PR (latency/memory numbers on the target Replit tier).
  - [ ] Client function takes a constructed prompt and returns raw model output, with clear timeout/unavailability error typing.
- **Testing Requirements:** Unit tests with a mocked LLM backend; a manual latency/resource benchmark recorded in the PR description.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Working LLM client, with a recorded feasibility decision.
- **Notes on Open Items:** 🔴 Open Item #2 — this is the resolution checkpoint. Do not proceed to TASK-8.9 (pipeline orchestration) until feasibility is confirmed or a fallback model is selected.

---

### TASK-8.7 — LLM Response Schema Validation

- **Module:** Analysis Module (AI)
- **Description:** Validate raw LLM output (TASK-8.6) against the platform's structured report schema (the 11 feature areas confirmed in `CLIENT_DISCUSSION_QA` / `API_SPEC.md` §8.12), rejecting malformed/incomplete responses before they are persisted.
- **Dependencies:** TASK-8.6
- **Files to Create:**
  - `backend/app/modules/analysis/ai/response_validator.py`
  - `backend/app/modules/analysis/ai/schema.py` (the structured analysis JSON schema, versioned via `schema_version`)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All 11 feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) are required fields in the schema, matching `API_SPEC.md` §8.12.
  - [ ] A response missing any required field or field type is rejected as invalid, not silently passed through.
- **Testing Requirements:** Unit tests — valid response passes, missing-field response fails, wrong-type-field response fails.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Standalone schema-validation function.

---

### TASK-8.8 — LLM Retry Logic

- **Module:** Analysis Module (AI)
- **Description:** Implement the retry-once-with-backoff behavior for LLM timeout/malformed-response failures, per `ARCHITECTURE.md` §10 ("Retry once with backoff; on repeated failure, surface a 'analysis failed, please retry' state").
- **Dependencies:** TASK-8.6, TASK-8.7
- **Files to Create:**
  - `backend/app/modules/analysis/ai/retry.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Exactly one retry on failure, then a terminal `failed` outcome — no unbounded retry loop.
- **Testing Requirements:** Unit tests — first-call failure + second-call success path; both-calls-fail terminal path.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Reusable retry wrapper for the LLM call.

---

### TASK-8.9 — Analysis Pipeline Orchestration Service

- **Module:** Analysis Module
- **Description:** The top-level service composing CV (TASK-8.4) → prompt (TASK-8.5) → LLM+validation+retry (TASK-8.6–8.8) → persistence (TASK-8.1), updating `facial_analyses.status` through `pending → processing → completed/failed`, matching the full sequence in `ARCHITECTURE.md` §7 and `API_SPEC.md` §11.
- **Dependencies:** TASK-8.1, TASK-8.4, TASK-8.5, TASK-8.6, TASK-8.7, TASK-8.8
- **Files to Create:**
  - `backend/app/modules/analysis/service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] CV failure and LLM failure both result in `status = 'failed'` with an appropriate distinguishable reason, without ever leaving a row stuck in `processing` indefinitely.
  - [ ] A successful run transitions to `completed` with both `measurements` and `analysis_content` populated and thereafter immutable (enforced by TASK-8.1).
- **Testing Requirements:** Integration tests covering: full success path, CV-stage failure, LLM-stage failure-then-retry-success, LLM-stage double failure.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Fully orchestrated analysis pipeline, the core of the product's value proposition.

---

### TASK-8.10 — `POST /api/v1/analysis` Endpoint

- **Module:** Analysis Module
- **Description:** Wire the analysis-creation endpoint per `API_SPEC.md` §8.6, including the input-state validation rules (questionnaire must be completed, image must be `valid`).
- **Dependencies:** TASK-8.9, TASK-5.3
- **Files to Create:**
  - `backend/app/modules/analysis/router.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] `202 Accepted` returned immediately; the pipeline itself runs per the documented async model.
  - [ ] `404` for IDs not owned by caller; `409` for incomplete questionnaire or non-`valid` image.
  - [ ] Calling again with the same input pair creates a **new** row (per `DATABASE.md` §5.4 Notes) — this is intentional, not a bug.
- **Testing Requirements:** API tests covering all documented status codes (`202`, `401`, `404`, `409`, `422`, `429`, `500`).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live endpoint.
- **Notes on Open Items:** Open Item #7 (regeneration policy) — backend permits repeat calls; whether the frontend exposes this as a user-facing "try again" action beyond failure-recovery is deferred to TASK-8.13/UX decision, not resolved here.

---

### TASK-8.11 — `GET /api/v1/analysis/{id}` Endpoint

- **Module:** Analysis Module
- **Description:** Status-polling endpoint returning `pending`/`processing`/`completed`(with preview)/`failed`, per `API_SPEC.md` §8.7. Never returns full `measurements`/`analysis_content` — that is exclusively gated behind Report endpoints (Phase 10).
- **Dependencies:** TASK-8.1, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/analysis/router.py`
- **Acceptance Criteria:**
  - [ ] Response shape matches all three documented states exactly.
  - [ ] `preview` object never includes full report content — enforced by an explicit response-model field allowlist, not just "don't include it" convention.
- **Testing Requirements:** API tests for all three states; a negative test asserting full `analysis_content` is never present in this endpoint's response.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live endpoint, correctly enforcing the payment-gate boundary at the API layer.

---

### TASK-8.12 — Apply Rate Limiting to Analysis Endpoint

- **Module:** Analysis Module
- **Description:** Apply the rate-limit dependency from TASK-3.8 to `POST /api/v1/analysis`, per `ARCHITECTURE.md` §9's explicit requirement to rate-limit the LLM-invocation path.
- **Dependencies:** TASK-3.8, TASK-8.10
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/analysis/router.py`
- **Acceptance Criteria:**
  - [ ] Exceeding the configured threshold returns `429` per `API_SPEC.md` §10.
- **Testing Requirements:** API test — burst requests beyond the threshold receive `429`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Rate-limited analysis endpoint.

---

### TASK-8.13 — Frontend Analysis Polling UI

- **Module:** Analysis Module
- **Description:** Analysis-in-progress page polling `GET /api/v1/analysis/{id}` (via `usePolling`, TASK-4.4) until a terminal state, then routing the user toward checkout (Phase 9) on `completed` or offering retry on `failed`.
- **Dependencies:** TASK-8.10, TASK-8.11, TASK-4.4
- **Files to Create:**
  - `frontend/src/services/analysisService.ts`
  - `frontend/src/components/analysis/AnalysisStatus.tsx`
  - `frontend/src/components/analysis/AnalysisPreview.tsx`
- **Files to Modify:**
  - `frontend/src/app/analysis/[id]/page.tsx`
- **Acceptance Criteria:**
  - [ ] User sees a clear processing state, then a preview + "unlock full report" call-to-action on completion, or a clear retry action on failure.
- **Testing Requirements:** Component tests (mocked polling states); manual E2E through all three terminal outcomes.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Working, end-to-end analysis-status experience.

---

### TASK-8.14 — Analysis Module Tests Consolidation (Including AI-Specific Cases)

- **Module:** Analysis Module
- **Description:** Close remaining coverage gaps, with explicit focus on AI-specific edge cases (malformed model output, timeout, retry exhaustion) not otherwise covered by generic module tests.
- **Dependencies:** TASK-8.1 through TASK-8.13
- **Files to Create:**
  - `backend/tests/modules/analysis/` (full suite, including `cv/` and `ai/` subfolders)
  - `frontend/src/components/analysis/__tests__/`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All Code Review Gate items pass for this module.
  - [ ] AI-specific failure modes from `ARCHITECTURE.md` §10 are each covered by at least one test.
- **Testing Requirements:** Unit, integration, API, AI-specific, manual — full pass.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Module sign-off ready for M3.

---

## 16. Phase 9 — Payment Module

**Goal:** Full Stripe checkout + webhook-driven unlock per `API_SPEC.md` §8.8–8.10 and `ARCHITECTURE.md` §4.7/§8.

### TASK-9.1 — Payment Repository

- **Module:** Payment Module
- **Description:** Data-access layer for `payments` (create `pending` row, update to `succeeded`/`failed`, fetch-by-id-with-ownership-check, fetch-by-`provider_checkout_session_id` for webhook matching).
- **Dependencies:** TASK-2.7, TASK-3.3
- **Files to Create:**
  - `backend/app/modules/payment/repository.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Lookup-by-checkout-session-id is indexed and used exclusively by the webhook handler (TASK-9.4).
- **Testing Requirements:** Unit + integration tests for all repository methods.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Reusable repository.

---

### TASK-9.2 — Stripe Client Wrapper

- **Module:** Payment Module
- **Description:** Thin wrapper around the Stripe SDK for creating Checkout Sessions and verifying webhook signatures, isolating the third-party SDK from the rest of the module per the "checkout adapter" abstraction anticipated in `ARCHITECTURE.md` §14.
- **Dependencies:** TASK-3.1 (Stripe keys from config)
- **Files to Create:**
  - `backend/app/modules/payment/stripe_client.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] No Stripe secret key is ever logged or returned to the client.
  - [ ] Wrapper exposes exactly two operations needed by this phase: create session, verify+parse webhook event.
- **Testing Requirements:** Unit tests with the Stripe SDK mocked/stubbed.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Isolated Stripe integration point.

---

### TASK-9.3 — `POST /api/v1/payments/checkout` Endpoint

- **Module:** Payment Module
- **Description:** Create a Checkout Session for a completed analysis, per `API_SPEC.md` §8.8, including the validation that the analysis is `completed` and has no existing `succeeded` payment.
- **Dependencies:** TASK-9.1, TASK-9.2, TASK-8.1, TASK-3.8 (rate limiting), TASK-5.3
- **Files to Create:**
  - `backend/app/modules/payment/service.py`
  - `backend/app/modules/payment/schemas.py`
  - `backend/app/modules/payment/router.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] `409` when the analysis isn't `completed` or is already paid.
  - [ ] A new `payments` row is created on every call, even if a prior `pending`/`failed` row exists for the same analysis, per `ARCHITECTURE.md` §10.
  - [ ] Rate limiting applied per `ARCHITECTURE.md` §9.
- **Testing Requirements:** API tests for all documented status codes (`200`, `401`, `403`, `404`, `409`, `429`, `500`).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Live checkout-initiation endpoint.

---

### TASK-9.4 — `POST /api/v1/payments/webhook` Endpoint

- **Module:** Payment Module
- **Description:** Receive and process Stripe webhook events per `API_SPEC.md` §8.9, verifying the `Stripe-Signature` header and handling idempotent re-delivery.
- **Dependencies:** TASK-9.2, TASK-9.1
- **Files to Create:**
  - `backend/app/modules/payment/webhook_handler.py`
- **Files to Modify:** `backend/app/modules/payment/router.py`
- **Acceptance Criteria:**
  - [ ] Invalid signature returns `401` without processing the payload.
  - [ ] A duplicate event (already-applied `provider_checkout_session_id`) returns `200` without reapplying any state change.
  - [ ] Unmatched events (no corresponding `payments` row) are logged and acknowledged with `200`, never erroring loudly (per §8.9).
- **Testing Requirements:** Integration tests — valid new event, duplicate event, invalid signature, unmatched event.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Idempotent, signature-verified webhook endpoint.

---

### TASK-9.5 — Transactional Unlock Logic

- **Module:** Payment Module
- **Description:** The single, isolated piece of logic that sets `payments.status = 'succeeded'`, `webhook_confirmed_at`, and `facial_analyses.is_unlocked = true` inside **one database transaction**, per the critical invariant in `ARCHITECTURE.md` §10 and `DATABASE.md` §8. This is deliberately its own task so it can be reviewed and tested in complete isolation, given how load-bearing this invariant is for the whole product.
- **Dependencies:** TASK-9.1, TASK-8.1
- **Files to Create:**
  - `backend/app/modules/payment/unlock.py`
- **Files to Modify:** `backend/app/modules/payment/webhook_handler.py` (calls this function)
- **Acceptance Criteria:**
  - [ ] A simulated failure mid-transaction (e.g., forced exception after the `payments` update but before the `facial_analyses` update) results in **neither** change being persisted — verified with an explicit test, not just code review.
  - [ ] No code path outside this function is permitted to set `is_unlocked = true`.
- **Testing Requirements:** Integration test specifically forcing a mid-transaction failure and asserting full rollback.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** The single, auditable source of report-unlock logic.

---

### TASK-9.6 — `GET /api/v1/payments/{id}` Endpoint

- **Module:** Payment Module
- **Description:** Read-only payment-status polling endpoint for the post-checkout-redirect UX, per `API_SPEC.md` §8.10. Reflects DB state only — never calls Stripe live.
- **Dependencies:** TASK-9.1, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/payment/router.py`
- **Acceptance Criteria:**
  - [ ] Ownership-scoped; `403`/`404` per documented rules.
- **Testing Requirements:** API tests — owner success, non-owner `403`, missing `404`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Live endpoint.

---

### TASK-9.7 — Frontend Checkout Redirect Flow

- **Module:** Payment Module
- **Description:** "Unlock your report" call-to-action that calls `POST /api/v1/payments/checkout` and redirects the browser to Stripe's hosted checkout URL, per `ARCHITECTURE.md` §4.1 ("Stripe is only reached via its hosted checkout redirect... no secret keys are ever present client-side").
- **Dependencies:** TASK-9.3, TASK-4.2
- **Files to Create:**
  - `frontend/src/services/paymentService.ts`
  - `frontend/src/components/payment/CheckoutButton.tsx`
- **Files to Modify:**
  - `frontend/src/components/analysis/AnalysisPreview.tsx` (wire the CTA)
- **Acceptance Criteria:**
  - [ ] Clicking "unlock" redirects to a real Stripe Checkout URL in a test-mode environment.
- **Testing Requirements:** Component test (mocked service call); manual E2E with Stripe test mode.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Working checkout initiation from the UI.

---

### TASK-9.8 — Frontend Post-Checkout Payment Status Polling

- **Module:** Payment Module
- **Description:** Page shown after Stripe redirects the user back, polling `GET /api/v1/payments/{id}` (via `usePolling`) until `succeeded`/`failed`, since the webhook may not have landed yet at redirect time.
- **Dependencies:** TASK-9.6, TASK-4.4
- **Files to Create:**
  - `frontend/src/components/payment/PaymentStatus.tsx`
- **Files to Modify:**
  - `frontend/src/app/analysis/[id]/page.tsx` (or a dedicated return route)
- **Acceptance Criteria:**
  - [ ] User sees a "confirming your payment..." state rather than a false failure while the webhook is in flight.
  - [ ] On confirmed success, user is routed to the unlocked report (Phase 10).
- **Testing Requirements:** Component tests (mocked polling states); manual E2E in Stripe test mode including a deliberate webhook delay.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Working post-payment UX bridging the webhook-latency gap.

---

### TASK-9.9 — Payment Module Tests Consolidation (Including Idempotency & Unlock Integrity)

- **Module:** Payment Module
- **Description:** Close remaining coverage gaps, with explicit focus on webhook idempotency and the transactional unlock invariant — the two highest-risk integration points in the entire system per `ARCHITECTURE.md` §13.
- **Dependencies:** TASK-9.1 through TASK-9.8
- **Files to Create:**
  - `backend/tests/modules/payment/`
  - `frontend/src/components/payment/__tests__/`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All Code Review Gate items pass for this module.
  - [ ] A report is never observed unlocked without a corresponding `succeeded` payment row, verified by test, not just constraint.
- **Testing Requirements:** Unit, integration, API, payment-specific (idempotency, transactional integrity), manual — full pass.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Module sign-off ready for M4.

---

## 17. Phase 10 — Report Module

**Goal:** Full report content + PDF delivery per `API_SPEC.md` §8.11–8.13 and `ARCHITECTURE.md` §4.8.

### TASK-10.1 — Report File Repository

- **Module:** Report Module
- **Description:** Data-access layer for `report_files` (create `pending`, update to `generated`/`failed`, fetch-latest-by-analysis-id).
- **Dependencies:** TASK-2.8, TASK-3.3
- **Files to Create:**
  - `backend/app/modules/report/repository.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] "Fetch most recent successfully generated file" query uses the `(facial_analysis_id, created_at DESC)` index from `DATABASE.md` §5.6.
- **Testing Requirements:** Unit + integration tests for all repository methods.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Reusable repository.

---

### TASK-10.2 — PDF Generation Service

- **Module:** Report Module
- **Description:** Render the persisted `facial_analyses.analysis_content` into a branded, downloadable PDF, per `ARCHITECTURE.md` §4.8. PDF generation always reads from the same persisted analysis content used by the on-screen report — never a separate/regenerated analysis.
- **Dependencies:** TASK-8.1
- **Files to Create:**
  - `backend/app/modules/report/pdf_generator.py`
  - `backend/app/modules/report/templates/report_template_v1.*` (template asset)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Generated PDF includes all 11 confirmed feature areas.
  - [ ] Template is tagged with a `template_version` matching `report_files.template_version`.
  - [ ] Generation failure does not affect the underlying `facial_analyses` row (isolated failure domain, per `ARCHITECTURE.md` §10).
- **Testing Requirements:** Unit tests — PDF generation from a fixture `analysis_content`; failure-path test (malformed content) does not throw uncaught.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Standalone, testable PDF-rendering service.

---

### TASK-10.3 — Report Storage Integration

- **Module:** Report Module
- **Description:** Persist the generated PDF via the storage abstraction (TASK-3.4), using a naming convention analogous to TASK-7.1 but for report files.
- **Dependencies:** TASK-3.4, TASK-10.2
- **Files to Create:**
  - `backend/app/modules/report/storage.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Storage key/reference is non-guessable and consistent with `report_files.storage_reference` semantics.
- **Testing Requirements:** Unit tests — save/read round-trip.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Wired PDF storage.
- **Notes on Open Items:** 🔴 Open Item #3 carried forward — swap-ready per TASK-3.4's abstraction.

---

### TASK-10.4 — Report Service (Generate-on-Demand Orchestration)

- **Module:** Report Module
- **Description:** Orchestrates TASK-10.2 → TASK-10.3 → TASK-10.1, triggered on-demand from the download endpoint (TASK-10.6) when no `generated` `report_files` row yet exists for the analysis, per `ARCHITECTURE.md` §10 ("PDF generation is retryable on demand").
- **Dependencies:** TASK-10.1, TASK-10.2, TASK-10.3
- **Files to Create:**
  - `backend/app/modules/report/service.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Generation is only ever triggered for an analysis with `is_unlocked = true` — enforced as an explicit application-layer invariant per `DATABASE.md` §8, since it cannot be a plain database constraint across two tables.
- **Testing Requirements:** Unit tests — generation triggers correctly on first request, reuses existing `generated` file on subsequent requests, refuses generation for a locked analysis.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Orchestration service enforcing the unlock invariant at the application layer.

---

### TASK-10.5 — `GET /api/v1/reports` Endpoint

- **Module:** Report Module
- **Description:** Dashboard listing endpoint per `API_SPEC.md` §8.11, scoped strictly to the caller's own `facial_analyses` rows, paginated.
- **Dependencies:** TASK-8.1, TASK-5.3
- **Files to Create:**
  - `backend/app/modules/report/schemas.py`
  - `backend/app/modules/report/router.py`
- **Files to Modify:** `backend/app/main.py`
- **Acceptance Criteria:**
  - [ ] Results ordered most-recent-first via the `(user_id, created_at DESC)` index.
  - [ ] Both locked and unlocked reports appear in the list, per §8.11.
  - [ ] Pagination defaults documented explicitly (Open Item — `API_SPEC.md` §16 item 7 — pick a sensible default, e.g., `page_size=20`, and flag it as the resolved default in the PR).
- **Testing Requirements:** API tests — pagination behavior, empty-list case, ordering.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live endpoint.

---

### TASK-10.6 — `GET /api/v1/reports/{id}` Endpoint

- **Module:** Report Module
- **Description:** Retrieve full report content when unlocked, or a locked-state `200` response otherwise, per `API_SPEC.md` §8.12 — the primary enforcement point for the payment gate at the API layer.
- **Dependencies:** TASK-8.1, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/report/router.py`
- **Acceptance Criteria:**
  - [ ] Locked state returns `200` with `analysis_content: null` (not an error).
  - [ ] A report belonging to another user returns the same `403`/`404` behavior regardless of lock state, per §13's anti-enumeration rule.
- **Testing Requirements:** API tests — unlocked-full-content, locked-null-content, non-owner behavior.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live endpoint, the primary payment-gate enforcement point.

---

### TASK-10.7 — `GET /api/v1/reports/{id}/download` Endpoint

- **Module:** Report Module
- **Description:** Return the branded PDF (binary or signed URL, per TASK-3.4's storage abstraction) per `API_SPEC.md` §8.13, generating on demand via TASK-10.4 if needed.
- **Dependencies:** TASK-10.4, TASK-5.3
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/report/router.py`
- **Acceptance Criteria:**
  - [ ] `403` for a locked analysis (distinct from the `200`-locked behavior of TASK-10.6, per §8.13's explicit distinction).
  - [ ] `202` returned while generation is in progress; `200` once ready.
- **Testing Requirements:** API tests — locked `403`, in-progress `202`, ready `200`, non-owner behavior.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Live endpoint.

---

### TASK-10.8 — Authorization Cross-Check Across All Report Endpoints

- **Module:** Report Module
- **Description:** A dedicated review-and-test task verifying every report endpoint (list, detail, download) enforces ownership identically and never leaks the existence of another user's analysis via inconsistent `403` vs. `404` behavior, per `API_SPEC.md` §13's explicit security rule.
- **Dependencies:** TASK-10.5, TASK-10.6, TASK-10.7
- **Files to Create:**
  - `backend/tests/modules/report/test_authorization.py`
- **Files to Modify:** Any endpoint found to be inconsistent.
- **Acceptance Criteria:**
  - [ ] A non-owner request against any report resource returns an identical response, whether the underlying resource exists or not.
- **Testing Requirements:** Integration tests specifically targeting cross-user access attempts.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Verified, consistent authorization behavior across the module.

---

### TASK-10.9 — Frontend Report View Page

- **Module:** Report Module
- **Description:** The unlocked-report page rendering `analysis_content` across all 11 feature areas, or a locked-state prompt directing back to checkout, per `PROJECT_OVERVIEW.md` §7's "Results" journey step.
- **Dependencies:** TASK-10.6, TASK-4.2, TASK-4.3
- **Files to Create:**
  - `frontend/src/services/reportService.ts`
  - `frontend/src/components/report/ReportView.tsx`
  - `frontend/src/components/report/FeatureSection.tsx`
- **Files to Modify:**
  - `frontend/src/app/reports/[id]/page.tsx`
- **Acceptance Criteria:**
  - [ ] Unlocked report renders all 11 feature sections; locked report shows a clear "unlock to view" state routing back to checkout.
- **Testing Requirements:** Component tests (locked/unlocked states); manual E2E.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Working, end-to-end report view.

---

### TASK-10.10 — Frontend PDF Download UI

- **Module:** Report Module
- **Description:** "Download PDF" action on the report page, handling the `202`-in-progress state gracefully (poll or retry) and the `200`-ready state (direct download or signed-URL link) per TASK-10.7.
- **Dependencies:** TASK-10.7, TASK-10.9, TASK-4.4
- **Files to Create:**
  - `frontend/src/components/report/DownloadButton.tsx`
- **Files to Modify:**
  - `frontend/src/components/report/ReportView.tsx`
- **Acceptance Criteria:**
  - [ ] User sees a "generating your PDF..." state rather than a false failure if generation is still in progress.
- **Testing Requirements:** Component tests (mocked `202`/`200` responses); manual E2E.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** Medium
- **Deliverables:** Working PDF download experience.

---

### TASK-10.11 — Report Module Tests Consolidation

- **Module:** Report Module
- **Description:** Close remaining coverage gaps and confirm conformance to `API_SPEC.md` §8.11–8.13, §13 and `DATABASE.md` §5.6.
- **Dependencies:** TASK-10.1 through TASK-10.10
- **Files to Create:**
  - `backend/tests/modules/report/` (remaining coverage)
  - `frontend/src/components/report/__tests__/`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All Code Review Gate items pass for this module.
- **Testing Requirements:** Unit, integration, API, security (authorization), manual — full pass.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Module sign-off ready for M4.

---

## 18. Phase 11 — Dashboard Module

**Goal:** A basic, authenticated-only, user-facing dashboard of the current user's own past reports plus a "Start New Analysis" entry point, per `ARCHITECTURE.md` §4.9 and `PROJECT_OVERVIEW.md`'s "basic user dashboard" scope (explicitly **not** a full internal data dashboard — see `PROJECT_OVERVIEW.md` §14 Assumptions). This is also the landing point for a user who signs in/signs up directly from the landing-page nav (TASK-4.9/TASK-5.9), not only a post-analysis destination.

### TASK-11.1 — Dashboard Aggregation (Reuses Report List)

- **Module:** Dashboard Module
- **Description:** Confirm and, if needed, extend `GET /api/v1/reports` (TASK-10.5) to serve the dashboard's exact display needs — no new backend endpoint is introduced, per `API_SPEC.md` §7 ("No admin... endpoints are included").
- **Dependencies:** TASK-10.5
- **Files to Create:** None
- **Files to Modify:** `backend/app/modules/report/schemas.py` (only if a display field is missing)
- **Acceptance Criteria:**
  - [ ] Confirmed: no new backend surface is created for the dashboard; it is a frontend composition of existing report-list data.
- **Testing Requirements:** N/A (verification-only task) — covered by TASK-10.5's tests.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Confirmed backend sufficiency for the dashboard.

---

### TASK-11.2 — Frontend Dashboard Page

- **Module:** Dashboard Module
- **Description:** Render the authenticated user's own reports (locked and unlocked) with clear visual distinction and a link into each report/download, per `ARCHITECTURE.md` §4.9. A prominent **"Start New Analysis"** button is always visible on this page (not only in the empty state), linking into the questionnaire (per `TASK-5.30`'s guard, this is already an authenticated context, so no re-gate is needed). Requires authentication — reached only via `RequireAuth` (TASK-5.30) or the post-authentication redirect from direct Sign In/Sign Up (TASK-4.9).
- **Dependencies:** TASK-10.5, TASK-4.3, TASK-5.30
- **Files to Create:**
  - `frontend/src/components/dashboard/ReportList.tsx`
  - `frontend/src/components/dashboard/ReportListItem.tsx`
  - `frontend/src/components/dashboard/StartNewAnalysisButton.tsx`
- **Files to Modify:**
  - `frontend/src/app/dashboard/page.tsx`
- **Acceptance Criteria:**
  - [ ] Locked reports show a "complete payment" affordance; unlocked reports link directly to the report/download.
  - [ ] Only the signed-in user's own reports ever render — no report list request can be made without a resolved session identity.
  - [ ] "Start New Analysis" is visible and functional both when reports exist and in the empty state.
  - [ ] Empty state (`EmptyState` from TASK-4.7) shown for a first-time user with no reports, reading "No reports available yet." with a "Start New Analysis" action.
- **Testing Requirements:** Component tests (populated, empty, mixed locked/unlocked states, "Start New Analysis" present in every state); manual E2E.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Working dashboard page.

---

### TASK-11.3 — Frontend Pagination UI

- **Module:** Dashboard Module
- **Description:** Pagination controls for the dashboard list, matching the `page`/`page_size`/`total` response shape from TASK-10.5.
- **Dependencies:** TASK-11.2
- **Files to Create:**
  - `frontend/src/components/dashboard/Pagination.tsx`
- **Files to Modify:**
  - `frontend/src/components/dashboard/ReportList.tsx`
- **Acceptance Criteria:**
  - [ ] Pagination controls correctly reflect and update `page`/`page_size` query parameters.
- **Testing Requirements:** Component tests; manual test with a seeded multi-page dataset.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** Low
- **Deliverables:** Working pagination.

---

### TASK-11.4 — Dashboard Module Tests Consolidation

- **Module:** Dashboard Module
- **Description:** Close remaining coverage gaps for the dashboard's frontend composition.
- **Dependencies:** TASK-11.1 through TASK-11.3
- **Files to Create:**
  - `frontend/src/components/dashboard/__tests__/`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] All Code Review Gate items pass for this module.
- **Testing Requirements:** Component, manual — full pass.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Module sign-off ready for M5.

---

## 19. Phase 12 — Testing

**Goal:** A consolidated, cross-module test pass beyond the per-module tests already embedded in Phases 5–11, per the categories in `REQUIREMENT_ENGINEERING.md` §7 risks and `ARCHITECTURE.md` §10.

### TASK-12.1 — Unit Test Suite Consolidation & Coverage Baseline

- **Module:** Testing
- **Description:** Establish a project-wide coverage baseline and close any gaps left by per-module unit tests from Phases 5–11.
- **Dependencies:** All Phase 5–11 module test tasks
- **Files to Create:**
  - `backend/pytest.ini` (or `pyproject.toml` test config) with coverage reporting
  - `frontend/jest.config.js` (or equivalent) with coverage reporting
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] A documented minimum coverage threshold is enforced in CI for both backend and frontend.
- **Testing Requirements:** Unit (this task's own output is the aggregate report).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Coverage baseline and report.

---

### TASK-12.2 — Integration Test Suite Consolidation

- **Module:** Testing
- **Description:** Verify cross-module integration paths not already exercised by any single module's tests — specifically the full Questionnaire → Upload → Analysis → Payment → Report chain against a real test database.
- **Dependencies:** All Phase 5–11 module test tasks
- **Files to Create:**
  - `backend/tests/integration/test_full_user_journey.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] A single integration test exercises the entire journey from `PROJECT_OVERVIEW.md` §7 end-to-end against a real (test) database and a stubbed Stripe/LLM.
- **Testing Requirements:** Integration.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Full-journey integration test.

---

### TASK-12.3 — API Contract Conformance Tests

- **Module:** Testing
- **Description:** Automated verification that the live OpenAPI schema matches `API_SPEC.md` for every endpoint — paths, methods, request/response shapes, and status codes.
- **Dependencies:** All Phase 6–11 endpoint tasks
- **Files to Create:**
  - `backend/tests/contract/test_api_spec_conformance.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Every endpoint listed in `API_SPEC.md` §7 exists with the documented method and path.
  - [ ] Every documented status code for each endpoint is reproducible by a corresponding test.
- **Testing Requirements:** API/contract.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Automated contract-conformance suite, reusable on every future PR.

---

### TASK-12.4 — AI Pipeline Test Suite (Cross-Cutting)

- **Module:** Testing
- **Description:** Beyond the per-task unit tests in Phase 8, assemble a dedicated AI-pipeline test suite covering realistic fixture images/measurements across a range of face shapes and edge cases (no face, poor lighting, multiple faces), verifying the deterministic/generative split holds under load.
- **Dependencies:** TASK-8.14
- **Files to Create:**
  - `backend/tests/ai/test_cv_pipeline_fixtures.py`
  - `backend/tests/ai/test_llm_pipeline_fixtures.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] At least one fixture per documented failure mode in `ARCHITECTURE.md` §10 (CV stage, LLM stage).
- **Testing Requirements:** AI-specific.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Fixture-driven AI pipeline regression suite.

---

### TASK-12.5 — Payment Test Suite (Cross-Cutting)

- **Module:** Testing
- **Description:** Beyond TASK-9.9, run a dedicated Stripe test-mode pass covering successful payment, declined card, abandoned checkout, and duplicate webhook delivery against a staging-like environment.
- **Dependencies:** TASK-9.9
- **Files to Create:**
  - `backend/tests/payment/test_stripe_test_mode_scenarios.md` (documented manual test-mode scenarios, since some require live Stripe test-mode interaction)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Every scenario in `ARCHITECTURE.md` §10's payment-failure row is exercised at least once in Stripe test mode.
- **Testing Requirements:** Payment-specific, manual (Stripe test mode).
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Documented, executed payment test-mode pass.

---

### TASK-12.6 — Security Test Pass

- **Module:** Testing
- **Description:** Dedicated security review and test pass across all modules — ownership/authorization enumeration (extending TASK-10.8 project-wide, now covering questionnaire, upload, analysis, and payment resources too, not just reports), authentication enforcement on every non-exempt endpoint (TASK-5.7), R2 object-key authorization (no protected object retrievable by key alone — `ARCHITECTURE.md` §11), input validation edge cases, SQL-injection surface review (should be none, given ORM-only access per `ARCHITECTURE.md` §9), and secrets-exposure review.
- **Dependencies:** All module phases
- **Files to Create:**
  - `backend/tests/security/test_cross_user_access.py`
  - `backend/tests/security/test_authentication_enforcement.py`
  - `backend/tests/security/test_r2_object_authorization.py`
  - `backend/tests/security/test_input_validation_edge_cases.py`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] No endpoint returns another user's questionnaire response, image, analysis, payment, or report data under any tested condition.
  - [ ] Every non-exempt endpoint (per `API_SPEC.md` §4's exception list) returns `401` when called without a valid session.
  - [ ] Knowing another user's R2 object key alone does not grant access to that object — retrieval always re-checks `user_id` ownership server-side.
  - [ ] No secret (Stripe key, DB credential, session secret) appears in logs, error responses, or client-visible payloads.
- **Testing Requirements:** Security.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Documented security test pass with findings resolved or explicitly ticketed.

---

### TASK-12.6a — Authentication & Navigation E2E Scenarios

- **Module:** Testing
- **Description:** Playwright E2E coverage for the confirmed authentication/navigation flows, per the new confirmed requirement. Complements TASK-3.4's happy-path E2E test with the auth-gated entry points.
- **Dependencies:** TASK-5.9, TASK-5.30, TASK-11.2
- **Files to Create:**
  - `frontend/e2e/auth-navigation.spec.ts`
- **Files to Modify:** None
- **Acceptance Criteria — the following journeys all pass:**
  - [ ] **New user:** Landing → Start My Analysis → Sign Up → Questionnaire → (rest of the existing happy path).
  - [ ] **Existing user:** Landing → Start My Analysis → Sign In → Questionnaire → (rest of the existing happy path).
  - [ ] **Direct sign-in:** Landing → Sign In (nav) → Dashboard (not a new analysis).
  - [ ] **Existing reports:** Sign In → Dashboard → report list shown → View → Download.
  - [ ] **No reports:** Sign In → Dashboard → empty state ("No reports available yet.") → Start New Analysis → Questionnaire.
  - [ ] **Ownership:** User A, signed in, cannot view, list, or download User B's report, analysis, image, or questionnaire response via direct URL manipulation — every attempt is rejected identically to a nonexistent resource.
- **Testing Requirements:** E2E (Playwright), run against a seeded two-user fixture for the ownership scenario.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1 day
- **Priority:** High
- **Deliverables:** Automated coverage for every navigation/ownership scenario in the confirmed requirement.

---

### TASK-12.7 — Performance Test Pass

- **Module:** Testing
- **Description:** Basic load/latency testing on the two highest-risk paths flagged in `ARCHITECTURE.md` §13: the LLM invocation path (especially given Open Item #2) and the checkout/webhook path under concurrent load.
- **Dependencies:** TASK-8.6, TASK-9.5
- **Files to Create:**
  - `backend/tests/performance/test_analysis_latency.py` (or a standalone load-testing script, e.g., using `locust`)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Recorded latency/throughput numbers for the analysis pipeline on the target Replit tier, feeding into the TASK-8.6 feasibility decision if not already finalized.
  - [ ] Concurrent checkout/webhook load does not produce any unlock-integrity violation (ties into TASK-9.9).
- **Testing Requirements:** Performance.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** Medium
- **Deliverables:** Documented performance baseline.

---

### TASK-12.8 — Manual QA Pass & Sign-Off Checklist

- **Module:** Testing
- **Description:** A structured, human-executed walkthrough of the entire user journey (`PROJECT_OVERVIEW.md` §7) on the deployed staging environment, covering both the happy path and every documented failure/edge case across all modules.
- **Dependencies:** TASK-12.1 through TASK-12.7
- **Files to Create:**
  - `docs/qa/manual_qa_checklist.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Every row in `ARCHITECTURE.md` §10's error-handling table has a corresponding manual QA checklist item, checked off.
  - [ ] Success Criteria from `PROJECT_OVERVIEW.md` §11 are each explicitly verified.
- **Testing Requirements:** Manual.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Signed-off manual QA checklist, the final gate before Phase 13.

---

## 20. Phase 13 — Deployment

**Goal:** A production deployment on Replit matching `ARCHITECTURE.md` §11.

### TASK-13.1 — Finalize Environment Variables & Confirm Open Items Before Launch 🔴 CHECKPOINT

- **Module:** Deployment
- **Description:** Consolidated pre-launch checkpoint for every unresolved item from Section 2 that has a hard deadline of "before launch": max upload size/format (#5), PostgreSQL hosting choice (#8), and confirmation that the storage backend decision (#3) has an assigned owner even if not fully resolved. Production `.env` values are finalized against TASK-1.5's template.
- **Dependencies:** TASK-1.5, TASK-7.2, TASK-3.4
- **Files to Create:**
  - `docs/deployment/pre_launch_open_items_signoff.md`
- **Files to Modify:** Production environment configuration (Replit Secrets)
- **Acceptance Criteria:**
  - [ ] Every row in the Section 2 table has an explicit "resolved" or "explicitly deferred with owner and date" status recorded.
- **Testing Requirements:** Manual review/sign-off.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Signed-off pre-launch open-items record.
- **Notes on Open Items:** 🔴 Open Item #8 — PostgreSQL hosting (Replit-managed vs. external) must be decided here; it affects TASK-13.2/13.3 directly.

---

### TASK-13.2 — Secrets Configuration on Replit

- **Module:** Deployment
- **Description:** Configure all production secrets (DB connection string, Stripe live/test keys, webhook signing secret, session secret, LLM runtime config) via Replit's secrets manager, per `ARCHITECTURE.md` §9/§11.
- **Dependencies:** TASK-13.1
- **Files to Create:** None (Replit Secrets are not committed to source)
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] No secret exists in any committed file.
  - [ ] Application boots successfully reading only from Replit Secrets in the deployed environment.
- **Testing Requirements:** Manual — deploy and verify successful boot with secrets sourced correctly.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Fully secrets-configured production environment.

---

### TASK-13.3 — Production Configuration & LLM Resource Validation

- **Module:** Deployment
- **Description:** Finalize production-mode configuration (debug off, restrictive CORS, production log level) and validate the LLM runtime's actual resource behavior on the production Replit tier, closing out Open Item #2 for real (not just the earlier feasibility spike from TASK-8.6).
- **Dependencies:** TASK-8.6, TASK-13.2
- **Files to Create:** None
- **Files to Modify:** `backend/app/core/config.py` (production profile), Replit configuration
- **Acceptance Criteria:**
  - [ ] Analysis pipeline completes within an acceptable latency on the actual production tier, or a documented fallback (smaller model / queued processing) is in place per `ARCHITECTURE.md` §8.
  - [ ] Debug mode is off; CORS restricted to the production frontend origin only.
- **Testing Requirements:** Manual load test on the production environment.
- **Estimated Complexity:** Large
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Production-validated configuration.
- **Notes on Open Items:** 🔴 Open Item #2 — final resolution point before go-live.

---

### TASK-13.4 — Health Check Validation in Deployed Environment

- **Module:** Deployment
- **Description:** Confirm the TASK-3.10 health endpoint behaves correctly against the production database and is reachable for Replit's own uptime monitoring.
- **Dependencies:** TASK-3.10, TASK-13.2
- **Files to Create:** None
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] `/health` returns `200` in production.
  - [ ] A simulated production DB outage is reflected as a degraded/`500` health response.
- **Testing Requirements:** Manual.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Verified production health check.

---

### TASK-13.5 — Production Logging & Monitoring

- **Module:** Deployment
- **Description:** Ensure the logging setup from TASK-3.2 is correctly capturing production traffic at an appropriate volume/level, and establish a minimal monitoring routine (what to watch: failed analyses, failed webhooks, error rate) given no dedicated observability tool was confirmed by any source document.
- **Dependencies:** TASK-3.2, TASK-13.3
- **Files to Create:**
  - `docs/deployment/monitoring_runbook.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Runbook documents exactly what a maintainer should check if analyses or payments start failing in production.
- **Testing Requirements:** Manual review.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** Medium
- **Deliverables:** Operational monitoring runbook.

---

### TASK-13.6 — Deployment Validation & Go-Live Checklist

- **Module:** Deployment
- **Description:** Final end-to-end validation on the production Replit deployment — a real (or Stripe-test-mode) run through the entire user journey against production infrastructure, before declaring the MVP live.
- **Dependencies:** TASK-13.1 through TASK-13.5, TASK-12.8
- **Files to Create:**
  - `docs/deployment/go_live_checklist.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Full journey (questionnaire → upload → analysis → payment → report → dashboard) completes successfully against production.
  - [ ] Every Success Criterion from `PROJECT_OVERVIEW.md` §11 is verified against the live deployment.
- **Testing Requirements:** Manual, end-to-end.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Go-live sign-off.

---

## 21. Phase 14 — Documentation

**Goal:** A handoff-ready documentation set enabling the client's own team to continue development independently, per the explicit maintainability requirement in `PROJECT_OVERVIEW.md` §2/§12 and `ARCHITECTURE.md` §2.

### TASK-14.1 — README

- **Module:** Documentation
- **Description:** Top-level `README.md` covering project purpose, tech stack, local setup, and how frontend/backend relate — the first thing a new engineer (client-side or otherwise) reads.
- **Dependencies:** All prior phases substantially complete
- **Files to Create:** None (updates the TASK-1.1 placeholder)
- **Files to Modify:** `README.md`
- **Acceptance Criteria:**
  - [ ] A new engineer can go from clone to running locally using only the README.
- **Testing Requirements:** Manual — a colleague unfamiliar with the project follows the README from scratch.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Complete top-level README.

---

### TASK-14.2 — Environment Setup Guide

- **Module:** Documentation
- **Description:** Step-by-step guide for provisioning a local dev environment and a Replit environment, including every secret/variable from TASK-1.5 with a plain-language description of what each one is for.
- **Dependencies:** TASK-13.2
- **Files to Create:**
  - `docs/setup/environment_setup.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Every variable in both `.env.example` files is documented with purpose and where to obtain its value (e.g., Stripe dashboard).
- **Testing Requirements:** Manual review against the actual `.env.example` files.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** High
- **Deliverables:** Standalone environment setup guide.

---

### TASK-14.3 — Developer Guide (Module Overview & Extension Points)

- **Module:** Documentation
- **Description:** A guide explaining the modular-monolith structure, each module's responsibility (mirroring `ARCHITECTURE.md` §4), and — critically — how each Phase 2 feature (`ARCHITECTURE.md` §14) is intended to attach, so the client's team knows exactly where to start when building admin panel, chat assistant, image generation, PayPal, email, or analytics.
- **Dependencies:** All module phases complete
- **Files to Create:**
  - `docs/developer_guide.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Every Phase 2 item from `ARCHITECTURE.md` §14 has a corresponding "how to add this" section pointing at real files/modules.
- **Testing Requirements:** Manual review by a second engineer for clarity/accuracy.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** High
- **Deliverables:** Client-facing developer/extension guide.

---

### TASK-14.4 — API Documentation Consolidation

- **Module:** Documentation
- **Description:** Ensure the live Swagger/OpenAPI docs (TASK-3.11) are complete and accurate, and produce a short companion note mapping each `API_SPEC.md` section to its live equivalent, for anyone integrating against the API directly.
- **Dependencies:** TASK-3.11, TASK-12.3
- **Files to Create:**
  - `docs/api_documentation_notes.md`
- **Files to Modify:** Router docstrings across all modules, as needed for Swagger completeness.
- **Acceptance Criteria:**
  - [ ] Every endpoint in the live `/docs` has a description, matching the intent (not necessarily verbatim text) of `API_SPEC.md`.
- **Testing Requirements:** Manual review of `/docs` against `API_SPEC.md`.
- **Estimated Complexity:** Small
- **Estimated Effort:** 4–8 hours
- **Priority:** Medium
- **Deliverables:** Complete, accurate live API documentation.

---

### TASK-14.5 — Deployment Notes (Including Pending Client Confirmations)

- **Module:** Documentation
- **Description:** Consolidate all deployment-relevant documentation (TASK-13.1's sign-off, TASK-13.5's runbook) into a single deployment notes document, explicitly restating any item that was shipped with a documented default pending client reconfirmation (e.g., upload size limits from TASK-7.2, question-set content from TASK-6.1).
- **Dependencies:** TASK-13.6
- **Files to Create:**
  - `docs/deployment/deployment_notes.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Every "documented default pending confirmation" flagged anywhere in this roadmap is restated in one place for the client/tech lead to review post-launch.
- **Testing Requirements:** Manual review.
- **Estimated Complexity:** Small
- **Estimated Effort:** 2–4 hours
- **Priority:** High
- **Deliverables:** Single consolidated deployment/handoff note.

---

### TASK-14.6 — Architecture Decision Records (ADRs)

- **Module:** Documentation
- **Description:** Write ADRs for the key decisions already made and documented across `ARCHITECTURE.md` §13 and `DATABASE.md` §12 (modular monolith, open-source LLM, Stripe-only Phase 1, UUID primary keys, structured-JSON-as-single-source-of-truth, storage abstraction), formatted as standard ADR documents for the client's ongoing reference. This task **records** decisions already made — it does not make new ones.
- **Dependencies:** All module phases complete
- **Files to Create:**
  - `docs/adr/0001-modular-monolith.md`
  - `docs/adr/0002-open-source-llm-layer.md`
  - `docs/adr/0003-stripe-only-phase-1.md`
  - `docs/adr/0004-structured-analysis-json-as-source-of-truth.md`
  - `docs/adr/0005-storage-backend-abstraction.md`
- **Files to Modify:** None
- **Acceptance Criteria:**
  - [ ] Each ADR follows a standard format (Context / Decision / Consequences) and cites the source document/section it formalizes.
- **Testing Requirements:** Manual review for accuracy against `ARCHITECTURE.md`/`DATABASE.md`.
- **Estimated Complexity:** Medium
- **Estimated Effort:** 1–2 days
- **Priority:** Medium
- **Deliverables:** A durable ADR set for future maintainers.

---

## 22. Appendix — Full Task Index

Use this table to seed a Kanban/Scrum board. Sort/filter by Module, Priority, or Complexity as needed. "Effort" uses the same buckets as each task's detailed entry.

| Task ID | Title | Module | Priority | Complexity | Effort |
|---|---|---|---|---|---|
| TASK-1.1 | Initialize Monorepo Structure | Project Initialization | High | Small | 2–4 hours |
| TASK-1.2 | Initialize Next.js Frontend Project | Project Initialization | High | Small | 2–4 hours |
| TASK-1.3 | Initialize FastAPI Backend Project | Project Initialization | High | Small | 2–4 hours |
| TASK-1.4 | Configure Linting & Formatting | Project Initialization | Medium | Small | 2–4 hours |
| TASK-1.5 | Environment Variable Scaffolding | Project Initialization | High | Small | 2–4 hours |
| TASK-1.6 | Replit Run Configuration | Project Initialization | High | Medium | 4–8 hours |
| TASK-2.1 | Configure SQLAlchemy Engine & Session Management | Database | High | Small | 2–4 hours |
| TASK-2.2 | Configure Alembic | Database | High | Small | 2–4 hours |
| TASK-2.3 | `users` Model & Migration | Database | High | Small | 2–4 hours |
| TASK-2.4 | `questionnaire_responses` Model & Migration | Database | High | Small | 2–4 hours |
| TASK-2.5 | `uploaded_images` Model & Migration | Database | High | Small | 2–4 hours |
| TASK-2.6 | `facial_analyses` Model & Migration | Database | High | Medium | 4–8 hours |
| TASK-2.7 | `payments` Model & Migration | Database | High | Medium | 4–8 hours |
| TASK-2.8 | `report_files` Model & Migration | Database | High | Small | 2–4 hours |
| TASK-2.9 | Full Index & Constraint Verification Pass | Database | High | Medium | 4–8 hours |
| TASK-2.10 | Seed Data Script (Development Only) | Database | Low | Small | 2–4 hours |
| TASK-3.1 | Application Configuration | Backend Foundation | High | Small | 2–4 hours |
| TASK-3.2 | Logging Setup | Backend Foundation | High | Small | 2–4 hours |
| TASK-3.3 | Database Session Dependency Injection | Backend Foundation | High | Small | 2–4 hours |
| TASK-3.4 | File Storage Abstraction Interface | Backend Foundation | High | Medium | 4–8 hours |
| TASK-3.5 | Standard Response Envelope | Backend Foundation | High | Small | 2–4 hours |
| TASK-3.6 | Global Exception Handler | Backend Foundation | High | Medium | 4–8 hours |
| TASK-3.7 | Security / Session Utilities | Backend Foundation | High | Medium | 4–8 hours |
| TASK-3.8 | Rate Limiting Middleware | Backend Foundation | Medium | Medium | 4–8 hours |
| TASK-3.9 | Core Middleware (CORS, Logging, Correlation IDs) | Backend Foundation | High | Small | 2–4 hours |
| TASK-3.10 | Health Check Endpoint | Backend Foundation | High | Small | 2–4 hours |
| TASK-3.11 | OpenAPI / Swagger Configuration | Backend Foundation | Medium | Small | 2–4 hours |
| TASK-4.1 | Frontend Folder Structure & Routing Scaffold | Frontend Foundation | High | Small | 2–4 hours |
| TASK-4.2 | API Client | Frontend Foundation | High | Medium | 4–8 hours |
| TASK-4.3 | Shared UI Components | Frontend Foundation | High | Medium | 1–2 days |
| TASK-4.4 | Shared Hooks | Frontend Foundation | High | Medium | 4–8 hours |
| TASK-4.5 | Theming / Design Tokens | Frontend Foundation | Medium | Small | 4–8 hours |
| TASK-4.6 | Layout Components | Frontend Foundation | Medium | Small | 2–4 hours |
| TASK-4.7 | Loading & Error State Components | Frontend Foundation | High | Small | 4–8 hours |
| TASK-4.8 | Landing Page Navigation | Frontend Foundation | High | Small | 2–4 hours |
| TASK-4.9 | Redirect-Intent Utility | Frontend Foundation | High | Small | 2–4 hours |
| TASK-5.1 | Password Hashing & Session Utilities | User Module | High | Small | 4–8 hours |
| TASK-5.2 | User Schemas & Repository | User Module | High | Small | 4–8 hours |
| TASK-5.3 | `get_current_user` Dependency | User Module | High | Medium | 4–8 hours |
| TASK-5.4 | `POST /api/v1/auth/signup` Endpoint | User Module | High | Small | 4–8 hours |
| TASK-5.5 | `POST /api/v1/auth/signin` Endpoint | User Module | High | Small | 2–4 hours |
| TASK-5.6 | `POST /api/v1/auth/signout` and `GET /api/v1/auth/me` | User Module | High | Small | 2–4 hours |
| TASK-5.7 | Backend Protected-Route Enforcement | User Module | High | Small | 2–4 hours |
| TASK-5.8 | Frontend Session Bootstrap | User Module | High | Small | 2–4 hours |
| TASK-5.9 | Frontend Sign Up / Sign In Pages | User Module | High | Medium | 1 day |
| TASK-5.10 | Frontend Protected-Route Guard & "Start My Analysis" Gate | User Module | High | Medium | 4–8 hours |
| TASK-6.1 | Questionnaire Definition (Application Configuration) | Questionnaire Module | High | Medium | 4–8 hours |
| TASK-6.2 | `GET /api/v1/questionnaire` Endpoint | Questionnaire Module | High | Small | 2–4 hours |
| TASK-6.3 | Questionnaire Response Schemas | Questionnaire Module | High | Small | 2–4 hours |
| TASK-6.4 | Questionnaire Repository | Questionnaire Module | High | Small | 2–4 hours |
| TASK-6.5 | Questionnaire Service (Branch Validation Logic) | Questionnaire Module | High | Medium | 4–8 hours |
| TASK-6.6 | `POST /api/v1/questionnaire/responses` Endpoint | Questionnaire Module | High | Small | 2–4 hours |
| TASK-6.7 | `GET /api/v1/questionnaire/responses/{id}` Endpoint | Questionnaire Module | Medium | Small | 2–4 hours |
| TASK-6.8 | Frontend Questionnaire Flow UI | Questionnaire Module | High | Large | 2–4 days |
| TASK-6.9 | Questionnaire Module Tests Consolidation | Questionnaire Module | High | Medium | 4–8 hours |
| TASK-7.1 | Wire Storage Backend for Images | Image Upload Module | High | Small | 2–4 hours |
| TASK-7.2 | Image Validation Rules | Image Upload Module | High | Medium | 4–8 hours |
| TASK-7.3 | Image Schemas | Image Upload Module | High | Small | 2–4 hours |
| TASK-7.4 | Image Repository | Image Upload Module | High | Small | 2–4 hours |
| TASK-7.5 | Image Upload Service | Image Upload Module | High | Medium | 4–8 hours |
| TASK-7.6 | `POST /api/v1/images/upload` Endpoint | Image Upload Module | High | Medium | 4–8 hours |
| TASK-7.7 | `GET /api/v1/images/{id}` Endpoint | Image Upload Module | Medium | Small | 2–4 hours |
| TASK-7.8 | Frontend Upload UI with Validation Checklist | Image Upload Module | High | Large | 1–2 days |
| TASK-7.9 | Image Upload Module Tests Consolidation | Image Upload Module | High | Medium | 4–8 hours |
| TASK-8.1 | Facial Analysis Repository | Analysis Module | High | Medium | 4–8 hours |
| TASK-8.2 | MediaPipe Landmark Detection Integration | Analysis Module (CV) | High | Medium | 4–8 hours |
| TASK-8.3 | OpenCV Image Processing & Measurement | Analysis Module (CV) | High | Medium | 4–8 hours |
| TASK-8.4 | CV Pipeline Orchestration | Analysis Module (CV) | High | Small | 2–4 hours |
| TASK-8.5 | Prompt Builder | Analysis Module (AI) | High | Medium | 4–8 hours |
| TASK-8.6 | Open-Source LLM Client Integration 🔴 | Analysis Module (AI) | High | Large | 1–2 days |
| TASK-8.7 | LLM Response Schema Validation | Analysis Module (AI) | High | Medium | 4–8 hours |
| TASK-8.8 | LLM Retry Logic | Analysis Module (AI) | High | Small | 2–4 hours |
| TASK-8.9 | Analysis Pipeline Orchestration Service | Analysis Module | High | Large | 1–2 days |
| TASK-8.10 | `POST /api/v1/analysis` Endpoint | Analysis Module | High | Medium | 4–8 hours |
| TASK-8.11 | `GET /api/v1/analysis/{id}` Endpoint | Analysis Module | High | Small | 4–8 hours |
| TASK-8.12 | Apply Rate Limiting to Analysis Endpoint | Analysis Module | Medium | Small | 2–4 hours |
| TASK-8.13 | Frontend Analysis Polling UI | Analysis Module | High | Medium | 1–2 days |
| TASK-8.14 | Analysis Module Tests Consolidation | Analysis Module | High | Large | 1–2 days |
| TASK-9.1 | Payment Repository | Payment Module | High | Medium | 4–8 hours |
| TASK-9.2 | Stripe Client Wrapper | Payment Module | High | Medium | 4–8 hours |
| TASK-9.3 | `POST /api/v1/payments/checkout` Endpoint | Payment Module | High | Medium | 1–2 days |
| TASK-9.4 | `POST /api/v1/payments/webhook` Endpoint | Payment Module | High | Large | 1–2 days |
| TASK-9.5 | Transactional Unlock Logic | Payment Module | High | Medium | 4–8 hours |
| TASK-9.6 | `GET /api/v1/payments/{id}` Endpoint | Payment Module | Medium | Small | 2–4 hours |
| TASK-9.7 | Frontend Checkout Redirect Flow | Payment Module | High | Small | 4–8 hours |
| TASK-9.8 | Frontend Post-Checkout Payment Status Polling | Payment Module | High | Medium | 4–8 hours |
| TASK-9.9 | Payment Module Tests Consolidation | Payment Module | High | Large | 1–2 days |
| TASK-10.1 | Report File Repository | Report Module | High | Small | 2–4 hours |
| TASK-10.2 | PDF Generation Service | Report Module | High | Large | 1–2 days |
| TASK-10.3 | Report Storage Integration | Report Module | High | Small | 2–4 hours |
| TASK-10.4 | Report Service (Generate-on-Demand Orchestration) | Report Module | High | Medium | 4–8 hours |
| TASK-10.5 | `GET /api/v1/reports` Endpoint | Report Module | High | Medium | 4–8 hours |
| TASK-10.6 | `GET /api/v1/reports/{id}` Endpoint | Report Module | High | Medium | 4–8 hours |
| TASK-10.7 | `GET /api/v1/reports/{id}/download` Endpoint | Report Module | High | Medium | 4–8 hours |
| TASK-10.8 | Authorization Cross-Check Across All Report Endpoints | Report Module | High | Medium | 4–8 hours |
| TASK-10.9 | Frontend Report View Page | Report Module | High | Large | 1–2 days |
| TASK-10.10 | Frontend PDF Download UI | Report Module | Medium | Small | 4–8 hours |
| TASK-10.11 | Report Module Tests Consolidation | Report Module | High | Medium | 1–2 days |
| TASK-11.1 | Dashboard Aggregation (Reuses Report List) | Dashboard Module | Medium | Small | 2–4 hours |
| TASK-11.2 | Frontend Dashboard Page | Dashboard Module | High | Medium | 1–2 days |
| TASK-11.3 | Frontend Pagination UI | Dashboard Module | Low | Small | 4–8 hours |
| TASK-11.4 | Dashboard Module Tests Consolidation | Dashboard Module | Medium | Small | 2–4 hours |
| TASK-12.1 | Unit Test Suite Consolidation & Coverage Baseline | Testing | High | Medium | 4–8 hours |
| TASK-12.2 | Integration Test Suite Consolidation | Testing | High | Large | 1–2 days |
| TASK-12.3 | API Contract Conformance Tests | Testing | High | Large | 1–2 days |
| TASK-12.4 | AI Pipeline Test Suite (Cross-Cutting) | Testing | High | Large | 1–2 days |
| TASK-12.5 | Payment Test Suite (Cross-Cutting) | Testing | High | Medium | 4–8 hours |
| TASK-12.6 | Security Test Pass | Testing | High | Large | 1–2 days |
| TASK-12.7 | Performance Test Pass | Testing | Medium | Medium | 1–2 days |
| TASK-12.8 | Manual QA Pass & Sign-Off Checklist | Testing | High | Large | 1–2 days |
| TASK-13.1 | Finalize Environment Variables & Confirm Open Items 🔴 | Deployment | High | Medium | 4–8 hours |
| TASK-13.2 | Secrets Configuration on Replit | Deployment | High | Small | 2–4 hours |
| TASK-13.3 | Production Configuration & LLM Resource Validation 🔴 | Deployment | High | Large | 1–2 days |
| TASK-13.4 | Health Check Validation in Deployed Environment | Deployment | High | Small | 2–4 hours |
| TASK-13.5 | Production Logging & Monitoring | Deployment | Medium | Small | 2–4 hours |
| TASK-13.6 | Deployment Validation & Go-Live Checklist | Deployment | High | Medium | 4–8 hours |
| TASK-14.1 | README | Documentation | High | Small | 4–8 hours |
| TASK-14.2 | Environment Setup Guide | Documentation | High | Small | 4–8 hours |
| TASK-14.3 | Developer Guide (Module Overview & Extension Points) | Documentation | High | Medium | 1–2 days |
| TASK-14.4 | API Documentation Consolidation | Documentation | Medium | Small | 4–8 hours |
| TASK-14.5 | Deployment Notes (Including Pending Client Confirmations) | Documentation | High | Small | 2–4 hours |
| TASK-14.6 | Architecture Decision Records (ADRs) | Documentation | Medium | Medium | 1–2 days |

**Total tasks:** 122 across 14 phases (was 113; Phase 4 gained 2 tasks — TASK-4.8, TASK-4.9 — and Phase 5 grew from 3 to 10 tasks, plus TASK-12.6a, to build out the confirmed authentication requirement).
**🔴 Checkpoint tasks (require an explicit human decision before/during implementation):** TASK-8.6, TASK-13.1, TASK-13.3. (Authentication is no longer a checkpoint — the mechanism is confirmed; Phase 5 is a direct build.)

---

## 23. Closing Notes

- This roadmap is derived exclusively from `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, the client discussion transcript, and the confirmed authentication/ownership requirement. No endpoint, table, module boundary, or business rule was introduced beyond what those documents already establish.
- Every remaining Open Item carried forward from those documents (Section 2) is either implemented against its documented default behavior, or scheduled as an explicit checkpoint task — never silently assumed. Authentication (formerly Open Item #1) and file storage (formerly Open Item #3) are now resolved and are no longer checkpoints.
- `CODING_STANDARDS.md` was referenced as an available input but does not exist among the project's finalized documents (see §0). Supply it before Phase 3 for full conformance, or confirm its absence is intentional.
- Recommended immediate next step: complete Phase 1, then build out Phase 5 (Authentication) before assigning any downstream module work, since nearly every subsequent endpoint depends on the `get_current_user` dependency built in TASK-5.3.
