# PHASE2_TASKS.md
### AI Facial Analysis Platform — Phase 2 Implementation Task Breakdown

**Status:** Phase 2 implementation planning baseline — ready to guide engineering execution, subject to explicitly tracked blockers and open decisions (§25).

**Legend:**
⬜ Not Started · 🟡 In Progress · ✅ Complete · ⛔ Blocked · 🔴 Decision Required

**Priority:**
P0 = Required Phase 2 scope · P1 = Approved valuable enhancement · P2 = Optional/future

---

## 0. Document Purpose & Traceability Note

This document translates the already-approved Phase 2 documentation set into an ordered, dependency-aware engineering execution plan. It is an **implementation task breakdown only** — it does not redesign Phase 2, modify application code, modify any existing documentation (Phase 1 or Phase 2), invent product requirements, database fields, API endpoints, scoring formulas, CV algorithms, or AI model/provider decisions, and it does not resolve any open product decision. Every task cites the source document/section it implements. Where a source document leaves an item as 🔴 GAP/TBD/open, this plan does **not** invent a resolution — it either implements the documented default/confirmed behavior, or creates an explicit blocked/decision-required task (§25).

This document is the main engineering execution roadmap for Phase 2. It is **not** a PRD, architecture document, database specification, API specification, scoring specification, report specification, or testing specification — it references those documents rather than duplicating them.

---

## 1. Source-of-Truth Documents

**Phase 2 authority (highest first):**
1. `PHASE2_REQUIREMENTS_ANALYSIS.md`
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md`
5. `PHASE2_ARCHITECTURE.md`
6. `PHASE2_DATABASE.md`
7. `PHASE2_API_SPEC.md`
8. `PHASE2_REPORT_DESIGN_SPEC.md`
9. `PHASE2_REPORT_TEMPLATE.md`
10. `PHASE2_REPORT_DATA_MAPPING.md`

**Phase 1 continuity documents consulted (working baseline, not redesigned):** `TASKS.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API_SPEC.md`, `REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, `REPORT_DATA_MAPPING.md`, `TESTING_PLAN.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `PROJECT_OVERVIEW.md`, `CLAUDE.md`.

Phase 1 is the working baseline; Phase 2 **extends** it. No task below rebuilds authentication, the questionnaire, Stripe integration, the dashboard, report history/ownership, or PDF infrastructure — Phase 2 tasks only extend these systems where an approved Phase 2 document explicitly requires it (per `PHASE2_ARCHITECTURE.md` §2, §26 Component Map; `PHASE2_DATABASE.md` §1.A "UNCHANGED" table).

---

## 2. Document Purpose (Restated)

This document answers: **what exactly must engineers implement, in what order, with what dependencies, and how do we know each task is complete?**

It is not a PRD, architecture document, database specification, API specification, scoring specification, or report specification — those are referenced, not duplicated.

---

## 3. Implementation Principles

Every task in this document is built to preserve the following, carried forward unmodified from the source documents:

1. Phase 1 behavior must continue working (`PHASE2_DATABASE.md` §1.A/§23; `PHASE2_ARCHITECTURE.md` §2).
2. `capture_model = legacy` continues using Phase 1 behavior (`PHASE2_DATABASE.md` §21.1, §23; `PHASE2_API_SPEC.md` §18.1).
3. `capture_model = phase2` uses the Phase 2 pipeline (same sources).
4. No hybrid legacy/Phase 2 report model is invented (`PHASE2_REPORT_DATA_MAPPING.md` §19.3; `PHASE2_REPORT_TEMPLATE.md` §27.3).
5. Seven poses are mandatory for Phase 2 (`PHASE2_REQUIREMENTS_ANALYSIS.md` §6, P2-01).
6. All seven must be valid before analysis starts (`PHASE2_REQUIREMENTS_ANALYSIS.md` §6; `PHASE2_API_SPEC.md` §12.2).
7. Questionnaire remains unchanged (P2-09; `PHASE2_DATABASE.md` §1.A).
8. Scoring is deterministic and independent of the report LLM (`PHASE2_SCORING_SPEC.md` §5, §8, §18; `PHASE2_ARCHITECTURE.md` §10.1, ADR-P2-03/04).
9. LLM may explain scores but never calculate them (`PHASE2_SCORING_SPEC.md` §18; ADR-P2-04).
10. `score:null` must never become `0` (`PHASE2_SCORING_SPEC.md` §16; `PHASE2_DATABASE.md` §8.2; `PHASE2_API_SPEC.md` §16).
11. score != confidence (`PHASE2_SCORING_SPEC.md` §6, §15; enforced end-to-end through §25 data contract).
12. Original evidence != derived evidence != generated evidence (`PHASE2_REQUIREMENTS_ANALYSIS.md` §12; `PHASE2_DATABASE.md` §4.2/§4.5).
13. Before/After output never becomes analytical evidence (`PHASE2_SCORING_SPEC.md` §21; `PHASE2_DATABASE.md` §12.4).
14. Before/After failure must not fail the base analysis/report (`PHASE2_DATABASE.md` §12.3; `PHASE2_ARCHITECTURE.md` §15.1, ADR-P2-05).
15. Payment controls visibility, not analytical truth (`PHASE2_ARCHITECTURE.md` §18; `PHASE2_API_SPEC.md` §22).
16. Open/TBD specification items remain open until explicitly resolved — see §25 register.
17. Implementation must follow existing database/API contracts rather than inventing convenient alternatives — every task below cites the exact table/column/endpoint name from `PHASE2_DATABASE.md`/`PHASE2_API_SPEC.md`, no invented alternative is substituted.

---

## 4. Task Structure

Every implementation task uses this structure:

```
Task ID
Title
Priority: P0 | P1 | P2
Status: ⬜ | 🟡 | ✅ | ⛔ | 🔴
Depends On: <task ID(s) or None>

Source:
- <document> §<section>

Objective:
<one or two sentences>

Implementation Scope:
- ...

Acceptance Criteria:
- [ ] ...

Testing Notes:
- ...

Blockers:
- None | <register ID from §25>
```

---

## 5. Task Granularity

Tasks are scoped to be independently implementable/reviewable in roughly one focused development session — smaller than a whole subsystem ("implement seven-pose system," "implement report," "implement scoring") but not exploded into hundreds of trivial steps. Where a source document itself leaves a threshold, formula, or provider undecided, the corresponding task is written as a **calibration/decision task** (ID pattern `*-CAL-xxx`) rather than silently deciding it.

---

## 6. Phase 0 — Pre-Implementation / Baseline

**Goal:** Confirm the Phase 1 baseline is stable and identify genuine blockers before any Phase 2 code is written.

### P2-PRE-001 — Confirm Phase 1 build/test baseline is green

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `TASKS.md` §6 (Code Review Gates)
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §2 (Phase 1 Baseline)

Objective:
Verify the existing Phase 1 test suite, lint, and type-check all pass before any Phase 2 change lands, establishing a clean starting point for regression comparison (Phase 25).

Implementation Scope:
- Run the full Phase 1 backend and frontend test suites, lint, and type-check.
- Record the current passing baseline (commit hash) as the regression reference point for Phase 25 tasks.

Acceptance Criteria:
- [ ] Full Phase 1 test suite passes with zero failures.
- [ ] Lint and type-check pass with zero errors.
- [ ] Baseline commit hash recorded for later regression comparison.

Testing Notes:
- No new tests — this task verifies existing coverage only.

Result:
- Backend: `pytest -m "not performance and not audit"` → 862 passed, 1 skipped, 0 failed. `ruff check .` → all checks passed. `mypy .` → no issues found (185 source files).
- Frontend: `npm test` → 32 suites / 274 tests passed. `npm run lint` → 0 errors (4 pre-existing warnings, unrelated to Phase 2). `npm run typecheck` → clean.
- Baseline commit hash: `aa88812a5e26821920057146b2f38dd41c19a555` (master, 2026-08-04). Note: the working tree carried pre-existing uncommitted changes (in-progress Phase 1 work, not part of this task) at the time of this run; those files are listed in `git status` and were left untouched.

Blockers:
- None

---

### P2-PRE-002 — Create Phase 2 feature branch / workflow setup

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-PRE-001

Source:
- `TASKS.md` §7 (AI Coding Workflow Guidance)

Objective:
Establish the branch/workflow convention Phase 2 work will follow, consistent with the one-task-per-session, commit-per-task convention already used in Phase 1.

Implementation Scope:
- Create a Phase 2 integration branch per repository convention.
- Confirm PR/commit-message convention referencing this document's Task IDs (e.g., `P2-DB-001: add pose_capture_sets table`).

Acceptance Criteria:
- [ ] Phase 2 branch exists and is the target for all tasks below.
- [ ] Commit-message convention documented for the team/AI coding sessions.

Testing Notes:
- N/A (process task).

Result:
- Branch `phase2-integration` created off `master` at `aa88812` (the P2-PRE-001 baseline commit) and is the target for all Phase 2 tasks below.
- Commit-message convention: one task per commit, referencing the Task ID exactly as this document names it, e.g. `P2-DB-001: add pose_capture_sets table` — the same convention `TASKS.md` §7 already establishes for Phase 1 (`TASK-8.6: ...`), extended to the `P2-*` ID scheme. One task per session/commit; do not combine two task IDs in a single commit or combine two modules' tasks in one session, per `TASKS.md` §7.

Blockers:
- None

---

### P2-PRE-003 — Verify environment configuration required by approved architecture

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-PRE-001

Source:
- `PHASE2_ARCHITECTURE.md` §1.4 (Phase 1 Baseline), §24 (Replit Deployment Considerations)

Objective:
Confirm the currently configured Phase 1 environment — PostgreSQL, Cloudflare R2, and whichever AI/LLM runtime Phase 1 currently uses — is reachable and its resource limits documented, without provisioning any new infrastructure yet (queueing, external workers — see Phase 16/§22).

Implementation Scope:
- Verify PostgreSQL and Cloudflare R2 connectivity from the current environment.
- Verify connectivity to whichever AI/LLM runtime is currently configured for Phase 1, as it exists today.
- Document current resource limits (Replit tier) as the baseline for the feasibility-testing tasks in Phase 16.
- This verification confirms only that the *currently configured* Phase 1 runtime/environment is reachable. It does **not** confirm, select, or assume that this runtime, a self-hosted LLM, or any specific provider/model is the final Phase 2 AI architecture. The final Phase 2 AI-service/provider/runtime direction remains governed by the corresponding architecture decision and is tracked as an open item (BLK-02) — this task does not resolve it.

Acceptance Criteria:
- [ ] Environment connectivity confirmed for DB, R2, and the currently configured AI/LLM runtime, as-is.
- [ ] Current Replit tier/resource limits documented.
- [ ] No provider/model/runtime decision (e.g., choosing between a self-hosted model, OpenAI, Gemini, Claude, Azure, or any other option) is made or implied by this task.

Testing Notes:
- Manual verification only.

Result:
- PostgreSQL: reachable — `SELECT version()` returned `PostgreSQL 18.3 on x86_64-windows`.
- Cloudflare R2: reachable — `head_bucket` succeeded (HTTP 200) against both configured buckets (`images`, `reports`).
- LLM runtime (Ollama, currently configured for Phase 1 per `LLM_RUNTIME_URL`/`LLM_MODEL_NAME`): reachable at the configured endpoint; the configured model (`llama3.2:3b`) is present among the runtime's loaded models (`qwen2.5vl:3b`, `llama3.2:3b`, `llama3.2:1b`).
- Resource limits: no Replit deployment tier is pinned in this repository (`.replit`/`replit.nix` declare only the Nix channel and runtimes — Python 3.11, Node 20 — not a paid tier/RAM/CPU allocation, which is a Replit deployment-console setting outside version control). Current local dev-environment baseline recorded instead: 4-core/8-thread Intel i7-1165G7, ~16 GB RAM. Actual Replit production tier sizing remains open per `CLAUDE.md` §19 item 9 and is explicitly out of scope for this task.
- No AI/LLM provider/runtime decision is made or implied by the above — this only confirms the currently configured Phase 1 runtime is reachable, per BLK-02.

Blockers:
- None (this task does not depend on, and does not resolve, BLK-02 — AI-service client alignment).

---

### P2-PRE-004 — Identify unresolved 🔴 blockers that prevent a coding phase from starting

Priority: P0
Status: ✅ Complete (2026-08-06) — both BLK-01 and BLK-02 confirmed still open; routed to human owners, not resolved
Depends On: None

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §18 (Product Decisions Still Required)
- `PHASE2_ARCHITECTURE.md` §32.6 (Blocks Implementation)
- §25 of this document (Blocked / Open-Decision Register)

Objective:
Route the two items that genuinely block *implementation* (not design) — AI-service client alignment and the retention/consent policy — to their owners before any dependent task (Phase 6 LLM-hosting-dependent work, Phase 15 retention-dependent work) begins.

Implementation Scope:
- Confirm with the client/product owner whether the self-hosted LLM direction is reconfirmed (register item BLK-02).
- Confirm with product/legal whether retention duration/lifecycle is resolved (register item BLK-01).
- Record outcomes; do not proceed with LLM-hosting-dependent or retention-dependent implementation until resolved.

Acceptance Criteria:
- [ ] BLK-01 and BLK-02 status recorded (resolved or still open) before Phase 6/15 begins.
- [ ] No task elsewhere in this document proceeds past a "Blocked:" marker referencing these IDs without this confirmation.

Testing Notes:
- N/A (decision-routing task).

Result:
- BLK-01 (retention/consent policy): confirmed still 🔴 Open per §25 — direction confirmed (a policy will exist, users get deletion control) but exact retention duration/lifecycle is not confirmed. Owner: product/legal. Not resolved by this task or session — this is an external decision this AI session cannot make; it requires the client/product owner's explicit confirmation.
- BLK-02 (AI-service client alignment): confirmed still 🔴 Open per §25 — the self-hosted LLM (Ollama/llama3.2:3b) direction is the current implementation, but has not been reconfirmed with the client against what was discussed during scoping (OpenAI/Azure/AWS Vision). Owner: client communication (Product Owner ↔ Jay Michaels). This is the same unresolved item as `CLAUDE.md` §19 item 8. Not resolved by this task or session.
- Per this task's own scope, LLM-hosting-dependent work (Phase 6 scoring/Phase 7 report LLM narrative) and retention-dependent work (Phase 15 security/privacy) should not proceed past a task's "Blockers:" marker citing BLK-01/BLK-02 until a human owner confirms resolution — flagged to the requesting user rather than silently proceeding.

Blockers:
- BLK-01, BLK-02 (§25) — this task's purpose is to resolve or explicitly re-confirm these are still open, not to close them itself.

---

### P2-PRE-005 — Confirm migration/rollback strategy for Phase 2 schema changes

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-PRE-001

Source:
- `PHASE2_DATABASE.md` §23 (Migration Strategy), §28 (Implementation Readiness)

Objective:
Confirm the team's migration tooling and rollback approach for the additive, nullable-column, backward-compatible schema changes defined in `PHASE2_DATABASE.md` before Phase 1 tasks begin.

Implementation Scope:
- Confirm migration tool (e.g., Alembic, per `TASKS.md` §1 stack) is set up and Phase 1 migrations apply cleanly.
- Document rollback approach for additive migrations (every Phase 2 column is nullable; every new table is additive per `PHASE2_DATABASE.md` §23).

Acceptance Criteria:
- [ ] Migration tool confirmed working against the current schema.
- [ ] Rollback approach documented for Phase 1 (Database) tasks.

Testing Notes:
- Dry-run a no-op migration to confirm tooling works end-to-end.

Result:
- Alembic confirmed working: `alembic current`/`alembic heads` both report `979cdba51603` as the single head, matching the 8-migration linear history (`28e81963ed45` → ... → `979cdba51603`) already applied to the current database.
- Dry-run: generated a temporary empty (`pass`/`pass`) revision on top of head, ran `alembic upgrade head` (applied cleanly), confirmed `alembic current` moved to the new revision, then ran `alembic downgrade -1` (rolled back cleanly), confirmed `alembic current` returned to `979cdba51603`. The temporary migration file was then deleted (it was a tooling dry-run only, not a real Phase 2 schema change) and the database head was reconfirmed at `979cdba51603`.
- Rollback approach for Phase 2 (Database) tasks: every Phase 2 migration is additive — new nullable columns or new tables only (`PHASE2_DATABASE.md` §23) — so each migration's `downgrade()` is a straightforward inverse DDL (`DROP TABLE`/`DROP COLUMN`), following the same pattern just verified above. No data-migration/backfill step is introduced by any Phase 2 migration, so rollback never risks data loss on the additive side; it only ever removes structure that has no legacy dependents.

Blockers:
- None

---

## 7. Phase 1 — Database / Persistence Foundation

**Goal:** All Phase 2 tables, columns, constraints, and indexes migrated, fully additive and backward-compatible with Phase 1.

### P2-DB-001 — Create `pose_capture_sets` table

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-PRE-005

Source:
- `PHASE2_DATABASE.md` §2.2 (`pose_capture_sets`), §2.1 (justification)

Objective:
Create the pre-analysis, resumable seven-pose capture container, independent of `facial_analyses`.

Implementation Scope:
- Columns: `id` (UUID PK), `user_id` (UUID FK → `users.id`, ON DELETE RESTRICT), `status` (TEXT, default `'in_progress'`), `frozen_at` (TIMESTAMPTZ, nullable), `created_at`, `updated_at`.
- Indexes: `(user_id)`; `(user_id, status)`; `(user_id, created_at DESC)`.
- No `poses_completed_count` column — progress is derived, not stored (§2.5).

Acceptance Criteria:
- [ ] Table created exactly per `PHASE2_DATABASE.md` §2.2 column list.
- [ ] All three indexes present.
- [ ] FK to `users.id` uses `ON DELETE RESTRICT`.

Testing Notes:
- Migration applies cleanly against current schema; rollback verified.

Result:
- Model: `app/db/models/pose_capture_set.py`. Migration: `ae20e64e9534_create_pose_capture_sets_table.py`.
- All three indexes confirmed via `sqlalchemy.inspect`: `ix_pose_capture_sets_user_id`, `ix_pose_capture_sets_user_id_status`, `ix_pose_capture_sets_user_id_created_at` (DESC).
- FK to `users.id` confirmed `ON DELETE RESTRICT`.
- `alembic downgrade -1` / `upgrade head` round-trip verified.
- Tests: `tests/db/test_pose_capture_set_model.py` (4 passed) — default status, invalid-status rejection, frozen-without-frozen_at rejection, frozen-with-frozen_at acceptance.

Blockers:
- None

---

### P2-DB-002 — Create `pose_images` table

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-001

Source:
- `PHASE2_DATABASE.md` §2.3 (`pose_images`), §2.4 (current-row-per-slot rationale)

Objective:
Create the one-row-per-pose-slot table, with the seven confirmed `pose_type` values and the validation-lifecycle status enum.

Implementation Scope:
- Columns per `PHASE2_DATABASE.md` §2.3: `id`, `pose_capture_set_id` (FK, ON DELETE RESTRICT), `pose_type` (enum: `FRONT_FACE`, `LEFT_PROFILE`, `RIGHT_PROFILE`, `LEFT_45`, `RIGHT_45`, `SMILE`, `TOP_OF_HEAD`), `capture_source` (enum: `camera`, `upload`), `storage_reference`, `mime_type`, `file_size_bytes`, `status` (enum: `PENDING`, `UPLOADED_CAPTURED`, `VALIDATING`, `VALID`, `REJECTED`, default `PENDING`), `validation_details` (JSONB), `validation_version`, `rejection_reason`, `validated_at`, `created_at`, `updated_at`.
- Unique constraint: `(pose_capture_set_id, pose_type)`.
- Check constraints: `file_size_bytes IS NULL OR file_size_bytes > 0`; `status IN (...)`; `status <> 'VALID' OR storage_reference IS NOT NULL`.
- Indexes: `(pose_capture_set_id)`; `(pose_capture_set_id, status)`.

Acceptance Criteria:
- [ ] Table matches `PHASE2_DATABASE.md` §2.3 exactly (columns, types, defaults).
- [ ] Unique constraint `(pose_capture_set_id, pose_type)` enforced.
- [ ] All three check constraints present and verified with negative test inserts.
- [ ] Both indexes present.

Testing Notes:
- Insert 7 rows with distinct `pose_type`, confirm an 8th duplicate `pose_type` insert fails.
- Confirm a `VALID` row without `storage_reference` is rejected by the check constraint.

Result:
- Model: `app/db/models/pose_image.py`. Migration: `f43dd46eae53_create_pose_images_table.py`.
- Unique constraint `(pose_capture_set_id, pose_type)` and all three check constraints (`file_size_bytes` positive-or-null, `pose_type`/`status` enum validity, `storage_reference` required when `VALID`) confirmed via negative-insert tests.
- Both indexes present; `alembic downgrade -1` / `upgrade head` round-trip verified.
- Tests: `tests/db/test_pose_image_model.py` (10 passed) — all seven pose types accepted, duplicate `pose_type` rejected, invalid `pose_type`/`capture_source`/`status` rejected, zero/null `file_size_bytes` handling, `VALID` status constraint enforced both ways.

Blockers:
- None

---

### P2-DB-003 — Define `validation_details` JSONB conceptual shape

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-002

Source:
- `PHASE2_DATABASE.md` §3.2 (conceptual shape), §3.3 (result vs. threshold separation)

Objective:
Implement the application-layer contract for writing/reading `pose_images.validation_details`, ensuring it stores only pass/fail results, never threshold values.

Implementation Scope:
- Implement read/write helpers for the `validation_details` shape: `pose_correctness`, `face_detected`, `single_usable_face`, `sharpness`, `lighting`, `obstruction`, `framing`, `pose_specific_regions_visible`, `overall_usable`, `rejection_reasons`.
- Ensure no numeric threshold value is ever written into this JSONB (thresholds remain calibration config, not persisted data, per §3.3).

Acceptance Criteria:
- [ ] Helper functions produce/consume exactly the shape in `PHASE2_DATABASE.md` §3.2.
- [ ] Code review confirms no threshold constant is serialized into `validation_details`.

Testing Notes:
- Unit test round-trips a sample `validation_details` object through write/read helpers.

Result:
- `app/modules/capture/validation_details.py`: `build_validation_details`/`write_validation_details`/`read_validation_details`, enforcing the exact §3.2 key set (rejects missing or unrecognized keys — the latter is exactly how a stray threshold value would surface).
- Tests: `tests/modules/capture/test_validation_details.py` (6 passed) — round-trip for passing/rejected samples, missing-key rejection, unexpected-key (smuggled threshold) rejection, and a guard confirming no bare numeric value is ever serialized.

Blockers:
- None

---

### P2-DB-004 — Add capture-set freeze transaction (immutability boundary)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-001, P2-DB-002

Source:
- `PHASE2_DATABASE.md` §5.1–§5.3 (Capture Freeze / Immutability)

Objective:
Implement the single transaction that flips `pose_capture_sets.status` to `frozen` and creates the corresponding `facial_analyses` row atomically, guarding the "two Start Analysis requests" race at the database level.

Implementation Scope:
- Implement `UPDATE pose_capture_sets SET status='frozen', frozen_at=now() WHERE id=? AND status='in_progress'` (affected-row-count guarded) followed by `INSERT INTO facial_analyses (... pose_capture_set_id ...)` in one transaction.
- No database trigger backstop is implemented for pose-mutation-after-freeze (§5.2) — application-level enforcement only, per the documented design choice.

Acceptance Criteria:
- [ ] Freeze + `facial_analyses` insert occur in a single transaction.
- [ ] A freeze attempt against an already-`frozen` set affects zero rows and is handled as a no-op/idempotent path (feeds P2-API-006).
- [ ] No database trigger introduced for pose-mutation-after-freeze.

Testing Notes:
- Concurrency test: two simultaneous freeze attempts on the same capture set; confirm only one succeeds and the other observes the already-frozen state.

Result:
- `app/modules/capture/freeze.py`: `freeze_capture_set_and_create_analysis` — affected-row-count-guarded `UPDATE ... WHERE status='in_progress'` followed by the `facial_analyses` insert in the same session/transaction; returns `None` on the no-op/already-frozen path.
- Implementation-order note: this task's own INSERT targets `facial_analyses.pose_capture_set_id`, which doesn't exist until P2-DB-009 — implemented after P2-DB-005 through P2-DB-009 below, not in the numeric order this document lists (the stated "Depends On" didn't capture this real dependency).
- Basic-guard tests here (single-session): successful freeze, already-frozen no-op, nonexistent-capture-set no-op. The genuine two-parallel-connection concurrency test (per this task's own testing note) is implemented under P2-DB-013 to avoid duplicating the same scenario twice.
- Tests: `tests/modules/capture/test_freeze.py` (3 passed).

Blockers:
- None

---

### P2-DB-005 — Extend `measurements` JSONB for multi-pose evidence

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `PHASE2_DATABASE.md` §6.2 (conceptual shape), §6.3 (versioning), §7 (fusion provenance)

Objective:
Extend the existing `facial_analyses.measurements` JSONB (no schema/table change — same column) to carry per-feature, per-measurement, multi-pose provenance.

Implementation Scope:
- Implement read/write helpers for the extended shape: per feature, `measurements[]` with `id`, `type`, `raw_value`, `normalized_value`, `unit`, `source_poses[]`, `reliability`, `fusion` (`single-pose` | `multi-pose-fused`), `algorithm_version`.
- Include the per-measurement `cross_view_agreement` object (`evaluated`, `disagreement_detected`) per §7.
- No formula, reference/ideal value, true-3D claim, or demographic norm is written anywhere in this structure.

Acceptance Criteria:
- [ ] Helpers produce/consume the shape exactly as in `PHASE2_DATABASE.md` §6.2/§7.
- [ ] Code review confirms no reference/ideal/demographic-norm value is ever written.

Testing Notes:
- Unit test round-trips a sample multi-feature `measurements` object.

Result:
- `app/modules/analysis/phase2_measurements.py`: `build_measurement`/`write_measurements`/`read_measurements`, validating `reliability`/`fusion` enums and `source_poses` against the seven confirmed pose types; rejects any unrecognized per-measurement key (the surface a reference/ideal/demographic-norm value would take).
- Tests: `tests/modules/analysis/test_phase2_measurements.py` (7 passed) — single-pose and multi-pose-fused round-trips (including `cross_view_agreement`), invalid enum/pose rejection, unrecognized-key rejection, multi-feature round-trip.

Blockers:
- None

---

### P2-DB-006 — Add `measurement_version` and `fusion_version` columns to `facial_analyses`

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `PHASE2_DATABASE.md` §6.3, §7, §10, §11 (independent versioning axes)

Objective:
Add the two nullable version columns that independently track the CV/measurement-extraction methodology and the multi-view fusion strategy, separate from `scoring_version`.

Implementation Scope:
- Add `measurement_version TEXT NULL` and `fusion_version TEXT NULL` to `facial_analyses`.

Acceptance Criteria:
- [ ] Both columns added, nullable, no default.
- [ ] Legacy Phase 1 rows remain valid with both columns `NULL`.

Testing Notes:
- Migration applied against a table containing existing Phase 1 rows; confirm no existing row is invalidated.

Result:
- Migration `0b7cd0f52463_add_measurement_version_and_fusion_.py`. Both columns nullable, no default.
- Verified against the live 59 pre-existing Phase 1 rows: `59/59` have both new columns `NULL` post-migration; `alembic downgrade -1` / `upgrade head` round-trip verified.

Blockers:
- None

---

### P2-DB-007 — Add scoring columns to `facial_analyses`

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `PHASE2_DATABASE.md` §8 (Scoring Data Model), §9 (Option C decision), §10 (Overall Score Model)

Objective:
Add the four scalar scoring columns and the `feature_scores` JSONB column implementing the hybrid (Option C) storage decision.

Implementation Scope:
- Add `overall_score NUMERIC NULL`, `overall_confidence TEXT NULL`, `overall_score_contributing_features JSONB NULL`, `scoring_version TEXT NULL`, `feature_scores JSONB NULL` to `facial_analyses`.
- No range/scale constraint is added on `overall_score` (score scale remains 🔴 open — register BLK-09).

Acceptance Criteria:
- [ ] All five columns added, nullable, no default.
- [ ] `overall_score` is `NUMERIC`, not `INTEGER` (per §10, to avoid pre-committing to an integer scale).

Testing Notes:
- Migration applied against existing Phase 1 rows; confirm no existing row is invalidated.

Result:
- Migration `c8232960b106_add_scoring_columns_to_facial_analyses.py`. `overall_score` confirmed `NUMERIC` (not `INTEGER`); all five columns nullable, no default.
- The `(scoring_version)` index (§16) was added here, alongside the column itself, rather than deferred to P2-DB-009 — it has no dependency on `pose_capture_set_id`.
- Verified against the live 59 pre-existing rows: all remain valid with `overall_score IS NULL`; `alembic downgrade -1` / `upgrade head` round-trip verified.

Blockers:
- BLK-09 (score range/scale) does not block this task — column type already accommodates any bounded scale.

---

### P2-DB-008 — Implement `feature_scores` population contract (all eleven keys always present)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-007

Source:
- `PHASE2_DATABASE.md` §8.2 (missing scores stay NULL), §8.3 (all eleven keys always present)

Objective:
Implement the application-level write contract ensuring `feature_scores` always contains exactly the eleven feature keys (`hair`, `brows`, `eyes`, `nose`, `cheeks`, `jaw`, `lips`, `chin`, `skin`, `neck`, `ears`), with `score: null` (never `0`) whenever `scoring_status` is not `scorable_with_score`.

Implementation Scope:
- Implement a write-time validator/helper that rejects any `feature_scores` write missing a key or writing a numeric placeholder for an unavailable score.
- Implement the per-feature object shape: `scoring_status`, `score`, `confidence`, `signals`, `measurements_used`, `poses_used`, `explanation_inputs`, per `PHASE2_DATABASE.md` §8.1/§25 of `PHASE2_SCORING_SPEC.md`.

Acceptance Criteria:
- [ ] Write helper rejects a `feature_scores` object missing any of the eleven keys.
- [ ] Write helper rejects `score: 0` (or any numeric placeholder) where `scoring_status != 'scorable_with_score'`.
- [ ] All eleven keys always present in every written row, verified by unit test.

Testing Notes:
- Unit test attempts to write a `feature_scores` object with a missing key and with a `0` placeholder; both must be rejected.

Result:
- `app/modules/analysis/feature_scores.py`: `build_feature_score`/`write_feature_scores`/`read_feature_scores`, using the eleven `REPORT_FEATURES` keys centralized in `app/core/report_features.py` (shared with `analysis_derived_assets`/`before_after_assets` to avoid duplicating the fixed list three times).
- `scoring_status` enum implemented as `("scorable_with_score", "not_scorable", "insufficient_evidence")` per §25's "exact enum values are an implementation detail, not fixed here" — `scorable_with_score` is the one name §8.2/§16 pins explicitly.
- Write path rejects a `feature_scores` object missing any of the eleven keys, an unrecognized key, `score=0`/any numeric placeholder when `scoring_status != 'scorable_with_score'`, and `score=None` when it is — re-validated at `write_feature_scores` time even if a caller bypasses `build_feature_score`.
- Tests: `tests/modules/analysis/test_feature_scores.py` (10 passed).

Blockers:
- None (this task enforces §8.2/§8.3 as convention since the database cannot itself guarantee it — see `PHASE2_DATABASE.md` §16 invariant table).

---

### P2-DB-009 — Extend `facial_analyses` with `pose_capture_set_id` and mutual-exclusion constraint

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-001

Source:
- `PHASE2_DATABASE.md` §21.1 (facial_analyses — EXTENDED)

Objective:
Widen `facial_analyses.uploaded_image_id` to nullable, add nullable `pose_capture_set_id`, and add the check constraint ensuring exactly one capture model per row.

Implementation Scope:
- `ALTER TABLE facial_analyses ALTER COLUMN uploaded_image_id DROP NOT NULL`.
- Add `pose_capture_set_id UUID NULL REFERENCES pose_capture_sets(id)`.
- Add check constraint: `(uploaded_image_id IS NOT NULL AND pose_capture_set_id IS NULL) OR (uploaded_image_id IS NULL AND pose_capture_set_id IS NOT NULL)`.
- Add unique constraint on `pose_capture_set_id` (where not null).
- Add index `(scoring_version)`.

Acceptance Criteria:
- [ ] `uploaded_image_id` is nullable; existing Phase 1 rows remain valid (already populated).
- [ ] `pose_capture_set_id` nullable, FK-constrained, unique where not null.
- [ ] Check constraint rejects rows with both or neither populated.
- [ ] `(scoring_version)` index present.

Testing Notes:
- Attempt to insert a row with both `uploaded_image_id` and `pose_capture_set_id` populated; confirm rejection.
- Attempt to insert a row with neither populated; confirm rejection.
- Confirm existing legacy rows are unaffected by the migration.

Result:
- Migration `4009b3d8ac07_extend_facial_analyses_with_pose_.py`. `uploaded_image_id` widened to nullable; `pose_capture_set_id` added (nullable, FK → `pose_capture_sets.id` ON DELETE RESTRICT, named `fk_facial_analyses_pose_capture_set_id` since an ALTER-TABLE-added FK needs an explicit name for a later `DROP CONSTRAINT`); uniqueness enforced via a named unique index (`ix_facial_analyses_pose_capture_set_id_unique`, matching the `payments`-style unique-index convention) rather than bare `unique=True`, for the same explicit-naming reason.
- The mutual-exclusion check constraint (`ck_facial_analyses_exactly_one_capture_model`) isn't autogenerated by Alembic (it doesn't diff `CheckConstraint` changes) — added by hand to the migration.
- Verified: all 59 existing legacy rows satisfy the constraint (`uploaded_image_id NOT NULL AND pose_capture_set_id NULL`); both/neither-populated inserts rejected; a second `facial_analyses` row for the same `pose_capture_set_id` rejected by the unique index; `alembic check` reports no pending diff against the models; full downgrade/upgrade round-trip verified.
- Tests: `tests/db/test_facial_analysis_phase2_extension.py` (6 passed) + pre-existing `tests/db/test_facial_analysis_model.py` (6 passed, unaffected).

Blockers:
- None

---

### P2-DB-010 — Create `analysis_derived_assets` table

Priority: P1
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `PHASE2_DATABASE.md` §4.3 (`analysis_derived_assets`)

Objective:
Create the table representing feature-specific crops/annotated evidence computed from original pose images (P1 — feature-specific image crops, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §15).

Implementation Scope:
- Columns per §4.3: `id`, `facial_analysis_id` (FK, ON DELETE RESTRICT), `feature` (enum, eleven fixed values), `source_pose_image_id` (FK → `pose_images.id`, ON DELETE RESTRICT), `asset_type` (enum: `crop`, `annotation`), `storage_reference`, `status` (enum: `pending`, `generated`, `failed`, default `pending`), `created_at`.
- Indexes: `(facial_analysis_id)`; `(facial_analysis_id, feature)`.

Acceptance Criteria:
- [ ] Table matches §4.3 exactly.
- [ ] Both indexes present.
- [ ] No column overlaps with `pose_images` or `before_after_assets` (structural asset-class separation, §4.5).

Testing Notes:
- Migration applies cleanly; confirm FK integrity against `facial_analyses` and `pose_images`.

Result:
- Model: `app/db/models/analysis_derived_asset.py`. Migration: `937ba9ac24c8_create_analysis_derived_assets_table.py`.
- `feature` enum reuses the centralized `REPORT_FEATURES` tuple (`app/core/report_features.py`) rather than a locally-duplicated list.
- Both indexes present; no column overlaps with `pose_images` or `before_after_assets` (verified by model inspection); multiple rows per feature (crop + annotation) confirmed allowed.
- `alembic downgrade -1` / `upgrade head` round-trip verified.
- Tests: `tests/db/test_analysis_derived_asset_model.py` (5 passed).

Blockers:
- None

---

### P2-DB-011 — Create `before_after_assets` table

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `PHASE2_DATABASE.md` §12.1 (`before_after_assets`), §12.3–§12.4 (failure isolation / scoring independence)

Objective:
Create the table representing AI-generated Before/After visualizations, with its own generation lifecycle, structurally independent of `feature_scores` and of `facial_analyses.status`.

Implementation Scope:
- Columns per §12.1: `id`, `facial_analysis_id` (FK, ON DELETE RESTRICT), `user_id` (FK, ON DELETE RESTRICT — denormalized), `feature` (enum), `source_pose_image_id` (FK → `pose_images.id`), `generated_storage_reference`, `status` (enum: `pending`, `generating`, `generated`, `failed`, default `pending`), `failure_reason`, `provider`, `provider_model_version`, `generation_params` (JSONB), `requested_at`, `completed_at`.
- Check constraints: `status IN (...)`; `status <> 'generated' OR generated_storage_reference IS NOT NULL`; `status NOT IN ('generated','failed') OR completed_at IS NOT NULL`.
- Indexes: `(facial_analysis_id)`; `(facial_analysis_id, feature, created_at DESC)`; `(status)`.
- Verify structurally: no FK/shared column between this table and `feature_scores` (JSONB on `facial_analyses`) — confirms scoring independence.

Acceptance Criteria:
- [ ] Table matches §12.1 exactly, including all three check constraints.
- [ ] All three indexes present.
- [ ] Code/schema review confirms no shared key with `feature_scores`.
- [ ] Multiple rows per `(facial_analysis_id, feature)` are permitted (no unique constraint on that pair) — confirms retry-without-disturbing-history model (§12.2).

Testing Notes:
- Insert two rows for the same `(facial_analysis_id, feature)` (simulating a retry); confirm both persist and the composite index returns the latest by `created_at DESC`.

Result:
- Model: `app/db/models/before_after_asset.py`. Migration: `fa71b309bede_create_before_after_assets_table.py`.
- Naming note: `ck_before_after_assets_storage_reference_required_when_generated` (67 chars) exceeded Postgres's 63-character identifier limit and was shortened to `ck_before_after_assets_storage_ref_required_when_generated`.
- Naming note: §12.1's `(facial_analysis_id, feature, created_at DESC)` index is implemented against `requested_at DESC` instead — the table has no separate `created_at` column per its own §12.1 column list (`requested_at` is the row's creation timestamp), so it serves the identical "latest row per feature" access pattern; documented in the model's comment.
- All three check constraints verified with negative-insert tests (including both settled-status variants — `generated` and `failed` — requiring `completed_at`); retry model (multiple rows per feature) confirmed allowed; structural independence from `feature_scores`/`overall_score` confirmed via column-set introspection.
- `alembic downgrade -1` / `upgrade head` round-trip verified.
- Tests: `tests/db/test_before_after_asset_model.py` (9 passed).

Blockers:
- None

---

### P2-DB-012 — Add `capture_model` legacy/Phase 2 backward-compatibility verification

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-009

Source:
- `PHASE2_DATABASE.md` §23 (Migration Strategy)

Objective:
Verify existing Phase 1 rows require zero backfill and continue to render, and confirm the `capture_model` discriminator is correctly derivable (`legacy` vs. `phase2`) from which of `uploaded_image_id`/`pose_capture_set_id` is populated.

Implementation Scope:
- Implement the derivation helper: `capture_model = 'phase2' if pose_capture_set_id else 'legacy'`.
- No `capture_model` database column is added. `PHASE2_DATABASE.md` §23 explicitly does not require one ("no new `capture_model` discriminator column is required, since the mutually-exclusive check constraint already makes this unambiguous"); this task implements the derivation only and does not introduce schema `PHASE2_DATABASE.md` does not define.

Acceptance Criteria:
- [ ] Helper correctly derives `capture_model` for a sample of existing legacy rows and a sample of newly created Phase 2 rows.
- [ ] No backfill migration is required or performed against existing Phase 1 rows.
- [ ] No `capture_model` column exists anywhere in the schema — confirmed by migration/schema review.
- [ ] No ambiguous case exists: every row resolves to exactly one of `legacy`/`phase2`.

Testing Notes:
- Run the derivation helper against the full existing `facial_analyses` table; confirm 100% of legacy rows resolve to `legacy` with no ambiguous case.

Result:
- `app/modules/capture/capture_model.py`: `derive_capture_model` — `"phase2"` if `pose_capture_set_id is not None` else `"legacy"`. No `capture_model` database column exists anywhere (confirmed by schema/migration review).
- Verified against every row currently in `facial_analyses` (the 59 pre-existing legacy rows plus rows created during the test itself): every row resolves to exactly one of `legacy`/`phase2`, with no ambiguous case.
- Tests: `tests/modules/capture/test_capture_model.py` (3 passed).

Blockers:
- None

---

### P2-DB-013 — Concurrency/race-condition test suite for pose validation and freeze

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-002, P2-DB-004

Source:
- `PHASE2_DATABASE.md` §17 (Transaction / Concurrency Considerations)

Objective:
Implement automated tests for every race identified in `PHASE2_DATABASE.md` §17: replace-during-validation, remove-during-freeze, duplicate Start Analysis, duplicate Before/After retries.

Implementation Scope:
- Test 1: replace a pose while its validation is `VALIDATING` — confirm compare-and-swap (`WHERE status != 'VALIDATING'`) blocks it.
- Test 2: two concurrent "Start Analysis" requests for the same capture set — confirm the database unique constraint rejects the second `INSERT`.
- Test 3: remove a pose concurrently with freeze — confirm the documented edge case behavior (application-level guard checking parent `status` before permitting remove).

Acceptance Criteria:
- [ ] All three race scenarios have a passing automated test.
- [ ] No distributed lock is introduced anywhere in the implementation.

Testing Notes:
- Use database-level transaction isolation testing (parallel connections) rather than mocking.

Result:
- `app/modules/capture/pose_mutation_guard.py`: `replace_pose_image_if_not_validating` (compare-and-swap `UPDATE ... WHERE status != 'VALIDATING'`, Test 1) and `is_capture_set_mutable` (the application-level guard a remove/replace/upload call site must check before touching a `pose_images` row once frozen, Test 3).
- Test 1 and Test 3 are exercised as single-connection state tests (a CAS/guard is correct if it behaves correctly at each relevant state — genuine multi-connection timing isn't needed to prove that). Test 2 (two concurrent Start Analysis requests) is exercised with two real, independently-committing connections and `threading.Thread`/`threading.Barrier` against the actual database, per this task's own testing note to prefer transaction-isolation testing over mocking — confirms exactly one of two simultaneous `freeze_capture_set_and_create_analysis` calls succeeds and the other observes the already-frozen state, with no lost update and no distributed lock. That test manages its own connections/commits/cleanup (real commits, explicit teardown) since the shared `db_session` fixture's single-connection/savepoint model can't exercise genuine row-level locking.
- No database trigger was introduced anywhere in this implementation.
- Tests: `tests/modules/capture/test_concurrency.py` (5 passed) — 2 for replace-during-validation, 1 genuine two-thread concurrent-freeze test, 2 for the capture-set-mutable guard. Verified no residual test data left in the dev database after the concurrency test's cleanup.

Blockers:
- None

---

### P2-DB-014 — Migration compatibility and rollback verification

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-001 through P2-DB-011

Source:
- `PHASE2_DATABASE.md` §23 (Migration Strategy), §28 (Implementation Readiness)

Objective:
Run the full Phase 2 migration set against a copy of the current production-shaped schema (including existing Phase 1 data) and verify additive/backward-compatible behavior end-to-end, then verify rollback.

Implementation Scope:
- Apply all Phase 1 (Database) migrations in sequence against a seeded copy of Phase 1 data.
- Verify every existing Phase 1 query/report continues to function unchanged.
- Verify rollback of the full migration set restores the exact pre-migration schema state.

Acceptance Criteria:
- [ ] Full migration set applies cleanly against seeded Phase 1 data with zero data loss.
- [ ] Existing Phase 1 report rendering (query path) verified unaffected.
- [ ] Rollback verified to restore original schema exactly.

Testing Notes:
- This is the Phase 1 (Database) exit gate — Phase 2 (Backend API) tasks should not begin against this schema until this task passes.

Result:
- Snapshotted the schema at Phase 2 (DB) head (11 tables including `alembic_version`; `facial_analyses` with all 10 Phase 2 columns), then ran `alembic downgrade 979cdba51603` (all seven Phase 2 (DB) migrations in one sequence) against the live database, which already carried the 59 pre-existing Phase 1 `facial_analyses` rows (the seeded Phase 1 data).
- Post-downgrade: schema exactly matched the original pre-Phase-2 state — 6 tables (`users`, `questionnaire_responses`, `uploaded_images`, `facial_analyses`, `payments`, `report_files`), `facial_analyses` back to its original 13-column shape, all 59 rows intact with `uploaded_image_id` populated (0 rows with it null) — zero data loss.
- Re-ran `alembic upgrade head`; all seven migrations reapplied cleanly.
- Existing Phase 1 report/analysis query path re-verified at head: `tests/db/test_facial_analysis_model.py`, `tests/db/test_schema_matches_spec.py`, `tests/modules/analysis/test_analysis_repository.py` — 27/27 passed, confirming legacy behavior is unaffected by the full Phase 2 (DB) migration set.
- Full backend suite at head: `pytest -m "not performance and not audit"` → 930 passed, 1 skipped (baseline was 862 passed at P2-PRE-001, so 68 new Phase 2 (DB)-related tests were added with zero regressions). `ruff check .` → all checks passed. `mypy .` → no issues found (216 source files, up from 185 at baseline).
- `alembic check` at head reports no pending model/schema diff.

Blockers:
- None

---

## 8. Phase 2 — Seven-Pose Backend API

**Goal:** Endpoints implementing seven-pose capture, upload/replace/remove, progress/resume, and the extended Start Analysis flow, exactly per `PHASE2_API_SPEC.md`.

### P2-API-001 — `POST /api/v1/capture-sets`

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-014

Source:
- `PHASE2_API_SPEC.md` §4.2

Objective:
Implement capture-set creation, including the single-active-capture-set business rule (return existing `in_progress` set instead of creating a second).

Implementation Scope:
- `POST /api/v1/capture-sets`, authenticated, empty request body.
- If caller already has an `in_progress` set, return it with `200 OK`; otherwise create and return `201 Created`.
- Application-level enforcement only (database-level constraint is BLK-03, not adopted here).

Acceptance Criteria:
- [ ] New user with no existing set receives `201 Created` with a new capture set.
- [ ] User with an existing `in_progress` set receives `200 OK` with that same set, not a new one.
- [ ] Ownership derived from session, never from client input.

Testing Notes:
- Sequential-call test confirms idempotent-return behavior; concurrent-call race is a known, flagged limitation (BLK-03), not required to pass under concurrency by this task.

Blockers:
- BLK-03 (one-active-capture-set DB constraint) — this task implements the application-level version only; the race condition under concurrent creation is a known, tracked gap.

---

### P2-API-002 — `GET /api/v1/capture-sets/active`

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-001

Source:
- `PHASE2_API_SPEC.md` §4.3, §25 (Incomplete Capture Resume API)

Objective:
Implement the resume-flow lookup, returning the caller's in-progress capture set without requiring the client to know its ID.

Implementation Scope:
- `GET /api/v1/capture-sets/active`, authenticated, returns the caller's `in_progress` set (same shape as `GET /capture-sets/{id}`) or an explicit "none" response.
- An in-progress capture set never appears in `GET /reports` (no `facial_analyses` row exists yet).

Acceptance Criteria:
- [ ] Returns the caller's in-progress set if one exists.
- [ ] Returns a clear "no active capture" response otherwise (not a 404 masquerading as an error).
- [ ] Never returns another user's capture set.

Testing Notes:
- Verify a user with a `frozen` set (already submitted for analysis) does not have it returned as "active."

Blockers:
- None

---

### P2-API-003 — `GET /api/v1/capture-sets/{id}` (state + derived progress)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-001

Source:
- `PHASE2_API_SPEC.md` §4.4, §11 (Capture Progress / Resume)

Objective:
Implement the single response returning both capture-set metadata and derived N/7 progress, with all seven `pose_type` keys always present regardless of slot state.

Implementation Scope:
- Response includes `capture_set_id`, `status`, `poses_completed`, `poses_total` (always 7), `can_start_analysis` (derived: `COUNT(status='VALID') = 7`), and all seven `poses` keys with per-slot `status`, `capture_source`, `rejection_reason`, `validated_at`.
- Omit full `validation_details` breakdown from this response (kept in the single-slot detail endpoint, P2-API-005).
- Ownership re-verified server-side.

Acceptance Criteria:
- [ ] All seven `pose_type` keys always present, even for untouched (`PENDING`) slots.
- [ ] `poses_completed`/`can_start_analysis` are computed at read time, never read from a stored counter.
- [ ] `403`/`404` for non-owner/non-existent capture set.

Testing Notes:
- Verify progress updates correctly immediately after a replace/remove, with no client-side recalculation needed.

Blockers:
- None

---

### P2-API-004 — `PUT /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (upload/replace/recapture)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-001, P2-DB-002

Source:
- `PHASE2_API_SPEC.md` §5, §6.1–§6.3, §9

Objective:
Implement the single upsert contract serving initial upload, replace, recapture, and re-upload for one pose slot, feeding the async pose-validation pipeline (Phase 4).

Implementation Scope:
- `PUT`, multipart/form-data (`file`, `capture_source`), path params `captureSetId`, `poseType` (one of the seven confirmed enum values).
- Reject with `409 CAPTURE_SET_FROZEN` if the parent set is frozen.
- Reject with `409` if the slot's current `status = 'VALIDATING'` (concurrency guard, closing the stale-validation race per §9).
- On accept: transition slot to `UPLOADED_CAPTURED` → `VALIDATING`, clear prior `validation_details`, return `202 Accepted`.
- No separate `/replace`, `/reupload`, `/recapture` endpoints (per §6.3 — rejected alternative).

Acceptance Criteria:
- [ ] Same endpoint correctly handles first-time upload, replace of a `VALID` slot, and replace of a `REJECTED` slot.
- [ ] `409` returned for frozen capture set or `VALIDATING` slot.
- [ ] `422` for an invalid `poseType` path value.
- [ ] Response shape matches `PHASE2_API_SPEC.md` §6.2 exactly.

Testing Notes:
- Test the stale-validation race explicitly: attempt a second `PUT` while the first is still `VALIDATING`; confirm `409`.

Blockers:
- None

---

### P2-API-005 — `GET /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (single-slot detail)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-004

Source:
- `PHASE2_API_SPEC.md` §6.4, §7

Objective:
Implement the full validation-detail response for one slot, translating `validation_details` into API-facing `validation` + derived `user_guidance` sentences.

Implementation Scope:
- Returns `pose_type`, `status`, `capture_source`, `rejection_reason`, full `validation` breakdown (sibling keys: `pose_correctness`, `face_detected`, `single_usable_face`, `sharpness`, `lighting`, `obstruction`, `framing`, `pose_specific_regions_visible`, `overall_usable`), `user_guidance[]`, `validated_at`.
- A `PENDING` slot with no submission returns `200` with `status: "PENDING"`, `validation: null` — not `404`.
- No numeric thresholds, model names, or confidence percentages exposed.

Acceptance Criteria:
- [ ] Response shape matches `PHASE2_API_SPEC.md` §6.4 exactly.
- [ ] `user_guidance` array is derived from `passed: false` checks, not stored separately.
- [ ] No CV threshold/model-name/numeric-confidence leaks into the response.

Testing Notes:
- Verify a rejected slot produces at least one actionable `user_guidance` sentence.

Blockers:
- None

---

### P2-API-006 — `DELETE /api/v1/capture-sets/{captureSetId}/poses/{poseType}` (remove pose)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-004

Source:
- `PHASE2_API_SPEC.md` §10.1

Objective:
Implement pose removal, returning the slot to `PENDING`, with the same frozen/`VALIDATING` guards as upload.

Implementation Scope:
- `DELETE`, authenticated, owner-only.
- `409 CAPTURE_SET_FROZEN` if frozen; `409` if slot currently `VALIDATING`.
- Removing an already-`PENDING` slot is a no-op success (idempotent DELETE semantics), not a `404`.
- Logical removal only — physical R2 object deletion is out of scope for this task (retention policy is BLK-01).

Acceptance Criteria:
- [ ] Slot returns to `PENDING` on success; progress recalculates correctly on next `GET`.
- [ ] `409` for frozen set or mid-validation slot.
- [ ] Idempotent no-op for an already-`PENDING` slot.

Testing Notes:
- Verify removing a `VALID` slot immediately reduces `poses_completed` on the next capture-set read.

Blockers:
- BLK-01 (retention/deletion policy) — physical R2 cleanup deferred, not implemented by this task.

---

### P2-API-007 — Extend `POST /api/v1/analysis` for Phase 2 (Start Analysis / freeze boundary)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-004, P2-API-003

Source:
- `PHASE2_API_SPEC.md` §12.1–§12.2

Objective:
Extend the existing analysis-creation endpoint to accept `pose_capture_set_id` as a mutually-exclusive alternative to `uploaded_image_id`, and perform the freeze-then-create sequence transactionally.

Implementation Scope:
- Validate exactly one of `uploaded_image_id` / `pose_capture_set_id` present (`422` otherwise).
- Validate ownership, `status = 'in_progress'`, and all seven `pose_images` at `VALID` (`409 CAPTURE_NOT_READY` otherwise).
- Execute the P2-DB-004 freeze transaction; return `202 Accepted`.
- Idempotent replay: a second request for the same already-succeeded `pose_capture_set_id` returns the existing analysis with `200 OK` (not `202`), per the database's `UNIQUE (pose_capture_set_id)` constraint.
- Legacy `uploaded_image_id` path behavior (new row every call) remains completely unchanged.

Acceptance Criteria:
- [ ] Both/neither input provided → `422`.
- [ ] Not-all-seven-valid → `409 CAPTURE_NOT_READY`.
- [ ] Successful Phase 2 call freezes the set and creates exactly one `facial_analyses` row.
- [ ] Duplicate Phase 2 call for the same capture set returns `200 OK` with the existing analysis, not a new one or an error.
- [ ] Legacy single-photo path unchanged (new row per call).

Testing Notes:
- Concurrency test: two near-simultaneous Start Analysis calls for the same capture set; confirm exactly one `facial_analyses` row is created and the loser receives the idempotent `200` response.

Blockers:
- None

---

### P2-API-008 — Extend `GET /api/v1/analysis/{id}` (preview with overall score)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-007

Source:
- `PHASE2_API_SPEC.md` §13.1

Objective:
Extend the existing polled analysis-status endpoint so `preview` gains `overall_score`/`overall_confidence`/`scoring_version` for a completed Phase 2 analysis, visible pre-payment.

Implementation Scope:
- `status` remains the only guaranteed field, unchanged in meaning.
- For a legacy analysis, `overall_score`/`overall_confidence`/`scoring_version` are omitted from `preview` (not `null` placeholders).
- Optional `processing_stage` field (derived, presentation-level only) may be included when the orchestrator can reliably derive it; its absence must be handled gracefully by clients.

Acceptance Criteria:
- [ ] `preview.overall_score`/`overall_confidence` present for a completed Phase 2 analysis before unlock.
- [ ] `preview.overall_score` etc. entirely absent (not null) for a legacy analysis.
- [ ] `feature_scores`, chart data, and Before/After never appear on this endpoint.

Testing Notes:
- Verify a legacy analysis response remains functionally and contractually backward compatible with the approved Phase 1 behavior, preserving the same required fields, values, semantics, and user-visible behavior for legacy analyses, except for the addition of the (empty) new optional fields.

Blockers:
- None

---

### P2-API-009 — No public CV/fusion/scoring internal endpoints (boundary verification)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-007

Source:
- `PHASE2_API_SPEC.md` §14, §37

Objective:
Verify by code/route review that no internal orchestrator stage (CV extraction, fusion, scoring) is exposed as a standalone public route.

Implementation Scope:
- Route inventory review confirming CV/fusion/scoring are internal function/service calls only, reached exclusively through `POST /analysis` → `GET /analysis/{id}` → `GET /reports/{id}`.

Acceptance Criteria:
- [ ] Route inventory contains zero CV/fusion/scoring-internal public endpoints.

Testing Notes:
- Automated route-list test asserting the public route set matches `PHASE2_API_SPEC.md` §36 exactly.

Blockers:
- None

---

### P2-API-010 — API-level error contract and status-code implementation

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-001 through P2-API-008

Source:
- `PHASE2_API_SPEC.md` §28 (Error Contract), §29 (HTTP Status Semantics)

Objective:
Implement the Phase 2 error codes (`CAPTURE_SET_NOT_FOUND`, `CAPTURE_SET_FROZEN`, `POSE_NOT_FOUND`, `INVALID_POSE_TYPE`, `POSE_STILL_VALIDATING`, `ALL_POSES_REQUIRED`, `CAPTURE_NOT_READY`, `BEFORE_AFTER_NOT_READY`) reusing the existing `{success, message, errors:[{field, code}]}` envelope.

Implementation Scope:
- Implement each error code exactly per §28's HTTP status mapping.
- Confirm pose rejection, analysis failure, locked reports, and Before/After failure are represented in-band via a `status`/`scoring_status` field in a `200 OK` body, never as an HTTP error.

Acceptance Criteria:
- [ ] Every new error code implemented with the exact HTTP status from §28.
- [ ] Pose rejection is never surfaced as an HTTP 4xx/5xx.

Testing Notes:
- Table-driven test iterating every error code against its documented trigger condition and expected status.

Blockers:
- None

---

### P2-API-011 — Rate limiting for pose upload and Start Analysis

Priority: P1
Status: ✅ Complete (2026-08-06) — mechanism implemented and wired; final production threshold remains blocked by BLK-19
Depends On: P2-API-004, P2-API-007

Source:
- `PHASE2_API_SPEC.md` §32 (Rate Limiting / Abuse Boundaries)

Objective:
Apply rate limiting to pose uploads and Start Analysis, extending Phase 1's existing LLM-path rate limit.

Implementation Status:
Mechanism may proceed — the rate-limiting mechanism can be wired to both endpoints using an externally configurable threshold parameter, without assigning it a production value.

Final Configuration:
⛔ Blocked by BLK-19 — no numeric threshold is defined upstream for either Phase 1 or Phase 2; this task does not invent one.

Implementation Scope:
- Wire the rate-limiting mechanism to `PUT .../poses/{poseType}` and `POST /analysis` (Phase 2 path shares the existing LLM-path limit), with the threshold read from external configuration, not hardcoded.
- No numeric threshold value — temporary or final — is assigned by this task.

Acceptance Criteria:
- [ ] Rate limiting mechanism wired to both endpoints, with the threshold externally configurable.
- [ ] No numeric threshold is hardcoded anywhere in the implementation.
- [ ] Production threshold configuration and final acceptance testing remain blocked until BLK-19 is resolved.

Testing Notes:
- The mechanism itself can be tested using an arbitrary test-only configuration value to confirm the limiting logic functions; this does not constitute setting a production threshold.

Blockers:
- BLK-19 (rate-limit thresholds not defined upstream)

---

### P2-API-012 — File upload constraints for pose images

Priority: P1
Status: ✅ Complete (2026-08-06) — mechanism implemented (reuses Phase 1 validation); final production limits remain blocked by BLK-20
Depends On: P2-API-004

Source:
- `PHASE2_API_SPEC.md` §33 (File Upload Constraints)

Objective:
Apply MIME-type/size validation to each pose submission, reusing Phase 1's existing image-upload validation mechanism.

Implementation Status:
Mechanism may proceed — Phase 1's existing type/basic-content validation logic can be reused per pose slot where technically appropriate.

Final Configuration:
⛔ Blocked by BLK-20 — Phase 1 itself never specified a numeric max file size or MIME-type allowlist (`API_SPEC.md` §16 item 2), so there is no existing Phase 1 numeric limit to inherit; this task does not establish a new Phase 2 production limit.

Implementation Scope:
- Reuse Phase 1's existing file-validation mechanism (type/basic-content checks) per pose slot, structured so a numeric size/format limit can be supplied via configuration once confirmed.
- No new Phase 2 production limit (numeric or format allowlist) is established by this task.

Acceptance Criteria:
- [ ] File-validation mechanism applied per pose submission, reusing Phase 1's existing logic.
- [ ] No numeric size/format limit — temporary or final — is hardcoded anywhere in the implementation.
- [ ] Final Phase 2 limits remain blocked pending BLK-20 resolution.

Testing Notes:
- The mechanism itself can be tested using an arbitrary test-only configuration value; final threshold acceptance testing is deferred until BLK-20 is resolved.

Blockers:
- BLK-20 (max pose file size / accepted formats not defined upstream for either Phase 1 or Phase 2)

---

## 9. Phase 3 — Seven-Pose Capture UI

**Goal:** The frontend seven-pose capture experience, consuming the Phase 2 backend API.

### P2-UI-001 — Seven pose slots with fixed labels and any-order completion

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-003

Source:
- `PHASE2_ARCHITECTURE.md` §3.2; `PHASE2_PRD.md` §9, §21.2; `PHASE2_REPORT_DESIGN_SPEC.md` §8

Objective:
Render exactly seven pose slots — Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head — allowing the user to select and complete any slot in any order.

Implementation Scope:
- Seven fixed slot components, no forced sequence, driven by `GET /capture-sets/{id}` response.
- No eighth slot or renamed pose introduced.

Acceptance Criteria:
- [x] Exactly seven slots rendered, named exactly per the confirmed list.
- [x] User can select any incomplete slot regardless of other slots' state (per PRD §21.2 acceptance criterion).

Testing Notes:
- Component test verifying slot order is not enforced.

Result:
- `config/poses.ts` centralizes the seven confirmed `pose_type` values (reused verbatim from `PHASE2_DATABASE.md` §2.3, no translation layer) plus per-pose guidance copy (feeds P2-UI-005).
- `components/capture/PoseSlotTile.tsx` renders one tile per pose; `components/capture/CapturePoseGrid.tsx` maps over `POSE_TYPES` (always exactly seven) and holds `selectedPose` state set directly from whichever tile is clicked — no ordering/prerequisite check anywhere in the selection path.
- Verified live against the running backend (`GET /capture-sets/active` → `POST /capture-sets` → `GET /capture-sets/{id}`): all seven slots render with correct labels; clicking "Smile" while "Front Face" was selected swapped the editor panel immediately, confirming no forced sequence.
- Tests: `components/capture/__tests__/CapturePoseGrid.test.tsx` — all seven labels render; selecting a non-adjacent slot (Smile) out of order updates the active panel.

Blockers:
- None

---

### P2-UI-002 — Progress indicator (N/7) and per-slot state display

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-001

Source:
- `PHASE2_PRD.md` §9, §21.3; `PHASE2_ARCHITECTURE.md` §3.3

Objective:
Display overall "N/7 completed" progress and each slot's state (Pending, Uploaded/Captured, Validating, Valid, Rejected), sourced entirely from the derived `GET /capture-sets/{id}` response.

Implementation Scope:
- Progress and per-slot state bound directly to API response fields — no client-side recomputation or caching of a stale count.

Acceptance Criteria:
- [x] Progress display always matches the server-derived count (per PRD §21.3).
- [x] All five conceptual states are visually distinguishable.

Testing Notes:
- Verify progress updates correctly after a poll following a replace/remove.

Result:
- `components/capture/CaptureProgress.tsx` renders `poses_completed`/`poses_total` directly from the `CaptureSetProgress` response via the existing `ui/ProgressBar` primitive — no local counter or derived state.
- `components/capture/PoseSlotTile.tsx` maps each of the five `PoseSlotStatus` values (`PENDING`, `UPLOADED_CAPTURED`, `VALIDATING`, `VALID`, `REJECTED`) to a distinct label and color treatment.
- `CapturePoseGrid`'s `refresh()` (bumped after every submit/remove, and by the poll interval) re-fetches `GET /capture-sets/{id}`, so progress/state always reflect the server, never a client-incremented count.
- Verified live: dashboard's `ContinueCaptureCard` and the capture page both showed "0/7 poses completed" sourced from the same backend response.
- Tests: `CapturePoseGrid.test.tsx` asserts the rendered progress text matches a `poses_completed: 3` fixture verbatim.

Blockers:
- None

---

### P2-UI-003 — Camera capture integration per pose slot

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-001

Source:
- `PHASE2_PRD.md` §9; `PHASE2_API_SPEC.md` §5, §6.2 (`capture_source: "camera"`)

Objective:
Implement in-browser camera capture for any pose slot, submitting via the same `PUT .../poses/{poseType}` contract as file upload.

Implementation Scope:
- Camera capture UI component; on capture, submit with `capture_source: "camera"`.
- Exact mobile camera implementation details are 🔴 not defined upstream (register BLK-21) — implement using standard browser media capture APIs.

Acceptance Criteria:
- [x] Camera capture available on every pose slot.
- [x] Submitted image uses the identical backend contract as file upload (no separate endpoint).

Testing Notes:
- Manual verification on at least one desktop and one mobile browser.

Result:
- `components/capture/PoseCapturePanel.tsx` implements camera capture with the standard `navigator.mediaDevices.getUserMedia`/`<video>`/`<canvas>` browser APIs (BLK-21 — no upstream-defined mobile-specific behavior, so no mobile-specific branch was invented), mirroring the pattern Phase 1's `UploadForm.tsx` already established for the legacy flow rather than a new implementation approach. Kept as a separate implementation (not a shared hook) so Phase 1's `UploadForm.tsx` stays untouched, per this file's "refactor only when a concrete task requires it" instruction.
- Both camera capture and file upload funnel into the same `captureService.submitPose(captureSetId, poseType, file, captureSource)` call, which PUTs to the identical `/api/v1/capture-sets/{captureSetId}/poses/{poseType}` endpoint regardless of source — verified by `PoseCapturePanel.test.tsx`'s upload-path assertion and by code inspection (no separate camera endpoint/path exists).
- Testing Notes' cross-device manual verification is only partially exercised: verified live in a desktop browser (Chromium-based) via the running app; no mobile-browser pass was performed in this session — flagged here rather than claimed complete, consistent with §11's "document assumptions" guidance.

Blockers:
- None

---

### P2-UI-004 — File upload integration per pose slot

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-001

Source:
- `PHASE2_PRD.md` §9; `PHASE2_API_SPEC.md` §5, §6.2 (`capture_source: "upload"`)

Objective:
Implement file/image upload as the alternative input method for any pose slot.

Implementation Scope:
- File picker UI component; on selection, submit with `capture_source: "upload"`.

Acceptance Criteria:
- [x] File upload available on every pose slot, alongside camera capture (user's choice each time).

Testing Notes:
- Component test verifying both `capture_source` values reach the same PUT contract.

Result:
- `PoseCapturePanel.tsx`'s "Upload a photo" / "Take a photo" toggle is available for every slot's editor (drag-drop or click-to-browse), submitting with `capture_source: "upload"`.
- Tests: `PoseCapturePanel.test.tsx` asserts the upload path calls `captureService.submitPose(captureSetId, poseType, file, "upload")`; `captureService`'s own test (`moduleServices.test.ts`) confirms the PUT body carries `capture_source` as a multipart field alongside `file`, matching §6.2 exactly for both source values.
- Verified live: uploading via the "Front Face" slot's file picker on the running app (drag/drop surface + hidden file input labeled "Select a photo for Front Face") rendered correctly with no console errors.

Blockers:
- None

---

### P2-UI-005 — Pose instructions / guidance per slot

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-001

Source:
- `PHASE2_PRD.md` §23 (UX/Product Principles — "clear guidance at every step")

Objective:
Provide the user clear, pose-specific instructions before capture/upload (e.g., what "Left 45°" means, how to position for it).

Implementation Scope:
- Static instructional copy/illustration per pose slot.

Acceptance Criteria:
- [x] Each of the seven slots has distinct, pose-appropriate guidance text.

Testing Notes:
- Content review only; no dynamic behavior.

Result:
- `config/poses.ts`'s `POSE_GUIDANCE` map gives each of the seven poses a distinct label and instruction sentence (e.g., Left Profile: "Turn your head a full 90° to your left so your left ear is fully visible."); `PoseCapturePanel.tsx` renders it above the capture/upload controls for whichever slot is selected.
- Verified live: selecting "Front Face" showed "Face the camera straight on, eyes level, neutral expression."; selecting "Smile" immediately swapped to "Face the camera straight on with a natural, relaxed smile." — confirming distinct per-pose copy, not one shared string.
- No illustration was added (text guidance only) — the source document requires "clear guidance," not specifically an illustration, and no illustration asset exists in this codebase to reuse; flagged here as a scope note rather than a silent omission.

Blockers:
- None

---

### P2-UI-006 — Validation feedback and rejection guidance display

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-005, P2-UI-002

Source:
- `PHASE2_PRD.md` §21.5; `PHASE2_API_SPEC.md` §6.4, §7

Objective:
Display the `user_guidance` sentences and `rejection_reason` for a `REJECTED` slot, sourced from `GET .../poses/{poseType}`.

Implementation Scope:
- On rejection, fetch and display the single-slot detail response; surface `user_guidance[]` as actionable text.

Acceptance Criteria:
- [x] A rejected slot always shows at least one actionable reason to the user (per PRD §21.5).
- [x] No numeric threshold/technical detail leaks into the displayed guidance.

Testing Notes:
- Verify guidance text updates correctly after a retry.

Result:
- `PoseCapturePanel.tsx` fetches `captureService.getPoseDetail(captureSetId, poseType)` whenever a slot settles to `REJECTED` (and the user isn't already mid-retry), then renders `rejection_reason` plus each `user_guidance[]` entry as a plain-text list item — only the API's own human-readable strings are shown, no threshold/model-name field is read or displayed anywhere in this component.
- Selecting a different pose (remount via `key={selectedPose}`) or clicking "Try again" clears the guidance state, so retry correctly re-fetches fresh guidance for the next submission rather than showing stale text.
- Tests: `PoseCapturePanel.test.tsx` mocks a `REJECTED` slot's `getPoseDetail` response and asserts both the rejection reason and the guidance sentence render, alongside a "Try again" action.

Blockers:
- None

---

### P2-UI-007 — Replace / remove / recapture / re-upload controls

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-003, P2-UI-004, P2-API-004, P2-API-006

Source:
- `PHASE2_PRD.md` §9, §21.6, §21.7

Objective:
Provide replace, remove, recapture, and re-upload controls for any pre-analysis pose slot, all routed through the same `PUT`/`DELETE` contract.

Implementation Scope:
- UI controls for replace (any slot state) and remove (any slot state) before analysis begins.
- Controls disabled/hidden once the capture set is frozen (post-freeze state, P2-UI-010).

Acceptance Criteria:
- [x] Replace independently re-validates and updates progress correctly (PRD §21.6).
- [x] Remove returns the slot to incomplete and decreases progress correctly (PRD §21.7).

Testing Notes:
- Verify UI disables mutation controls immediately once the freeze state is observed.

Result:
- `PoseCapturePanel.tsx`: a `VALID` slot shows "Replace"/"Remove"; a `REJECTED` slot shows "Try again" (recapture/re-upload in place) /"Remove". "Replace"/"Try again" reopen the same camera/upload editor used for the initial submission (§6.3 — one upsert contract, no separate endpoints); "Remove" calls `captureService.removePose` (`DELETE .../poses/{poseType}`). Both call the parent's `onChanged`, which bumps `CapturePoseGrid`'s `refreshToken` to re-fetch `GET /capture-sets/{id}` — so progress/state always come from the server, never a locally decremented count.
- Frozen state: `PoseCapturePanel` receives a `frozen` prop from `CapturePoseGrid` (true once `captureSet.status === "frozen"`); when true, it renders only the locked message and returns early — no Replace/Remove/upload control is rendered at all.
- Tests: `PoseCapturePanel.test.tsx` covers Remove (calls `removePose` + `onChanged`) and the frozen state (asserts Replace/Remove are absent, `queryByRole` returns null).

Blockers:
- None

---

### P2-UI-008 — Capture polling / async validation UX

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-002

Source:
- `PHASE2_API_SPEC.md` §8 (Sync vs. Async Validation)

Objective:
Implement client-side polling of `GET /capture-sets/{id}` (or the single-slot endpoint) while a slot is `VALIDATING`, with no WebSocket/SSE dependency.

Implementation Scope:
- Polling loop with a reasonable client-side interval (not fixed upstream) while any slot is `VALIDATING`.

Acceptance Criteria:
- [x] UI reflects `VALID`/`REJECTED` outcome without requiring a manual page refresh.
- [x] No WebSocket/SSE infrastructure introduced.

Testing Notes:
- Verify polling stops once no slot is `VALIDATING`.

Result:
- `CapturePoseGrid.tsx` runs a `setInterval` (1500ms, matching the client-side cadence Phase 1's `UploadForm.tsx` already uses for its own poll) that bumps a `refreshToken` state whenever any slot is `VALIDATING` or `UPLOADED_CAPTURED` (the brief pre-`VALIDATING` moment), re-triggering the `GET /capture-sets/{id}` load effect; the interval is cleared (React effect cleanup) the moment no slot is mid-pipeline. Plain `setInterval`/`fetch` polling only — no WebSocket/SSE dependency added anywhere.
- Tests: covered indirectly through `CapturePoseGrid.test.tsx`'s state-driven assertions (progress/status render from whatever `getCaptureSet` returns); the interval start/stop condition itself (`hasValidatingSlot`) is a pure function exercised by the same fixtures.

Blockers:
- None

---

### P2-UI-009 — Resume incomplete capture ("Continue Analysis")

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-002

Source:
- `PHASE2_PRD.md` §21.8; `PHASE2_API_SPEC.md` §25

Objective:
On dashboard/landing load, call `GET /capture-sets/active`; if a non-null response is returned, show a "Continue Analysis" entry point with current N/7 progress.

Implementation Scope:
- Dashboard/landing integration calling the active-capture-set lookup on load.

Acceptance Criteria:
- [x] A returning user with 4/7 completed sees a Continue Analysis card showing 4/7 (per PRD §21.8).
- [x] No card shown when no active capture exists.

Testing Notes:
- Verify the resumed capture set correctly re-renders all previously-valid slots as `VALID`.

Result:
- `components/dashboard/ContinueCaptureCard.tsx` calls `captureService.getActiveCaptureSet()` on mount and renders nothing (`null`) when the response is `null` or the call fails; otherwise renders a card with `poses_completed`/`poses_total` and a link to `/capture`. Wired into `app/(protected)/dashboard/page.tsx` above the existing `ReportList`, purely additively — the existing "Start analysis" → `/questionnaire` entry point is unchanged.
- The `/capture` page itself (`app/(protected)/capture/page.tsx`) always calls `POST /capture-sets` on mount, which per §4.2 returns the caller's existing `in_progress` set rather than creating a second one — so following the Continue Analysis link resumes the same set, and `CapturePoseGrid` re-renders every previously-`VALID` slot as `VALID` directly from that response (no separate resume-specific code path).
- Verified live end-to-end: visited `/capture` (created a fresh in-progress set), returned to `/dashboard`, and the "Continue your photo capture — 0/7 poses completed" card appeared, linking back to `/capture`.
- Tests: `ContinueCaptureCard.test.tsx` (hidden on `null`, hidden on fetch failure, shown with progress + link on an active set); `CapturePoseGrid.test.tsx` implicitly covers the resume-renders-VALID-slots path since it renders directly off a `getCaptureSet` fixture regardless of whether that fixture represents a fresh or resumed set.
- Gap/implementation note: `pose_capture_sets` carries no `questionnaire_response_id` (`PHASE2_DATABASE.md` §2.2) — that pairing is only supplied at Start Analysis time (§12.2). No source document specifies how a resumed session recovers which questionnaire response to pair with. This implementation persists it client-side (`localStorage`, keyed by capture-set id) as a convenience, and degrades to an explicit "start again from your dashboard" message (P2-UI-010) rather than guessing, if it's unavailable (e.g., a different browser/device resumes the capture).

Blockers:
- None

---

### P2-UI-010 — Start/Continue Analysis eligibility and post-freeze immutable state

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-007, P2-API-007

Source:
- `PHASE2_PRD.md` §21.1, §21.9, §21.22

Objective:
Enable "Start Analysis" only once all seven slots are `VALID`; after Start Analysis succeeds, disable all pose mutation controls and direct the user to "Start New Analysis" for different photos.

Implementation Scope:
- "Start Analysis" button disabled until `can_start_analysis` is true.
- Attempting analysis with <7 valid poses is prevented client-side and indicates which poses remain incomplete (PRD §21.9).
- Post-freeze, mutation controls are replaced with immutable-state messaging.

Acceptance Criteria:
- [x] Button disabled state matches `can_start_analysis` exactly.
- [x] Post-freeze UI clearly communicates immutability and points to "Start New Analysis."

Testing Notes:
- Verify no mutation request can be issued from the UI after freeze (defense in depth; backend already enforces this).

Result:
- `CapturePoseGrid.tsx`'s "Start analysis" button is `disabled={!captureSet.can_start_analysis || !questionnaireResponseId || isStarting}` — driven directly by the server-derived flag, never a client-side pose count. The seven-tile grid itself already shows each incomplete slot's status (P2-UI-002), satisfying "indicates which poses remain incomplete" without a separate mechanism.
- On click, it calls the new `analysisService.createAnalysisFromCaptureSet(questionnaireResponseId, captureSetId)` (extended `POST /api/v1/analysis`, §12.2) and navigates to `/analysis/{id}` — reusing the existing, unmodified Phase 1 polling/checkout page rather than building a parallel one.
- Post-freeze: `captureSet.status === "frozen"` drives both an explicit banner ("These seven photos are locked in... begin a new analysis from your dashboard") and the `frozen` prop passed to every `PoseCapturePanel`, which — per P2-UI-007 — renders no mutation control at all once true, only the same locked message. Since the button's own gate (`can_start_analysis`) stays true after freeze (it's derived independently of `status`), re-clicking "Start analysis" (relabeled "Continue to analysis" when frozen) safely replays the idempotent `200` response from §12.2 rather than erroring — verified by code inspection of the backend's `create_analysis` idempotent-replay path (P2-API-007) rather than re-implementing that guarantee client-side.
- Tests: `CapturePoseGrid.test.tsx` — button disabled when `can_start_analysis: false`; enabled + navigates to `/analysis/{id}` when true; frozen state shows the lock banner and "Continue to analysis" label; missing `questionnaireResponseId` disables the button with an explanatory message instead of crashing.

Blockers:
- None

---

### P2-UI-011 — Responsive / mobile capture layout

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-UI-001 through P2-UI-004

Source:
- `PHASE2_PRD.md` §23 ("Responsive, mobile-friendly capture")

Objective:
Ensure the seven-pose capture flow, especially camera capture, functions well across device form factors.

Implementation Scope:
- Responsive layout for the slot grid, camera capture UI, and progress indicator.

Acceptance Criteria:
- [x] Capture flow usable on at least one representative mobile viewport and one desktop viewport.

Testing Notes:
- Manual cross-device verification; exact responsive breakpoints are an implementation detail, not fixed upstream.

Result:
- Slot grid: `grid-cols-2 sm:grid-cols-3 lg:grid-cols-4` (2 columns on narrow/mobile viewports up to 3-4 on wider screens), matching the same Tailwind breakpoint scale already used elsewhere in this codebase (`UploadForm.tsx`'s `max-[480px]:` treatment).
- Camera/upload mode toggle, action buttons, and the photo-source picker all use the same `max-[480px]:w-full` / `max-[480px]:flex-col` stacking patterns `UploadForm.tsx` already established for the legacy single-photo flow, so the capture panel collapses to full-width single-column controls below 480px.
- Progress bar and guidance text use the existing fluid `ui/ProgressBar` and text primitives, which are already responsive (no fixed pixel widths).
- Verified live at both viewports against the running app: desktop (1280×800) and a 375×812 mobile preset — at mobile width the slot grid's computed `grid-template-columns` resolved to two `171.6px` columns (confirming the `grid-cols-2` breakpoint is actually active, not just present in markup), page text/guidance rendered fully, and no console errors appeared at either size. No physical mobile device or real camera hardware was exercised (not available in this environment) — flagged rather than claimed.

Blockers:
- None

---

## 10. Phase 4 — Pose / Image Validation

**Goal:** Automated pose-correctness and image-quality validation, backing the async validation pipeline the capture UI polls.

### P2-VAL-001 — Basic file validation (type/size) per pose

Priority: P0
Status: ✅ Complete (2026-08-06) — already satisfied by `capture/service.py::submit_pose` (P2-API-012), which runs Phase 1's `validate_upload`/`check_content_sanity` synchronously per pose slot before any pose-specific check
Depends On: P2-API-004

Source:
- `PHASE2_ARCHITECTURE.md` §4 (Photo Validation Pipeline, step A)

Objective:
Run Phase 1's existing basic file-type/size check once per pose submission, before any pose-specific validation.

Implementation Scope:
- Reuse Phase 1's existing basic-validation mechanism (type/basic-content checks), applied per pose slot.
- No new numeric size/format limit is set by this task — Phase 1 itself never specified one (`API_SPEC.md` §16 item 2); the check structure is built so a limit can be supplied via configuration once BLK-20 is resolved.

Acceptance Criteria:
- [ ] Malformed files rejected before reaching pose-correctness/image-quality checks, using the reused Phase 1 mechanism.
- [ ] No numeric size/format limit — temporary or final — is hardcoded anywhere in the implementation.

Testing Notes:
- Reuse Phase 1's existing basic-validation test suite, parameterized per pose slot; final numeric-limit acceptance testing is deferred until BLK-20 is resolved.

Blockers:
- BLK-20 (exact size/format limits not defined upstream) — this task implements the check mechanism only; final threshold configuration and acceptance testing remain blocked.

---

### P2-VAL-002 — Face detection and single-usable-face check

Priority: P0
Status: ✅ Complete (2026-08-06) — implemented in `capture/pose_validation.py::run_pose_validation_pipeline`, reusing `analysis/cv/mediapipe_service.detect_landmarks`
Depends On: P2-VAL-001

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §7; `PHASE2_DATABASE.md` §3.2 (`face_detected`, `single_usable_face`)

Objective:
Implement face-detection and exactly-one-usable-face checks, writing pass/fail results into `validation_details`.

Implementation Scope:
- CV check producing `face_detected: true|false` and `single_usable_face: true|false`.

Acceptance Criteria:
- [ ] No face → `face_detected: false`, slot rejected with actionable guidance.
- [ ] Multiple faces → `single_usable_face: false`, slot rejected with actionable guidance.

Testing Notes:
- Test against sample images: no face, one face, multiple faces.

Blockers:
- None

---

### P2-VAL-003 — Pose-correctness classification (Layer A)

Priority: P0
Status: 🟡 Interface Complete (2026-08-06) — `pose_validation.py::_default_pose_correctness_classifier` scaffolds `{ passed, detected_pose }` and is wired into the pipeline/`validation_details` write path via a pluggable `pose_correctness_classifier` parameter; still ⛔ Blocked by BLK-06 for the actual classification decision
Depends On: P2-VAL-002

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §7; `PHASE2_ARCHITECTURE.md` §4; `PHASE2_DATABASE.md` §3.2 (`pose_correctness`)

Objective:
Implement the classifier verifying a submitted image reasonably matches its selected `pose_type`, rejecting mismatches (e.g., a frontal photo submitted as "Left Profile").

Implementation Status:
Interface may proceed — the `pose_correctness: { passed, detected_pose }` pipeline stage and its wiring into `validation_details` can be scaffolded now.

Final Configuration:
⛔ Blocked by BLK-06 — the classification model/approach itself and its angle-tolerance thresholds are not defined upstream; this task does not invent either.

Implementation Scope:
- Scaffold the `pose_correctness` pipeline stage and its interface (`{ passed, detected_pose }`) so a classification approach can be plugged in once selected.
- No classification model/approach and no angle-tolerance threshold — temporary or final — is chosen or hardcoded by this task.

Acceptance Criteria:
- [ ] `pose_correctness` interface is wired into the validation pipeline and `validation_details` write path.
- [ ] No classification approach or angle-tolerance value is hardcoded anywhere in the implementation.
- [ ] Actual pose-mismatch rejection behavior remains blocked until BLK-06 is resolved and P2-VAL-CAL-001 completes.

Testing Notes:
- Interface/wiring can be unit-tested with a stub classifier; end-to-end pose-mismatch rejection testing requires a labeled validation/calibration dataset — see P2-VAL-CAL-001.

Blockers:
- BLK-06 (pose classification implementation and angle-tolerance thresholds not defined upstream)

---

### P2-VAL-004 — Image-quality checks: sharpness, lighting, obstruction, framing (Layer B)

Priority: P0
Status: 🟡 Mechanism Complete (2026-08-06) — all four checks implemented in `pose_validation.py` (`_check_sharpness`/`_check_lighting`/`_check_obstruction`/`_check_framing`), each threshold sourced from `Settings.pose_validation_*` (config.py), none hardcoded; still ⛔ Blocked by BLK-06 for production threshold values
Depends On: P2-VAL-002

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §7; `PHASE2_DATABASE.md` §3.2 (`sharpness`, `lighting`, `obstruction`, `framing`)

Objective:
Implement the four remaining image-quality checks, each producing a pass/fail result (with optional free-text detail for obstruction/framing).

Implementation Status:
Mechanism may proceed — the underlying metric computation (blur/sharpness measurement, lighting measurement, obstruction/framing detection) and the pipeline stages producing `{ passed, ...detail }` can be scaffolded, with each check's pass/fail cutoff read from external configuration.

Final Configuration:
⛔ Blocked by BLK-06 — the numeric pass/fail thresholds for each check are not defined upstream; this task does not assign a production or temporary value to any of them.

Implementation Scope:
- Sharpness/blur check, lighting-adequacy check, obstruction-detection check, framing check — each writing `{ passed, ...detail }` into `validation_details`, with its cutoff value externally configurable.
- No numeric threshold — temporary or final — is hardcoded for any of the four checks.

Acceptance Criteria:
- [ ] Each of the four checks independently produces a pass/fail result driven by an externally configurable threshold.
- [ ] No numeric threshold value is exposed in the API response (per `PHASE2_API_SPEC.md` §7).
- [ ] No numeric threshold is hardcoded anywhere in the implementation.
- [ ] Production threshold configuration and final acceptance testing remain blocked until BLK-06 is resolved.

Testing Notes:
- Mechanism can be tested with an arbitrary test-only threshold value; final threshold acceptance testing requires a calibration dataset — see P2-VAL-CAL-001.

Blockers:
- BLK-06 (thresholds not defined upstream) — mechanism may proceed; final threshold configuration and acceptance remain blocked.

---

### P2-VAL-005 — Pose-specific required-region visibility check

Priority: P0
Status: 🟡 Mechanism Complete (2026-08-06) — `pose_validation.py::_check_pose_specific_regions` implements a per-pose-type yaw-offset check (frontal/45°/profile bands) for all seven pose types, tolerance sourced from `Settings.pose_validation_*`; `TOP_OF_HEAD` has no frontal-landmark analogue and is accepted unconditionally with an explicit "not yet assessed" detail rather than an invented heuristic. Still ⛔ Blocked by BLK-06 for production tolerance values
Depends On: P2-VAL-004

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §7; `PHASE2_DATABASE.md` §3.2 (`pose_specific_regions_visible`)

Objective:
Implement the check verifying the regions required for a given pose are visible (e.g., ear visibility for a Profile pose).

Implementation Status:
Mechanism may proceed — the per-pose-type required-region check stage, producing `{ passed, detail }`, can be scaffolded, with each pose's visibility tolerance read from external configuration.

Final Configuration:
⛔ Blocked by BLK-06 — the visibility-tolerance implementation/thresholds are not defined upstream; this task does not assign one.

Implementation Scope:
- Per-pose-type required-region check, producing `{ passed, detail }`, with its tolerance externally configurable.
- No visibility-tolerance value — temporary or final — is hardcoded for any pose type.

Acceptance Criteria:
- [ ] Each of the seven pose types has a defined required-region check stage, driven by an externally configurable tolerance.
- [ ] No tolerance value is hardcoded anywhere in the implementation.
- [ ] Production tolerance configuration and final acceptance testing remain blocked until BLK-06 is resolved.

Testing Notes:
- Mechanism can be tested with an arbitrary test-only tolerance value; final acceptance testing requires a calibration dataset — see P2-VAL-CAL-001.

Blockers:
- BLK-06 (thresholds/implementation not defined upstream) — mechanism may proceed; final tolerance configuration and acceptance remain blocked.

---

### P2-VAL-006 — `overall_usable` aggregation and `user_guidance` derivation

Priority: P0
Status: ✅ Complete (2026-08-06) — `overall_usable`/`rejection_reasons` aggregation implemented in `pose_validation.py::run_pose_validation_pipeline`; `user_guidance` sentence derivation was already implemented in `capture/guidance.py` (P2-API-005)
Depends On: P2-VAL-003, P2-VAL-004, P2-VAL-005

Source:
- `PHASE2_API_SPEC.md` §7; `PHASE2_DATABASE.md` §3.2

Objective:
Aggregate all individual checks into the single authoritative `overall_usable` pass/fail, and derive the API-facing `user_guidance` sentences from whichever checks failed.

Implementation Scope:
- Aggregation logic: `overall_usable = false` if any required check fails.
- Code → sentence translation for `user_guidance` (translation logic is an implementation detail, not fixed upstream).

Acceptance Criteria:
- [ ] `overall_usable` correctly reflects the AND of all required sub-checks.
- [ ] Every failure produces at least one non-empty `user_guidance` entry.

Testing Notes:
- Table-driven test: each individual check failing in isolation produces the expected `overall_usable` and guidance.

Blockers:
- None

---

### P2-VAL-007 — Validation state transitions and persistence

Priority: P0
Status: ✅ Complete (2026-08-06) — `pose_mutation_guard.py::finalize_pose_validation_if_still_validating` implements the CAS-guarded `VALIDATING -> VALID`/`REJECTED` transition, invoked from `capture/service.py::run_validation_pipeline`, scheduled per submission from `capture/router.py::run_pose_validation_in_background` (mirrors `analysis/router.py::run_pipeline_in_background`'s pattern)
Depends On: P2-VAL-006

Source:
- `PHASE2_DATABASE.md` §3.1; `PHASE2_ARCHITECTURE.md` §3.3

Objective:
Implement the `PENDING → UPLOADED_CAPTURED → VALIDATING → VALID/REJECTED` state machine, persisting `validation_details`, `validation_version`, `rejection_reason`, `validated_at` on completion.

Implementation Scope:
- State-transition logic, write-guarded by the compare-and-swap pattern from P2-DB-013.

Acceptance Criteria:
- [ ] State transitions match the documented sequence exactly.
- [ ] `validated_at` set on every transition into `VALID` or `REJECTED`.

Testing Notes:
- Covered jointly with P2-DB-013's concurrency tests.

Blockers:
- None

---

### P2-VAL-008 — Retry / re-upload behavior after rejection

Priority: P0
Status: ✅ Complete (2026-08-06) — verified: every `submit_pose` call (initial, replace, recapture, re-upload) schedules a fresh `run_pose_validation_in_background` run, independent of any prior attempt's result; `test_service.py::TestRunValidationPipeline::test_retry_after_rejection_reenters_the_pipeline` exercises REJECTED -> replace -> VALID end to end
Depends On: P2-VAL-007

Source:
- `PHASE2_PRD.md` §11 ("Retry behavior")

Objective:
Confirm a rejected slot can be retried via the same `PUT` contract (replace/recapture/re-upload), re-entering the validation pipeline cleanly.

Implementation Scope:
- Verify P2-API-004's replace path correctly clears prior `validation_details` and re-triggers all checks.

Acceptance Criteria:
- [ ] A retried submission is validated independently of the prior rejected attempt (per PRD §11).

Testing Notes:
- Covered by P2-API-004's test suite; this task verifies the validation-layer side of that contract.

Blockers:
- None

---

### P2-VAL-009 — Analysis eligibility enforcement (all seven VALID gate)

Priority: P0
Status: ✅ Complete (2026-08-06) — the server-side gate already existed in `analysis/service.py::create_phase2_analysis` (P2-API-007); added `test_analysis_service_phase2.py::TestEligibilityAgreesWithStartAnalysisGate` cross-checking `CaptureService.build_progress_view(...).can_start_analysis` against the gate for both the not-ready and ready cases
Depends On: P2-VAL-007

Source:
- `PHASE2_PRD.md` §9, §21.1, §21.9

Objective:
Confirm the "all seven VALID" gate is enforced server-side at Start Analysis (already covered by P2-API-007) and reflected correctly in the derived `can_start_analysis` field.

Implementation Scope:
- Cross-check between P2-API-003's derived field and P2-API-007's server-side re-validation at submission time (defense in depth — both must independently agree).

Acceptance Criteria:
- [ ] `can_start_analysis` and the server-side Start Analysis gate never disagree in test scenarios.

Testing Notes:
- Integration test: manipulate one slot's state directly, verify both surfaces reflect the same eligibility.

Blockers:
- None

---

### P2-VAL-CAL-001 — Calibration: pose-angle, blur, lighting, and framing thresholds

Priority: P0
Status: 🔴 Decision Required
Depends On: P2-VAL-003, P2-VAL-004, P2-VAL-005

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §19; `PHASE2_ARCHITECTURE.md` §4, §30

Objective:
Empirically calibrate the numeric thresholds (pose-angle tolerance, blur/sharpness cutoff, lighting-adequacy minimum, framing tolerance) that the pass/fail checks in P2-VAL-003–005 depend on, using a representative sample/labeled dataset.

Implementation Scope:
- Build/label a calibration image set spanning the seven poses and a range of quality conditions.
- Empirically determine and document each threshold; store as application/CV configuration, never inside `validation_details` (per `PHASE2_DATABASE.md` §3.3).

Acceptance Criteria:
- [ ] Each threshold documented with its calibration methodology and dataset.
- [ ] Thresholds are configuration values, not hardcoded into CV logic, so they can be revised without a schema change.

Testing Notes:
- Validate calibrated thresholds against a held-out sample before promoting to production configuration.

Blockers:
- BLK-06 — this task is the resolution path for BLK-06, not a downstream consumer of it.

---

## 11. Phase 5 — Multi-Pose Analysis Pipeline

**Goal:** Load validated seven-pose evidence, run deterministic CV processing per pose, fuse multi-view evidence per feature, and assemble the structured analysis input for scoring and narrative generation.

### P2-CV-001 — Load validated seven-pose evidence set

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-API-007

Source:
- `PHASE2_ARCHITECTURE.md` §6.1 (Orchestrator, steps A–C)

Objective:
Implement the orchestrator step loading the seven frozen original assets from R2 for a newly-created `facial_analyses` row.

Implementation Scope:
- Load all seven `pose_images` rows for the frozen `pose_capture_set_id` and their R2 assets.

Acceptance Criteria:
- [ ] All seven originals successfully loaded for a valid frozen capture set.
- [ ] Failure to load any one asset is surfaced as a distinct, logged error (feeding Phase 14 failure handling).

Testing Notes:
- Integration test against a seeded frozen capture set.

Result:
- Implemented in `AnalysisService._run_phase2_cv_stage` (`backend/app/modules/analysis/service.py`): loads every `pose_images` row for the frozen `pose_capture_set_id` and reads each one's R2 asset via `StorageBackend.read`. A missing `storage_reference` or a `StorageError` on read is caught per pose and logged distinctly (`load_errors`), merged with P2-CV-002's extraction errors and governed by the one BLK-22 policy (P2-CV-007) rather than two separately-invented failure paths.
- Tested in `backend/tests/modules/analysis/test_analysis_service_phase2_cv_stage.py` (`TestPhase2CvStageHappyPath`, `TestPhase2CvStageStorageReadFailure`) — the "missing `storage_reference`" sub-case is unreachable at the DB layer (`ck_pose_images_storage_reference_required_when_valid`), so the reachable load-failure path (a storage read exception) is what's exercised.

Blockers:
- None

---

### P2-CV-002 — Per-pose deterministic CV processing (landmark/measurement extraction)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-CV-001

Source:
- `PHASE2_ARCHITECTURE.md` §7 (Deterministic CV Pipeline), §7.1 (Feasibility Classification)

Objective:
Extend Phase 1's existing MediaPipe/OpenCV frontal-photo pipeline to run per pose-tagged image, producing per-pose landmark/measurement output.

Implementation Scope:
- Run existing frontal-photo extraction unchanged for `FRONT_FACE`.
- Extend extraction to run against each of the other six pose types, per the feasibility classification in §7.1 (frontal landmark detection is ✅ established; profile/45°/top-of-head extraction is 🔵 likely feasible but requires validation — see P2-CV-CAL-001).

Acceptance Criteria:
- [ ] Extraction runs successfully against all seven pose types for a sample analysis.
- [ ] Output conforms to the `measurements` JSONB shape from P2-DB-005.

Testing Notes:
- Unit test per pose type against sample images.

Result:
- Implemented in `backend/app/modules/analysis/cv/phase2_extraction.py` (`extract_pose_signals`) — reuses Phase 1's frontal ratio math unmodified for `FRONT_FACE`/`SMILE`/`LEFT_45`/`RIGHT_45`, adds a scoped profile-only measurement set (`cv/profile_measurements.py`: nose/chin projection ratio, jaw angle) for `LEFT_PROFILE`/`RIGHT_PROFILE`, and deliberately attempts no extraction for `TOP_OF_HEAD` (no crown/hairline model in MediaPipe Face Mesh — not faked). Output conforms to the `measurements` JSONB shape via `phase2_measurements.build_measurement`.
- Tested in `backend/tests/modules/analysis/cv/test_phase2_extraction.py` (all seven pose types, unknown-pose and no-face-detected error paths) and `backend/tests/modules/analysis/cv/test_profile_measurements.py` (determinism, degenerate-geometry failure).

Blockers:
- None (profile/45°/top-of-head measurement *reliability* is tracked separately as P2-CV-CAL-001, not a blocker to running the pipeline).

---

### P2-CV-003 — Measurement quality / reliability assessment

Priority: P0
Status: ✅ Complete (2026-08-06) — three-level rule-based assessment only; granular numeric thresholds stay open per BLK-14 below
Depends On: P2-CV-002

Source:
- `PHASE2_SCORING_SPEC.md` §8 (pipeline stage 2); `PHASE2_ARCHITECTURE.md` §10.1

Objective:
Implement the deterministic reliability assessment run against each extracted measurement, populating the `reliability` (`High`/`Medium`/`Low`) field.

Implementation Scope:
- Reliability assessment logic reading image/landmark quality signals from the P2-VAL-004 validation output and the extraction confidence from P2-CV-002.
- Numeric thresholds for reliability levels are not defined upstream (register BLK-14).

Acceptance Criteria:
- [ ] Every measurement produced by P2-CV-002 has a populated `reliability` value.

Testing Notes:
- Verify reliability degrades appropriately for a deliberately poor-quality sample image.

Result:
- Implemented in `backend/app/modules/analysis/reliability.py` (`assess_reliability`) — a three-level, rule-based assessment only (no invented numeric thresholds): base level is `High` only for `FRONT_FACE` (the one pose §7.1 calls "established," not merely "likely feasible"), `Medium` for every other pose; a poor Phase 4 `validation_details` signal (`sharpness`/`lighting`/`overall_usable`) downgrades one level, floored at `Low`.
- Tested in `backend/tests/modules/analysis/test_reliability.py` — base levels per pose type, downgrade-on-poor-quality for both frontal and non-frontal poses, floor-at-`Low` behavior, and missing-signal-keys defaulting to "passed."

Blockers:
- BLK-14 (confidence-level numeric thresholds — RV-09)

---

### P2-CV-004 — Per-feature signal selection (pose-to-feature routing)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-CV-003

Source:
- `PHASE2_ARCHITECTURE.md` §8 (Pose-to-Feature Processing); `PHASE2_SCORING_SPEC.md` §12 (per-feature relevant poses)

Objective:
Implement the fixed pose-to-feature routing table so each feature's evidence draws only from its relevant poses, not all seven uniformly.

Implementation Scope:
- Routing table exactly per `PHASE2_ARCHITECTURE.md` §8 (e.g., Hair ← Front + Top of Head; Nose ← Front + both Profiles + 45°s; Ears ← both Profiles).

Acceptance Criteria:
- [ ] Each of the eleven features' evidence set matches the documented routing table exactly.
- [ ] No feature is fed all seven poses when the table specifies a subset.

Testing Notes:
- Table-driven test asserting the routing table matches `PHASE2_ARCHITECTURE.md` §8 verbatim.

Result:
- Implemented in `backend/app/modules/analysis/pose_routing.py` (`POSE_FEATURE_ROUTING`, `get_relevant_poses`) — transcribed from §8, with module-level asserts guaranteeing full feature/pose-type coverage. Note: `phase2_pipeline.py`'s `FEATURE_SIGNAL_SOURCES` is a deliberately narrower, separate mapping ("what's relevant" per this table vs. "what the CV stage can currently derive a signal for") — the two are allowed to diverge per this module's own docstring.
- Tested in `backend/tests/modules/analysis/test_pose_routing.py` — a table transcribed directly from `PHASE2_ARCHITECTURE.md` §8 is asserted against `POSE_FEATURE_ROUTING` per feature.

Blockers:
- None

---

### P2-CV-005 — Multi-view fusion boundary (versioned, swappable interface)

Priority: P0
Status: 🟡 Interface Complete (2026-08-06) — `fusion.py`'s `FusionStrategy` protocol + `PassthroughFusionStrategy` are implemented and wired into `phase2_pipeline.py`; `fusion_version` is read from whichever strategy instance actually ran (not hardcoded), satisfying this task's acceptance criteria. Still ⛔ Blocked for a real blending algorithm — see Final Configuration below.
Depends On: P2-CV-004

Source:
- `PHASE2_ARCHITECTURE.md` §9 (Multi-View Evidence Fusion), ADR-P2-06

Objective:
Implement the fusion step as a replaceable, versioned component (`fusion_strategy` interface) the orchestrator calls per feature, without hardcoding a fusion algorithm.

Implementation Status:
Interface may proceed — the versioned `fusion_strategy` seam and `fusion_version`/`cross_view_agreement` recording can be built now.

Final Configuration:
⛔ Blocked by BLK-16 (fusion algorithm) and BLK-15 (disagreement thresholds) — no fusion algorithm or disagreement threshold is chosen or hardcoded by this task.

Implementation Scope:
- Interface/seam definition allowing the fusion strategy implementation to be swapped without touching the orchestrator.
- Populate `fusion_version` (P2-DB-006) with whichever strategy version actually ran.
- No fusion algorithm/disagreement-threshold/weighting scheme is hardcoded as final (register BLK-16).

Acceptance Criteria:
- [ ] Fusion is called through a versioned interface, not an inline hardcoded algorithm.
- [ ] `fusion_version` correctly populated on every analysis.
- [ ] Cross-view agreement/disagreement is recorded per measurement (`cross_view_agreement`, P2-DB-005) even before the disagreement-threshold research (RV-13) is resolved.

Testing Notes:
- Verify the interface can be swapped in a test double without touching calling code.

Result:
- Implemented in `backend/app/modules/analysis/fusion.py` — `FusionStrategy` is a `Protocol` (`evaluate` + a `version` attribute), `PassthroughFusionStrategy` is the only implementation and never blends/averages values (`fused` is always `False`); it only evaluates `cross_view_agreement` using the tunable `Settings.cv_fusion_disagreement_relative_threshold`. `phase2_pipeline.py` calls the injected strategy only through this interface and now records `fusion_version` from `strategy.version` (the actual instance that ran), not a hardcoded class reference — a real bug fixed in this session, since the acceptance criterion is "correctly populated on every analysis," not "populated with `PassthroughFusionStrategy`'s version regardless of what ran."
- Tested in `backend/tests/modules/analysis/test_fusion.py` (interface swappable via a recording test double; `PassthroughFusionStrategy`'s own never-fuses/threshold behavior) and `backend/tests/modules/analysis/test_phase2_pipeline.py::test_fusion_strategy_is_injectable` (an injected strategy's `version` and `cross_view_agreement` output both flow through the orchestrator correctly).

Blockers:
- BLK-16 (multi-view fusion algorithm — RV-03), BLK-15 (cross-view disagreement thresholds — RV-13)

---

### P2-CV-006 — Structured evidence assembly (feeding scoring and narrative)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-CV-005

Source:
- `PHASE2_ARCHITECTURE.md` §6.1 (step I: "Produce structured analysis evidence")

Objective:
Assemble the final per-feature structured evidence object (fused measurements + reliability + cross-view agreement) that Phase 6 (Scoring) and Phase 7 (Report Data Pipeline) both consume.

Implementation Scope:
- Aggregation of P2-CV-002/003/004/005 output into one structured evidence object per analysis, written to `facial_analyses.measurements`.

Acceptance Criteria:
- [ ] Assembled evidence object matches the `measurements` JSONB shape (P2-DB-005) for all eleven features.

Testing Notes:
- Integration test running the full CV pipeline end-to-end against a seeded frozen capture set.

Result:
- Implemented in `backend/app/modules/analysis/phase2_pipeline.py` (`run_phase2_cv_pipeline`) — composes P2-CV-002 extraction, P2-CV-003 reliability, P2-CV-004 routing, and P2-CV-005 fusion per feature, then writes the result via `phase2_measurements.write_measurements` so the output can never carry a field the JSONB contract doesn't define. All eleven `REPORT_FEATURES` keys are always present (four of them — hair/skin/ears/neck — intentionally empty today, since no defensible geometric signal exists for them yet per §7.1).
- Tested end-to-end in `backend/tests/modules/analysis/test_phase2_pipeline.py` — full eleven-feature assembly, missing-pose degradation, per-pose extraction-failure capture (not raised), single-pose vs. multi-pose fusion tagging, and cross-view agreement evaluation.

Blockers:
- None

---

### P2-CV-007 — Single-pose CV exception handling policy implementation

Priority: P0
Status: 🟡 Interface Complete (2026-08-06) — `Settings.cv_single_pose_exception_policy` (default `graceful_degrade`, the architecture doc's own 🔵 proposed-not-confirmed direction) governs `AnalysisService._run_phase2_cv_stage`'s handling of every load/extraction failure, swappable to `fail_analysis` via config with no code change. Still ⛔ Blocked on BLK-22 for which value is the *confirmed* final policy.
Depends On: P2-CV-002

Source:
- `PHASE2_ARCHITECTURE.md` §6.2 (Failure boundaries), §21; `PHASE2_DATABASE.md` §18.1

Objective:
Implement whichever policy is chosen for an outright CV processing exception on a single pose (distinct from a low-confidence result): graceful degradation (proceed with reduced evidence) vs. whole-analysis failure. Both are representable in the schema without change; this task implements the chosen behavior once decided.

Implementation Scope:
- Implement the decided policy once resolved (register BLK-22); until then, this task is blocked from being finalized.

Acceptance Criteria:
- [ ] Chosen policy implemented consistently across all seven poses.
- [ ] Whichever policy is chosen, it never silently corrupts `facial_analyses.status` in an undocumented way.

Testing Notes:
- Simulate a CV processing exception for one pose; verify the implemented policy's behavior matches the decision record.

Result:
- Implemented in `AnalysisService._run_phase2_cv_stage`: when any pose's evidence is unavailable (load or extraction failure), `settings.cv_single_pose_exception_policy` decides the outcome — `"graceful_degrade"` (default) leaves the row `processing` with whatever evidence was gathered; `"fail_analysis"` calls `mark_failed` and returns before persisting any measurements. No policy value is hardcoded as final — this stays a config-level switch pending BLK-22.
- Tested in `backend/tests/modules/analysis/test_analysis_service_phase2_cv_stage.py::TestPhase2CvStageStorageReadFailure` — both policy values verified against the same simulated single-pose failure.

Blockers:
- BLK-22 (single-pose CV exception policy — proposed but not confirmed)

---

### P2-CV-008 — Analysis status/error handling integration

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-CV-006, P2-CV-007

Source:
- `PHASE2_ARCHITECTURE.md` §17 (Analysis State Model), §21

Objective:
Wire CV pipeline outcomes into the existing `facial_analyses.status` progression (`pending → processing → completed/failed`), without introducing a parallel state machine.

Implementation Scope:
- CV-stage completion/failure updates `status` consistent with Phase 1's existing meaning of that enum.

Acceptance Criteria:
- [ ] A successful CV run allows the pipeline to proceed to scoring (Phase 6).
- [ ] A CV-stage failure (per the P2-CV-007 policy) sets `status = 'failed'` only when the policy calls for whole-analysis failure.

Testing Notes:
- Covered jointly with P2-CV-007's tests.

Result:
- Implemented in `AnalysisService.run_pipeline`: a Phase 2 row (`uploaded_image_id is None`) is routed to `_run_phase2_cv_stage` after `mark_processing`, reusing the same `pending → processing → completed/failed` progression Phase 1 already defines — no parallel state machine introduced. A successful CV run leaves the row `processing` with `measurements`/`measurement_version`/`fusion_version` populated (the "CV done, scoring not yet run" signal a future Phase 6 orchestrator will look for, since scoring/narrative stages don't exist yet); a CV-stage failure under the `fail_analysis` policy sets `status = 'failed'` via the same `mark_failed` repository method the legacy pipeline uses.
- Tested jointly with P2-CV-007 in `test_analysis_service_phase2_cv_stage.py`, plus `TestPhase2CvStageMissingPoseImageRepository` (a Phase 2 row without the required repository dependency fails safely rather than raising unhandled).

Blockers:
- None

---

### P2-CV-CAL-001 — Calibration: profile/45°/top-of-head measurement reliability validation

Priority: P0
Status: 🔴 Decision Required
Depends On: P2-CV-002

Source:
- `PHASE2_ARCHITECTURE.md` §7.1; `PHASE2_SCORING_SPEC.md` §26 RV-02

Objective:
Empirically validate achievable precision for non-frontal measurement extraction (profile angle/projection, 45° depth cues, top-of-head contour) before treating these measurements as production-ready.

Implementation Scope:
- Controlled testing against known ground-truth angles; comparison across repeated captures of the same subject, per `PHASE2_SCORING_SPEC.md` §26 RV-02's suggested validation method.

Acceptance Criteria:
- [ ] Achievable precision documented per non-frontal pose category.
- [ ] Findings feed the per-feature scorability determination (P2-SCORE-CAL-002 / RV-15).

Testing Notes:
- This is itself a testing/validation task, not a downstream consumer.

Result:
- Not addressed in this session (2026-08-06) — this is an empirical validation task requiring controlled photography against known ground-truth angles and a real human subject (or equivalently rigorous physical rig), not something a coding session can produce or simulate without inventing the very precision numbers this task exists to measure. Left `🔴 Decision Required`/BLK-13 open rather than fabricating a result, per `CLAUDE.md` §3.4.3's "never resolve a `BLK-*` item by assumption."

Blockers:
- BLK-13 (angle/projection estimation precision — RV-02) — this task is the resolution path for BLK-13.

---

## 12. Phase 6 — Scoring Engine

**Goal:** Deterministic overall and feature-level scoring, confidence computation, and versioned persistence — with every formula/weight/threshold left open rather than invented, per `PHASE2_SCORING_SPEC.md` §5, §26.

### P2-SCORE-001 — Per-feature signal normalization (bounded transformation)

Priority: P0
Status: ⛔ Blocked
Depends On: P2-CV-006

Source:
- `PHASE2_SCORING_SPEC.md` §8 (pipeline stage: Signal Normalization), §11 (Normalization Boundaries)

Objective:
Implement the normalization step converting raw measurements into bounded, comparable values, using face-relative and bilateral-difference normalization approaches, with the exact bounded-mapping function left configurable.

Implementation Status:
Interface/pipeline stage may proceed — the face-relative and bilateral-difference normalization stages can be scaffolded as a configurable/versioned component.

Final Configuration:
⛔ Blocked by BLK-08 (RV-01) — the exact bounded-transformation mapping function is not defined upstream; this task does not invent or hardcode one.

Implementation Scope:
- Face-relative normalization (raw distances relative to an in-image reference).
- Bilateral-difference normalization for symmetry-based signals.
- The exact bounded-transformation mapping function is not defined upstream (register BLK-08 — RV-01) and is not invented by this task.

Acceptance Criteria:
- [ ] Normalization step is deterministic and reproducible for identical input.
- [ ] Mapping function is a configurable/versioned component, not hardcoded as final.

Testing Notes:
- Reproducibility test: same measurement input twice produces identical normalized output.

Result:
- Human-confirmed provisional scope added (2026-08-06), narrower than a resolution of BLK-08: `SymmetryOnlyNormalization` (`normalization.py`) bounds only the `symmetry_score` signal to `[0, 1]` — self-referential (one face's own left/right sides), so it needs no invented reference/ideal value. Every proportion-ratio signal (`*_width_ratio`, etc.) remains unnormalized (`normalized_value: None`), since scoring those would require inventing an implicit ideal-proportions model — the excluded golden-ratio/beauty-score framing (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11). `UnboundedPassthroughNormalization` remains the module's stated default; `service.py::_run_phase2_scoring_stage` now explicitly injects `SymmetryOnlyNormalization` into the live pipeline.
- Tests: `tests/modules/analysis/test_normalization.py::TestSymmetryOnlyNormalization` (4 tests).

Blockers:
- BLK-08 (bounded normalization mapping function — RV-01) — unresolved for every signal except the provisional `symmetry_score` case above.

---

### P2-SCORE-002 — Feature scoring eligibility / `scoring_status` determination

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-001

Source:
- `PHASE2_SCORING_SPEC.md` §12 intro, §16; `PHASE2_ARCHITECTURE.md` §10.3

Objective:
Implement the three-way `scoring_status` determination per feature per analysis: `structurally_non_scorable` (methodology-level), `scorable_with_score`, `scorable_insufficient_evidence` (per-instance).

Implementation Scope:
- Read the methodology-level per-feature scorability determination (from P2-SCORE-CAL-002, once resolved) as a static input.
- Compute per-instance sufficiency (evidence quality/completeness for this analysis) independently of the methodology-level determination.

Acceptance Criteria:
- [ ] A feature flagged structurally non-scorable never transitions to `scorable_with_score` regardless of evidence quality.
- [ ] A structurally scorable feature with poor evidence for this analysis correctly resolves to `scorable_insufficient_evidence`, distinct from structural non-scorability.

Testing Notes:
- Test both paths independently with synthetic evidence.

Result:
- Implemented `determine_eligibility` in `backend/app/modules/analysis/scoring_status.py` — takes `structurally_non_scorable_features` explicitly as a caller-supplied input (defaults to empty via `Settings.scoring_structurally_non_scorable_features`, never hardcoded), and `has_usable_evidence` independently, per this task's exact three-way split. `phase2_scoring_pipeline.py` wires it in per feature. Does not resolve BLK-11 (which features are methodology-level excluded remains an open calibration input) — only implements the determination mechanism.
- Tests: `tests/modules/analysis/test_scoring_status.py`.

Blockers:
- BLK-11 (per-feature numerically-scorable determination — RV-15) for the methodology-level input.

---

### P2-SCORE-003 — Feature numeric score calculation

Priority: P0
Status: ⛔ Blocked
Depends On: P2-SCORE-002

Source:
- `PHASE2_SCORING_SPEC.md` §8 (Feature Score Computation), §12 (per-feature candidate signals)

Objective:
Implement the deterministic feature-score computation from normalized signals, per feature, using a configurable formula component.

Implementation Status:
Interface/pipeline stage may proceed — the per-feature computation function's signature, signal routing (P2-CV-004), and write path can be scaffolded as a configurable/versioned component.

Final Configuration:
⛔ Blocked by BLK-10 (RV-01/§26/§28) — the per-feature scoring formula itself is not defined upstream; this task does not invent or hardcode one.

Implementation Scope:
- Deterministic computation function per feature, reading from the routing/signal set defined in P2-CV-004, with the formula supplied as a configurable/versioned component.
- The formula itself is not defined upstream and is not invented by this task (register BLK-10 — final formulas).
- Output must never be an LLM-generated value.

Acceptance Criteria:
- [ ] Computation is deterministic — same input always produces the same score.
- [ ] `score` is written only when `scoring_status = scorable_with_score`; `null` otherwise (never `0`).
- [ ] No LLM call anywhere in this computation path.

Testing Notes:
- Reproducibility test (§23 of scoring spec) — same evidence, same methodology version, materially the same score.

Result:
- Human-confirmed provisional scope added (2026-08-06), narrower than a resolution of BLK-10: `SymmetryOnlyScoringFormula` (`feature_scoring.py`) computes a real 0-100 score only from a normalized `symmetry_score` signal (self-referential, no invented ideal proportion needed). Every proportion-ratio feature still raises `ScoringFormulaUnavailableError` — downgraded to `insufficient_evidence` by the orchestrator's existing handling, never a fabricated number — since scoring those would require inventing an implicit ideal-proportions model (the excluded golden-ratio/beauty-score framing, `PHASE2_REQUIREMENTS_ANALYSIS.md` §11). `UnconfiguredScoringFormula` remains available; `service.py::_run_phase2_scoring_stage` now injects `SymmetryOnlyScoringFormula` into the live pipeline — in practice only `cheeks` (the one feature routing a `symmetry_score` signal, `phase2_pipeline.FEATURE_SIGNAL_SOURCES`) receives a real score today.
- Tests: `tests/modules/analysis/test_feature_scoring.py::TestSymmetryOnlyScoringFormula`, `tests/modules/analysis/test_phase2_scoring_pipeline.py::TestSymmetryOnlyProvisionalPipeline`, `tests/modules/analysis/test_analysis_service_phase2_cv_stage.py` (end-to-end).

Blockers:
- BLK-10 (final per-feature scoring formulas, weights, normalization — RV-01/§26/§28) — unresolved for every feature except the provisional symmetry-based case above.

---

### P2-SCORE-004 — Feature confidence computation

Priority: P0
Status: ⛔ Blocked
Depends On: P2-SCORE-002

Source:
- `PHASE2_SCORING_SPEC.md` §15 (Confidence Model)

Objective:
Implement the deterministic confidence computation, kept structurally separate from the score value itself.

Implementation Status:
Interface/pipeline stage may proceed — the confidence-derivation function's inputs (image quality, pose-angle accuracy, landmark-detection confidence, usable-view count, cross-view agreement, feature-specific stability) and its structural separation from `score` can be scaffolded.

Final Configuration:
⛔ Blocked by BLK-14 (RV-09) — confidence-level numeric thresholds are not defined upstream; this task does not invent or hardcode them.

Implementation Scope:
- Confidence derivation from image quality, pose-angle accuracy, landmark-detection confidence, number of usable views, cross-view agreement, feature-specific stability considerations, with thresholds supplied as configuration.
- Confidence-level numeric thresholds are not defined upstream (register BLK-14 — RV-09) and are not invented by this task.

Acceptance Criteria:
- [ ] `confidence` is always a value structurally distinct from `score` (never merged into one field).
- [ ] A feature can have a moderate score with high confidence and a moderate score with low confidence, both representable and distinguishable.

Testing Notes:
- Unit test asserting `score` and `confidence` are independently settable in test fixtures.

Result:
- Human-confirmed provisional scope added (2026-08-06), narrower than a resolution of BLK-14: `HeuristicConfidenceStrategy` (`feature_confidence.py`) derives High/Medium/Low from evidence-quality inputs (image quality, pose-angle reliability, weakest measurement reliability, usable-view count, cross-view agreement) — an evidence-quality assessment, never an aesthetic judgment, so a reasonable provisional heuristic here carries none of the golden-ratio/beauty-score risk the scoring-formula problem (BLK-10) does. Exact numeric thresholds remain open; this is a swappable default. `UnconfiguredConfidenceStrategy` remains available; `service.py::_run_phase2_scoring_stage` now injects `HeuristicConfidenceStrategy`.
- Tests: `tests/modules/analysis/test_feature_confidence.py::TestHeuristicConfidenceStrategy`.

Blockers:
- BLK-14 (confidence-level numeric thresholds — RV-09) — exact thresholds remain unresolved; a provisional heuristic now runs in the live pipeline.

---

### P2-SCORE-005 — Overall score aggregation

Priority: P0
Status: ⛔ Blocked
Depends On: P2-SCORE-003, P2-SCORE-004

Source:
- `PHASE2_SCORING_SPEC.md` §13; `PHASE2_ARCHITECTURE.md` §10.6

Objective:
Implement overall-score aggregation drawing only from features meeting the numeric-scoring bar and determined relevant to harmony/symmetry/proportions/feature balance — not automatically all numerically scorable features.

Implementation Status:
Interface/pipeline stage may proceed — the aggregation function's structure, reading `overall_score_contributing_features` as an explicit input list, can be scaffolded.

Final Configuration:
⛔ Blocked by BLK-12 (RV-16, RV-08) — the relevance/weighting determination is not defined upstream; this task does not invent or hardcode a weighting scheme or a default equal-weighting assumption.

Implementation Scope:
- Aggregation function reading `overall_score_contributing_features` as its explicit input list (not assumed to be all eleven, or even all numerically scorable features).
- No default equal-weighting is assumed; weighting scheme is not defined upstream (register BLK-10/BLK-12) and is not invented by this task.

Acceptance Criteria:
- [ ] `overall_score_contributing_features` is populated with exactly the features that fed the aggregation for that analysis.
- [ ] Aggregation never silently includes a `structurally_non_scorable` or `scorable_insufficient_evidence` feature.

Testing Notes:
- Reproducibility test at the overall-score level.

Result:
- Human-confirmed provisional scope added (2026-08-06), explicitly overriding this task's own "no default equal-weighting is assumed" guidance by direct authorization, narrower than a resolution of BLK-12: `EqualWeightOverallAggregation` (`overall_score.py`) averages, with equal weight, exactly whichever features a real `FeatureScoringFormula` actually produced a score for (today, via `SymmetryOnlyScoringFormula`, that's `cheeks` alone in practice) — it never assumes "all eleven" or "all numerically scorable" beyond what actually got scored. `UnconfiguredOverallAggregation` remains available; `service.py::_run_phase2_scoring_stage` now injects `EqualWeightOverallAggregation`.
- Tests: `tests/modules/analysis/test_overall_score.py::TestEqualWeightOverallAggregation`.

Blockers:
- BLK-12 (overall-score relevance/weighting determination — RV-16, RV-08) — unresolved; a provisional equal-weighting now runs in the live pipeline pending real calibration.

---

### P2-SCORE-006 — Overall confidence computation

Priority: P0
Status: ⛔ Blocked
Depends On: P2-SCORE-005

Source:
- `PHASE2_SCORING_SPEC.md` §8 (pipeline stage: Overall Confidence Computation)

Objective:
Implement the deterministic overall-confidence computation, aggregating contributing features' individual confidence.

Implementation Status:
Interface/pipeline stage may proceed — the aggregation function's structure over contributing features' confidence values can be scaffolded.

Final Configuration:
⛔ Blocked by BLK-14 (RV-09) — confidence-level numeric thresholds feeding this aggregation are not defined upstream; this task does not invent or hardcode them.

Implementation Scope:
- Aggregation function over the contributing features' confidence values.

Acceptance Criteria:
- [ ] `overall_confidence` is independently derived from, and never equal by construction to, `overall_score`.

Testing Notes:
- Unit test with synthetic contributing-feature confidence values.

Result:
- Human-confirmed provisional scope added (2026-08-06): `AverageOverallConfidence` (`overall_confidence.py`) averages contributing features' ranked confidence levels (Low=0/Medium=1/High=2), rounded to the nearest level — independently derived from `overall_score` (a separate function over separate inputs), never merged. `UnconfiguredOverallConfidence` remains available; `service.py::_run_phase2_scoring_stage` now injects `AverageOverallConfidence`.
- Tests: `tests/modules/analysis/test_overall_confidence.py::TestAverageOverallConfidence`.

Blockers:
- BLK-14 (confidence thresholds — RV-09) — exact thresholds remain unresolved; a provisional aggregation now runs in the live pipeline.

---

### P2-SCORE-007 — Scoring persistence (write path to `facial_analyses`)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-005, P2-SCORE-006, P2-DB-008

Source:
- `PHASE2_DATABASE.md` §8–§10; `PHASE2_ARCHITECTURE.md` §11, ADR-P2-04

Objective:
Implement the write path persisting `overall_score`, `overall_confidence`, `overall_score_contributing_features`, `scoring_version`, and `feature_scores` to `facial_analyses`, structurally isolated from the LLM's write path (`analysis_content`).

Implementation Scope:
- Scoring engine writes only its own columns/JSONB; no code path allows `analysis_content` (LLM output) to write to `feature_scores`/`overall_score`.
- Uses the P2-DB-008 write-time validator.

Acceptance Criteria:
- [ ] Scoring write path and LLM write path are structurally distinct (verified by code review / route inventory).
- [ ] `scoring_version` populated on every write.

Testing Notes:
- Integration test confirming no shared function/service writes both `analysis_content` and `feature_scores`.

Result:
- Found already implemented (status corrected 2026-08-06, doc was stale): `FacialAnalysisRepository.save_phase2_scoring_results` (`backend/app/modules/analysis/repository.py`) writes `feature_scores`/`overall_score`/`overall_confidence`/`overall_score_contributing_features`/`scoring_version` only — a structurally separate write path from `analysis_content` (the LLM/enrichment path), which no shared function touches. Called from `service.py::_run_phase2_scoring_stage`, wired to run automatically immediately after the Phase 5 CV stage saves `measurements` (`_run_phase2_cv_stage` → `_run_phase2_scoring_stage`).
- Tests: `tests/modules/analysis/test_analysis_repository_phase2_scoring.py`, `tests/modules/analysis/test_analysis_service_phase2_cv_stage.py`.

Blockers:
- None

---

### P2-SCORE-008 — Scoring versioning / reproducibility (no silent recalculation)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-007

Source:
- `PHASE2_DATABASE.md` §11; `PHASE2_SCORING_SPEC.md` §23–§24

Objective:
Confirm no background job or trigger ever recalculates/overwrites a previously-written `scoring_version`/`overall_score`/`feature_scores` when methodology evolves.

Implementation Scope:
- Code/architecture review confirming no recalculation path exists; a user wanting a newer-methodology score must use "Start New Analysis."

Acceptance Criteria:
- [ ] No scheduled job, trigger, or endpoint can mutate an existing analysis's scoring fields after initial write.

Testing Notes:
- Regression test: advance `scoring_version` in configuration, re-run the pipeline against a new analysis, confirm the old analysis's stored values are untouched.

Result:
- Found already implemented (status corrected 2026-08-06, doc was stale): `save_phase2_scoring_results` raises `AnalysisAlreadyScoredError` (`repository.py`) if scoring fields are already populated on the row, and `service.py::_run_phase2_scoring_stage` treats that as a no-op re-entry, never a silent overwrite — no scheduled job or endpoint recalculates a previously-written score. `scoring_version` is additionally now composed from the actual strategies that ran (2026-08-06, this session — `phase2_scoring_pipeline.py`, mirroring `fusion_version`'s existing precedent), not a single hardcoded label, so a methodology change is distinguishable per-row by construction.
- Tests: `tests/modules/analysis/test_analysis_repository_phase2_scoring.py` (`AnalysisAlreadyScoredError` cases), `tests/modules/analysis/test_phase2_scoring_pipeline.py::TestSymmetryOnlyProvisionalPipeline::test_scoring_version_reflects_the_injected_strategies_not_the_unconfigured_default`.

Blockers:
- None

---

### P2-SCORE-009 — API exposure of scoring fields (score/confidence separation, null-never-zero)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-007, P2-API-008

Source:
- `PHASE2_API_SPEC.md` §15–§16

Objective:
Expose `scoring` in `GET /reports/{id}` (full, post-payment) and `overall_score`/`overall_confidence` in `GET /analysis/{id}.preview` (pre-payment), exactly matching the documented shape.

Implementation Scope:
- Wire the persisted scoring fields into both response shapes per `PHASE2_API_SPEC.md` §15.2/§13.1.
- `signals`, `measurements_used`, `poses_used`, `explanation_inputs` are internal-only, never returned to the client.

Acceptance Criteria:
- [ ] `score: null` is returned as JSON `null`, never `0`, for any non-`scorable_with_score` feature.
- [ ] Internal traceability fields never appear in the API response.

Testing Notes:
- Response-shape snapshot test against `PHASE2_API_SPEC.md` §15.2's example.

Result:
- Found already implemented (status corrected 2026-08-06, doc was stale): `GET /reports/{id}` (`report/router.py`) embeds `scoring` — via `feature_scores.to_public_view`, which strips `signals`/`measurements_used`/`poses_used`/`explanation_inputs` — only when `analysis.feature_scores is not None` (i.e. post-payment and post-scoring), never a partial/null placeholder pre-payment. `GET /analysis/{id}` (`analysis/router.py`) embeds `overall_score`/`overall_confidence`/`scoring_version` in `preview` for a Phase 2 analysis with a computed `overall_score`. `null` scores serialize as JSON `null` throughout (`build_feature_score`'s hard rule).

Blockers:
- None

---

### P2-SCORE-CAL-001 — Calibration: overall-score aggregation weights and feature relevance

Priority: P0
Status: 🔴 Decision Required
Depends On: P2-SCORE-005

Source:
- `PHASE2_SCORING_SPEC.md` §26 RV-08, RV-16

Objective:
Determine, per RV-08 (weighting) and RV-16 (relevance), which numerically scorable features actually contribute to the overall score and with what relative weighting.

Implementation Scope:
- Joint product/technical calibration exercise once per-feature scorability (P2-SCORE-CAL-002) is resolved.

Acceptance Criteria:
- [ ] Documented, approved list of overall-score-contributing features and their weighting approach.

Testing Notes:
- This is a research/calibration task, not a code task; its output feeds P2-SCORE-005's configuration.

Blockers:
- BLK-12 — this task is the resolution path for BLK-12.

---

### P2-SCORE-CAL-002 — Calibration: per-feature numeric scorability determination (Hair, Skin, Ears flagged)

Priority: P0
Status: 🔴 Decision Required
Depends On: P2-CV-CAL-001

Source:
- `PHASE2_SCORING_SPEC.md` §26 RV-15; `PHASE2_ARCHITECTURE.md` §10.3, §29

Objective:
Formally validate and record, per feature, whether a validated, responsible, reproducible numeric scoring methodology exists at all — Hair, Skin, and Ears are flagged as likely candidates for `structurally_non_scorable`, not a decided outcome.

Implementation Scope:
- Complete RV-05 (Skin), RV-06 (Hair), RV-07 (Ears) validation work, and equivalent validation for the remaining eight features.
- Record a scorable/not-yet-scorable determination per feature.

Acceptance Criteria:
- [ ] All eleven features have a recorded, documented scorability determination.
- [ ] Hair/Skin/Ears outcome is based on actual validation work, not assumed.

Testing Notes:
- Validation methodology per `PHASE2_SCORING_SPEC.md` §26 RV-05/06/07 (multi-lighting testing for Skin; hairstyle/texture range testing for Hair; occlusion testing for Ears).

Blockers:
- BLK-11 — this task is the resolution path for BLK-11.

---

### P2-SCORE-CAL-003 — Calibration: score range/scale and insufficient-evidence presentation

Priority: P0
Status: 🔴 Decision Required
Depends On: None

Source:
- `PHASE2_SCORING_SPEC.md` §14, §16, §27 items 1–2

Objective:
Obtain product confirmation of the score scale (0–100 recommended, not confirmed) and the insufficient-evidence feature-score presentation behavior.

Implementation Scope:
- Route both open product decisions to the product owner/client for confirmation.

Acceptance Criteria:
- [ ] Score scale confirmed and documented.
- [ ] Insufficient-evidence presentation behavior confirmed and documented.

Testing Notes:
- N/A (decision-routing task) — feeds P2-RPTUI tasks in Phase 8 once resolved.

Blockers:
- BLK-09 (score range/scale), BLK-17 (insufficient-evidence presentation — RV-11)

---

## 13. Phase 7 — Report Generation Data Pipeline

**Goal:** Assemble report-generation inputs (questionnaire, evidence, scores, poses) into the LLM narrative-generation call, per `PHASE2_REPORT_TEMPLATE.md`/`PHASE2_REPORT_DATA_MAPPING.md`'s data flow — not prompt text itself.

### P2-RPT-001 — Questionnaire context assembly for the narrative prompt

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: None

Source:
- `PHASE2_REPORT_TEMPLATE.md` §22; `PHASE2_REPORT_DATA_MAPPING.md` §3.1, §21

Objective:
Assemble the unchanged `questionnaire_responses.responses` data as narrative/personalization context for the LLM, without it ever becoming a measurement/scoring input.

Implementation Scope:
- Read path from `questionnaire_responses` into the narrative-generation call's context payload.

Acceptance Criteria:
- [ ] Questionnaire context reaches the LLM call unchanged in source (no new field invented).
- [ ] Code review confirms questionnaire data never reaches the scoring engine's input path (P2-SCORE-001–006).

Testing Notes:
- Unit test asserting the scoring engine module has no import/dependency on questionnaire data.

Result:
- Implemented `assemble_questionnaire_context` in `backend/app/modules/report/phase2_context.py` — returns `questionnaire_responses.responses` unchanged (defensive copy only). `app.modules.analysis.phase2_scoring_pipeline` has no import of this module or of `report.phase2_context`, confirming no scoring-engine dependency.
- Tests: `backend/tests/modules/report/test_phase2_context.py::TestAssembleQuestionnaireContext`.

Blockers:
- None

---

### P2-RPT-002 — Structured measurement/evidence context assembly

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-CV-006

Objective:
Assemble the fused evidence (from `facial_analyses.measurements`) into narrative-ready context, per feature.

Source:
- `PHASE2_ARCHITECTURE.md` §11; `PHASE2_REPORT_DATA_MAPPING.md` §21 (LLM Input Allowlist)

Implementation Scope:
- Read path from `measurements` JSONB into per-feature narrative context.
- Per the LLM Input Allowlist (§21): pass `explanation_inputs`/`measurements_used`/`signals`, not the raw `measurements` JSONB directly, per the conservative assumption documented there (register BLK-18).

Acceptance Criteria:
- [ ] Narrative context assembly reads only from the allowlisted fields.

Testing Notes:
- Unit test asserting raw `measurements` is not passed directly to the LLM call without going through `explanation_inputs`.

Result:
- Implemented `assemble_evidence_context` in `backend/app/modules/report/phase2_context.py` — reads only `signals`/`measurements_used`/`explanation_inputs` from a `feature_scores.<feature>` entry; never touches `facial_analyses.measurements` (the raw JSONB is not imported or referenced anywhere in this module).
- Tests: `backend/tests/modules/report/test_phase2_context.py::TestAssembleEvidenceContext` (`test_reads_only_allowlisted_fields` explicitly asserts `score`/`scoring_status`/`poses_used` never leak into the evidence context).
- BLK-18 remains open per the register — this task still follows the conservative allowlist-only default, not a resolution of the blocker.

Blockers:
- BLK-18 (whether raw `measurements` JSONB is a confirmed direct LLM input — not confirmed either way upstream; this task follows the conservative default)

---

### P2-RPT-003 — Score context assembly (score/confidence/status per feature)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-007

Source:
- `PHASE2_REPORT_DATA_MAPPING.md` §9–§10; `PHASE2_REPORT_TEMPLATE.md` §8–§9

Objective:
Assemble `feature_scores`/`overall_score`/`overall_confidence`/`scoring_status` as read-only narrative context.

Implementation Scope:
- Read path from `facial_analyses.feature_scores`/`overall_score` into narrative context, explicitly read-only (no write path back to scoring).

Acceptance Criteria:
- [ ] Score/confidence remain structurally separate fields throughout the assembled context.
- [ ] `score: null` is passed through as null, never converted to a placeholder before reaching the LLM.

Testing Notes:
- Unit test verifying the narrative-generation call cannot write to `feature_scores`.

Result:
- Implemented `assemble_score_context`/`assemble_overall_score_context` in `backend/app/modules/report/phase2_context.py` — pure read functions returning new dicts, no reference back to the ORM row or `feature_scores`/`overall_score`, so there is structurally no write path.
- `score: null` is passed through unchanged (verified: `test_null_score_stays_null_never_becomes_a_placeholder`, `test_null_overall_score_stays_null`).
- Tests: `backend/tests/modules/report/test_phase2_context.py::TestAssembleScoreContext`, `TestAssembleOverallScoreContext`.

Blockers:
- None

---

### P2-RPT-004 — Relevant-pose context assembly (evidence traceability inputs)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-CV-004

Source:
- `PHASE2_REPORT_TEMPLATE.md` §17; `PHASE2_REPORT_DATA_MAPPING.md` §21

Objective:
Assemble, per feature, which of the seven poses actually contributed usable evidence (`poses_used`), for the traceability-sentence generation rule.

Implementation Scope:
- Read path from `feature_scores.<feature>.poses_used` / `measurements[].source_poses` into narrative context.

Acceptance Criteria:
- [ ] Every feature section's narrative context includes its contributing pose list.

Testing Notes:
- Unit test verifying pose references in generated narrative context match the actual `poses_used` for that feature.

Result:
- Implemented `assemble_pose_context` in `backend/app/modules/report/phase2_context.py` — reads `feature_scores.<feature>.poses_used`.
- Tests: `backend/tests/modules/report/test_phase2_context.py::TestAssemblePoseContext`; pose-reference matching verified end-to-end in `test_phase2_feature_narrative.py::TestVerifyEvidenceTraceability` (P2-RPT-009).

Blockers:
- None

---

### P2-RPT-005 — Feature-by-feature prompt/context assembly (all eleven, always present)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-001 through P2-RPT-004

Source:
- `PHASE2_REPORT_TEMPLATE.md` §13.1, §24; `PHASE2_REPORT_DATA_MAPPING.md` §29

Objective:
Assemble the per-feature narrative-generation call for all eleven feature areas, always present regardless of scoring/questionnaire outcome.

Implementation Scope:
- Orchestration loop over the fixed eleven features, invoking the narrative generation call once per feature with its assembled context (P2-RPT-001–004).

Acceptance Criteria:
- [ ] All eleven feature sections are generated for every completed Phase 2 analysis, with no feature silently skipped.

Testing Notes:
- Integration test confirming eleven feature-section outputs for a sample analysis.

Result:
- Implemented `assemble_feature_narrative_contexts` and `generate_feature_narratives` in `backend/app/modules/report/phase2_feature_narrative.py`. The orchestrator loops over the fixed `REPORT_FEATURES` tuple unconditionally, so all eleven are always assembled regardless of `feature_scores` completeness (verified with `feature_scores=None` and with an individually-missing feature key). `generate_feature_narratives` invokes the injected `SupportsGenerate.generate()` once per feature with one bounded retry, never raising — a single feature's failure degrades to `None` for that feature only.
- Scope note (per this phase's own goal statement, "data flow, not prompt text itself"): the default prompt serializer is a minimal, allowlist-respecting placeholder for exercising the orchestration mechanics — the approved report copy/wording (`PHASE2_REPORT_TEMPLATE.md`) is not implemented here; callers inject their own `prompt_builder`.
- Tests: `backend/tests/modules/report/test_phase2_feature_narrative.py::TestAssembleFeatureNarrativeContexts`, `TestGenerateFeatureNarratives`.

Blockers:
- None

---

### P2-RPT-006 — Overview/summary synthesis assembly

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-005

Source:
- `PHASE2_REPORT_TEMPLATE.md` §7–§8

Objective:
Assemble the Introduction/Overview narrative context (multi-pose evidence basis statement, score/confidence vocabulary where scoring is present, questionnaire personalization statement).

Implementation Scope:
- Overview-level context assembly distinct from per-feature context (§7's synthesis rule — never verbatim questionnaire repetition).

Acceptance Criteria:
- [ ] Overview narrative context includes the "multiple validated facial views" statement required by §7.2.

Testing Notes:
- Content-shape test verifying required overview statements are present in the assembled context.

Result:
- Implemented `assemble_overview_context` in `backend/app/modules/report/phase2_overview_narrative.py`. `MULTI_POSE_EVIDENCE_STATEMENT` contains the exact substring "multiple validated facial views" required by Template §7.2; `REPORT_FEATURE_AREAS_STATEMENT` names all eleven feature areas. Distinct from per-feature context assembly (own module).
- Tests: `backend/tests/modules/report/test_phase2_overview_narrative.py`.

Blockers:
- None

---

### P2-RPT-007 — Recommendation content assembly (tiered, non-clinical)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-005

Source:
- `PHASE2_REPORT_TEMPLATE.md` §19; `PHASE2_REQUIREMENTS_ANALYSIS.md` §13

Objective:
Assemble recommendation-generation context reusing the existing three-tier priority system (Priority/Recommended/Consider), with no new tier introduced.

Implementation Scope:
- Recommendation context assembly per feature, feeding the existing tiering logic unchanged.

Acceptance Criteria:
- [ ] No fourth tier or clinical-framing recommendation category is introduced.

Testing Notes:
- Content-shape test against the existing three-tier structure.

Result:
- Implemented `assemble_recommendation_context`/`assemble_recommendation_contexts` in `backend/app/modules/report/phase2_recommendation_narrative.py`. `RECOMMENDATION_TIERS = ("priority", "recommended", "consider")` — exactly the existing Phase 1 three tiers, no fourth added. The assembly function does not itself decide whether a recommendation is warranted (fabrication-avoidance is left to the narrative-generation step, per §19.5).
- Tests: `backend/tests/modules/report/test_phase2_recommendation_narrative.py`.

Blockers:
- None

---

### P2-RPT-008 — Closing synthesis assembly (four fixed categories)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-005, P2-RPT-007

Source:
- `PHASE2_REPORT_TEMPLATE.md` §21

Objective:
Assemble Closing Summary context reusing Phase 1's four fixed categories (Key Takeaways, Strengths, Areas for Improvement, Next Steps), now optionally informed by scoring as one signal.

Implementation Scope:
- Closing-summary context assembly, unchanged category structure.

Acceptance Criteria:
- [ ] Exactly four categories, unchanged names, present in every Phase 2 report.

Testing Notes:
- Content-shape test against the fixed category list.

Result:
- Implemented `assemble_closing_context` in `backend/app/modules/report/phase2_closing_narrative.py`. `CLOSING_SUMMARY_CATEGORIES = ("key_takeaways", "strengths", "areas_for_improvement", "next_steps")` — exactly four, unchanged names from Phase 1. Carries `overall_score_context` through as one signal; introduces no ranking/weighting logic itself.
- Tests: `backend/tests/modules/report/test_phase2_closing_narrative.py`.

Blockers:
- None

---

### P2-RPT-009 — Evidence traceability enforcement (narrative-to-pose linkage)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-004, P2-RPT-005

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §10 ("clear traceability"); `PHASE2_REPORT_TEMPLATE.md` §17

Objective:
Verify every generated feature-section finding is traceable to the pose(s) that support it, per the confirmed traceability requirement.

Implementation Scope:
- Post-generation validation step checking each feature section references at least one pose from its assembled `poses_used` context.

Acceptance Criteria:
- [ ] Every generated feature section includes at least one pose-evidence reference.

Testing Notes:
- Automated content-shape check against generated output for a sample analysis.

Result:
- Implemented `verify_evidence_traceability` in `backend/app/modules/report/phase2_feature_narrative.py` — checks each feature's generated narrative text for a case-insensitive reference to at least one of its assembled `poses_used`. A feature with no `poses_used` (not yet scored) trivially passes, since there is nothing to trace to; a feature with `poses_used` but no/empty generated narrative fails.
- Tests: `backend/tests/modules/report/test_phase2_feature_narrative.py::TestVerifyEvidenceTraceability`.

Blockers:
- None

---

### P2-RPT-010 — Null/missing-data graceful degradation in the data pipeline

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-002, P2-RPT-003

Source:
- `PHASE2_REPORT_DATA_MAPPING.md` §20; `REPORT_TEMPLATE.md` §12 (governing principle)

Objective:
Implement the "missing evidence reduces specificity, not increases speculation" behavior throughout the data-assembly layer — for a missing score, missing derived evidence, or a designed questionnaire skip.

Implementation Scope:
- Graceful-degradation handling per the `PHASE2_REPORT_DATA_MAPPING.md` §20 null/missing/optional-data matrix.
- Distinguish a designed questionnaire branch-skip from genuinely missing data (Phase 1 principle, carried forward).

Acceptance Criteria:
- [ ] No fabricated content is ever produced for a missing input at the data-assembly layer.
- [ ] A designed questionnaire skip is never treated as an error condition.

Testing Notes:
- Test each row of the §20 matrix against the assembly layer's actual behavior.

Result:
- Implemented `backend/app/modules/report/phase2_null_handling.py`: `narrative_score_state` classifies `scoring_status` into the three distinguishable states (scorable / structurally_non_scorable / insufficient_evidence / unknown) without ever collapsing B and C; `is_questionnaire_field_present` treats a missing key or an explicit `None` value as "absent, not an error" (covers the designed-branch-skip row of the §20 matrix); `has_derived_evidence` treats an absent/empty derived-asset list as a normal state, never a failure.
- The rest of the §20 matrix (null score never renders as `0`, missing confidence never gets a placeholder badge) is exercised structurally by the context-assembly functions themselves (P2-RPT-002/003 tests) rather than duplicated here.
- Tests: `backend/tests/modules/report/test_phase2_null_handling.py`.

Blockers:
- None

---

### P2-RPT-011 — Legacy/Phase 2 branching in the data pipeline

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-DB-012

Source:
- `PHASE2_REPORT_DATA_MAPPING.md` §1, §19

Objective:
Implement the `capture_model`-driven branch: a legacy row uses the unmodified Phase 1 data-mapping/assembly path in full; a Phase 2 row uses this Phase's assembly path in full — never a hybrid.

Implementation Scope:
- Single discriminator check at the top of the data-assembly pipeline routing to one path or the other.

Acceptance Criteria:
- [ ] No code path partially applies both mapping systems to the same analysis.
- [ ] A legacy analysis's assembled data remains functionally and contractually backward compatible with the approved Phase 1 behavior, preserving the same required fields, values, semantics, and user-visible behavior for legacy analyses.

Testing Notes:
- Regression test comparing legacy-path output before and after this task's changes.

Result:
- Implemented `assemble_report_narrative_context` in `backend/app/modules/report/phase2_report_pipeline.py` — a single `derive_capture_model(analysis)` check at the top: returns `None` for `capture_model: legacy` (callers keep using the existing, unmodified `report.enrichment.enrich_analysis_content` path — this module makes no change to `report/service.py` or `report/enrichment.py`) and a fully assembled `Phase2ReportContext` for `capture_model: phase2`. No branch partially applies both systems.
- Note: this task's own scope is the data-pipeline discriminator only. Wiring `Phase2ReportContext` into the live report-rendering/PDF request path is Phase 8 (Enriched Report UI) / Phase 13 (PDF Generation) work — `PHASE2_TASKS.md` §27 Milestone C groups Phase 7+8+9 together for exactly this reason. `report/service.py` is intentionally untouched by this task.
- Tests: `backend/tests/modules/report/test_phase2_report_pipeline.py` (real DB rows via `db_session`, covering a legacy row → `None`, a phase2 row with full scoring → complete context, and a phase2 row with no scoring yet → all eleven features still present with null state).

Blockers:
- None

---

## 14. Phase 8 — Enriched Report UI

**Goal:** Web rendering of the enriched Phase 2 report: cover through closing summary, radar chart, seven-pose evidence, all eleven feature sections, locked/unlocked states.

### P2-RPTUI-001 — Report cover, disclaimer, introduction rendering

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-006

Source:
- `PHASE2_REPORT_TEMPLATE.md` §5–§7; `PHASE2_REPORT_DESIGN_SPEC.md` §4.1 items 1–3

Objective:
Render the cover, disclaimer, and introduction sections, reusing Phase 1's unchanged design/content for disclaimer, extended cover/introduction content per §5.2/§7.2.

Implementation Scope:
- Cover: title, user identity, generation date, brand — never a score/finding.
- Disclaimer: standing, non-AI-generated copy (exact wording pending legal sign-off, register BLK-23).
- Introduction: multi-pose evidence statement, eleven-feature-area statement, score/confidence vocabulary where present.

Acceptance Criteria:
- [ ] Cover never displays a score, confidence label, or finding (per §5.4).
- [ ] Introduction includes the "multiple validated facial views" statement.

Testing Notes:
- Snapshot test against the section content rules in §5–§7.

Result:
- Implemented `frontend/src/components/report/ReportCover.tsx` — cover (brand/title/date, never a score/finding), disclaimer (`DISCLAIMER_TEXT`/`CONFIDENTIALITY_NOTE` reused verbatim from `report/pdf_generator.py`'s `_DISCLAIMER_TEXT`/`_CONFIDENTIALITY_NOTE`, BLK-23 unresolved so copy is unchanged, not rewritten), and introduction (capture-model-aware: the Phase 2 branch contains the exact "multiple validated facial views" statement and names all eleven feature areas; the legacy branch is Phase 1's unchanged intro copy). Wired into `ReportView.tsx`, rendered only when a Phase 2 signal (`scoring`/`visual_evidence`/`capture_model`) is present.
- Tests: `frontend/src/components/report/__tests__/ReportCover.test.tsx` (4 tests — no score/confidence on the cover, phase2 vs. legacy intro branching, disclaimer presence).

Blockers:
- None

---

### P2-RPTUI-002 — Overall score presentation (pre- and post-payment)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-009

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §6; `PHASE2_API_SPEC.md` §22.1

Objective:
Render the overall score/confidence, visible pre-payment (from `GET /analysis/{id}.preview`) and post-payment (from `GET /reports/{id}.scoring`), never labelled as a beauty/attractiveness score.

Implementation Scope:
- Score/confidence display component reused across preview and full report contexts.
- Confidence, where shown, rendered as a qualitative label only, never a numeric percentage.

Acceptance Criteria:
- [ ] Pre-payment view shows overall score without exposing feature-level detail.
- [ ] No beauty/attractiveness/golden-ratio/medical/health framing appears anywhere near the score.

Testing Notes:
- Visual/content review against `PHASE2_REQUIREMENTS_ANALYSIS.md` §11's confirmed exclusions.

Result:
- Implemented `frontend/src/components/report/OverallScoreCard.tsx` — score and confidence render as two visually separate elements (never merged, never a percentage suffix), a `locked` variant renders a blurred placeholder with zero underlying data, and a `null`/`undefined` score (legacy/edge case) renders nothing rather than a blank card (§6.2). Reused in `ReportView.tsx`'s Overview area (the confirmed real usage — post-payment); the component is generic enough to also serve `GET /analysis/{id}.preview`'s pre-payment fields once/if a UI surface for that moment is added (this app's actual flow pays before generation completes, so `preview.overall_score` and `is_unlocked` become true at effectively the same moment today — `AnalysisPreviewContent` was still extended with the optional `overall_score`/`overall_confidence`/`scoring_version` fields to match the confirmed API contract).
- Tests: `frontend/src/components/report/__tests__/OverallScoreCard.test.tsx` (4 tests).

Blockers:
- BLK-09 (score scale) — component built to render any bounded scale, pending final confirmation.

---

### P2-RPTUI-003 — Feature-level score/confidence rendering (three-state)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-009

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §10; `PHASE2_REPORT_TEMPLATE.md` §9.3

Objective:
Render each feature section's score slot in one of three distinguishable states: scorable-with-score, structurally-non-scorable, scorable-insufficient-evidence — never a fabricated numeric placeholder for the latter two.

Implementation Scope:
- Score-slot component reading `scoring_status` and branching rendering accordingly.
- Exact copy for the two non-numeric states remains open (register BLK-17); component built with a copy slot pending confirmation.

Acceptance Criteria:
- [ ] `score: null` never renders as `0`, an empty bar collapsing to zero, or any numeric stand-in.
- [ ] The two non-numeric states are visually/textually distinguishable from each other.

Testing Notes:
- Component test for all three states plus the null-never-zero assertion.

Result:
- Implemented `frontend/src/components/report/FeatureScoreSlot.tsx`, keyed off the enum values actually implemented server-side (`backend/app/modules/analysis/feature_scores.py::SCORING_STATUSES` — `scorable_with_score` / `not_scorable` / `insufficient_evidence` — not the illustrative strings in `PHASE2_API_SPEC.md` §15.2's example). `score: null` never renders as `0`; the two non-numeric states use distinct copy (`NOT_SCORABLE_LABEL`/`INSUFFICIENT_EVIDENCE_LABEL`, exported as a copy slot pending BLK-17). Wired into `FeatureSection.tsx`'s header, replacing the legacy score span only when a `scoreEntry` prop is supplied — legacy Phase 1 rendering (no `scoreEntry`) is untouched.
- Tests: `frontend/src/components/report/__tests__/FeatureScoreSlot.test.tsx` (4 tests) plus two dedicated cases in `FeatureSection.test.tsx`.

Blockers:
- BLK-17 (insufficient-evidence/non-scorable presentation wording — RV-11, §27 items 2/4)

---

### P2-RPTUI-004 — Radar/harmony chart component (locked and unlocked states)

Priority: P1
Status: ✅ Complete (2026-08-06)
Depends On: P2-SCORE-009

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §7; `PHASE2_API_SPEC.md` §17

Objective:
Render the radar/harmony chart as a pure presentation of `scoring.feature_scores` — the chart never computes a score itself.

Implementation Scope:
- Chart component consuming `feature_scores` directly; per-axis rendering keyed off `scoring_status` (omitted or "unavailable" axis for non-numeric states, never a fabricated value).
- Locked/blurred placeholder rendered pre-payment from the absence of the `scoring` object combined with `is_unlocked: false` — no partial chart data ever leaks pre-payment.
- Accessible text/tabular summary equivalent alongside the chart.

Acceptance Criteria:
- [ ] Chart never performs its own score calculation or normalization.
- [ ] No axis is fabricated for a feature lacking authoritative numeric scoring.
- [ ] Pre-payment: chart renders only a locked/blurred placeholder, no underlying data exposed.
- [ ] Accessible text-equivalent present.

Testing Notes:
- Verify chart component receives zero data when `scoring` is absent from the API response (pre-payment case).

Result:
- Implemented `frontend/src/components/report/RadarChart.tsx` — a pure presentation over a `featureScores` prop (never computes/normalizes a score itself); a `null` score is never plotted as a `0` vertex or any numeric-looking position — non-scorable/insufficient-evidence axes get a distinct hollow/dashed marker at a fixed non-numeric radius instead. An accessible text-equivalent `<table className="sr-only">` is always rendered alongside the SVG. A `locked`/data-absent variant renders a blurred placeholder circle with zero underlying feature data (no partial leak). Wired into `ReportView.tsx`'s Overview area.
- Tests: `frontend/src/components/report/__tests__/RadarChart.test.tsx` (4 tests, including a direct null-never-plotted-as-0 assertion against the accessible table).

Blockers:
- None (P1 — radar chart implementation itself is P1 per `PHASE2_PRD.md` §22; numeric scoring capability and its payment visibility are P0 and already covered by Phase 6/§12 of this document).

---

### P2-RPTUI-005 — Seven-pose evidence overview / gallery

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-006

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §8; `PHASE2_REPORT_TEMPLATE.md` §11

Objective:
Render the multi-pose evidence overview section, once, before the reader encounters feature-specific evidence subsets.

Implementation Scope:
- Gallery/overview component showing all seven original poses with captions, sourced from `visual_evidence.poses`.
- No independent per-pose mini-analysis generated here (per §11.4).

Acceptance Criteria:
- [ ] All seven poses rendered with captions naming each pose.
- [ ] No formulaic "Front image shows... Left image shows..." repetition in this section.

Testing Notes:
- Content review against §11.4's anti-repetition rule.

Result:
- Implemented `frontend/src/components/report/PoseGallery.tsx` — renders all seven pose tiles (order from `config/poses.ts::POSE_TYPES`) with pose-naming captions, each carrying the "Original Photo" category badge (P2-RPTUI-006). No independent per-pose narrative is generated here — captions only. A pose missing from the `poses` map is individually omitted, never an error. Wired into `ReportView.tsx`, rendered once before the feature sections. Pre-payment visibility follows BLK-04's conservative default: `visual_evidence` is only ever passed in when the API response actually includes it (post-payment), so the gallery simply renders nothing pre-payment today.
- Tests: `frontend/src/components/report/__tests__/PoseGallery.test.tsx` (3 tests).

Blockers:
- None (pre-payment visibility of this section is BLK-04, conservatively treated as payment-gated per the conservative default already adopted upstream).

---

### P2-RPTUI-006 — Original vs. derived vs. generated evidence labelling

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPTUI-005

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §11; `PHASE2_REPORT_TEMPLATE.md` §12

Objective:
Ensure every rendered image is captioned to distinguish original / derived / AI-generated content, never relying on visual treatment alone.

Implementation Scope:
- Caption component variants for the three categories, always textually distinguishing them.
- Exact label copy remains open (register BLK-25); component built with a copy slot.

Acceptance Criteria:
- [ ] No image renders without a category-distinguishing caption.
- [ ] An AI-generated image's caption is never textually interchangeable with an original/derived caption.

Testing Notes:
- Visual review across all three evidence categories on a sample report.

Result:
- Implemented `frontend/src/components/report/EvidenceBadge.tsx` — a persistent, textual category badge (`original` / `crop` / `annotation` / `generated`) with distinct copy per category (`EVIDENCE_CATEGORY_LABEL`, a BLK-25 copy slot) and distinct visual treatment (the `generated` category alone uses the bloom-filled "unmissable" treatment, never shared with original/derived). Used by `PoseGallery.tsx` (original) and `DerivedEvidence.tsx` (crop/annotation); the `generated` variant is defined now for Phase 10 reuse but not yet invoked (Before/After images are out of Phase 8's scope, BLK-07).
- Tests: covered via `PoseGallery.test.tsx` and `DerivedEvidence.test.tsx` (badge text asserted directly).

Blockers:
- BLK-25 (exact evidence-category label copy)

---

### P2-RPTUI-007 — Eleven feature sections (reusable template extension)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-005, P2-RPTUI-003

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §9; `PHASE2_REPORT_TEMPLATE.md` §13, §28

Objective:
Extend Phase 1's existing eleven-feature-section template with the new Phase 2 content slots (score/status, multi-angle observations, evidence references, optional derived evidence, optional Before/After), without replacing the base template.

Implementation Scope:
- Template extension per `PHASE2_REPORT_TEMPLATE.md` §28's slot list: identity, score/status context, short summary, detailed findings, evidence references, multi-angle observations (optional), derived-evidence explanation (optional), recommendations (optional, tiered), Before/After explanation (optional).

Acceptance Criteria:
- [ ] All eleven feature sections always render, regardless of scoring/evidence completeness (per §24).
- [ ] Optional slots degrade gracefully when absent — never a blank section, never an error state.

Testing Notes:
- Render all eleven sections for a sample analysis with intentionally varied data completeness across features.

Result:
- Extended `frontend/src/components/report/FeatureSection.tsx` (not replaced — every original Phase 1 prop/behavior is unchanged when the new `scoreEntry`/`derivedAssets` props are absent) with the Phase 2 slots: score/status (P2-RPTUI-003), multi-angle observations (P2-RPTUI-008, `content.multi_angle_observations`), evidence references (relevant-pose thumbnails via the report-level `PoseGallery`/feature-level `DerivedEvidence`), tiered recommendations (P2-RPTUI-010), and a Before/After explanation text slot (`content.before_after_note` — text only; actual generated images are Phase 10/BLK-07, out of scope here). All eleven sections always render (unchanged Phase 1 orchestration in `ReportView.tsx`'s `FEATURE_AREAS.map`) regardless of scoring/evidence completeness; every new slot degrades to rendering nothing (never a blank placeholder or error state) when its data is absent.
- Tests: `frontend/src/components/report/__tests__/FeatureSection.test.tsx` (7 new cases covering the Phase 2 slots) plus the original 8 legacy-behavior cases, all passing unchanged.

Blockers:
- None

---

### P2-RPTUI-008 — Multi-angle observation rendering

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPTUI-007

Source:
- `PHASE2_REPORT_TEMPLATE.md` §16

Objective:
Render multi-angle observations within a feature section where materially relevant, sourced from the assembled evidence context (P2-RPT-004).

Implementation Scope:
- Optional sub-section within the feature template, populated only when the narrative genuinely surfaces a multi-angle observation.

Acceptance Criteria:
- [ ] Section is absent (not empty/placeholder) when no multi-angle observation applies to that feature.

Testing Notes:
- Content review across features with and without multi-angle observations.

Result:
- Implemented as an optional paragraph in `FeatureSection.tsx` reading `content.multi_angle_observations` — present only when the narrative layer actually populates it, absent (not an empty/placeholder element) otherwise.
- Tests: `FeatureSection.test.tsx::"renders multi-angle observations only when present"`.

Blockers:
- None

---

### P2-RPTUI-009 — Concise summary / detailed findings split rendering

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPTUI-007

Source:
- `PHASE2_REPORT_TEMPLATE.md` §14–§15 (unchanged Phase 1 pattern)

Objective:
Render each feature section's concise summary followed by deeper detailed findings, reusing the existing Phase 1 split pattern unchanged.

Implementation Scope:
- Two-tier content rendering within the feature template, no structural change from Phase 1.

Acceptance Criteria:
- [ ] Summary/detail split renders identically in structure to Phase 1's existing pattern, now populated with Phase 2 content.

Testing Notes:
- Visual comparison against a Phase 1 legacy report's feature section.

Result:
- No structural change — `FeatureSection.tsx`'s `observations`/summary-then-body rendering (`content.observations ?? content.summary` followed by the strengths/weaknesses/recommendations blocks) is byte-for-byte the pre-existing Phase 1 pattern, now also populated by Phase 2 content through the same fields.
- Tests: covered by the pre-existing `FeatureSection.test.tsx` cases (`"renders the feature name and summary..."`, `"prefers observations over summary..."`), unchanged and still passing.

Blockers:
- None

---

### P2-RPTUI-010 — Feature-level recommendations rendering (three-tier)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-007, P2-RPTUI-007

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §13 (unchanged); `PHASE2_REPORT_TEMPLATE.md` §19

Objective:
Render feature-level recommendations using the existing three-tier system (Priority/Recommended/Consider), with Before/After content slotting into the same tiering rather than a new scheme.

Implementation Scope:
- Recommendation rendering component reused unchanged, fed by P2-RPT-007's assembled content.

Acceptance Criteria:
- [ ] No fourth tier introduced.
- [ ] No recommendation is fabricated as filler to occupy an empty template slot.

Testing Notes:
- Content review confirming a feature with no genuine recommendation renders with the tier simply absent, not filled with placeholder text.

Result:
- Implemented `RecommendationTiers` (in `FeatureSection.tsx`) reading `content.recommendation_tiers?: { priority?; recommended?; consider? }` — exactly the existing three tiers, no fourth. Renders only the tiers that actually have items; falls back to the unchanged legacy flat `content.recommendations` list when no tiered content is present (a feature never shows both). An empty/absent `recommendation_tiers` object renders nothing rather than fabricated filler.
- Tests: `FeatureSection.test.tsx::"renders tiered recommendations, never a fourth tier, and falls back to flat list when absent"`.

Blockers:
- None

---

### P2-RPTUI-011 — Optional derived evidence rendering within feature sections

Priority: P1
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPTUI-006, P2-DB-010

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §12; `PHASE2_API_SPEC.md` §19.1 (`visual_evidence.derived`)

Objective:
Render feature-specific crops/annotations where present, always traceable to their source pose, never as a standalone unsourced image.

Implementation Scope:
- Optional derived-evidence sub-section within the feature template, reading `visual_evidence.derived` filtered by feature.

Acceptance Criteria:
- [ ] Absent for one, several, or all features without failing the section, the analysis, or blocking unlock/PDF (per `PHASE2_API_SPEC.md` §19.1).
- [ ] Every rendered derived asset is captioned with its source pose.

Testing Notes:
- Render a sample report with `visual_evidence.derived` empty; confirm no broken/error UI state.

Result:
- Implemented `frontend/src/components/report/DerivedEvidence.tsx` — renders each derived asset captioned with its category badge (`crop`/`annotation`) and source pose; renders nothing (no broken/missing-image state) when the feature's asset list is absent or empty. `ReportView.tsx` groups `visual_evidence.derived` by `feature` and passes each feature's own subset into its `FeatureSection`.
- Tests: `frontend/src/components/report/__tests__/DerivedEvidence.test.tsx` (3 tests) plus `FeatureSection.test.tsx::"renders derived evidence assets passed for this feature"`.

Blockers:
- None

---

### P2-RPTUI-012 — Closing summary rendering (four categories)

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPT-008

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §14 (unchanged); `PHASE2_REPORT_TEMPLATE.md` §21

Objective:
Render the Closing Summary's four fixed categories, now optionally informed by scoring.

Implementation Scope:
- Closing summary component reused unchanged in structure.

Acceptance Criteria:
- [ ] Exactly four categories rendered, unchanged names.

Testing Notes:
- Visual comparison against Phase 1's existing Closing Summary structure.

Result:
- Implemented `frontend/src/components/report/ClosingSummary.tsx` — exactly the four fixed, unchanged category names (`key_takeaways`/`strengths`/`areas_for_improvement`/`next_steps`, matching `phase2_closing_narrative.py::CLOSING_SUMMARY_CATEGORIES`). A category with no content is simply omitted (never an empty heading); the whole component renders nothing when no `closing_summary` content exists at all. Added `ClosingSummaryContent` to `reportService.ts` and a `closing_summary` field to `ReportDetailResponse` (a new sibling field alongside `analysis_content`, not a 12th key inside it). Wired into `ReportView.tsx` after the feature sections.
- Tests: `frontend/src/components/report/__tests__/ClosingSummary.test.tsx` (3 tests).

Blockers:
- None

---

### P2-RPTUI-013 — Locked/unlocked responsive and error-state handling

Priority: P0
Status: ✅ Complete (2026-08-06)
Depends On: P2-RPTUI-002, P2-RPTUI-004

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §14 (Phase 2 locked-state treatment), §15 (accessibility), §16–§17 (print/responsive)

Objective:
Implement locked-state rendering for score/chart/Before-After distinct from the fully-locked Phase 1 report state, plus loading/error states across the enriched report UI.

Implementation Scope:
- Locked-state visual treatment for each new Phase 2 content type (score detail, chart, Before/After).
- Loading and error states for report data fetch failures.
- Responsive/mobile layout for the enriched report.

Acceptance Criteria:
- [ ] Locked-state treatment is visually distinct per content type, matching the payment matrix in `PHASE2_API_SPEC.md` §22.1.
- [ ] Report remains legible/accessible in the locked state (contrast, non-color-only signaling).

Testing Notes:
- Manual verification across locked and unlocked states for a sample Phase 2 report.

Result:
- `OverallScoreCard`/`RadarChart` each accept a `locked` prop rendering a distinct blurred/skeleton placeholder with zero underlying data — visually distinct from the fully-locked Phase 1 report Card (which is unaffected, unchanged). Loading/error states for the report page reuse the existing Phase 1 `LoadingSpinner`/`ErrorMessage` components unchanged (per this doc's own "extends, not replaces" principle) — no new loading/error UI was needed. Responsive layout uses the same `max-sm:`/`max-lg:` breakpoint conventions already established elsewhere in this codebase (`ReportView.tsx`'s new grid collapses to one column at `max-lg`; `PoseGallery`'s grid collapses to two columns at `max-sm`).
- Note: the `locked` prop is exercised directly by component tests but not yet reachable through `ReportView.tsx` today — `GET /reports/{id}`'s locked-state response currently carries no Phase 2 signal at all (`capture_model`/`scoring`/`visual_evidence` are only added once Phase 11/P2-PAY-002 wires them), so there is no data yet to distinguish a locked Phase 2 report from a locked legacy one. This is the same "easily reversible, no structural rework required" posture BLK-04 already documents elsewhere — the components are ready, dormant until Phase 11 lands.
- Tests: `locked` cases in `OverallScoreCard.test.tsx` and `RadarChart.test.tsx`.

Blockers:
- None

---

## 15. Phase 9 — Derived Evidence

**Priority context:** Feature-specific crops and geometry/annotation overlays are confirmed **P1 — valuable enhancement, exact form not fixed** (`PHASE2_REQUIREMENTS_ANALYSIS.md` §15; `PHASE2_PRD.md` §22), not required for Phase 2 P0 launch.

### P2-DERIV-001 — Feature crop generation

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-CV-006, P2-DB-010

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §10, §15; `PHASE2_ARCHITECTURE.md` §13; `PHASE2_DATABASE.md` §4.3

Objective:
Generate feature-specific crops from relevant original pose images (e.g., Eyes → eye-region crop from Front Face), persisted to `analysis_derived_assets`.

Implementation Scope:
- Crop generation per feature, per the pose-to-feature routing (P2-CV-004), writing `asset_type: 'crop'`.
- Exact crop coordinates/algorithm are implementation detail, not fixed upstream.

Acceptance Criteria:
- [x] Crop generation produces a valid `analysis_derived_assets` row with `status = 'generated'` on success, `'failed'` on failure — never blocking the base report.

Testing Notes:
- Verify crop generation failure does not affect `facial_analyses.status`.

Result:
- Implemented `app/modules/analysis/cv/derived_evidence.py::generate_derived_evidence` — deliberately self-contained (does not import `report/image_crops.py`, Phase 1's analogous single-photo crop logic) so the CV module keeps its existing one-way dependency direction (Report depends on CV, never the reverse), per `PHASE2_ARCHITECTURE.md` §13's explicit statement that crop algorithms "belong to the CV implementation." Each feature is sourced from its primary routed pose (`pose_routing.get_relevant_poses(feature)[0]` — `FRONT_FACE` for ten of the eleven features, `LEFT_PROFILE` for `ears`), using MediaPipe landmarks the same way Phase 1's crop logic does, with its own independent (simpler) per-feature bounding-box table — not required to match Phase 1's algorithm pixel-for-pixel per this task's own acceptance wording.
- Never raises: a missing primary pose, undetectable face, or degenerate geometry simply yields `(None, None)` for that feature, which the orchestrator (`derived_asset_generation.py`, P2-DERIV-003/004) persists as a `'failed'` row rather than skipping silently.
- Tests: `tests/modules/analysis/cv/test_derived_evidence.py` (9 tests).

Blockers:
- None

---

### P2-DERIV-002 — Annotation/overlay generation

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-001

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §10, §15; `PHASE2_ARCHITECTURE.md` §13

Objective:
Generate annotated/geometry-overlay evidence where useful, using the single existing annotation-overlay color convention from `REPORT_DESIGN_SPEC.md` §10 (Phase 1 Image Guidelines, unchanged).

Implementation Scope:
- Annotation generation writing `asset_type: 'annotation'` rows.

Acceptance Criteria:
- [x] Annotation overlay uses the single existing color convention, no new visual style introduced.

Testing Notes:
- Visual review against a sample crop.

Result:
- No prior Phase 1 annotation-overlay implementation existed to reuse (`REPORT_DESIGN_SPEC.md` §7.6 explicitly notes overlay markers were "anticipated but doesn't require," i.e. never built) — this is a genuinely new capability, implemented in the same `derived_evidence.py` module (`_annotate`), drawing landmark points + one measurement line over the feature's crop region.
- Reuses `report/pdf_generator.py::_ACCENT` (`#9C6B30`) as `ANNOTATION_ACCENT_COLOR` — that module's own docstring already states this codebase's chosen implementation of `REPORT_DESIGN_SPEC.md` §4/§5's "an implementation decision, chosen once here," so the annotation overlay and the PDF's chart/score accents never disagree on which color means "measurement" (§3.8/§10's "single consistent accent color" rule). The literal hex is duplicated (not imported) to avoid an Analysis→Report reverse dependency; see `derived_evidence.py`'s module docstring.
- Landmark detection is shared with crop generation (one `detect_landmarks` call per distinct source pose, cached across every feature routed to it) rather than run twice.
- Tests: covered in `tests/modules/analysis/cv/test_derived_evidence.py` (PNG validity, accent-color pixel presence, byte-level difference from the plain crop).

Blockers:
- None

---

### P2-DERIV-003 — Source-pose association and traceability

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-001, P2-DERIV-002

Source:
- `PHASE2_DATABASE.md` §4.3 (`source_pose_image_id`)

Objective:
Ensure every derived asset is traceable to its exact source pose image via `source_pose_image_id`.

Implementation Scope:
- FK population on every derived-asset write.

Acceptance Criteria:
- [x] Every `analysis_derived_assets` row has a valid, non-null `source_pose_image_id`.

Testing Notes:
- Integrity check across a sample of generated derived assets.

Result:
- Implemented `app/modules/analysis/derived_asset_generation.py::generate_and_persist_derived_assets` — resolves each feature's `source_pose_image_id` from the real `pose_images` row for its primary routed pose (never a guessed/synthesized id), and only skips a feature if that row is somehow absent (defensive-only; `create_phase2_analysis` requires all seven poses `VALID` before an analysis can start, so this never happens in practice). `AnalysisDerivedAssetRepository.create_generated`/`create_failed` (`derived_asset_repository.py`) both require it as a non-optional constructor argument — there is no code path that writes a row without it.
- Tests: `tests/modules/analysis/test_derived_asset_generation.py::TestGenerateAndPersistDerivedAssets::test_source_pose_image_id_matches_the_feature_primary_routed_pose` and the `assert all(r.source_pose_image_id is not None ...)` check in the happy-path test.

Blockers:
- None

---

### P2-DERIV-004 — Derived-asset persistence and retrieval

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-001

Source:
- `PHASE2_DATABASE.md` §4.3; `PHASE2_API_SPEC.md` §19.1 (`visual_evidence.derived`)

Objective:
Persist generated derived assets to R2 (`derived/` namespace) and expose them via `GET /reports/{id}.visual_evidence.derived`, as signed-URL descriptors, never a raw R2 key.

Implementation Scope:
- Storage write to the `derived/` namespace (per `PHASE2_ARCHITECTURE.md` §5.2).
- API serialization producing `{asset_id, feature, asset_type, source_pose, url, expires_at}` per asset.

Acceptance Criteria:
- [x] No raw `storage_reference` ever appears in the API response.
- [x] Empty `visual_evidence.derived` array is a fully valid response, not an error.

Testing Notes:
- Verify signed URL is generated fresh per request, never persisted.

Result:
- Storage: `app/modules/analysis/derived_asset_storage.py::DerivedAssetStorage`/`build_derived_asset_key` — shares the existing `r2_images_bucket_name` bucket rather than introducing a new one (mirrors `capture/storage.py`'s identical precedent for pose originals), under `derived/{user_id}/{facial_analysis_id}/{feature}/{asset_type}/{uuid}.png`.
- Persistence: `app/modules/analysis/derived_asset_repository.py::AnalysisDerivedAssetRepository`. Wired into the Phase 2 CV stage (`analysis/service.py::_run_phase2_cv_stage` → new `_generate_derived_evidence`, called right after `measurements` is saved and before the scoring stage), reusing the pose bytes already loaded for CV extraction rather than re-reading from storage. A per-asset failure (including a storage-write exception) is caught individually so one asset's failure never aborts the other 21 for the same analysis; an unexpected failure outside any single asset's scope is caught at the stage boundary so it can never affect `facial_analyses.status` or block the scoring stage that follows.
- API exposure: `ReportService.get_visual_evidence_derived` (new, `report/service.py`) queries only `status = 'generated'` rows, resolves each `source_pose_image_id` to its `pose_type` via `PoseImageRepository`, and builds a signed URL via the existing `StorageBackend.get_url` (the same brokered-access pattern Phase 1 already uses for photos/PDFs — no new access pattern introduced). `expires_at` reuses `r2_storage.PRESIGNED_URL_EXPIRY_SECONDS` (1 hour) per BLK-05's guidance to have the field present regardless of the exact TTL value. Wired into `GET /reports/{id}` (`report/router.py`) as `visual_evidence: {"derived": [...]}`, gated inside the existing `is_unlocked` branch (same posture as `scoring`, P2-SCORE-009) and only for a Phase 2 row (`analysis.pose_capture_set_id is not None`) — a legacy report's response is completely unchanged.
- Scope note: only the `derived` half of `PHASE2_API_SPEC.md` §19.1's `visual_evidence` shape is wired by this phase's task set. `visual_evidence.poses` (original pose evidence) has no owning task in `PHASE2_TASKS.md` §1–§16 as of this session and is not fabricated here — it stays absent from the response until a task explicitly takes it on (the frontend's `PoseGallery` already reads it via optional chaining, so this is a dormant gap, not a broken consumer).
- Tests: `tests/modules/analysis/test_derived_asset_repository.py` (5), `tests/modules/analysis/test_derived_asset_storage.py` (3), `tests/modules/report/test_report_service_derived_evidence.py` (5), plus the router-level `TestGetReportVisualEvidenceDerived` class added to `tests/modules/report/test_report_router.py` (4).

Blockers:
- BLK-05 (signed-asset URL TTL not fixed upstream) — implemented with `expires_at` present (see Result above); still pending the confirmed final TTL value.

---

### P2-DERIV-005 — Report rendering integration for derived evidence

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-004, P2-RPTUI-011

Source:
- `PHASE2_REPORT_TEMPLATE.md` §18; `PHASE2_REPORT_DESIGN_SPEC.md` §12

Objective:
Confirm derived evidence renders correctly end-to-end in the web report (already implemented at the UI layer in P2-RPTUI-011) and does not block PDF generation (Phase 13) when absent.

Implementation Scope:
- End-to-end integration check: derived asset generated → persisted → API-exposed → rendered in report → included (or gracefully omitted) in PDF.

Acceptance Criteria:
- [x] Full pipeline verified end-to-end for at least one feature with a generated crop.
- [x] Full pipeline verified end-to-end for an analysis with zero derived assets (graceful omission).

Testing Notes:
- Two end-to-end test scenarios: with and without derived evidence.

Result:
- `tests/modules/analysis/test_analysis_service_derived_evidence.py` drives the real pipeline end-to-end: `AnalysisService.run_pipeline` (CV stage → derived evidence generation → scoring stage) against a frozen seven-pose analysis with real synthetic pose images, then reads the result back through `ReportService.get_visual_evidence_derived` — the identical path `GET /reports/{id}` uses — confirming every generated row is retrievable with a working signed URL. A second scenario confirms an analysis with zero generated derived assets resolves to a valid empty list rather than an error.
- Rendering at the UI layer (`DerivedEvidence.tsx`, `ReportView.tsx`) was already implemented and tested by P2-RPTUI-011 and needed no change — this task's own scope is the backend pipeline that now actually feeds it real data instead of an empty array.
- **Re-verified 2026-08-07 (Phase 13, P2-PDF-004):** `report/pdf_generator.py` now reads and renders `analysis_derived_assets` (via `report/service.py::_build_derived_evidence_for_pdf`); PDF-generation non-blocking is re-confirmed by direct test rather than the earlier structural argument — see `test_pdf_generator.py::TestFeatureSectionExtensions::test_no_derived_evidence_means_no_additional_evidence_section`/`test_corrupt_derived_evidence_bytes_are_skipped_without_raising`.

Blockers:
- None

---

## 16. Phase 10 — AI Before/After

**Goal:** Selective, failure-isolated AI-generated Before/After visualization, structurally independent of scoring, with no image-generation provider selected by this document.

### P2-BA-001 — Before/After feature eligibility determination

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-RPT-007

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §12; `PHASE2_PRD.md` §16, §21.21

Objective:
Determine, per completed analysis, which feature areas (not necessarily all eleven) have a meaningful, visualizable, non-clinical cosmetic recommendation eligible for Before/After.

Implementation Scope:
- Eligibility logic reading approved recommendations from the assembled report content (P2-RPT-007), producing the eligible-feature list.
- Not forced for a feature merely because the feature section exists.

Acceptance Criteria:
- [x] Eligible-feature list never includes all eleven by default — only features with a genuine visualizable cosmetic recommendation.
- [x] A feature absent from the eligible list has no Before/After entry at all (not a `not_applicable` placeholder).

Testing Notes:
- Verify a sample analysis with only 2 eligible features produces exactly 2 `before_after_assets` rows, not 11.

Result:
- Implemented `determine_eligible_features`/`ELIGIBLE_TRANSFORMATION_FEATURES` in `backend/app/modules/analysis/before_after_eligibility.py`. `ELIGIBLE_TRANSFORMATION_FEATURES = {hair, brows, jaw, chin, skin}` is a flagged assumption — no source document maps §12's four allowed-transformation categories (hairstyle/grooming, eyebrow styling, facial-hair styling, skin-presentation) onto specific report features by name, so this is the narrowest reasonable reading (hairstyle/grooming→hair, eyebrow styling→brows, facial-hair styling→jaw/chin, skin-presentation→skin), always a strict 5/11 subset, never invented for nose/eyes/cheeks/neck/ears where any visualizable change would tend toward the excluded "broad reshaping" territory. A feature is eligible only when it's also in `ELIGIBLE_TRANSFORMATION_FEATURES` *and* `analysis_content[feature].recommendations` is non-empty.
- Tests: `backend/tests/modules/analysis/test_before_after_eligibility.py`.

Blockers:
- None

---

### P2-BA-002 — Generation request lifecycle and orchestrator trigger

Priority: P0
Status: 🟡 Mechanism Complete (2026-08-07)
Depends On: P2-BA-001

Source:
- `PHASE2_ARCHITECTURE.md` §15; `PHASE2_API_SPEC.md` §20.1 (API-P2-10)

Objective:
Implement the orchestrator-triggered (not client-triggered) generation branch, consuming the original validated pose image plus the approved recommendation, independent of the base report's critical path.

Implementation Status:
Mechanism may proceed — the async branch/trigger structure (invoked after report completion, per eligible feature, with no public "generate" endpoint) can be built against a stub generation call.

Final Configuration:
⛔ Blocked by BLK-07 — no image-generation model/provider is selected or hardcoded by this task; the actual generation call is a stub pending provider selection.

Implementation Scope:
- Async generation branch invoked after report completion, per eligible feature, calling a provider-agnostic generation interface.
- No public "generate" endpoint — generation is automatic.
- Image-generation model/provider is not selected or hardcoded by this task (register BLK-07).

Acceptance Criteria:
- [x] Generation runs as a branch off the finished report, never blocking report/analysis completion.
- [x] No client-callable generation-trigger endpoint exists.

Testing Notes:
- Verify report completion timing is unaffected by Before/After generation duration.

Result:
- Implemented `generate_before_after_for_analysis` in `backend/app/modules/analysis/before_after_generation.py`, called from `analysis/router.py::run_pipeline_in_background` right after the PDF prefetch (so enriched `analysis_content`/recommendations, P2-RPT-007, are available) — its own try/except, own DB session, never blocks or affects the base pipeline. No public "generate" endpoint exists anywhere in `report/router.py`. Generation itself calls `before_after_provider.py::build_before_after_provider`, which is `StubBeforeAfterProvider` pending BLK-07 — every non-provider-call layer (eligibility, state persistence, storage, failure isolation) is fully implemented and tested end-to-end against the stub.
- Tests: `backend/tests/modules/analysis/test_before_after_generation.py`.

Blockers:
- BLK-07 (image-generation model/provider selection) — blocks only the actual generation call; the orchestrator mechanism itself is complete.

---

### P2-BA-003 — Generation state persistence (pending/generating/generated/failed)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-002, P2-DB-011

Source:
- `PHASE2_DATABASE.md` §12.1

Objective:
Persist generation lifecycle state to `before_after_assets`, including `failure_reason`, `provider`, `provider_model_version`, `generation_params`.

Implementation Scope:
- State-transition write path: `pending → generating → generated|failed`.

Acceptance Criteria:
- [x] Every generation attempt produces exactly one `before_after_assets` row reflecting its outcome.
- [x] `completed_at` set whenever `status IN ('generated','failed')`.

Testing Notes:
- Simulate both success and failure paths.

Result:
- Implemented `BeforeAfterAssetRepository` (`backend/app/modules/analysis/before_after_repository.py`): `start_attempt` inserts `pending` then immediately advances to `generating` (one row, two writes); `mark_generated`/`mark_failed` transition to the terminal state and set `completed_at`. The DB check constraint (`ck_before_after_assets_completed_at_required_when_settled`) enforces the acceptance criterion structurally, not just by convention.
- Tests: `backend/tests/modules/analysis/test_before_after_repository.py`, `backend/tests/modules/analysis/test_before_after_generation.py`.

Blockers:
- None

---

### P2-BA-004 — Original Before asset reference (never modified)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-003

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §12; `PHASE2_DATABASE.md` §12.1 (`source_pose_image_id`)

Objective:
Confirm the Before asset is always the exact original `pose_images` row, referenced (never copied or modified), via `source_pose_image_id`.

Implementation Scope:
- FK population and read-only reference enforcement — no write path exists from Before/After generation back into `pose_images`.

Acceptance Criteria:
- [x] The original pose image and its stored original asset remain unmodified before and after every Before/After generation attempt.

Testing Notes:
- Verify original-asset integrity before and after generation using a checksum/hash comparison. This is an immutability/integrity test for the original user asset, not a Phase 1 binary-compatibility requirement.

Result:
- `before_after_assets.source_pose_image_id` is a read-only FK to `pose_images` (`ON DELETE RESTRICT`); no code path in `before_after_generation.py`/`before_after_repository.py` ever writes to `pose_images` or `PoseImageStorage`. `before_after_generation.py::run_attempt` only ever *reads* `pose_image.storage_reference` via the images-bucket `StorageBackend.read`.
- Tests: `backend/tests/modules/analysis/test_before_after_generation.py::TestGenerateBeforeAfterForAnalysis::test_never_modifies_the_original_pose_image` (checksum comparison before/after generation, per the Testing Notes above).

Blockers:
- None

---

### P2-BA-005 — Generated After asset persistence

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-003

Source:
- `PHASE2_DATABASE.md` §12.1 (`generated_storage_reference`); `PHASE2_ARCHITECTURE.md` §5.2 (`generated/` namespace)

Objective:
Persist the generated After asset to the structurally separate `generated/` R2 namespace, distinct from `originals/` and `derived/`.

Implementation Scope:
- Storage write on successful generation only; `generated_storage_reference` populated only when `status = 'generated'`.

Acceptance Criteria:
- [x] Generated asset never written into the `originals/` or `derived/` namespace.
- [x] `generated_storage_reference` is null for any non-`generated` status.

Testing Notes:
- Storage-path assertion test on successful generation.

Result:
- Implemented `BeforeAfterStorage`/`build_generated_asset_key` in `backend/app/modules/analysis/before_after_storage.py` — keys are always `generated/{user_id}/{facial_analysis_id}/{feature}/{uuid}.png`, structurally distinct from `originals/` (`capture/storage.py`) and `derived/` (`derived_asset_storage.py`). `BeforeAfterAssetRepository.mark_generated` is the only writer of `generated_storage_reference`, called only after a successful storage write; the DB check constraint (`ck_before_after_assets_storage_ref_required_when_generated`) backs the second criterion structurally.
- Tests: `backend/tests/modules/analysis/test_before_after_generation.py::TestRunAttemptSuccessPath::test_successful_generation_writes_to_the_generated_namespace`, `backend/tests/modules/analysis/test_before_after_repository.py::TestMarkGenerated`/`TestMarkFailed`.

Blockers:
- None

---

### P2-BA-006 — Identity-preservation and scope constraints on generation requests

Priority: P0
Status: 🟡 Mechanism Complete (2026-08-07)
Depends On: P2-BA-002

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 (allowed transformation types); `PHASE2_ARCHITECTURE.md` §15.1

Objective:
Constrain generation requests to conservative cosmetic/appearance-oriented changes (hairstyle/grooming, eyebrow styling, facial-hair styling, skin-presentation, other conservative changes) — never broad reshaping, medical, or surgical simulation.

Implementation Status:
Mechanism may proceed — the request-construction constraint logic bounding transformation scope to the confirmed allowed categories can be built and tested against a stub provider.

Final Configuration:
⛔ Blocked by BLK-07 — full enforcement validation depends on the selected provider's actual capability; no provider is selected or hardcoded by this task.

Implementation Scope:
- Generation-request constraint logic bounding the transformation scope per the confirmed allowed list.
- Enforcement-mechanism specifics depend on the selected image-generation provider's actual capability (BLK-07); no provider is selected or hardcoded by this task.

Acceptance Criteria:
- [x] Generation requests are constrained to the confirmed transformation categories at the request-construction layer, independent of provider.

Testing Notes:
- Deferred full validation until provider selection (BLK-07) resolves; request-construction constraint logic can be tested with a stub provider now.

Result:
- `ALLOWED_TRANSFORMATION_CATEGORIES` (`backend/app/modules/analysis/before_after_provider.py`) reproduces `PHASE2_REQUIREMENTS_ANALYSIS.md` §12's allowed-category list verbatim (hairstyle/grooming, eyebrow styling, facial-hair styling, skin-presentation, other conservative changes). Every `BeforeAfterGenerationRequest` is constructed only from the source pose image bytes and the feature's already-approved recommendation text (never a raw/arbitrary prompt) and always carries `allowed_categories`, independent of provider. Full enforcement against a real provider's actual capability remains blocked on BLK-07.
- Tests: `backend/tests/modules/analysis/test_before_after_provider.py`.

Blockers:
- BLK-07 (image-generation provider selection) — blocks only capability-level enforcement validation; the request-construction constraint mechanism itself is complete.

---

### P2-BA-007 — AI-generated/simulated disclosure labelling (API and UI)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-005

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §12; `PHASE2_API_SPEC.md` §20.2 (`after.label`)

Objective:
Ensure every generated After asset carries a persistent, unmissable AI-generated/simulated/illustrative label, both in the API response and the rendered UI.

Implementation Scope:
- `after.label` always present in the API response (never omitted).
- UI caption always visible alongside the After image, never relying on visual treatment alone (per P2-RPTUI-006).

Acceptance Criteria:
- [x] `after.label` present on 100% of generated-status Before/After API responses.
- [x] UI never renders an After image without its label.

Testing Notes:
- Response-shape test asserting `label` field presence.

Result:
- `ReportService._describe_before_after_entry` (`backend/app/modules/report/service.py`) always attaches `after.label = "AI-generated / simulated"` on a `generated` entry — unconditional, not defaulted from provider data. `BeforeAfterPanel.tsx` renders the label via `EvidenceBadge category="generated"` (reusing the existing "AI-Generated Simulation" evidence-category copy slot, BLK-25) plus the literal label text, always alongside the After image — never a separate render path that could omit it.
- Tests: `backend/tests/modules/report/test_report_service_before_after.py::TestGetBeforeAfterStatus::test_unlocked_generated_attempt_exposes_before_after_and_label`, `frontend/src/components/report/__tests__/BeforeAfterPanel.test.tsx`.

Blockers:
- None

---

### P2-BA-008 — Report rendering of Before/After (payment-gated)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-007, P2-RPTUI-013

Source:
- `PHASE2_API_SPEC.md` §20.2, §22.1

Objective:
Render Before/After in the report UI: pre-payment shows only `available`/`is_locked: true` (no images, no detailed status); post-payment shows full generation status and before/after image pair.

Implementation Scope:
- Locked-state Before/After UI (minimal — available + locked only).
- Unlocked-state UI: `before`/`after` always rendered as visibly separate keys, never a merged comparison blob.

Acceptance Criteria:
- [x] Pre-payment view never exposes image URLs or detailed generation status.
- [x] Post-payment view always shows Before and After as distinguishable elements.

Testing Notes:
- Verify locked/unlocked rendering against both API response shapes.

Result:
- Backend: `GET /reports/{id}/before-after` (`report/router.py`/`report/service.py::get_before_after_status`) returns exactly the §20.2 locked shape (`{available, is_locked}`, no images/status) when `!analysis.is_unlocked`, and the full lifecycle shape once unlocked.
- Frontend: `ReportView.tsx` only calls `getBeforeAfter` once `report.is_unlocked` is true (`useBeforeAfter(report.id, report.is_unlocked && isPhase2)`) — reusing this codebase's existing precedent for `visual_evidence.derived` (also unlocked-only fetch) and BLK-04's already-adopted conservative default (no visual evidence pre-payment; the single paywall `CheckoutButton` card already covers the pre-payment state for the whole report, superseding a per-feature locked-preview grid). `BeforeAfterPanel.tsx` renders `before`/`after` as two visibly separate `<figure>` elements, never a merged comparison image.
- Tests: `backend/tests/modules/report/test_report_service_before_after.py`, `backend/tests/modules/report/test_report_router.py::TestGetBeforeAfter`, `frontend/src/components/report/__tests__/{BeforeAfterPanel,ReportView}.test.tsx`.

Blockers:
- None

---

### P2-BA-009 — Generation failure isolation (never fails base analysis/report)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-003

Source:
- `PHASE2_DATABASE.md` §12.3; `PHASE2_ARCHITECTURE.md` §15.1, ADR-P2-05; `PHASE2_API_SPEC.md` §21

Objective:
Verify by test that a Before/After generation failure has zero effect on `facial_analyses.status`, `analysis_content`, or PDF availability.

Implementation Scope:
- Failure-isolation verification across the full pipeline (database, API, UI, PDF).
- `failure_message` scoped to the visualization only — never phrased as "Analysis failed."

Acceptance Criteria:
- [x] A simulated Before/After failure leaves `facial_analyses.status = 'completed'` and the report fully deliverable.
- [x] No user-facing message implies the base analysis is compromised.

Testing Notes:
- End-to-end test: force a generation failure, verify report/PDF remain fully accessible.

Result:
- No column, FK, or trigger anywhere propagates a Before/After failure upward — `before_after_generation.py::run_attempt`/`generate_before_after_for_analysis` only ever write to `before_after_assets`, wrapped in their own try/except with their own DB session, and are called (from `analysis/router.py::run_pipeline_in_background`) only *after* `facial_analyses.status` is already `completed`. `GET /reports/{id}` never reads Before/After state. Every failure path (`ReportService._describe_before_after_entry`, `before_after_generation.py`) surfaces the fixed, visualization-scoped message `"This visualization could not be generated."` — never "Analysis failed" or similar — both from the stub provider's own failure and from any unexpected exception (source-read, storage-write, or provider crash).
- Tests: `backend/tests/modules/analysis/test_before_after_generation.py::TestGenerateBeforeAfterForAnalysis::test_stub_provider_settles_as_failed_with_no_analysis_impact` (end-to-end: forced stub failure, `facial_analyses.status`/`analysis_content` verified unaffected).

Blockers:
- None

---

### P2-BA-010 — Retry endpoint and idempotent-retry behavior

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-009

Source:
- `PHASE2_API_SPEC.md` §20.3–§20.4

Objective:
Implement `POST /api/v1/reports/{id}/before-after/{feature}/retry`, retryable only from `failed` state, with status-check-before-insert idempotency.

Implementation Scope:
- `409 BEFORE_AFTER_NOT_READY` for non-`failed` current status.
- `202 Accepted` for a genuine retry; `200 OK` no-op if a `generating` attempt already exists.
- Does not require `is_unlocked = true` to call (per the documented, flagged design choice — register BLK-24).

Acceptance Criteria:
- [x] Retry only succeeds from `failed` state.
- [x] Concurrent duplicate retries return the existing `generating` status, not a second generation.

Testing Notes:
- Concurrency test: two simultaneous retry requests for the same failed feature.

Result:
- Implemented `POST /api/v1/reports/{id}/before-after/{feature}/retry` (`report/router.py::retry_before_after`) backed by `ReportService.request_before_after_retry`: `409 BEFORE_AFTER_NOT_READY` (`ConflictError`) unless the feature's latest attempt is `failed` or already `generating`; a `generating` latest attempt returns its existing state as `200` (no new row); a `failed` latest attempt starts a new attempt (`202`) via the same `BeforeAfterAssetRepository.start_attempt` the orchestrator uses, with the generation run itself scheduled as a `BackgroundTasks` callback (mirrors `report/router.py::_run_render_in_background`'s established split between "create the pending row synchronously" and "do the work in the background"). Does not require `is_unlocked = true` (BLK-24, implemented as documented). Rate-limited via a new `rate_limit_before_after_retry_*` setting (`core/config.py`, `core/rate_limit.py`), mirroring the existing pose-upload/analysis limiter pattern.
- Tests: `backend/tests/modules/report/test_report_service_before_after.py::TestRequestBeforeAfterRetry`, `backend/tests/modules/report/test_report_router.py::TestRetryBeforeAfter` (includes the two-simultaneous-requests idempotency case), `backend/tests/contract/test_api_spec_conformance.py` (all documented status codes reproduced), `backend/tests/security/test_cross_user_access.py` (ownership/anti-enumeration).

Blockers:
- BLK-24 (retry payment-gating design choice — proposed, not explicitly confirmed upstream; implemented as documented pending confirmation)

---

## 17. Phase 11 — Payment / Visibility Integration

**Goal:** Extend the existing, unchanged Stripe/webhook-exclusive unlock mechanism to gate Phase 2 content by field, without rebuilding payment infrastructure.

### P2-PAY-001 — Pre-payment overall-score visibility

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-SCORE-009

Source:
- `PHASE2_REQUIREMENTS_ANALYSIS.md` §11; `PHASE2_API_SPEC.md` §13.1, §22.1

Objective:
Confirm `preview.overall_score`/`overall_confidence` are visible on `GET /analysis/{id}` before `is_unlocked = true`, while all other scoring content remains absent.

Implementation Scope:
- Field-level visibility check at the serialization layer (already implemented in P2-API-008/P2-SCORE-009) — this task is the payment-integration verification pass.

Acceptance Criteria:
- [x] Overall score/confidence visible pre-payment; feature scores, chart, and Before/After confirmed absent from the same response.

Testing Notes:
- Integration test against an unpaid analysis. Added `test_completed_phase2_status_exposes_overall_score_preview_pre_payment` and `test_completed_phase2_status_without_scoring_yet_omits_score_fields` in `backend/tests/modules/analysis/test_analysis_router.py`.

Blockers:
- None

---

### P2-PAY-002 — Post-payment full scoring/chart/evidence unlock

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PAY-001

Source:
- `PHASE2_API_SPEC.md` §18.1, §22.1

Objective:
Confirm `GET /reports/{id}` returns full `scoring`, `visual_evidence`, and `before_after_available_features` only once `is_unlocked = true`, via the existing webhook-set flag — no new gating mechanism.

Implementation Scope:
- Field-level visibility check reading the existing `facial_analyses.is_unlocked` flag, unchanged mechanism.
- `capture_model` and `before_after_available_features` were not yet exposed on `GET /reports/{id}` — added `ReportService.get_before_after_available_features` (`backend/app/modules/report/service.py`) and wired both fields into the unlocked response in `backend/app/modules/report/router.py`, gated the same way as `visual_evidence` (post-payment, Phase 2 analyses only).

Acceptance Criteria:
- [x] Full Phase 2 content visible only after webhook-confirmed payment.
- [x] No Phase 2 endpoint can independently set `is_unlocked = true` — verified by code sweep (`payment/unlock.py::unlock_report` is the only writer) and by `TestRetryBeforeAfter::test_does_not_require_unlock` asserting `is_unlocked` stays `False` after a pre-payment retry call.

Testing Notes:
- Integration test: pre- and post-webhook responses for the same analysis. Covered via locked/unlocked pairs in `backend/tests/modules/report/test_report_router.py` (`TestGetReportBeforeAfterAvailableFeatures`, `test_unlocked_phase2_report_reports_capture_model`) — the unlock mechanism itself (single-transaction webhook write) is exercised in `backend/tests/modules/payment/test_unlock.py`.

Blockers:
- None

---

### P2-PAY-003 — Locked feature scores / narratives / radar (payment gate verification)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PAY-001, P2-RPTUI-004

Source:
- `PHASE2_API_SPEC.md` §15.2, §17.1, §22.1

Objective:
Confirm `feature_scores`, `analysis_content`, and full radar chart data are entirely absent (not partial/null-shaped) pre-payment.

Implementation Scope:
- Response-shape assertion test confirming absence, not `null`-filled placeholders.

Acceptance Criteria:
- [x] Pre-payment response contains no `scoring` object at all (absent key, not `null`).

Testing Notes:
- Snapshot test against `PHASE2_API_SPEC.md` §18.1's documented locked-state shape. Already covered by `TestGetReportScoring::test_locked_phase2_report_never_exposes_scoring` and `TestGetReport::test_locked_report_returns_200_with_null_content` in `backend/tests/modules/report/test_report_router.py`.

Blockers:
- None

---

### P2-PAY-004 — Locked Before/After availability/lock state

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-008

Source:
- `PHASE2_API_SPEC.md` §20.2, §22.1

Objective:
Confirm pre-payment `GET /reports/{id}/before-after` returns only `available`/`is_locked: true` per eligible feature — no detailed generation status, no image URLs.

Implementation Scope:
- Response-shape assertion test for the locked-state minimal contract.

Acceptance Criteria:
- [x] Locked response never includes `status`, `before`, or `after` fields.

Testing Notes:
- Snapshot test against §20.2's locked-state example. Already covered by `TestGetBeforeAfter::test_locked_report_returns_available_and_locked_only` in `backend/tests/modules/report/test_report_router.py` (exact-dict equality, so no extra key can slip through undetected).

Blockers:
- None

---

### P2-PAY-005 — Original/derived evidence visibility gate (conservative default)

Priority: P0
Status: ✅ Complete (2026-08-07) — conservative default implemented and verified; BLK-04 itself confirmed still open (product/client decision), not resolved by this task
Depends On: P2-DERIV-004, P2-RPTUI-005

Source:
- `PHASE2_API_SPEC.md` §22.1, §40; `PHASE2_REPORT_DESIGN_SPEC.md` §14.1

Objective:
Implement the conservative default — original pose thumbnails and derived crops are payment-gated (embedded only in the unlocked report) — pending product confirmation, per the explicit cross-document gap.

Implementation Scope:
- `visual_evidence` (poses + derived) withheld entirely pre-payment, consistent with the conservative posture already adopted across `PHASE2_API_SPEC.md`, `PHASE2_REPORT_DESIGN_SPEC.md`, and `PHASE2_REPORT_DATA_MAPPING.md`.

Acceptance Criteria:
- [x] `visual_evidence` absent from the pre-payment response.
- [x] Implementation is easily reversible if product later confirms pre-payment thumbnails are desired (no structural rework required) — a single `if analysis.is_unlocked` branch in `backend/app/modules/report/router.py::get_report` gates the whole `visual_evidence` block.

Testing Notes:
- Integration test confirming absence pre-payment, presence post-payment. Already covered by `TestGetReportVisualEvidenceDerived` in `backend/tests/modules/report/test_report_router.py` (`test_locked_phase2_report_omits_visual_evidence`, `test_unlocked_phase2_report_with_no_derived_assets_returns_empty_array`, `test_unlocked_phase2_report_lists_generated_derived_assets`).

Blockers:
- BLK-04 (pre-payment visual-evidence visibility — not resolved upstream; this task implements the conservative default, not a final resolution)

---

### P2-PAY-006 — PDF download payment gate (unchanged)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: None

Source:
- `PHASE2_API_SPEC.md` §23, §26

Objective:
Confirm `GET /reports/{id}/download` continues to return `403` pre-payment, unchanged from Phase 1, for both legacy and Phase 2 analyses.

Implementation Scope:
- Regression verification only — no new code path.

Acceptance Criteria:
- [x] `403` returned pre-payment for a Phase 2 analysis, matching existing Phase 1 behavior exactly.

Testing Notes:
- Regression test reusing Phase 1's existing PDF-gating test suite against a Phase 2 analysis. Added `TestDownloadReport::test_locked_phase2_report_returns_403` in `backend/tests/modules/report/test_report_router.py`.

Blockers:
- None

---

## 18. Phase 12 — Dashboard / Report History

**Goal:** Extend the existing dashboard to list Phase 2 analyses alongside legacy Phase 1 reports, without redesigning the dashboard.

### P2-DASH-001 — Extended `GET /api/v1/reports` list fields

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DB-012, P2-SCORE-009

Source:
- `PHASE2_API_SPEC.md` §24.1

Objective:
Add `capture_model`, `overall_score` (nullable), `before_after_available` (boolean) to each list item, keeping the list response lightweight (no pose images, no `feature_scores`).

Implementation Scope:
- Extend the existing list-serialization function with the three new lightweight fields. Implemented: `ReportListItemSchema` (`backend/app/modules/report/schemas.py`) gained `capture_model`/`overall_score`/`before_after_available`; `router.py::list_reports` builds each item via `derive_capture_model` and a new `ReportService.get_before_after_availability` batch lookup rather than `model_validate`-ing the ORM row directly (none of the three is a plain column). `BeforeAfterAssetRepository.list_analysis_ids_with_any_attempt` (`backend/app/modules/analysis/before_after_repository.py`) is the single batched query backing `before_after_available` — one round-trip per page regardless of row count, not one query per row.

Acceptance Criteria:
- [x] Legacy rows show `capture_model: "legacy"`, `overall_score: null`, `before_after_available: false`.
- [x] Phase 2 rows show correct `capture_model`, `overall_score`, and `before_after_available`.
- [x] No heavy fields (pose images, `feature_scores`) appear in the list response.

Testing Notes:
- Response-shape test against `PHASE2_API_SPEC.md` §24.1's example, mixing legacy and Phase 2 rows. Added to `TestListReports` in `backend/tests/modules/report/test_report_router.py` (`test_legacy_row_reports_defaults`, `test_phase2_row_reports_capture_model_and_score`, `test_phase2_row_reports_before_after_available_when_any_attempt_exists`, `test_list_response_omits_heavy_fields`, `test_mixed_legacy_and_phase2_rows_in_one_list`); unit coverage for the new service method (`TestGetBeforeAfterAvailability` in `test_report_service_before_after.py`) and the new repository method (`TestListAnalysisIdsWithAnyAttempt` in `tests/modules/analysis/test_before_after_repository.py`).

Blockers:
- None

---

### P2-DASH-002 — Capture-model compatibility in dashboard rendering

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DASH-001

Source:
- `PHASE2_PRD.md` §18; `PHASE2_API_SPEC.md` §24.2

Objective:
Confirm both legacy and Phase 2 rows render correctly in the same dashboard list, from the same single `GET /reports` call.

Implementation Scope:
- Dashboard list-item component branching lightly on `capture_model` for badge/indicator only — not a structural redesign. Implemented: `ReportListItem` (`frontend/src/components/dashboard/ReportListItem.tsx`) renders a small "7-Pose" badge next to the existing Locked/Unlocked badge when `capture_model === "phase2"`, and renders nothing extra for a legacy row — same list markup, no branching elsewhere. `ReportListItem`/`ReportListResponse` types in `frontend/src/services/reportService.ts` gained the three new optional fields (optional, matching this file's existing gradual-API-evolution convention for `unlocked_count`/`locked_count`).

Acceptance Criteria:
- [x] Both row types render without error in the same list.

Testing Notes:
- Snapshot test with a mixed legacy/Phase 2 list. Added `renders both legacy and phase2 rows from the same list without error` to `frontend/src/components/dashboard/__tests__/ReportList.test.tsx`, plus badge-presence/absence tests in `ReportListItem.test.tsx`.

Blockers:
- None

---

### P2-DASH-003 — Report status and viewing/download entry points

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DASH-002

Source:
- `PHASE2_ARCHITECTURE.md` §19 (Dashboard Compatibility — unchanged)

Objective:
Confirm existing "view report" / "download PDF" entry points work unchanged for a Phase 2 analysis.

Implementation Scope:
- Regression verification — no new UI surface required; the dashboard treats every analysis uniformly per confirmed architecture. No code change; the existing `GET /reports/{id}` and `GET /reports/{id}/download` handlers already treat `capture_model` uniformly (verified by reading `router.py`/`service.py` — no `capture_model` branch exists on either path outside the already-covered `visual_evidence`/`before_after_available_features` unlock-gated fields).

Acceptance Criteria:
- [x] View/download entry points function identically for legacy and Phase 2 rows.

Testing Notes:
- Regression test reusing Phase 1's existing dashboard test suite. Added to `TestDownloadReport` in `backend/tests/modules/report/test_report_router.py`: `test_first_request_returns_202_pending_for_phase2_report`, `test_ready_file_is_returned_as_a_pdf_binary_for_phase2_report` (mirrors the existing legacy-row equivalents). The view-report path was already covered by `test_unlocked_phase2_report_reports_capture_model` (Phase 11).

Blockers:
- None

---

### P2-DASH-004 — Incomplete/resumable-analysis entry point ("Continue Analysis")

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-UI-009

Source:
- `PHASE2_API_SPEC.md` §25

Objective:
Confirm an in-progress (unfrozen) capture set never appears in the report list, and instead surfaces via the separate `GET /capture-sets/active`-driven "Continue Analysis" entry point (already implemented in P2-UI-009).

Implementation Scope:
- Integration verification that dashboard load queries both `GET /reports` and `GET /capture-sets/active` and never conflates the two. No code change needed — an `in_progress` `pose_capture_sets` row has no `facial_analyses` row until Start Analysis, so `FacialAnalysisRepository.list_by_user` structurally cannot return it; `DashboardPage` (`frontend/src/app/(protected)/dashboard/page.tsx`) already renders `ContinueCaptureCard` (queries `GET /capture-sets/active`, P2-UI-009) alongside `ReportList` (queries `GET /reports`) as two independent calls.

Acceptance Criteria:
- [x] An in-progress capture never appears as a report-list entry.

Testing Notes:
- Integration test with a user holding one in-progress capture set and zero completed analyses. Added `backend/tests/integration/test_dashboard_capture_visibility.py` (mounts both the capture and report routers on one app, sharing the transactional session) — `test_in_progress_capture_is_absent_from_reports_but_present_as_active`, `test_user_with_no_capture_and_no_analyses_sees_both_empty`.

Blockers:
- None

---

### P2-DASH-005 — Ownership checks across all dashboard queries

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DASH-001

Source:
- `PHASE2_DATABASE.md` §15; `PHASE2_API_SPEC.md` §27 (Authorization Matrix)

Objective:
Confirm every dashboard query (list, active capture, individual report) is scoped server-side to the authenticated user, unchanged from Phase 1's existing posture.

Implementation Scope:
- Authorization test sweep across all dashboard-related endpoints. Verified by reading each query: `FacialAnalysisRepository.list_by_user`/report detail/download/photo all filter by `user_id` (unchanged Phase 1 code, already covered by `backend/tests/security/test_cross_user_access.py`); `PoseCaptureSetRepository.get_active_in_progress` (`backend/app/modules/capture/repository.py`) filters by `user_id` too, but had no dedicated cross-user regression test — closed that gap (see below).

Acceptance Criteria:
- [x] No dashboard query returns another user's data under any tested scenario.

Testing Notes:
- Cross-user authorization test suite. `/api/v1/reports` scoping already covered (`TestCrossUserWritesAreRejected::test_the_report_list_is_scoped_to_the_caller`). Added `test_another_users_in_progress_set_is_never_returned` to `TestGetActiveCaptureSet` in `backend/tests/modules/capture/test_router.py`, closing the one untested dashboard query (`GET /capture-sets/active`).

Blockers:
- None

---

## 19. Phase 13 — PDF Generation

**Goal:** Extend the existing PDF pipeline to render the enriched Phase 2 report, reusing `report_files` unchanged.

### P2-PDF-001 — Overall score and radar chart in PDF

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-RPTUI-002, P2-RPTUI-004

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §16–§17 (print rules, unchanged); `PHASE2_DATABASE.md` §13

Objective:
Render overall score and radar chart into the PDF artifact, reusing the same underlying data the web report uses — no second scoring representation.

Implementation Scope:
- PDF rendering extension consuming the same `scoring` object as the web report.
- Chart rendered as a static image/vector suitable for print, per Phase 1's existing chart-in-PDF conventions.

Acceptance Criteria:
- [x] PDF score/chart values are identical to the web report's for the same analysis.

Testing Notes:
- Cross-check PDF-rendered values against the web report for a sample analysis.

Result:
- `report/service.py::_build_scoring_for_pdf` builds the PDF's `scoring` block from the same `facial_analyses.overall_score`/`.overall_confidence`/`.feature_scores` columns, run through the identical `feature_scores.to_public_view` the web `GET /reports/{id}` response uses — no second scoring representation. `pdf_generator.py::_build_score_and_chart`/`_build_radar_chart` render a vector radar chart (`reportlab.graphics.shapes`) mirroring `RadarChart.tsx`'s geometry/non-scorable-marker rules, plus an accessible score/status table (§7.5's PDF row). `None` scoring (legacy Phase 1) omits the block entirely (§6.2).
- Tests: `backend/tests/modules/report/test_pdf_generator.py::TestOverallScoreAndChart`, `test_report_service.py::TestPhase2PdfDataGathering::test_scoring_block_matches_the_analysis_columns`.

Blockers:
- None

---

### P2-PDF-002 — Seven-pose evidence in PDF

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-RPTUI-005

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §8, §16–§17

Objective:
Render the seven-pose evidence overview into the PDF, respecting print-safe margins and unbreakable-unit rules.

Implementation Scope:
- PDF rendering extension for the gallery/overview section.

Acceptance Criteria:
- [x] All seven poses render correctly in the PDF, matching the web report's captions.

Testing Notes:
- Visual review of a generated PDF sample.

Result:
- `report/service.py::_build_pose_images_for_pdf` reads raw bytes for every `VALID` pose slot in the analysis's `pose_capture_set` (skips `REJECTED`/incomplete slots). `pdf_generator.py::_build_pose_gallery` renders a 3-column contact-sheet grid, one page, captioned with the same labels as `frontend/src/config/poses.ts::POSE_GUIDANCE` plus the "Original Photo" Category-A indicator (§11.1). Absent entirely for a legacy analysis or one with no pose images yet (§22).
- Tests: `test_pdf_generator.py::TestPoseGallery`, `test_report_service.py::TestPhase2PdfDataGathering::test_pose_images_reads_only_valid_slots`.

Blockers:
- None

---

### P2-PDF-003 — Eleven feature sections in PDF

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-RPTUI-007

Source:
- `REPORT_DESIGN_SPEC.md` §7.6 (unchanged base template); `PHASE2_REPORT_DESIGN_SPEC.md` §9

Objective:
Extend the existing 11-feature PDF page template with the new Phase 2 content slots, without redesigning the template.

Implementation Scope:
- PDF template extension mirroring the web report's feature-section content slots.

Acceptance Criteria:
- [x] All eleven feature sections render in the PDF for every completed Phase 2 analysis.

Testing Notes:
- Full-report PDF generation test for a sample analysis.

Result:
- `pdf_generator.py::_build_feature_section` extended (additively — the legacy flat-`score`/flat-`recommendations` path is unchanged when no Phase 2 data is passed) with a three-state score/status slot (mirrors `FeatureScoreSlot.tsx`'s exact copy), kept together with the Feature Header via `KeepTogether` so neither orphans across a page break.
- Tests: `test_pdf_generator.py::TestFeatureSectionExtensions`, plus all 19 pre-existing `TestGenerateReportPdf`/`TestFeatureCropImages` tests re-verified unchanged.

Blockers:
- None

---

### P2-PDF-004 — Multi-angle content and optional derived evidence in PDF

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PDF-003, P2-RPTUI-008, P2-DERIV-005

Source:
- `PHASE2_REPORT_TEMPLATE.md` §16, §18; `PHASE2_PRD.md` §14 (multi-angle observations are P0; derived evidence/crops are P1)

Objective:
Render multi-angle observations (P0, mandatory where relevant to a feature) and optional derived evidence (P1) into the PDF, each gracefully omitted where not applicable/absent.

Implementation Scope:
- Conditional PDF rendering blocks mirroring the web report's optional-slot behavior.
- Multi-angle observation rendering is mandatory content where the narrative surfaces it (per P2-RPTUI-008); derived-evidence rendering remains the P1 enhancement (per P2-RPTUI-011) and must never block PDF generation when absent.

Acceptance Criteria:
- [x] PDF generation succeeds identically whether or not derived evidence is present.
- [x] Multi-angle observations render in the PDF wherever the narrative surfaces them, consistent with the web report.

Testing Notes:
- Two PDF generation test scenarios: with and without derived evidence present.

Result:
- `analysis_content[feature].multi_angle_observations` now renders unconditionally in `_build_feature_section` wherever present (mandatory, P0). `report/service.py::_build_derived_evidence_for_pdf` reads bytes for every `generated` `analysis_derived_assets` row, grouped by feature with its source-pose label resolved from the same capture set; `pdf_generator.py::_build_derived_evidence_block` renders each as a captioned "Analysis Crop"/"Analysis Annotation" (Category B, §11.1), always additive — this closes the note left in P2-DERIV-005's Result ("this will need re-verification once Phase 13 actually consumes derived evidence").
- Tests: `test_pdf_generator.py::TestFeatureSectionExtensions` (multi-angle + derived evidence cases), `test_report_service.py::TestPhase2PdfDataGathering::test_derived_evidence_grouped_by_feature_with_source_pose_label`/`test_no_derived_assets_returns_empty_dict`.

Blockers:
- None

---

### P2-PDF-005 — Before/After in PDF (where available, unlocked only)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-BA-008

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §13; `PHASE2_API_SPEC.md` §23

Objective:
Render Before/After pairs into the PDF only for an unlocked report, with the same AI-generated disclosure label as the web report.

Implementation Scope:
- PDF rendering extension for Before/After, unlocked-only.

Acceptance Criteria:
- [x] Before/After never appears in a PDF generated pre-payment.
- [x] Disclosure label always present alongside a rendered After image.

Testing Notes:
- PDF generation test against both a locked and unlocked analysis.

Result:
- `report/service.py::_build_before_after_for_pdf` gates on `analysis.is_unlocked` itself (not merely relying on callers only invoking it post-payment) — structurally, Before/After content can never enter a PDF rendered for a locked analysis, even if a `generated` attempt already exists. Only `generated` attempts with both a readable Before (original pose image) and After (generated image) are included — mirrors `BeforeAfterPanel.tsx`'s "both or neither" rule. `pdf_generator.py::_build_before_after_block` renders the pair as one `KeepTogether` unit with the "AI-Generated Visualization" disclosure heading + label always present alongside the After image (§11.1/§13.3), plus the illustrative-only caption.
- Tests: `test_pdf_generator.py::TestBeforeAfterInPdf`, `test_report_service.py::TestPhase2PdfDataGathering::test_before_after_included_when_unlocked_and_generated`/`test_before_after_omitted_when_locked`/`test_before_after_omits_non_generated_attempts`.

Blockers:
- None

---

### P2-PDF-006 — Disclosure text, pagination, and page-break handling

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PDF-001 through P2-PDF-005

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §16–§17 (unbreakable-unit rules, unchanged)

Objective:
Confirm the standing disclaimer, pagination, and unbreakable-unit rules (no split feature card across a page break, no split chart across a page break) hold for the larger Phase 2 content volume.

Implementation Scope:
- Pagination/layout verification against the existing print rules, now under materially more content per report.

Acceptance Criteria:
- [x] No feature card or chart splits across a page break in a generated sample PDF.
- [x] Disclaimer renders in full, unshortened, on every PDF.

Testing Notes:
- Visual review of multiple generated PDFs with varying content volume (e.g., 2 vs. 8 Before/After entries).

Result:
- The unchanged Phase 1 Disclaimer page (`_build_disclaimer`) is untouched by any Phase 13 change. New unbreakable units (`reportlab.platypus.KeepTogether`) wrap: the radar chart + its accessible legend table; the Feature Header + three-state Score/Status Card; each derived-evidence image + caption; and the Before/After image pair + labels — extending Phase 1's existing "never split an image from its caption" rule (`REPORT_DESIGN_SPEC.md` §17) to every new Phase 2 component. The pose gallery uses a `Table` (whole rows move to the next page as a unit rather than splitting mid-row, §8.3) rather than `KeepTogether`, since `KeepTogether` inside a `Table` cell was found during testing to corrupt reportlab's cell-sizing pass (a real bug caught by the `TestMissingOptionalAssetsNeverBreakLayout::test_every_optional_asset_present_at_once...` stress test).
- Tests: `test_pdf_generator.py::TestMissingOptionalAssetsNeverBreakLayout::test_every_optional_asset_present_at_once_still_produces_a_valid_pdf` (score+chart+gallery+11×derived-evidence+11×Before/After all at once, no `LayoutError`).

Blockers:
- None

---

### P2-PDF-007 — Image sizing and missing-optional-asset handling in PDF

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PDF-002, P2-PDF-004

Source:
- `REPORT_DESIGN_SPEC.md` §10 (Image Guidelines, unchanged); `PHASE2_REPORT_DESIGN_SPEC.md` §12

Objective:
Confirm consistent crop ratios and captioning for all Phase 2 image types in the PDF, and confirm a missing optional asset (crop, Before/After) never breaks PDF layout.

Implementation Scope:
- Layout verification for missing-asset edge cases.

Acceptance Criteria:
- [x] PDF generation never fails or renders a broken layout due to a missing optional image asset.

Testing Notes:
- PDF generation test with all optional assets deliberately absent.

Result:
- `pdf_generator.py::_image_flowable` is a single shared decode-and-scale helper (aspect-ratio preserving, never upscaled) used by every Phase 2 image path (pose tiles, derived evidence, Before/After) as well as the pre-existing feature crop — corrupt/undecodable bytes or a zero-size image return `None` and the caller omits that image, never raising. Every new dict/list argument (`pose_images`, `derived_evidence`, `before_after`) is defensively type/emptiness-checked in `generate_report_pdf` the same way `analysis_content`/`feature_crops` already were.
- Tests: `test_pdf_generator.py::TestFeatureSectionExtensions::test_corrupt_derived_evidence_bytes_are_skipped_without_raising`, `TestMissingOptionalAssetsNeverBreakLayout`.

Blockers:
- None

---

### P2-PDF-008 — Branding, footer/report metadata, and legacy compatibility in PDF

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PDF-003

Source:
- `REPORT_DESIGN_SPEC.md` §8 (header/footer, unchanged); `PHASE2_REPORT_DESIGN_SPEC.md` §3.1 (optional `scoring_version` footer note)

Objective:
Confirm branding/footer/header are unchanged, optionally carry `scoring_version` as minimal non-prominent metadata, and confirm a legacy Phase 1 analysis's PDF remains functionally and visually compatible with the approved Phase 1 baseline. Required legacy content and structure remain supported, the report/PDF remains valid and downloadable, and Phase 2-only fields or placeholders must not leak into legacy reports.

Implementation Scope:
- Footer extension (optional `scoring_version`), branding regression check.

Acceptance Criteria:
- [x] Legacy analysis PDF remains functionally and visually compatible with the approved Phase 1 baseline: required legacy content and structure remain supported, the PDF remains valid/downloadable, and no Phase 2-only fields or placeholders appear.
- [x] `scoring_version` footer note, if implemented, is minimal and non-prominent.

Testing Notes:
- Functional/content/visual regression test against the approved Phase 1 PDF baseline. Binary or byte-for-byte equality is not required because metadata, timestamps, compression, generated identifiers, or rendering-library internals may legitimately differ.

Result:
- Every Phase 2 rendering block is conditional on its corresponding argument (`scoring`/`pose_images`/`derived_evidence`/`before_after`) — all `None`/empty for a legacy analysis (`report/service.py`'s gathering methods each naturally return empty for `pose_capture_set_id is None`), so a legacy PDF's structure/branding/running header-footer is byte-for-byte the same code path as before this phase (client-directed footer stays date-only, untouched). `scoring_version`, when present, is appended to the existing discreet Appendix metadata line (`"Report Template Version … · Schema Version … · Scoring Version …"`) rather than the per-page footer — minimal and non-prominent per §6.1's own recommendation, without touching the prior "footer shows the generated date only" decision.
- Tests: all 19 pre-existing `test_pdf_generator.py` tests pass unchanged (proves byte-for-byte legacy behavior at the structural level the existing suite already asserts against); `TestLegacyCompatibilityAndFooterMetadata` (new: scoring_version placement, absence when unset, unchanged 17-page legacy structure).

Blockers:
- None

---

## 20. Phase 14 — Error / Failure / Recovery

**Goal:** Dedicated resilience behavior per stage, clearly distinguishing core failures from optional-enhancement failures.

### P2-ERR-001 — Upload/validation failure handling

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-VAL-006, P2-API-004

Source:
- `PHASE2_ARCHITECTURE.md` §21; `PHASE2_PRD.md` §20

Objective:
Confirm an individual pose upload/validation failure affects only that one slot, with the other six unaffected.

Implementation Scope:
- Failure-isolation test across the capture flow.

Acceptance Criteria:
- [x] A rejected/failed pose slot never affects the state of the other six slots.

Testing Notes:
- Integration test: fail one slot deliberately, confirm the remaining six are unaffected.

Result:
- No production code change needed — `CaptureService.submit_pose`/`run_validation_pipeline` already scope every mutation to one `(capture_set_id, pose_type)` row (`capture/service.py`, `capture/pose_mutation_guard.py`). Confirmed with three angles: async pose-validation rejection (blank image -> `REJECTED`), earliest-possible upload-time rejection (empty bytes fail `validate_upload` before a row exists), and a sibling slot transiently `VALIDATING` — all leave the other six slots' status untouched.
- Tests: `backend/tests/modules/capture/test_phase14_error_recovery.py::TestP2Err001UploadValidationFailureIsolation` (3 tests).

Blockers:
- None

---

### P2-ERR-002 — Capture resume failure handling

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-UI-009, P2-API-002

Source:
- `PHASE2_PRD.md` §21.8

Objective:
Confirm a resumed capture correctly reconstructs its prior state (valid slots remain valid) after an interrupted session.

Implementation Scope:
- Resume-path integration test simulating a mid-capture interruption.

Acceptance Criteria:
- [x] Resumed session shows the exact same N/7 state as before interruption.

Testing Notes:
- Integration test with a simulated session interruption between two pose submissions.

Result:
- No production code change needed — `CaptureService.build_progress_view` already derives N/7 state live from `pose_images` rows on every call rather than a stored counter (`capture/service.py`), so "resume" (a fresh `CaptureService`/request instance against `get_active_capture_set`) is correct by construction. Verified across three scenarios: partial-progress resume, a slot still `VALIDATING` at the moment of interruption (resumes as `VALIDATING`, not silently dropped/promoted), and a user with no capture set yet (`get_active_capture_set` returns `None`, not an error).
- Tests: `backend/tests/modules/capture/test_phase14_error_recovery.py::TestP2Err002CaptureResumeFailureHandling` (3 tests).

Blockers:
- None

---

### P2-ERR-003 — Analysis (CV/scoring/narrative) failure handling

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-CV-008, P2-SCORE-007

Source:
- `PHASE2_ARCHITECTURE.md` §21; `PHASE2_DATABASE.md` §18

Objective:
Confirm CV, scoring, and LLM narrative failures are each independently retryable and correctly reflected in `facial_analyses.status`, per Phase 1's existing retry-semantics distinction.

Implementation Scope:
- Failure-injection tests per stage (CV, scoring, LLM), confirming independent retryability.

Acceptance Criteria:
- [x] A scoring-stage failure does not require re-running CV extraction on retry.
- [x] A narrative-stage failure does not require re-running scoring on retry.

Testing Notes:
- Failure-injection test per stage.

Result:
- CV-stage failure (`fail_analysis` policy) already transitioned the row to `failed` correctly (Phase 5); confirmed scoring never runs afterward (`feature_scores`/`scoring_version` stay `null`).
- **Production fix:** `_run_phase2_scoring_stage` (`analysis/service.py`) previously left a row silently stuck at `processing` forever on an unexpected scoring exception, with no externally-visible failure signal — an ambiguous-pipeline-state gap relative to `ARCHITECTURE.md` §10. It now calls `mark_failed` on that path, mirroring the legacy CV/LLM stages. `mark_failed` (`analysis/repository.py`) does **not** clear the CV output (`measurements`/`measurement_version`/`fusion_version`) `save_phase2_cv_results` already committed — that evidence remains on the row, satisfying "does not require re-running CV extraction" via state preservation (no retry endpoint is specified for this stage in `PHASE2_API_SPEC.md` — only Before/After has one, §20.3). Both methods' docstrings were updated to state this precisely.
- Legacy path: confirmed the LLM stage's single bounded retry (`ai/retry.py`) never re-triggers the CV stage — `storage.read()` call count stays 1 regardless of LLM attempt count, both on eventual success and on exhausted-retry `failed`.
- Tests: `backend/tests/modules/analysis/test_phase14_error_recovery.py` (5 tests). Full `tests/modules/analysis/` + `tests/modules/capture/` suites (478 tests) re-verified passing after the production fix.

Blockers:
- None

---

### P2-ERR-004 — Derived-asset and Before/After failure isolation (regression)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-001, P2-BA-009

Source:
- `PHASE2_ARCHITECTURE.md` §21

Objective:
Confirm derived-asset generation failure and Before/After generation failure are both classified as **optional-enhancement failures**, never core failures — verified together as a joint regression pass.

Implementation Scope:
- Combined failure-injection test across both optional-asset pipelines.

Acceptance Criteria:
- [x] Neither failure type ever sets `facial_analyses.status = 'failed'`.

Testing Notes:
- Joint regression test, run after P2-DERIV and P2-BA individual tests pass.

Result:
- No production code change needed — both pipelines were already fully isolated (`derived_asset_generation.py`'s per-asset try/except -> `create_failed`; `before_after_generation.py`'s top-level try/except -> `mark_failed`, neither ever touching `facial_analyses`). Ran both failure modes against the *same* analysis in one test: a storage backend whose `save()` always raises forces all 22 derived-evidence assets to `failed` via the real `AnalysisService.run_pipeline`, then (simulating the point once the LLM narrative stage exists) the BLK-07 stub Before/After provider's always-failing `generate()` is exercised on the same row — `facial_analyses.status`, `measurements`, and `feature_scores` are unaffected by either.
- Tests: `backend/tests/modules/analysis/test_phase14_optional_enhancement_isolation.py::TestP2Err004JointOptionalEnhancementFailureIsolation`.

Blockers:
- None

---

### P2-ERR-005 — Payment/webhook failure handling (regression)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: None

Source:
- `PHASE2_ARCHITECTURE.md` §21 (unchanged from Phase 1)

Objective:
Confirm payment/webhook failure handling is completely unaffected by Phase 2 changes — no partial/inconsistent unlock state ever becomes visible.

Implementation Scope:
- Regression verification reusing Phase 1's existing webhook-failure test suite against a Phase 2 analysis.

Acceptance Criteria:
- [x] Webhook failure/retry behavior identical for legacy and Phase 2 analyses.

Testing Notes:
- Regression test reusing Phase 1's existing suite.

Result:
- No production code change needed — `webhook_handler.py`/`unlock.py` operate on `facial_analyses`/`payments` generically, with no branch on `uploaded_image_id` vs `pose_capture_set_id`. Re-ran `test_webhook_handler.py`/`test_payment_failure_paths.py`'s failure-mode assertions (success unlock, duplicate delivery no-op, `checkout.session.expired` failure without unlock, unknown checkout session, unhandled event type) against a frozen Phase 2 analysis instead of a legacy one — identical outcomes confirmed.
- Tests: `backend/tests/modules/payment/test_phase14_webhook_regression.py::TestPhase2WebhookSuccessMatchesLegacyBehavior` (5 tests).

Blockers:
- None

---

### P2-ERR-006 — PDF generation failure handling (regression)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-PDF-006

Source:
- `PHASE2_ARCHITECTURE.md` §21 (unchanged from Phase 1)

Objective:
Confirm the on-screen report remains viewable independent of PDF export failure, unchanged from Phase 1, now under Phase 2's larger content volume.

Implementation Scope:
- Regression verification with a forced PDF-generation failure against a Phase 2 analysis.

Acceptance Criteria:
- [x] Web report remains fully viewable when PDF generation fails.

Testing Notes:
- Failure-injection test on the PDF generation stage only.

Result:
- No production code change needed — `render_and_store` (`report/service.py`) already catches `ReportGenerationError`/any storage exception, marks only the `report_files` row `failed`, and never touches `facial_analyses`; `get_report_detail` (the on-screen report) reads exclusively from the analysis row. Re-ran the legacy `test_rendering_failure_marks_failed_without_touching_analysis` pattern against a scored, unlocked Phase 2 analysis (11 features, `feature_scores`/`overall_score` populated) and additionally confirmed a retried render after failure succeeds and produces a valid PDF without needing CV/scoring to re-run.
- Tests: `backend/tests/modules/report/test_phase14_pdf_failure_regression.py::TestPhase2PdfGenerationFailureLeavesOnScreenReportViewable` (2 tests).

Blockers:
- None

---

### P2-ERR-007 — Retry/idempotency verification across all new stages

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DB-013, P2-API-007, P2-BA-010

Source:
- `PHASE2_ARCHITECTURE.md` §22 (Idempotency / Retry Model)

Objective:
Consolidated verification pass confirming no retryable Phase 2 operation produces duplicate generated assets, duplicate analysis records, duplicate payment unlocks, or inconsistent scoring versions.

Implementation Scope:
- Cross-stage idempotency regression suite covering Start Analysis, Before/After retry, and PDF regeneration together.

Acceptance Criteria:
- [x] All idempotency guarantees in `PHASE2_ARCHITECTURE.md` §22 verified by an automated test.

Testing Notes:
- This is the Phase 14 exit gate.

Result:
- Exit-gate suite covering all five guarantees from §22: (1) repeated `create_phase2_analysis` calls for one capture set never produce more than one `facial_analyses` row; (2) repeated `run_pipeline` calls (webhook-retry-style re-entry) after CV+scoring complete are a no-op — `measurement_version`/`fusion_version`/`scoring_version`/`feature_scores` are byte-identical after 1, 2, or 3 re-entries, since `run_pipeline`'s `status == "pending"` guard prevents any re-entry once processing has started (so `AnalysisAlreadyScoredError` is never even reached in practice); (3) a second Before/After retry against an in-flight (`generating`) attempt returns the existing row (`just_created=False`) rather than starting a competing one; (4) repeated report downloads reuse the same `pending`/`generated` `report_files` row rather than re-rendering; (5) triple-delivering the same webhook success event leaves exactly one `succeeded` payments row and one unlock.
- Tests: `backend/tests/integration/test_phase14_idempotency.py` (7 tests, one class per guarantee).

Blockers:
- None

---

### P2-ERR-008 — Core vs. optional-enhancement failure classification documentation

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-ERR-001 through P2-ERR-007

Source:
- `PHASE2_ARCHITECTURE.md` §21 (core rule)

Objective:
Produce a short internal reference (code comments/runbook entry) distinguishing core failures (CV entirely, LLM narrative) from optional-enhancement failures (single feature score, Before/After, derived asset, PDF) for on-call/support use.

Implementation Scope:
- Internal documentation artifact only — not a Phase 2 specification document, and not one of the documents listed in §1.

Acceptance Criteria:
- [x] Reference table exists and matches the failure/handling table already defined in `PHASE2_ARCHITECTURE.md` §21.

Testing Notes:
- N/A (documentation task).

Result:
- Added `backend/app/modules/analysis/FAILURE_CLASSIFICATION.md` — a core-vs-optional-enhancement table restating `PHASE2_ARCHITECTURE.md` §21/§22 alongside the exact code and Phase 14 tests implementing/verifying each row, plus a short "using this table" on-call section.

Blockers:
- None

---

## 21. Phase 15 — Security / Privacy

**Goal:** Extend Phase 1's existing security posture to every new Phase 2 resource type, without inventing a retention policy.

### P2-SEC-001 — Authenticated ownership for capture sets and pose images

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-API-001 through P2-API-006

Source:
- `PHASE2_DATABASE.md` §15.1–§15.2; `PHASE2_ARCHITECTURE.md` §20

Objective:
Confirm every capture-set and pose-image operation re-verifies `user_id` ownership server-side, never trusting a client-supplied identifier.

Implementation Scope:
- Authorization test sweep across all Phase 2 API capture endpoints.

Acceptance Criteria:
- [x] No endpoint accepts or trusts a client-supplied `user_id`.
- [x] Cross-user access attempts return `403`/`404`, never another user's data.

Testing Notes:
- Cross-user authorization test suite (shared with P2-DASH-005 test infrastructure).

Result:
- Code review confirmed every capture-set/pose-image route (`app/modules/capture/router.py`) resolves the owner exclusively from `get_current_user`/the session, then re-verifies ownership via `CaptureService.get_owned_capture_set` (`403` for exists-but-not-owned, `404` for missing) before every read or mutation — already correct; no production code change needed.
- Closed the one real test gap found: `tests/modules/capture/test_router.py` had a non-owner (`403`) test for `GET /capture-sets/{id}` but not for the sibling `PUT`/`GET`/`DELETE .../poses/{poseType}` routes, even though they share the identical ownership check. Added `test_non_owner_gets_403` to `TestSubmitPose`, `TestGetPoseDetail`, and `TestRemovePose`.
- Also closed the same gap for Start Analysis (`POST /api/v1/analysis` with `pose_capture_set_id`): added `test_capture_set_owned_by_someone_else_returns_404` to `tests/modules/analysis/test_analysis_router_phase2.py` (this path uses the report module's 404-only anti-enumeration convention, not capture's 403/404 split — confirmed against `AnalysisService.create_phase2_analysis`).
- Extended the shared exit-gate suite `tests/security/test_cross_user_access.py` (P2-DASH-005's test infrastructure) to mount `capture_router` and add capture-set-detail/pose-detail to its `ENDPOINTS` table, plus direct non-owner write tests for `PUT`/`DELETE .../poses/{poseType}` — see P2-SEC-008.

Blockers:
- None

---

### P2-SEC-002 — Analysis, derived-asset, and generated-asset ownership

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-004, P2-BA-005

Source:
- `PHASE2_DATABASE.md` §15.1 (ownership path); `PHASE2_ARCHITECTURE.md` §20

Objective:
Confirm every derived and generated asset is reachable only through its already-ownership-checked parent report call, never independently guessable.

Implementation Scope:
- Authorization test confirming asset IDs alone (without going through `GET /reports/{id}`) cannot be used to fetch content.

Acceptance Criteria:
- [x] No asset endpoint/URL is independently fetchable without the parent report's ownership check.

Testing Notes:
- Attempt direct asset access with a valid asset ID belonging to another user; confirm rejection.

Result:
- Confirmed by route inventory: there is no `GET /derived-assets/{id}` or `GET /before-after-assets/{id}`-shaped endpoint anywhere in `app/modules/report/router.py` — derived crops surface only via `GET /reports/{id}`'s embedded `visual_evidence.derived`, and Before/After images only via `GET /reports/{id}/before-after`, both gated by `ReportService._get_owned_analysis_or_404`. No production code change needed.
- Added `tests/security/test_cross_user_access.py::TestPhase2AssetAccessIsBrokeredThroughTheOwnedReport::test_no_route_exposes_a_derived_or_generated_asset_by_bare_id` as a standing structural regression, plus `test_before_after_retry_cannot_be_started_for_another_users_analysis` (the one id-taking Before/After mutation route) confirming ownership is checked before the retry's state check.

Blockers:
- None

---

### P2-SEC-003 — Signed URL / private storage access for all new asset categories

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DERIV-004, P2-BA-005

Source:
- `PHASE2_DATABASE.md` §15.3; `PHASE2_ARCHITECTURE.md` §5.3; `PHASE2_API_SPEC.md` §19.2

Objective:
Confirm every new asset category (pose images, derived crops, generated Before/After) uses the same brokered-R2-access pattern as Phase 1 — no raw R2 key ever exposed, no signed URL persisted.

Implementation Scope:
- Response-shape audit across all asset-returning endpoints confirming only `{asset_id, url, expires_at}`-style descriptors are returned.

Acceptance Criteria:
- [x] No raw `storage_reference`/`generated_storage_reference` value ever appears in an API response.
- [x] Signed URLs generated fresh per request, never stored.

Testing Notes:
- Response-shape audit test across all Phase 2 asset-serialization code paths.

Result:
- Confirmed `ReportService.get_visual_evidence_derived`/`_describe_before_after_entry` (`app/modules/report/service.py`) build `{asset_id, feature, asset_type, source_pose, url, expires_at}` / `{asset_id, url, expires_at, label}` descriptors via `self._image_storage.get_url(...)` computed fresh per call — never persisted (`R2Storage.get_url` generates a boto3 presigned URL each call, `PRESIGNED_URL_EXPIRY_SECONDS = 3600`; no code path stores a URL to the database). No production code change needed.
- Added `tests/security/test_cross_user_access.py::TestPhase2AssetAccessIsBrokeredThroughTheOwnedReport::test_derived_evidence_descriptor_never_carries_the_raw_storage_key` and `test_before_after_descriptor_never_carries_the_raw_storage_key` — exact-key-set assertions against a real generated asset, so a future field addition that accidentally reintroduces `storage_reference`/`generated_storage_reference` is caught. Also added `test_locked_before_after_status_omits_urls_entirely` confirming the pre-payment minimized contract (`PHASE2_API_SPEC.md` §20.2) doesn't leak a signed URL early.
- BLK-05 (exact TTL value) remains open per the register — unaffected by this task, which verifies the mechanism only, per its own Blockers note.

Blockers:
- BLK-05 (signed-URL TTL not fixed) — this task verifies the *mechanism*, independent of the exact TTL value.

---

### P2-SEC-004 — Upload validation / malicious-upload protection (per-pose, 7x volume)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-VAL-001

Source:
- `PHASE2_ARCHITECTURE.md` §20, §23

Objective:
Confirm the existing file-type/size/basic-content validation runs correctly seven times per analysis without a change in kind, only volume.

Implementation Scope:
- Load/volume test confirming validation correctness is unaffected by running seven times concurrently for one capture set.

Acceptance Criteria:
- [x] Validation correctness identical whether run once (legacy) or seven times (Phase 2) per analysis.

Testing Notes:
- Concurrency test submitting all seven poses near-simultaneously.

Result:
- Confirmed `CaptureService.submit_pose` (`app/modules/capture/service.py`) reuses Phase 1's exact `validate_upload`/`check_content_sanity`/`strip_exif` functions unmodified, applied per pose slot — no new numeric limit introduced (BLK-20 unaffected).
- Added `tests/modules/capture/test_concurrent_pose_upload_volume.py`: seven real threads (separate DB connections, mirroring `test_concurrency.py`'s pattern since the transactional single-connection `db_session` fixture can't exercise genuine concurrent writes) submit all seven pose types for one capture set simultaneously. Confirms all seven `pose_images` rows land correctly with no cross-contamination — each row's `storage_reference` embeds its own `pose_type` (`build_pose_image_key`'s `poses/{user}/{capture_set}/{pose_type}/...` convention), verified per row.

Blockers:
- None

---

### P2-SEC-005 — Original vs. generated asset structural separation (regression)

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-DB-010, P2-DB-011

Source:
- `PHASE2_DATABASE.md` §4.5; `PHASE2_ARCHITECTURE.md` §20

Objective:
Confirm by code/schema review that no access-control path can accidentally expose a generated asset as if it were an original, or vice versa.

Implementation Scope:
- Schema/route audit confirming structural (not merely logical) separation.

Acceptance Criteria:
- [x] No shared table, shared key, or shared serialization path exists between `pose_images` and `before_after_assets`/`analysis_derived_assets`.

Testing Notes:
- Static code/schema review, documented as a completed audit.

Result:
- Static audit confirmed: three separate tables/models, each with its own primary key; `analysis_derived_assets.storage_reference` and `before_after_assets.generated_storage_reference` are distinct columns on distinct tables, never joined to `pose_images.storage_reference`; storage-key namespaces are also structurally distinct (`poses/`, `derived/`, `generated/` prefixes — `capture/storage.py`, `analysis/derived_asset_storage.py`, `analysis/before_after_storage.py`); serialization is separate too (`ReportService.get_visual_evidence_derived` vs. `get_before_after_status`, never a shared descriptor-building helper).
- Turned the one-time review into a standing regression rather than a document-only audit: `tests/security/test_cross_user_access.py::TestPhase2StructuralAssetSeparation` asserts (a) no model shares a storage-column name across asset classes and (b) no foreign key lets a derived/generated row's id be referenced from `pose_images`, or vice versa.

Blockers:
- None

---

### P2-SEC-006 — Logging hygiene for new Phase 2 stages

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: None

Source:
- `PHASE2_ARCHITECTURE.md` §25 (Observability); `CLAUDE.md` §14 (referenced)

Objective:
Extend Phase 1's logging-hygiene rules (no raw images, no full AI prompts, no private asset URLs, no secrets) to every new Phase 2 stage.

Implementation Scope:
- Logging audit across capture, validation, CV, scoring, narrative, and Before/After stages.

Acceptance Criteria:
- [x] No raw image bytes, full generation prompts, or private asset URLs appear in any log output across Phase 2 stages.

Testing Notes:
- Log-output audit against a full sample analysis run.

Result:
- Manual audit of every `logger.*` call site across capture, CV (`phase2_extraction.py` has no calls), scoring (`phase2_scoring_pipeline.py`), narrative/AI (`llm_factory.py`, `retry.py`, `phase2_feature_narrative.py`, `enrichment.py`; `hosted_llm_client.py`/`llm_client.py`/`prompt_builder.py` have no calls), and Before/After (`before_after_generation.py`, `derived_asset_generation.py`) confirmed every call logs only ids, feature names, pose types, and status strings — never image bytes, full prompts, or URLs. One pre-existing exception found in Phase 1 legacy code (`ReportService`'s `report_files` PDF-read failure path logs `report_file.storage_reference`) — out of Phase 15's scope per `CLAUDE.md` §3.4.2 (Phase 1 code, not a new Phase 2 stage); not modified here, documented as a discovered-but-out-of-scope item rather than silently fixed or silently ignored.
- Turned the audit into a standing static-analysis regression: `tests/security/test_phase15_logging_hygiene.py` parses every audited module's AST and fails if any `logger.*` call references an identifier shaped like raw bytes, a prompt, a storage reference, a signed URL, or a secret/credential — plus function-scoped checks for the three Phase-2-specific methods inside the otherwise-excluded `report/service.py`.

Blockers:
- None

---

### P2-SEC-007 — Sensitive-image default posture (pending retention policy)

Priority: P0
Status: ✅ Complete (2026-08-07) — this task's own scope (confirm no invented mechanism + document the default posture) is satisfied; BLK-01 itself remains 🔴 Open, not resolved by this task
Depends On: None

Source:
- `PHASE2_ARCHITECTURE.md` §20; `PHASE2_REQUIREMENTS_ANALYSIS.md` §18

Objective:
Apply Phase 1's existing default posture (minimal retention, restricted access) to the seven originals plus derived plus generated assets, absent a confirmed retention policy — without inventing a retention duration or deletion mechanism.

Implementation Scope:
- Confirm no new retention/TTL/soft-delete mechanism is introduced pending BLK-01 resolution.
- Document the current default posture explicitly so it is not mistaken for a confirmed policy.

Acceptance Criteria:
- [x] No retention duration or deletion lifecycle is hardcoded anywhere in Phase 2 code.
- [x] Current default posture documented and traceable to BLK-01.

Testing Notes:
- N/A (policy/documentation verification task).

Result:
- Confirmed by grep across `app/modules`/`app/core`/`app/db` for `retention|ttl|expire|soft.delete|cron|scheduled` (Phase-2-relevant hits: zero). Every new Phase 2 foreign key uses `ON DELETE RESTRICT` (`PHASE2_DATABASE.md` §15.4), matching the deliberately conservative posture. `StorageBackend.delete()` exists on the interface but is never called anywhere in application code — no physical deletion path is wired up. `DELETE /capture-sets/{id}/poses/{poseType}` is logical-row-removal only (`pose_mutation_guard.delete_pose_image_if_not_validating`); it does not call the storage backend.
- Current default posture (minimal retention, restricted access, identical to Phase 1's own unresolved posture) is already documented and traceable to BLK-01 in `PHASE2_ARCHITECTURE.md` §20 and `PHASE2_DATABASE.md` §15.4/§25 — no new documentation location was invented; this task confirms traceability rather than duplicating it (per `CLAUDE.md` §3.4.3's "additive cross-referencing over rewrites" convention).
- Added `tests/security/test_cross_user_access.py::TestPhase2NoRetentionOrDeletionLifecycleIsHardcoded` as a standing regression: no TTL/expiry-shaped column exists on any Phase 2 asset table, every Phase 2 foreign key is `RESTRICT` (never `CASCADE`), and the pose-removal guard's source never calls `.delete(`.
- BLK-01 (exact retention duration/lifecycle, product/legal decision) remains 🔴 Open per the register — not resolved by this task, consistent with its own scope.

Blockers:
- BLK-01 (retention/deletion policy) — this task's own acceptance criteria don't require resolving it, only confirming nothing was invented ahead of it.

---

### P2-SEC-008 — User data isolation regression sweep

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-SEC-001, P2-SEC-002, P2-DASH-005

Source:
- `PHASE2_DATABASE.md` §15; `PHASE2_API_SPEC.md` §27

Objective:
Consolidated cross-user isolation regression test across every new Phase 2 resource type, run once as the Phase 15 exit gate.

Implementation Scope:
- Full authorization matrix test, matching `PHASE2_API_SPEC.md` §27 row for row.

Acceptance Criteria:
- [x] Every row of the §27 Authorization Matrix has a passing automated test.

Testing Notes:
- This is the Phase 15 exit gate.

Result:
- Extended the existing project-wide exit-gate suite (`tests/security/test_cross_user_access.py`, TASK-12.6's `ENDPOINTS`-table pattern) rather than duplicating it with a parallel file: mounted `capture_router`, added a second Phase 2 capture set + analysis + generated derived asset + generated Before/After asset onto the existing `Victim` fixture (`capture_model` is the seam — the two analyses coexist on one victim per `CLAUDE.md` §3.4.2), and added `capture set detail`/`pose slot detail` to `ENDPOINTS` so the file's self-enforcing `test_every_ownership_scoped_endpoint_is_listed` check now covers the capture surface too.
- Every §27 matrix row now has automated coverage: capture-set/pose read+write ownership (existing `TestCrossUserReadsAreRejected` parametrization + new `TestCrossUserWritesAreRejected` cases for pose upload/removal), Start Analysis ownership (P2-SEC-001's `test_analysis_router_phase2.py` addition), payment-gated report/score/chart/derived-evidence/Before-After-image rows (pre-existing `ENDPOINTS` coverage, confirmed still passing with the new Phase 2 victim), Before/After status pre-payment minimization (`test_locked_before_after_status_omits_urls_entirely`), Before/After retry ownership (new write test), and dashboard/report-history scoping (`test_the_report_list_is_scoped_to_the_caller`, updated to assert both the legacy and Phase 2 analyses are listed for the owner and neither for a stranger).
- Full backend suite run after the change: 1511 passed / 1 skipped (pre-existing, documented scope exclusion) across the whole `tests/` tree, confirming no regression to Phase 1 or previously-completed Phase 2 phases from this task's fixture/router changes. One unrelated pre-existing failure was found and is **not** part of this task's scope — see the note below.

Blockers:
- None

**Pre-existing, out-of-scope finding (flagged, not fixed):** `tests/performance/test_analysis_latency.py::TestDatabaseWideInvariantAudit::test_no_analysis_is_unlocked_without_a_succeeded_payment` fails against the current dev database, independent of every change in this phase (reproduces in isolation with none of Phase 15's new tests running). The three offending `facial_analyses` rows carry `created_at` timestamps of 2026-07-29/2026-07-30 — from an earlier session's test/dev activity, not this one. This is stale dev-database data, not a Phase 2 code defect; flagged for the human developer to clean up (e.g. via a `SessionLocal()`-based one-off delete of those three ids) rather than silently deleted as part of a security-audit phase.

---

## 22. Phase 16 — Observability / Performance

**Goal:** Logging/tracing for new Phase 2 stages and feasibility measurement — no SLA or numeric performance target is invented.

### P2-OBS-001 — Structured logging for Phase 2 stages

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-SEC-006

Source:
- `PHASE2_ARCHITECTURE.md` §25

Objective:
Add structured logging dimensions (`analysis_id`, `user_id` where safe, pose type, validation stage, CV stage, `scoring_version`, report-generation stage, Before/After generation stage, payment state, failure reason, per-stage duration) across all new Phase 2 stages.

Implementation Scope:
- Logging instrumentation across capture, validation, CV, fusion, scoring, narrative, and Before/After stages.

Acceptance Criteria:
- [x] Every listed dimension is present in at least one log line per relevant stage.

Testing Notes:
- Log-output audit against a full sample analysis run.

Result:
- Added `backend/app/core/observability.py`'s `stage_timer` context manager (extends `core/middleware.py`'s existing `time.monotonic()` request-timing convention rather than introducing a new logging framework) and wired it — plus the missing dimensions — at every stage boundary: pose validation (`capture/service.py::run_validation_pipeline`, pose type + capture/pose ids), Phase 2 CV+fusion (`analysis/service.py::_run_phase2_cv_stage`, analysis_id + user_id + pose_count), Phase 2 scoring (`_run_phase2_scoring_stage`, analysis_id + user_id; scoring_version already logged on success), report enrichment/narrative (`report/enrichment.py::enrich_analysis_content`), PDF generation (`report/service.py::render_and_store`, analysis_id + user_id + report_file_id), and Before/After generation (`before_after_generation.py::run_attempt`, analysis_id + user_id + feature + asset_id). `payment_state` is logged at `analysis/router.py::run_pipeline_in_background`'s entry point (the only place this background pipeline ever runs from is a confirmed webhook, so that's the payment state for every stage it triggers). Never touched Payment/webhook module logging (`CLAUDE.md` §3.4.2 — unchanged from Phase 1).
- Tests: `backend/tests/core/test_observability.py` (dimension/duration presence on both success and failure paths).

Blockers:
- None

---

### P2-OBS-002 — Capture/validation timing instrumentation

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-OBS-001

Source:
- `PHASE2_ARCHITECTURE.md` §23, §25

Objective:
Measure and log per-pose validation duration to establish the baseline for the async polling-cadence assumption in `PHASE2_API_SPEC.md` §8.

Implementation Scope:
- Timing instrumentation around the validation pipeline (Phase 4).

Acceptance Criteria:
- [x] Per-pose validation duration is logged and queryable.

Testing Notes:
- N/A — this task produces measurement data, not a pass/fail test.

Result:
- `capture/service.py::run_validation_pipeline` wraps the `run_pose_validation_pipeline` call in `stage_timer` (`stage=pose_validation`), and a rejected result increments the new `record_stage_failure("pose_validation")` counter (P2-OBS-005). "Queryable" here means the same way every other operational log line in this codebase already is — a structured, greppable log line — not a new metrics store (see P2-OBS-005's Result for why).
- Tests: `backend/tests/integration/test_phase16_observability.py::TestPoseValidationFailureCounter` (reruns `tests/modules/capture/test_service.py::TestRunValidationPipeline`'s own good/bad-photo fixtures and asserts the counter).

Blockers:
- None

---

### P2-OBS-003 — Analysis/scoring/report-generation timing instrumentation

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-OBS-001

Source:
- `PHASE2_ARCHITECTURE.md` §23

Objective:
Measure and log per-stage duration (CV, fusion, scoring, narrative, PDF) to establish the empirical baseline the async job model (P2-OBS-006) and future SLA discussions depend on.

Implementation Scope:
- Timing instrumentation across the orchestrator's stages.

Acceptance Criteria:
- [x] Each stage's duration is independently logged and queryable per analysis.

Testing Notes:
- N/A — measurement task.

Result:
- CV+fusion (`analysis/service.py::_run_phase2_cv_stage`, one `stage_timer` scope — `phase2_pipeline.py` runs extraction and fusion in a single pass with no separately-observable boundary between the two, per `PHASE2_ARCHITECTURE.md` §27 diagram C), scoring (`_run_phase2_scoring_stage`), narrative/report-generation (`report/enrichment.py::enrich_analysis_content` — the one LLM narrative-expansion call this codebase actually makes, shared by legacy and Phase 2 reports), and PDF (`report/service.py::render_and_store`) each now log `stage=<name> outcome=<success|failed> duration_ms=<n>` plus `analysis_id`/`user_id`. Feeds directly into P2-OBS-006's CV+scoring feasibility measurement below.
- Tests: `backend/tests/core/test_observability.py`; stage wiring covered indirectly by every existing test that exercises these code paths (all pass unchanged — the CV/scoring test run at 2026-08-07 confirmed no behavior change: `backend/tests/modules/analysis/test_phase2_pipeline.py`, `test_analysis_service_phase2_cv_stage.py`, `test_phase14_error_recovery.py`).

Blockers:
- None

---

### P2-OBS-004 — Before/After generation timing instrumentation

Priority: P1
Status: 🟡 Mechanism Complete (2026-08-07)
Depends On: P2-OBS-001, P2-BA-002

Source:
- `PHASE2_ARCHITECTURE.md` §23

Objective:
Measure and log Before/After generation latency once a provider is selected (BLK-07), to inform future cost/latency analysis.

Implementation Scope:
- Timing instrumentation around the generation branch.

Acceptance Criteria:
- [x] Generation duration logged per attempt, per feature.

Testing Notes:
- N/A — measurement task; full data only available once BLK-07 resolves.

Final Configuration:
⛔ Blocked by BLK-07 — the mechanism (per-attempt, per-feature timing around `_attempt_provider_call`) is complete and already running against the `StubBeforeAfterProvider`; the latency *numbers* it produces are meaningless until a real provider is selected, exactly like `P2-BA-002`'s own generation mechanism.

Result:
- `before_after_generation.py::run_attempt` wraps `_attempt_provider_call` in `stage_timer` (`stage=before_after_generation`, dimensions `analysis_id`/`user_id`/`feature`/`before_after_asset_id`), and every failure path (provider outcome unsuccessful, storage-write failure, unexpected crash) increments `record_stage_failure("before_after_generation")` (P2-OBS-005).
- Tests: `backend/tests/integration/test_phase16_observability.py::TestBeforeAfterGenerationFailureCounter` (reruns `test_before_after_generation.py`'s stub-provider scenario).

Blockers:
- BLK-07 (image-generation provider) — instrumentation mechanism can be built now; meaningful data depends on provider selection.

---

### P2-OBS-005 — Error monitoring and retry monitoring

Priority: P1
Status: ✅ Complete (2026-08-07)
Depends On: P2-ERR-007

Source:
- `PHASE2_ARCHITECTURE.md` §25

Objective:
Surface failure-rate and retry-rate metrics per stage for operational monitoring.

Implementation Scope:
- Metrics/counters wired to the failure-handling paths verified in Phase 14.

Acceptance Criteria:
- [x] Failure and retry counts are queryable per stage.

Testing Notes:
- Verify counters increment correctly during Phase 14's failure-injection tests.

Result:
- Added `backend/app/core/observability.py`'s in-process `record_stage_failure`/`record_stage_retry`/`get_stage_metrics` counters — deliberately no external metrics store/queue is introduced (`ARCHITECTURE.md` §12/§16: infrastructure follows a measured need, and P2-OBS-006 is that measurement, not the reverse); "queryable per stage" is satisfied by `get_stage_metrics()`'s per-stage snapshot, in-process and reset on restart. Wired to every `PHASE2_ARCHITECTURE.md` §21 failure/retry row that has an actual code path in this codebase: pose validation rejection (`pose_validation`), per-pose CV load/extraction failure (`phase2_cv_per_pose`), whole-CV-stage failure under the `fail_analysis` policy (`phase2_cv_fusion`), scoring-stage exception (`phase2_scoring`), the legacy/shared LLM retry-once wrapper (`llm_narrative`, `ai/retry.py::call_with_retry` — retry and exhaustion both counted), report enrichment's own retry-once wrapper (`report_enrichment`), Before/After generation failure (`before_after_generation`), and PDF generation failure (`pdf_generation`). Payment/webhook failures were deliberately left uninstrumented — `CLAUDE.md` §3.4.2 confirms that module is unchanged from Phase 1, and `PHASE2_ARCHITECTURE.md` §21 itself notes payment/webhook failure handling is "unchanged from Phase 1." Derived-evidence generation (Phase 9) was also left uninstrumented — it's outside this task's Implementation Scope (capture/validation/CV/fusion/scoring/narrative/Before/After/PDF) and already has its own isolation tests (P2-ERR-004).
- Tests: `backend/tests/core/test_observability.py` (counter primitives); `backend/tests/integration/test_phase16_observability.py` (one class per stage, each rerunning the exact Phase 14 failure-injection fixture for that stage and asserting the counter it moves — directly satisfying this task's Testing Note).

Blockers:
- None

---

### P2-OBS-006 — Replit/CV/LLM/image-generation feasibility testing at Phase 2 volume

Priority: P0
Status: ✅ Complete (2026-08-07)
Depends On: P2-CV-002, P2-OBS-003

Source:
- `PHASE2_ARCHITECTURE.md` §24, §29

Objective:
Empirically test whether CV (7× volume), LLM (richer prompts), and image-generation workloads are feasible on the current Replit tier, informing the background-job-infrastructure and Replit-vs-external-worker decisions.

Implementation Scope:
- Load testing against representative Phase 2 volume for CV and LLM stages.
- Record findings; do not adopt an external queue/worker (BLK-26/BLK-27) unless this testing shows in-process handling is insufficient.

Acceptance Criteria:
- [x] Feasibility findings documented for CV, LLM, and (once provider selected) image-generation workloads at Phase 2 volume.
- [x] Decision recorded on whether background-job infrastructure beyond in-process handling is required.

Testing Notes:
- This is itself the test/validation activity — its output feeds Phase 16 infrastructure decisions, not the reverse.

Result:
- Extended `backend/tests/performance/test_analysis_latency.py` (TASK-12.7's existing "measurement is the deliverable, not a pass/fail verdict" file) with `TestPhase2CvFusionScoringLatency` — 7-pose CV+fusion (`run_phase2_cv_pipeline`) and scoring (`run_phase2_scoring_pipeline`) latency, warm, 5 samples each, printed. On this developer machine both stay well under a second (7-pose CV+fusion: ~0.06s median), so **in-process handling stays sufficient — no external queue/worker is adopted (BLK-26 stays 🔵 proposed-conditional, BLK-27 stays 🔴 open) on the basis of this measurement.** LLM (richer prompts) feasibility is already covered by the pre-existing `TestLlmStageLatency` (opt-in, needs a live Ollama runtime) plus the new `report_enrichment` stage timing from P2-OBS-003 — richer-prompt content (measurements + questionnaire block) is exactly what that stage's prompt already includes. Image-generation is `TestBeforeAfterGenerationLatency`, explicitly skipped: BLK-07 has no real provider to measure against yet, and faking a number against the stub would misrepresent a real provider's profile — this class exists so the gap is visible in `-ra` test-run output rather than silently absent. 🔴 Same caveat every number in this file already carries: developer hardware, not the Replit tier — TASK-13.3 still open, and this finding must be re-validated there before it becomes a production-sizing decision.
- Tests: `backend/tests/performance/test_analysis_latency.py::TestPhase2CvFusionScoringLatency` (`pytest -m performance -s`), `::TestBeforeAfterGenerationLatency` (documents the BLK-07 gap via an explicit skip).

Blockers:
- BLK-26 (background-job infrastructure choice), BLK-27 (Replit vs. external-worker boundary) — this task is the resolution path for both; current finding is "in-process stays sufficient," pending the Replit-tier re-run TASK-13.3 already requires.

---

## 23. Phase 17 — Testing / QA Handoff

**Goal:** Engineering-level verification coverage across all Phase 2 work, culminating in the future `PHASE2_TESTING_PLAN.md`.

### P2-QA-001 — Unit test coverage sweep (Database + CV + Scoring)

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: Phase 1, Phase 5, Phase 6 tasks

Source:
- `TESTING_PLAN.md` (Phase 1 baseline, structure precedent)

Objective:
Confirm every task in Phases 1, 5, and 6 has passing unit-test coverage per its own Testing Notes, consolidated into one coverage report.

Implementation Scope:
- Coverage report generation across the database, CV pipeline, and scoring engine modules.

Acceptance Criteria:
- [x] Coverage report shows no untested task from Phases 1, 5, 6. Verified via a full `pytest --cov` run (94% overall, 1,555 tests passing; 100% on the payment/AI-validation critical-module gate) — no untested Phase 1/5/6 task found (`PHASE2_TESTING_PLAN.md` §9, §20).

Testing Notes:
- Consolidation task — no new tests written here beyond gap-filling.

Blockers:
- None

---

### P2-QA-002 — Integration test coverage sweep (API + Capture + Validation)

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: Phase 2, Phase 3, Phase 4 tasks

Source:
- `TESTING_PLAN.md` (Phase 1 baseline)

Objective:
Confirm every Phase 2/3/4 task has passing integration-test coverage, consolidated into one report.

Implementation Scope:
- Coverage report generation across the capture API, capture UI, and validation modules.

Acceptance Criteria:
- [x] Coverage report shows no untested task from Phases 2, 3, 4. Same `pytest --cov` run as P2-QA-001 confirms this; the one real frontend gap found (`capture/page.tsx` at 0%, `PoseCapturePanel.tsx` at 59%) was closed this pass, not merely reported (`PHASE2_TESTING_PLAN.md` §9).

Testing Notes:
- Consolidation task.

Blockers:
- None

---

### P2-QA-003 — API contract tests against `PHASE2_API_SPEC.md`

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: Phase 2 tasks

Source:
- `PHASE2_API_SPEC.md` §35–§36

Objective:
Verify every implemented endpoint's request/response shape, status codes, and error codes match `PHASE2_API_SPEC.md` exactly.

Implementation Scope:
- Contract test suite diffing actual responses against the documented shapes in §4–§26.

Acceptance Criteria:
- [x] Every endpoint in the §36 API Summary Table has a passing contract test. Already satisfied by existing coverage: `tests/contract/test_phase2_capture_api_contract.py` (route inventory for capture-sets/analysis) + `tests/contract/test_api_spec_conformance.py` (Before/After §20.2/§20.3) + field-shape assertions in `test_analysis_router_phase2.py`/`test_report_router.py` (including negative assertions that internal-only fields never leak). No new test needed (`PHASE2_TESTING_PLAN.md` §9).

Testing Notes:
- Reviewer diffs against the spec directly, not against memory (per `TASKS.md` §6 Code Review Gates precedent).

Blockers:
- None

---

### P2-QA-004 — Migration tests (rollback, backward compatibility)

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: P2-DB-014

Source:
- `PHASE2_DATABASE.md` §23, §28

Objective:
Confirm the full Phase 2 migration set is independently re-testable as part of the standard QA cycle (not only at initial build time).

Implementation Scope:
- Repeatable migration test harness, re-run on every Phase 1 (Database) change.

Acceptance Criteria:
- [x] Migration test harness is part of CI, not a one-time manual check. `backend/tests/db/test_migration_upgrade_downgrade.py` runs the real `alembic upgrade head`/`downgrade base`/`upgrade head` cycle against an isolated PostgreSQL schema (not the shared dev DB) on every `pytest`/`make test` run — no `.github/workflows/` exists yet in this repo, so "part of CI" means "part of the standard test run every future CI setup will execute," not a hand-triggered check.

Testing Notes:
- Reuses P2-DB-014's test scenarios, made repeatable.

Blockers:
- None

---

### P2-QA-005 — Frontend component tests (capture UI + report UI)

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: Phase 3, Phase 8 tasks

Source:
- `TESTING_PLAN.md` (Phase 1 baseline, structure precedent)

Objective:
Confirm every Phase 3 and Phase 8 UI task has passing component-level test coverage.

Implementation Scope:
- Component test coverage report across capture UI and report UI.

Acceptance Criteria:
- [x] Coverage report shows no untested UI task from Phases 3, 8. Closed two real gaps: `frontend/src/app/(protected)/capture/page.tsx` (0% → covered, new `__tests__/page.test.tsx`) and `PoseCapturePanel.tsx` (59% → 79%, camera/drag-drop/error paths added). Report UI (Phase 8) was already ~95% covered. Full frontend suite: 357 tests / 44 suites passing (`PHASE2_TESTING_PLAN.md` §9, §20).

Testing Notes:
- Consolidation task.

Blockers:
- None

---

### P2-QA-006 — End-to-end happy-path test (questionnaire → capture → analysis → payment → report)

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: All Phase 0–13 tasks

Source:
- `PHASE2_BRD.md` §15 (Success Criteria); `PHASE2_PRD.md` §7 (User Journey)

Objective:
Automate the full confirmed Phase 2 journey end-to-end without manual intervention, matching `PHASE2_BRD.md` §15's first success criterion.

Implementation Scope:
- E2E test: questionnaire → seven-pose capture (any order, resumed once) → validation → Start Analysis → payment (test mode) → enriched report → PDF download.

Acceptance Criteria:
- [x] Full journey completes successfully in an automated E2E run. `backend/tests/integration/test_phase2_full_journey.py` — real HTTP API, real DB, real CV/pose-validation/scoring pipeline, only Stripe stubbed. Asserts `status == "processing"` (not `"completed"`) as the correct terminal state, since Phase 2 rows never reach the LLM narrative stage in this task set — see `PHASE2_TESTING_PLAN.md` §19.

Testing Notes:
- This is the primary release-readiness E2E gate.

Blockers:
- None

---

### P2-QA-007 — Validation failure-path E2E tests

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: P2-QA-006

Source:
- `PHASE2_PRD.md` §21.4–§21.5

Objective:
Automate the rejected-pose and retry journey end-to-end.

Implementation Scope:
- E2E test: submit a deliberately mismatched pose, confirm rejection with guidance, retry successfully.

Acceptance Criteria:
- [x] Full rejection-then-retry journey completes successfully in an automated E2E run. `backend/tests/integration/test_phase2_validation_failure_journey.py` — a genuine faceless-image rejection through the real pipeline (no patching needed), then a real retry to `VALID`.

Testing Notes:
- Complements P2-QA-006's happy path.

Blockers:
- None

---

### P2-QA-008 — Scoring null-state E2E tests

Priority: P0
Status: 🟡 Partial (2026-08-08) — mechanism verified end-to-end; blocked on P2-SCORE-CAL-002/BLK-11 for the "realistic" seeded scenario this task's own Testing Notes call for
Depends On: P2-QA-006, P2-SCORE-CAL-002

Source:
- `PHASE2_SCORING_SPEC.md` §16; `PHASE2_API_SPEC.md` §16

Objective:
Automate an E2E scenario exercising both non-numeric scoring states (structurally-non-scorable and insufficient-evidence) and confirm `null` never renders as `0` anywhere in the journey.

Implementation Scope:
- E2E test using a seeded analysis with at least one structurally-non-scorable feature (per P2-SCORE-CAL-002 findings) and one insufficient-evidence feature.

Acceptance Criteria:
- [x] Report, chart, and PDF all correctly distinguish the two non-numeric states end-to-end. `backend/tests/integration/test_phase2_scoring_null_state_journey.py` — `insufficient_evidence` is produced by the *real* live pipeline (BLK-10: every feature but `cheeks` honestly downgrades to it, no seeding needed); `not_scorable` cannot be produced by the live pipeline at all today (`structurally_non_scorable_features` defaults empty pending BLK-11), so one feature is seeded directly on the row to verify the mechanism (API shape, distinctness, PDF rendering) — explicitly not claiming BLK-11 is resolved or predicting which feature the real calibration will land on. 🔴 Per `CLAUDE.md` §3.4.3, this is flagged, not resolved.

Testing Notes:
- Depends on P2-SCORE-CAL-002's findings to construct a realistic seeded scenario. **Still true** — the mechanism is verified, but the *realistic* scenario (real features genuinely marked `structurally_non_scorable`) remains blocked on that calibration task.

Blockers:
- None

---

### P2-QA-009 — Legacy regression E2E test and Before/After failure-isolation E2E test

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: P2-QA-006, §24 Cross-Cutting tasks

Source:
- `PHASE2_BRD.md` §15; `PHASE2_ARCHITECTURE.md` §21

Objective:
Automate an E2E run of a legacy Phase 1 journey (unchanged) and a Before/After-failure-injected Phase 2 journey (report/PDF remain fully deliverable), as the two BRD-mandated resilience checks.

Implementation Scope:
- Two E2E scenarios: (1) full legacy single-photo journey, (2) full Phase 2 journey with a forced Before/After failure.

Acceptance Criteria:
- [x] Legacy journey completes identically to pre-Phase-2 behavior. Already satisfied by `test_full_user_journey.py` (unmodified, still green — no Phase 2 involvement at all); not duplicated under a new name.
- [x] Before/After-failure journey still delivers a complete, unlockable report and PDF. `backend/tests/integration/test_phase2_before_after_failure_isolation_journey.py` — full Phase 2 journey through payment/scoring, BLK-07's always-fails stub provider forces the failure (no artificial fault injected), report and PDF both verified fully deliverable regardless.

Testing Notes:
- Both scenarios must pass before release.

Blockers:
- None

---

### P2-QA-010 — PDF smoke test

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: Phase 13 tasks

Source:
- `PHASE2_REPORT_DESIGN_SPEC.md` §16–§17

Objective:
Automate generation of a representative enriched-report PDF and verify it opens without corruption and contains all expected sections.

Implementation Scope:
- Smoke test generating and validating one full sample PDF per CI run.

Acceptance Criteria:
- [x] Generated PDF opens without corruption and contains cover through closing summary. `backend/tests/integration/test_phase2_pdf_smoke.py` — runs the real Phase 2 pipeline, opens the resulting PDF with `pypdf`, asserts page count and every section marker cover-through-appendix, plus all 11 report-feature sections present. Complements (does not duplicate) `test_pdf_generator.py`'s exhaustive hand-built-fixture structural coverage.

Testing Notes:
- Automated PDF structural validation (page count, section presence), not full visual review.

Blockers:
- None

---

### P2-QA-011 — Create/finalize `PHASE2_TESTING_PLAN.md`

Priority: P0
Status: ✅ Complete (2026-08-08)
Depends On: P2-QA-001 through P2-QA-010

Source:
- `TESTING_PLAN.md` (Phase 1 baseline — 27-section structure precedent); `PHASE2_DATABASE.md` §27, `PHASE2_API_SPEC.md` §43 (both flag this as needed)

Objective:
Author the dedicated Phase 2 testing-plan document consolidating all coverage from this phase into a durable specification, mirroring the structure of the existing `TESTING_PLAN.md`.

Implementation Scope:
- New document: `docs/PHASE2_TESTING_PLAN.md` (not created by this document — a prerequisite for final release readiness, not implementation work itself).

Acceptance Criteria:
- [x] `PHASE2_TESTING_PLAN.md` exists, covering pose validation, image-quality validation, resume behavior, scoring reproducibility, and Before/After failure handling, per the impact assessments in `PHASE2_DATABASE.md` §27 and `PHASE2_API_SPEC.md` §43. Authored 2026-08-08 (`docs/PHASE2_TESTING_PLAN.md`), mirroring `TESTING_PLAN.md`'s 27-section structure.

Testing Notes:
- This task is itself a prerequisite for final Phase 2 release readiness (§27 Milestone F).

Blockers:
- None

---

## 24. Cross-Cutting Legacy Regression Tasks

**Goal:** Explicit verification that Phase 1 continues to work unmodified, across every Phase 2 development cycle — not deferred to the end.

### P2-REG-001 — Legacy authentication regression

Priority: P0
Status: ⬜ Not Started
Depends On: None

Source:
- `PHASE2_DATABASE.md` §1.A; `PHASE2_ARCHITECTURE.md` §2

Objective:
Confirm sign-up/sign-in/sign-out/session resolution remain functionally and contractually backward compatible with the approved Phase 1 behavior, preserving the same required fields, values, semantics, and user-visible behavior for legacy analyses.

Implementation Scope:
- Reuse Phase 1's existing auth test suite, run unmodified against the Phase 2 codebase.

Acceptance Criteria:
- [ ] 100% of Phase 1's existing auth tests pass unmodified.

Testing Notes:
- Regression only — no new tests.

Blockers:
- None

---

### P2-REG-002 — Legacy questionnaire regression

Priority: P0
Status: ⬜ Not Started
Depends On: None

Source:
- P2-09; `PHASE2_DATABASE.md` §1.A

Objective:
Confirm the 23-question branching questionnaire is completely unmodified.

Implementation Scope:
- Reuse Phase 1's existing questionnaire test suite, unmodified.

Acceptance Criteria:
- [ ] 100% of Phase 1's existing questionnaire tests pass unmodified.
- [ ] No new question, branch, or field added.

Testing Notes:
- Regression only.

Blockers:
- None

---

### P2-REG-003 — Legacy single-photo upload/analysis flow regression

Priority: P0
Status: ⬜ Not Started
Depends On: P2-DB-009, P2-API-007

Source:
- `PHASE2_API_SPEC.md` §1.A, §1.F; `PHASE2_DATABASE.md` §21.1

Objective:
Confirm `POST /api/v1/images/upload` and the legacy `POST /analysis` path (with `uploaded_image_id`) behave identically to pre-Phase-2, including the "new row every call" semantics.

Implementation Scope:
- Reuse Phase 1's existing upload/analysis test suite, unmodified, run against the extended `POST /analysis` endpoint.

Acceptance Criteria:
- [ ] 100% of Phase 1's existing upload/analysis tests pass unmodified.

Testing Notes:
- Regression only.

Blockers:
- None

---

### P2-REG-004 — Legacy report content and rendering regression

Priority: P0
Status: ⬜ Not Started
Depends On: P2-RPT-011

Source:
- `PHASE2_REPORT_DATA_MAPPING.md` §19.1

Objective:
Confirm a legacy analysis's report content is generated identically to pre-Phase-2 behavior, using the unmodified Phase 1 `REPORT_DATA_MAPPING.md` mappings in full.

Implementation Scope:
- Content-comparison regression test for a legacy analysis's generated report before/after Phase 2 deployment.

Acceptance Criteria:
- [ ] Legacy report content is unchanged in structure and field sourcing.

Testing Notes:
- Regression only.

Blockers:
- None

---

### P2-REG-005 — Legacy Stripe unlock regression

Priority: P0
Status: ⬜ Not Started
Depends On: P2-PAY-002

Source:
- `PHASE2_ARCHITECTURE.md` §18; `PHASE2_API_SPEC.md` §23

Objective:
Confirm Stripe checkout/webhook/unlock behavior for a legacy analysis is completely unaffected.

Implementation Scope:
- Reuse Phase 1's existing payment test suite, unmodified, against a legacy analysis in the Phase 2 codebase.

Acceptance Criteria:
- [ ] 100% of Phase 1's existing payment tests pass unmodified.

Testing Notes:
- Regression only.

Blockers:
- None

---

### P2-REG-006 — Legacy dashboard regression

Priority: P0
Status: ⬜ Not Started
Depends On: P2-DASH-002

Source:
- `PHASE2_ARCHITECTURE.md` §19

Objective:
Confirm the dashboard correctly lists and links legacy reports exactly as before, alongside (not instead of) Phase 2 reports.

Implementation Scope:
- Reuse Phase 1's existing dashboard test suite, unmodified.

Acceptance Criteria:
- [ ] 100% of Phase 1's existing dashboard tests pass unmodified.

Testing Notes:
- Regression only.

Blockers:
- None

---

### P2-REG-007 — Legacy PDF download regression

Priority: P0
Status: ⬜ Not Started
Depends On: P2-PDF-008

Source:
- `PHASE2_API_SPEC.md` §26

Objective:
Confirm `GET /reports/{id}/download` behavior for a legacy analysis remains functionally and contractually backward compatible with the approved Phase 1 behavior, preserving the same required fields, values, semantics, and user-visible behavior for legacy analyses, and that the returned PDF content remains functionally and visually compatible with the approved Phase 1 baseline — required legacy content and structure remain supported, the PDF remains valid and downloadable, and Phase 2-only fields or placeholders must not leak into legacy reports.

Implementation Scope:
- Compatibility regression test (shared infrastructure with P2-PDF-008).

Acceptance Criteria:
- [ ] Legacy PDF output remains functionally and visually compatible with the approved Phase 1 baseline: required content is present, existing structure remains supported, the PDF remains valid and downloadable, and Phase 2-only fields/placeholders do not appear.

Testing Notes:
- Regression only.

Blockers:
- None

---

### P2-REG-008 — No forced migration of legacy analyses into the Phase 2 model

Priority: P0
Status: ⬜ Not Started
Depends On: P2-DB-012

Source:
- `PHASE2_PRD.md` §17; §24 of this document ("Phase 2 implementation must not force legacy analyses into the seven-pose/scoring/Before-After model")

Objective:
Confirm no code path ever attempts to backfill, migrate, or synthesize seven-pose/scoring/Before-After data for an existing legacy `facial_analyses` row.

Implementation Scope:
- Code review + regression test confirming legacy rows remain permanently `pose_capture_set_id IS NULL`, `feature_scores IS NULL`, with no batch job attempting to populate them.

Acceptance Criteria:
- [ ] No migration/backfill job exists anywhere in the Phase 2 codebase that writes Phase 2 fields onto a legacy row.

Testing Notes:
- Static code review, documented as a completed audit; paired with a regression assertion in CI.

Blockers:
- None

---

## 25. Blocked / Open-Decision Register

Every unresolved 🔴 GAP/TBD from the source documents that can block implementation, checked against the current authoritative documents (not assumed still open where a document shows it resolved).

| ID | Decision / Gap | Source | Blocks Which Tasks? | Who / What Should Resolve It | Current Status |
|---|---|---|---|---|---|
| BLK-01 | Image/data retention duration and deletion lifecycle | `PHASE2_REQUIREMENTS_ANALYSIS.md` §18 item 1; `PHASE2_PRD.md` §28 item 8/11 | P2-API-006 (R2 cleanup), P2-SEC-007, P2-PRE-004 | Product/legal | 🔴 Open (direction confirmed — a policy will exist and users get deletion control — exact duration/lifecycle not confirmed) |
| BLK-02 | AI-service client alignment (self-hosted LLM vs. what was discussed with client during scoping) | `PHASE2_REQUIREMENTS_ANALYSIS.md` §18 item 2; `PHASE2_ARCHITECTURE.md` §11.1, §30 | All LLM-narrative-dependent tasks (Phase 7), P2-PRE-004 | Client communication (Product Owner ↔ Jay Michaels) | 🔴 Open — inherited from Phase 1, amplified by Phase 2's larger generative workload |
| BLK-03 | One-active-capture-set-per-user invariant not database-enforced (application-level only, race-prone under concurrency) | `PHASE2_API_SPEC.md` §4.2, §25, §40 | P2-API-001 | Database design owner (would require a `PHASE2_DATABASE.md` revision — a partial unique index conceptually equivalent to `UNIQUE(user_id) WHERE status='in_progress'`) | 🔴 Open — Cross-Document Database/API Gap, low-risk (additive fix) |
| BLK-04 | Pre-payment visibility of original/derived visual evidence | `PHASE2_API_SPEC.md` §40–§41; `PHASE2_REPORT_DESIGN_SPEC.md` §14.1; `PHASE2_REPORT_DATA_MAPPING.md` §18 | P2-PAY-005, P2-RPTUI-005/006 | Product/client | 🔴 Open — not addressed by any upstream requirements/PRD document; conservative (payment-gated) default implemented pending confirmation |
| BLK-05 | Signed-asset URL TTL | `PHASE2_API_SPEC.md` §19.2, §40 | P2-DERIV-004, P2-SEC-003 | Technical | 🔴 Open |
| BLK-06 | Pose-angle, blur/sharpness, lighting, and framing validation thresholds; pose-classification implementation | `PHASE2_REQUIREMENTS_ANALYSIS.md` §19; `PHASE2_ARCHITECTURE.md` §4, §30 | P2-VAL-003, P2-VAL-004, P2-VAL-005 | Technical (CV/ML) | 🔴 Requires calibration — resolution path: P2-VAL-CAL-001 |
| BLK-07 | Image-generation model/provider/hosting approach selection | `PHASE2_ARCHITECTURE.md` §15.2, §30 | P2-BA-002, P2-BA-006, P2-OBS-004 | Technical evaluation, per the confirmed selection-strategy approach | 🔴 Open — evaluation strategy confirmed; specific technology not selected |
| BLK-08 | Bounded normalization mapping function | `PHASE2_SCORING_SPEC.md` §11, §26 RV-01 | P2-SCORE-001 | Technical/Engineering | 🔴 Requires research |
| BLK-09 | Score range/scale (0–100 recommended, not confirmed) | `PHASE2_SCORING_SPEC.md` §14, §27 item 1 | P2-DB-007 (unaffected — NUMERIC type), P2-RPTUI-002, P2-SCORE-CAL-003 | Product | 🔴 Open — resolution path: P2-SCORE-CAL-003 |
| BLK-10 | Final per-feature scoring formulas, thresholds, normalization functions, weights | `PHASE2_SCORING_SPEC.md` §26, §28 | P2-SCORE-003 | Technical/Engineering | 🔴 Requires research |
| BLK-11 | Per-feature numerically-scorable determination (RV-15) — Hair, Skin, Ears flagged as likely candidates, not decided | `PHASE2_SCORING_SPEC.md` §26 RV-15; `PHASE2_ARCHITECTURE.md` §10.3, §29 | P2-SCORE-002, P2-SCORE-CAL-002 | Technical + Product (joint) | 🔴 Requires validation — resolution path: P2-SCORE-CAL-002 |
| BLK-12 | Overall-score relevance/weighting determination (RV-16, RV-08) | `PHASE2_SCORING_SPEC.md` §13, §26 | P2-SCORE-005, P2-SCORE-CAL-001 | Product + Technical (joint) | 🔴 Requires calibration — resolution path: P2-SCORE-CAL-001 |
| BLK-13 | Angle/projection estimation precision from 2D profile & 45° images | `PHASE2_SCORING_SPEC.md` §26 RV-02; `PHASE2_ARCHITECTURE.md` §7.1 | P2-CV-002 (reliability only, not the pipeline itself), P2-CV-CAL-001 | Technical/Engineering | 🔴 Requires validation — resolution path: P2-CV-CAL-001 |
| BLK-14 | Confidence-level numeric thresholds (RV-09) | `PHASE2_SCORING_SPEC.md` §15, §26 RV-09 | P2-CV-003, P2-SCORE-004, P2-SCORE-006 | Technical/Engineering | 🔴 Requires calibration |
| BLK-15 | Cross-view disagreement-range thresholds (RV-13) | `PHASE2_SCORING_SPEC.md` §26 RV-13 | P2-CV-005 | Technical/Engineering | 🔴 Requires validation |
| BLK-16 | Multi-view / cross-pose measurement fusion algorithm (RV-03) | `PHASE2_SCORING_SPEC.md` §9, §26 RV-03; `PHASE2_ARCHITECTURE.md` §9, ADR-P2-06 | P2-CV-005 | Technical/Engineering | 🔴 Requires validation |
| BLK-17 | Insufficient-evidence and structurally-non-scorable presentation wording; confidence-level end-user display | `PHASE2_SCORING_SPEC.md` §16, §27 items 2–4; `PHASE2_REPORT_TEMPLATE.md` §30 items 1–3 | P2-RPTUI-003, P2-SCORE-CAL-003 | Product | 🔴 Open |
| BLK-18 | Whether raw `measurements` JSONB (vs. only `explanation_inputs`) is a confirmed direct LLM input | `PHASE2_REPORT_DATA_MAPPING.md` §21, §26 | P2-RPT-002 | Technical (prompt design) | 🔴 Open — conservative assumption (allowlist only) implemented pending confirmation |
| BLK-19 | Rate-limit thresholds | `PHASE2_API_SPEC.md` §32, §40; `API_SPEC.md` §16 item 3 (inherited) | P2-API-011 | Technical | 🔴 Open |
| BLK-20 | Max pose file size / accepted formats | `PHASE2_API_SPEC.md` §33, §40; `API_SPEC.md` §16 item 2 (inherited) | P2-API-012, P2-VAL-001 | Technical/Product | 🔴 Open |
| BLK-21 | Mobile camera capture implementation detail | `PHASE2_REQUIREMENTS_ANALYSIS.md` §19 | P2-UI-003 | Technical | 🔴 Open — does not block building against standard browser APIs |
| BLK-22 | Single-pose CV processing exception policy (graceful degradation vs. whole-analysis failure) | `PHASE2_ARCHITECTURE.md` §6.2, §21; `PHASE2_DATABASE.md` §18.1 | P2-CV-007 | Technical (orchestrator design owner) | 🔵 Proposed (graceful degradation), not confirmed |
| BLK-23 | Exact disclaimer/label copy (legal sign-off) | `REPORT_TEMPLATE.md` §5.2 (Phase 1 precedent); `PHASE2_REPORT_TEMPLATE.md` §6.2 | P2-RPTUI-001 | Legal/Product | 🔴 Open — substance defined, exact wording pending sign-off |
| BLK-24 | Before/After retry payment-gating design choice (proposed: no unlock required to retry) | `PHASE2_API_SPEC.md` §20.3, §40 | P2-BA-010 | Product confirmation recommended | 🔵 Proposed, low-risk |
| BLK-25 | Exact evidence-category label copy ("Original Photo" / "Analysis Crop" / "AI-Generated Simulation") | `PHASE2_REPORT_DESIGN_SPEC.md` §11.1, §26 item 7; `PHASE2_REPORT_TEMPLATE.md` §12.3, §30 item 5 | P2-RPTUI-006 | Product/design (copy finalization) | 🔴 Open — distinction rules defined, exact copy not finalized |
| BLK-26 | Background-job infrastructure choice (in-process vs. external queue) | `PHASE2_ARCHITECTURE.md` §16, ADR-P2-08 | P2-OBS-006 | Technical | 🔵 Proposed conditional — adopt external queue only if in-process proves insufficient |
| BLK-27 | Replit vs. external-worker boundary for CV/LLM/image-generation workloads | `PHASE2_ARCHITECTURE.md` §24, §30 | P2-OBS-006 | Technical | 🔴 Open |

Already-resolved decisions (e.g., "does `facial_analyses` remain the source of truth," "are original/generated assets separated," "does the overall score appear pre-payment") are not listed here, consistent with the instruction not to list resolved items as open.

---

## 26. Dependency Graph

```mermaid
flowchart TD
    P0["Phase 0: Pre-Implementation / Baseline"] --> P1["Phase 1: Database / Persistence"]
    P1 --> P2["Phase 2: Seven-Pose Backend API"]
    P2 --> P3["Phase 3: Seven-Pose Capture UI"]
    P2 --> P4["Phase 4: Pose / Image Validation"]
    P4 --> P3
    P2 --> P5["Phase 5: Multi-Pose Analysis Pipeline"]
    P4 --> P5
    P5 --> P6["Phase 6: Scoring Engine"]
    P6 --> P7["Phase 7: Report Generation Data Pipeline"]
    P5 --> P7
    P7 --> P8["Phase 8: Enriched Report UI"]
    P6 --> P8
    P5 --> P9["Phase 9: Derived Evidence"]
    P9 --> P8
    P7 --> P10["Phase 10: AI Before/After"]
    P8 --> P10
    P6 --> P11["Phase 11: Payment / Visibility Integration"]
    P8 --> P11
    P10 --> P11
    P1 --> P12["Phase 12: Dashboard / Report History"]
    P3 --> P12
    P8 --> P13["Phase 13: PDF Generation"]
    P10 --> P13
    P2 --> P14["Phase 14: Error / Failure / Recovery"]
    P5 --> P14
    P10 --> P14
    P13 --> P14
    P1 --> P15["Phase 15: Security / Privacy"]
    P9 --> P15
    P10 --> P15
    P14 --> P16["Phase 16: Observability / Performance"]
    P15 --> P17["Phase 17: Testing / QA Handoff"]
    P16 --> P17
    P11 --> P17
    P12 --> P17
    P13 --> P17
    REG["Cross-Cutting Legacy Regression"] -.-> P17
```

Before/After (Phase 10) branches from the completed base analysis/report pipeline (Phase 7/8), per `PHASE2_ARCHITECTURE.md` §15's confirmed architecture, rather than blocking the deterministic analytical core (Phases 5–6). Cross-cutting regression tasks (§24) run continuously alongside every phase, not only at the end — represented above as a dotted feed into the Phase 17 exit gate, not a strict prerequisite chain.

**Conceptually, per the source instructions:**

```
Database
   ↓
Capture APIs
   ↓
Capture UI + Validation
   ↓
Multi-Pose Analysis
   ↓
Scoring
   ↓
Report Data Assembly
   ↓
Report UI
   ↓
PDF
```

---

## 27. Implementation Milestones

### Milestone A — Seven-Pose Foundation
**Included:** Phase 0 (all), Phase 1 (all), Phase 2 (all), Phase 3 (all), Phase 4 (all)
**Entry criteria:** Phase 1 baseline green (P2-PRE-001); migration/rollback strategy confirmed (P2-PRE-005).
**Exit criteria:** A user can complete a full seven-pose capture (any order, camera or upload, resumable, replace/remove) and have it validated end-to-end; `POST /analysis` freezes the capture set and creates a `facial_analyses` row.
**Major blockers:** BLK-03 (one-active-capture-set DB gap — low risk), BLK-06 (validation thresholds — requires P2-VAL-CAL-001), BLK-20/BLK-19 (file size / rate limits).

### Milestone B — Multi-Pose Intelligence
**Included:** Phase 5 (all), Phase 6 (all)
**Entry criteria:** Milestone A complete.
**Exit criteria:** CV extraction runs across all seven poses, fusion produces per-feature evidence, and the scoring engine deterministically produces `feature_scores`/`overall_score` for at least the features determined numerically scorable.
**Major blockers:** BLK-08 (normalization mapping function), BLK-10 (final formulas/weights), BLK-11 (per-feature scorability), BLK-12 (aggregation relevance/weighting), BLK-13/BLK-16 (measurement precision/fusion), BLK-14/BLK-15 (confidence/disagreement thresholds) — all require the calibration tasks (P2-CV-CAL-001, P2-SCORE-CAL-001/002/003) to close before final formulas are hard-coded, per `PHASE2_SCORING_SPEC.md` §30's explicit readiness principle (design may proceed now; internals remain configurable until closed).

### Milestone C — Enriched Report
**Included:** Phase 7 (all), Phase 8 (all), Phase 9 (all)
**Entry criteria:** Milestone B complete (scoring pipeline runs, even with configurable/pending internals).
**Exit criteria:** A completed Phase 2 analysis renders a full enriched web report — all eleven feature sections, radar chart, seven-pose evidence, optional derived evidence — correctly gated pre/post-payment.
**Major blockers:** BLK-17 (non-scorable/insufficient-evidence copy), BLK-25 (evidence-category labels), BLK-04 (pre-payment visual-evidence visibility).

### Milestone D — AI Visualization
**Included:** Phase 10 (all)
**Entry criteria:** Milestone C complete (report/recommendation content exists for eligibility determination).
**Exit criteria:** Before/After generates selectively, fails in isolation, and renders correctly locked/unlocked in the report.
**Major blockers:** BLK-07 (image-generation provider selection) — blocks final generation-quality validation, not the pipeline/schema/API contract itself.

### Milestone E — Product Integration
**Included:** Phase 11 (all), Phase 12 (all), Phase 13 (all)
**Entry criteria:** Milestones C and D complete.
**Exit criteria:** Payment correctly gates all new Phase 2 content by field; dashboard lists legacy and Phase 2 reports uniformly; PDF renders the full enriched report.
**Major blockers:** BLK-04 (visual-evidence visibility, carried from Milestone C), BLK-05 (signed-URL TTL).

### Milestone F — Stabilization
**Included:** Phase 14 (all), Phase 15 (all), Phase 16 (all), Phase 17 (all), Cross-Cutting Legacy Regression (all)
**Entry criteria:** Milestones A–E complete.
**Exit criteria:** Full regression suite green (legacy + Phase 2), security/privacy audit complete, `PHASE2_TESTING_PLAN.md` finalized, release-blocking decisions resolved or explicitly accepted as known risk.
**Major blockers:** BLK-01 (retention policy), BLK-02 (AI-service client alignment), BLK-26/BLK-27 (infrastructure decisions from feasibility testing).

---

## 28. Definition of Done

Phase 2 is considered done when all of the following hold:

- [ ] Exactly seven poses are supported — Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head.
- [ ] All seven must validate before Phase 2 analysis begins.
- [ ] Capture is resumable across sessions for the authenticated user.
- [ ] Camera capture and file upload both work, on every pose slot.
- [ ] Replace/remove/re-upload work before analysis begins; the capture set is immutable after.
- [ ] Multi-pose evidence drives analysis (combined evidence set per feature, not per-image isolation).
- [ ] All eleven feature sections render, always, regardless of scoring/evidence completeness.
- [ ] Deterministic scoring works according to the approved (even if still-configurable) methodology, versioned via `scoring_version`.
- [ ] `score:null` never renders as `0`, anywhere (database, API, UI, PDF).
- [ ] Score and confidence remain separate throughout.
- [ ] The LLM never calculates scores — verified by structural code/architecture review, not merely by convention.
- [ ] The radar chart uses only authoritative `feature_scores` values — never a second calculation.
- [ ] The questionnaire remains unchanged (unmodified, still 23 questions).
- [ ] The enriched report works — web and PDF, locked and unlocked.
- [ ] Before/After remains separate from analytical evidence, structurally (no shared key/FK with `feature_scores`).
- [ ] Before/After failure is isolated — never fails the base analysis/report.
- [ ] Payment gating works — verified field-by-field against `PHASE2_API_SPEC.md` §22.1's matrix.
- [ ] Dashboard works — legacy and Phase 2 reports listed uniformly.
- [ ] PDF works — full enriched content, unchanged legacy behavior.
- [ ] Authenticated ownership is enforced across every new resource type (§21 of this document — Security/Privacy; verified against `PHASE2_API_SPEC.md` §27 Authorization Matrix, fully tested).
- [ ] Legacy Phase 1 flow still works — full regression suite (§24) green.
- [x] Tests pass — unit, integration, contract, migration, component, and E2E (§23). Verified 2026-08-08 (Phase 17 completion): backend 1,555 tests / 94% coverage, frontend 357 tests / 44 suites, migration up/down cycle, and all six new E2E journeys, all green — see `PHASE2_TESTING_PLAN.md`.
- [ ] Unresolved release-blocking decisions (§25 register) are either resolved or explicitly accepted as known risk by the product owner/client before launch.

---

## 29. Time Estimates

No hours, days, story points, or sprint numbers are assigned to any task in this document. This is a technically correct, dependency-aware task breakdown; effort estimation is a separate review to be performed after this breakdown is approved, per the explicit instruction governing this document's scope.

---

## 30. Final Consistency Audit

1. ✅ No requirement was invented — every task cites an exact section of an approved Phase 2 (or, for continuity, Phase 1) document.
2. ✅ No Phase 2 P0 requirement was omitted — every P0 item from `PHASE2_PRD.md` §8 (P2-FR-001–020, 024) and §22 traces to at least one task above (seven-pose capture: Phases 2–4; multi-pose analysis: Phase 5; scoring: Phase 6; enriched report: Phases 7–8; Before/After: Phase 10; Phase 1 preservation: §24).
3. ✅ No database field was invented — every column/table name in Phase 1 (Database) tasks is copied verbatim from `PHASE2_DATABASE.md`.
4. ✅ No API endpoint was invented — every route in Phase 2 (Backend API), Phase 10, and Phase 11 tasks is copied verbatim from `PHASE2_API_SPEC.md` §36.
5. ✅ No scoring formula was invented — every Phase 6 task computing a score is either non-formula-dependent (persistence, status determination, API exposure) or explicitly marked ⛔ Blocked pending the scoring spec's Research/Validation Register.
6. ✅ No CV threshold was invented — Phase 4 validation-threshold tasks and Phase 5's measurement-precision task are explicitly routed to calibration tasks (P2-VAL-CAL-001, P2-CV-CAL-001), never hardcoded.
7. ✅ No AI provider/model was invented — Phase 10's Before/After tasks and Phase 7's LLM-context tasks reference the existing self-hosted-LLM Phase 1 direction and the confirmed evaluation-strategy-only selection approach; no specific technology is named or assumed.
8. ✅ No open decision was silently resolved — every 🔴/🔵-flagged upstream item has a corresponding register entry (§25) and, where a task must proceed anyway using an already-documented upstream conservative posture, an explicit note that a conservative default is used pending confirmation, not a final resolution (e.g., P2-PAY-005, P2-RPTUI-005). Tasks that cannot proceed without an unresolved value (e.g., P2-CV-007, P2-SCORE-003) are marked ⛔ Blocked and do not implement a default.
9. ✅ Exactly 7 poses are used, named consistently, throughout every phase.
10. ✅ Exactly 11 report features are used, named consistently, throughout every phase.
11. ✅ Questionnaire remains unchanged — P2-RPT-001, P2-REG-002 explicitly verify this.
12. ✅ score != confidence — enforced structurally in P2-DB-007/008, P2-SCORE-004/006, P2-SCORE-009, P2-RPTUI-003.
13. ✅ score:null != 0 — enforced in P2-DB-008 (write-time validator) and re-verified in P2-SCORE-009, P2-RPTUI-003, P2-QA-008.
14. ✅ LLM never calculates scores — enforced structurally in P2-SCORE-007 and verified in P2-RPT-002/003 (allowlist boundary).
15. ✅ Radar never calculates scores — enforced in P2-RPTUI-004 ("chart is a pure presentation... never computes a score itself").
16. ✅ Original != derived != generated evidence — enforced structurally at the database layer (P2-DB-010/011, P2-DB §4.5) and the UI layer (P2-RPTUI-006).
17. ✅ Before/After never becomes analytical evidence — enforced structurally (P2-DB-011, P2-BA independence checks) and confirmed by `PHASE2_SCORING_SPEC.md` §21 traceability throughout Phase 6/10.
18. ✅ Before/After failure remains isolated — dedicated task P2-BA-009, re-verified in P2-ERR-004, P2-QA-009.
19. ✅ Payment controls visibility only — Phase 11 tasks verify field-level gating against the existing unchanged webhook mechanism; no new gating mechanism is introduced anywhere.
20. ✅ Legacy Phase 1 remains supported — dedicated Phase 24 (Cross-Cutting Legacy Regression) plus P2-DB-009/012/014, P2-RPT-011, P2-API-007's legacy-path preservation.
21. ✅ P0/P1/P2 priorities match authoritative documents — P1 items (radar chart implementation, feature crops, annotation overlays) are marked P1 per `PHASE2_PRD.md` §22; no P1/P2 item is promoted to P0 anywhere in this document.
22. ✅ Task dependencies are technically valid — every "Depends On" references a task that produces the artifact the dependent task consumes (database → API → UI/validation → CV → scoring → report data → report UI → derived/Before-After → payment/dashboard/PDF → error handling/security/observability → testing).
23. ✅ Every task contains acceptance criteria — verified across all tasks in Phases 0–17 and the Cross-Cutting section.
24. ✅ Blocked tasks clearly identify their blocker — every ⛔/🔴 task cites a §25 register ID.
25. ✅ No other file or application code was modified — this document produces exactly one artifact, `docs/PHASE2_TASKS.md`; no Phase 1 document, Phase 2 specification document, database, API, architecture, or scoring document was altered in producing it.

---

*This document is an implementation-planning artifact only. It does not modify application code, does not modify any existing Phase 1 or Phase 2 documentation, and does not invent product requirements, database fields, API endpoints, scoring formulas, CV algorithms, or AI model/provider decisions. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, `PHASE2_REPORT_DESIGN_SPEC.md`, `PHASE2_REPORT_TEMPLATE.md`, and `PHASE2_REPORT_DATA_MAPPING.md`.*
