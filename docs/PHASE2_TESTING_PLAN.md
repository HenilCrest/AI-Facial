# PHASE2_TESTING_PLAN.md — AI Facial Analysis Platform, Phase 2

**Status:** Official Testing Strategy — Phase 2 (seven-pose capture, scoring engine, enriched report, Before/After) scope only
**Depends on (single source of truth, not redesigned here):** `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, `PHASE2_REPORT_DESIGN_SPEC.md`, `PHASE2_REPORT_TEMPLATE.md`, `PHASE2_REPORT_DATA_MAPPING.md`, `PHASE2_TASKS.md`
**Mirrors:** `TESTING_PLAN.md`'s 27-section structure (the Phase 1 baseline this document extends, per `CLAUDE.md` §3.4.2 — Phase 1's own testing plan is unmodified)
**Audience:** QA Engineers, Developers, Technical Leads, SDETs, Claude Code and other AI coding assistants
**Legend:** ✅ Verified in this pass · 🔵 Testing-strategy recommendation (does not alter architecture/DB/API) · 🔴 Open blocker inherited from `PHASE2_TASKS.md` §25 — tested defensively/mechanism-only, not resolved here
**Authored:** 2026-08-08, as part of Phase 17 (`PHASE2_TASKS.md` §23, tasks P2-QA-001 through P2-QA-011)

This document does not redesign Phase 2's architecture, schema, or API contract, and does not modify `TESTING_PLAN.md` or any Phase 1 test. It records what Phase 2's test suite actually covers today, the gaps closed during Phase 17, and the gaps that remain open pending calibration decisions the test suite cannot resolve on its own.

---

## 1. Testing Objectives

Phase 2 adds three trust-critical promises on top of Phase 1's (`TESTING_PLAN.md` §1.1):

1. **A score is never fabricated.** `score` is `null` whenever `scoring_status != 'scorable_with_score'` — never `0`, never a placeholder. A single violation here is a direct integrity/trust breach, since a facial "score" is exactly the kind of number a user will over-interpret.
2. **Seven-pose capture must resume correctly.** A user can leave mid-capture and come back; losing progress or corrupting a slot's state is a direct conversion loss for a flow that already asks more of the user than Phase 1's single upload.
3. **Before/After (and derived evidence) are strictly optional enhancements.** Per `PHASE2_ARCHITECTURE.md` §21, a failure in either must never touch `facial_analyses.status`, the base report, or the PDF. Any test finding that a Before/After failure blocks or corrupts the report is a P0 regression, not a cosmetic bug.

Phase 1's testing philosophy carries over unchanged (`TESTING_PLAN.md` §1.3): never trust LLM output, separate deterministic (CV/scoring) from generative (LLM narrative) testing, payment correctness is non-negotiable, test the contract not the implementation.

---

## 2. Scope

### 2.1 In Scope

| Area | Covered |
|---|---|
| Seven-pose capture API | `capture-sets` CRUD, per-pose upsert, resume, freeze (`PHASE2_API_SPEC.md` §4, §6, §10) |
| Pose/image-quality validation | Face detection, sharpness, lighting, framing, obstruction, per-pose region visibility (`pose_validation.py`) |
| Multi-pose CV pipeline | Phase 2 signal extraction, fusion, measurement persistence (`phase2_pipeline.py`, `phase2_extraction.py`) |
| Scoring engine | Eligibility (`scoring_status.py`), the provisional symmetry-only formula, null-state handling, overall score aggregation |
| Enriched report | `feature_scores`, chart data source, visual evidence, per-feature narrative |
| Before/After | Eligibility, generation orchestration, retry, failure isolation |
| Payment/visibility integration | `capture_model`/`before_after_available_features` gating, unlock invariants unchanged from Phase 1 |
| PDF generation | Enriched-report sections (pose gallery, chart, Before/After, derived evidence) |
| Database | Phase 2 migrations (`pose_capture_sets`, `pose_images`, `analysis_derived_assets`, `before_after_assets`, scoring columns), rollback |
| API contract | Every `PHASE2_API_SPEC.md` §36 endpoint's shape and status codes |
| Legacy regression | Phase 1's single-photo journey, proven unaffected by every Phase 2 change |

### 2.2 Out of Scope

Unchanged from `TESTING_PLAN.md` §2.2, plus Phase 2's own confirmed non-goals (`PHASE2_REQUIREMENTS_ANALYSIS.md` §16): admin panel, conversational assistant, a second payment provider, email, analytics — none of these exist in Phase 2 either, so none are tested here.

Also explicitly out of scope for *this* document, because the live system cannot exercise them yet (🔴 open blockers — see §22):

- Real per-feature scoring formulas beyond the provisional `cheeks` symmetry score (BLK-10)
- Any feature genuinely marked `structurally_non_scorable` by a methodology decision (BLK-11)
- A real Before/After image-generation provider (BLK-07 — only the always-fails stub exists)
- `TOP_OF_HEAD` / directional pose-correctness classification beyond the BLK-06 pass-through placeholder

---

## 3. Testing Levels

Same pyramid as `TESTING_PLAN.md` §3 — Phase 2 adds volume, not a new level:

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

---

## 4. Module-Wise Testing

| Module | Unit | Integration | Contract | Notes |
|---|---|---|---|---|
| Database (Phase 2 tables) | ✅ `tests/db/test_pose_capture_set_model.py`, `test_pose_image_model.py`, `test_analysis_derived_asset_model.py`, `test_before_after_asset_model.py`, `test_facial_analysis_phase2_extension.py`, `test_schema_matches_spec.py` | — | — | Constraints, defaults, JSONB shape |
| Capture API | ✅ `tests/modules/capture/test_router.py`, `test_service.py`, `test_repository.py` | ✅ `test_concurrency.py`, `test_concurrent_pose_upload_volume.py`, `test_freeze.py` | ✅ `tests/contract/test_phase2_capture_api_contract.py` | Route inventory + error contract |
| Pose/image validation | ✅ `test_pose_validation.py`, `test_validation_details.py` | — | — | Real MediaPipe/OpenCV, no mocking of the deterministic stage |
| Multi-pose CV pipeline | ✅ `tests/modules/analysis/cv/test_phase2_extraction.py`, `test_profile_measurements.py` | ✅ `test_analysis_service_phase2_cv_stage.py`, `test_phase2_pipeline.py` | — | |
| Scoring engine | ✅ `test_feature_scoring.py`, `test_feature_scores.py`, `test_phase2_scoring_pipeline.py`, `test_analysis_repository_phase2_scoring.py` | — | — | BLK-08/09/10/11/12/14 still gate the general formula set |
| Report data pipeline | ✅ `test_phase2_report_pipeline.py`, `test_phase2_*_narrative.py`, `test_phase2_null_handling.py` | ✅ `test_report_service.py`, `test_report_service_derived_evidence.py`, `test_report_service_before_after.py` | ✅ extended-field assertions in `test_report_router.py` | |
| Derived evidence | ✅ `tests/modules/analysis/cv/test_derived_evidence.py` | ✅ `test_derived_asset_generation.py`, `test_derived_asset_repository.py`, `test_derived_asset_storage.py` | — | |
| Before/After | ✅ `test_before_after_eligibility.py`, `test_before_after_provider.py` | ✅ `test_before_after_generation.py`, `test_before_after_repository.py`, `test_phase14_optional_enhancement_isolation.py` | ✅ `test_api_spec_conformance.py` §20.2/§20.3 | |
| Payment/visibility | ✅ `test_capture_model.py` | ✅ `test_dashboard_capture_visibility.py` | ✅ | |
| PDF generation | ✅ `tests/modules/report/test_pdf_generator.py` (structural, `pypdf`-based) | ✅ `test_phase14_pdf_failure_regression.py` | ✅ `test_phase2_pdf_smoke.py` (new, §9) | |
| Migrations | ✅ `test_schema_matches_spec.py` | ✅ `test_migration_upgrade_downgrade.py` (new, §9) | — | Real `alembic upgrade`/`downgrade` round-trip |
| Frontend capture UI | ✅ `PoseSlotTile`, `CaptureProgress` (100%), `CapturePoseGrid` (82%), `PoseCapturePanel` (79%, raised from 59% in this pass), `capture/page.tsx` (new coverage, was 0%) | — | — | Camera-frame-capture-to-blob path (`canvas.toBlob`) is not exercised in jsdom — see §19 |
| Frontend report UI | ✅ 12 files under `components/report/__tests__/`, 95% statements | — | — | |
| E2E journeys | ✅ 6 new files (§9) | — | — | |

---

## 5. AI / Scoring Testing

Scoring is deterministic, not generative (`PHASE2_ARCHITECTURE.md` §14 — "the chart is a pure consumer of scoring-engine output"), so it is tested with exact-match assertions, the same posture `TESTING_PLAN.md` §1.3 applies to the CV stage:

- **Hard rule enforcement:** `build_feature_score`/`write_feature_scores` raise on any attempt to pair a numeric `score` with a non-`scorable_with_score` status, or vice versa (`feature_scores.py`) — verified at the unit level and re-verified end-to-end (§9).
- **Eligibility is never assumed:** `scoring_status.determine_eligibility` defaults `structurally_non_scorable_features` to empty until BLK-11 resolves — tests assert this default explicitly, not just its consequence.
- **The LLM never scores.** No test exercises a path where LLM output influences `feature_scores`/`overall_score` — `PHASE2_API_SPEC.md` §100's rule is architectural, and no code path exists that could violate it.

---

## 6. Database Testing

- Schema-vs-spec conformance: `test_schema_matches_spec.py` (existing, extended to Phase 2 tables).
- **New this phase:** `tests/db/test_migration_upgrade_downgrade.py` — runs the real `alembic upgrade head` / `downgrade base` / `upgrade head` cycle against an isolated PostgreSQL schema (not the shared dev database), closing P2-QA-004's "migration tests must be repeatable, not a one-time manual check" requirement. Verifies:
  - A clean schema reaches `head` and contains every Phase 1 + Phase 2 table.
  - `downgrade base` removes every application table it created (only `alembic_version` survives).
  - A second `upgrade head` after a full `downgrade base` succeeds — catches a migration whose `downgrade()` leaves behind a name its own `upgrade()` assumes is free.

---

## 7. Payment Testing

Unchanged invariant from `TESTING_PLAN.md` (`is_unlocked` requires a `succeeded` payment) — Phase 2 adds no new payment logic, only new fields gated by the same `is_unlocked` check (`capture_model`, `overall_score`, `before_after_available`, `scoring`, `visual_evidence`, `before_after_available_features`). Verified pre/post-payment for every added field in `test_report_router.py` and re-verified end-to-end in `test_phase2_full_journey.py`.

---

## 8. Security Testing

No new attack surface beyond Phase 1's posture (`TESTING_PLAN.md` §8) — Phase 2 endpoints reuse the same ownership/authentication dependency (`get_current_user`) and the same anti-enumeration convention (`TestAntiEnumeration` in `test_api_spec_conformance.py`). Phase 15 (`PHASE2_TASKS.md`) already completed the dedicated Phase 2 security/privacy pass (P2-SEC-001–008); this document does not re-litigate it.

---

## 9. Phase 17 Gap-Closure Work (this pass, 2026-08-08)

Six real gaps were identified against `PHASE2_TASKS.md` §23's eleven tasks and closed:

| Task | Gap found | Closed by |
|---|---|---|
| P2-QA-004 | No repeatable migration up/down test existed | `backend/tests/db/test_migration_upgrade_downgrade.py` (3 tests) |
| P2-QA-005 | `capture/page.tsx` had 0% coverage; `PoseCapturePanel.tsx` was 59% | `capture/__tests__/page.test.tsx` (5 tests); `PoseCapturePanel.test.tsx` extended (+7 tests, now 79%) |
| P2-QA-006 | No full Phase 2 HTTP-API-level happy-path E2E existed | `backend/tests/integration/test_phase2_full_journey.py` |
| P2-QA-007 | No automated reject-then-retry E2E existed | `backend/tests/integration/test_phase2_validation_failure_journey.py` |
| P2-QA-008 | No E2E proved both non-numeric scoring states end-to-end | `backend/tests/integration/test_phase2_scoring_null_state_journey.py` |
| P2-QA-009 | Before/After failure isolation was unit/service-level only, never through the real API+payment+PDF path | `backend/tests/integration/test_phase2_before_after_failure_isolation_journey.py` |
| P2-QA-010 | No structural (page-count/section-presence) smoke test on a *real pipeline* PDF | `backend/tests/integration/test_phase2_pdf_smoke.py` |

Three tasks were found **already satisfied** by existing coverage and were not duplicated (`CLAUDE.md` §10 — "prefer existing patterns... avoid unnecessary abstractions"):

- **P2-QA-001/002** (unit/integration coverage sweeps) — confirmed via a full `pytest --cov` run: 94% overall (1,550 tests passing, 1 legitimately skipped), 100% on the payment/AI-validation critical-module gate. No untested Phase 1/2/5/6 task found.
- **P2-QA-003** (API contract tests) — `test_phase2_capture_api_contract.py`'s route inventory + `test_api_spec_conformance.py`'s Before/After coverage together span every `PHASE2_API_SPEC.md` §36 endpoint's shape; field-level contract assertions (including negative assertions that internal-only fields like `signals`/`measurements_used` never leak) already exist in `test_analysis_router_phase2.py` and `test_report_router.py`.

---

## 10. File Upload / Capture Testing

Reuses Phase 1's exact file-validation mechanism per pose slot (`P2-API-012`) — no new numeric limits introduced (BLK-20 still open). Concurrency (`test_concurrency.py`, `test_concurrent_pose_upload_volume.py`) and resume-after-leaving (`test_capture_model.py`, capture `page.tsx` tests, §9) are both covered.

---

## 11. Error Handling Testing

Phase 14 (`PHASE2_TASKS.md`) already delivered the dedicated error/failure/recovery task set. This pass adds one thing Phase 14's own tests didn't: proving isolation **through the real HTTP+payment+PDF path**, not just at the service layer (§9, P2-QA-009).

---

## 12. Performance Testing

No new performance work in this pass — `make test-performance` (Phase 1 baseline) is unchanged and Phase 2 introduces no new latency-critical path beyond the already-instrumented CV/scoring/validation stages (Phase 16 observability, `PHASE2_TASKS.md`).

---

## 13. Compatibility Testing

Unchanged from `TESTING_PLAN.md` §12 — Phase 2's capture UI is responsive web only, same browser matrix as Phase 1.

---

## 14. Accessibility Testing

Not re-audited in this pass. `PoseCapturePanel`'s camera/upload toggle uses `aria-pressed`, and the drop-zone is keyboard-activatable (`role="button"`, `Enter`/`Space` handling, tested in §9's `PoseCapturePanel.test.tsx` additions) — beyond that, a dedicated accessibility pass is not part of Phase 17's scope.

---

## 15. Manual QA Checklist

- [ ] Complete a real seven-pose capture with a physical device camera (not upload) on iOS Safari and Android Chrome — the automated suite never drives a real `getUserMedia` frame capture (see §19).
- [ ] Visually review one full enriched-report PDF end-to-end for layout/typography quality — §9's smoke test proves structure, not visual polish.
- [ ] Manually verify the "resume later" capture flow across a real browser restart (not just localStorage assertions in `capture/page.tsx`'s tests).

---

## 16. User Acceptance Testing (UAT)

Same exit bar as `TESTING_PLAN.md` §1.7, extended: *a real user, unassisted, can complete questionnaire → seven-pose capture (including at least one rejection-and-retry) → payment → enriched report → PDF download, end to end, on the deployed environment.* `test_phase2_full_journey.py` and `test_phase2_validation_failure_journey.py` are the automated proxies for this; UAT itself remains a human pass, not automatable.

---

## 17. Test Environment

Unchanged from `TESTING_PLAN.md` §16 — real PostgreSQL, real MediaPipe/OpenCV, Stripe test mode, no live LLM required (Phase 2 rows never reach the LLM stage — see §19).

---

## 18. Test Data Strategy

- **Synthetic faces only** — `tests.modules.analysis.cv.conftest.make_synthetic_face_bytes()` (procedurally drawn, not a real person's likeness) is reused across every new Phase 2 E2E test, consistent with `CLAUDE.md` §14's sensitive-biometric-data posture.
- **Turned-pose geometry** is not procedurally generated (see §19) — the four angle-dependent poses (`LEFT_PROFILE`/`RIGHT_PROFILE`/`LEFT_45`/`RIGHT_45`) in the new E2E tests patch `_check_pose_specific_regions` rather than drawing geometrically distinct synthetic images, since `test_pose_validation.py` already covers that geometry exhaustively at the unit level and duplicating it in E2E tests would only re-test the same thing through more expensive machinery.

---

## 19. Automation Strategy / Known Automation Gaps

🔵 Everything in §9 runs via `pytest` / `npm test`, no new tooling introduced (no Playwright/Cypress added — `PHASE2_TASKS.md` never called for browser-level E2E, and the existing `TestClient`-driven "mount every router, drive it over real HTTP" pattern already established by `test_full_user_journey.py` was extended rather than replaced, per `CLAUDE.md` §10's "prefer existing patterns" rule).

Known, accepted gaps in what automation exercises today:

- **`canvas.toBlob`-based camera frame capture** (`PoseCapturePanel.tsx`'s `handleCapture`) is not exercised in jsdom — no native `<canvas>` 2D context is available without an extra native dependency (`canvas` npm package) this project doesn't otherwise need. The camera-*activation* path (`getUserMedia`, mode toggle, stream teardown) is covered; the actual frame-to-file conversion is not. Flagged in §15 for manual verification.
- **A Phase 2 analysis never reaches `facial_analyses.status = 'completed'`** through the real pipeline today — `AnalysisService.run_pipeline`'s own docstring confirms this: Phase 2 stops after the CV+scoring stage, since the LLM narrative stage for Phase 2 doesn't exist yet in this task set. Every Phase 2 E2E test in §9 therefore asserts `status == "processing"` as the correct terminal state, not `"completed"` — this is not a defect the tests should paper over.
- **Real turned-pose validation geometry** is not exercised by the new E2E journeys (§18) — only by the pre-existing unit suite.

---

## 20. Coverage Goals

Same floor as `TESTING_PLAN.md` §19: **≥80% enforced (`fail_under = 80`)**, with a recorded baseline above it.

**Measured this pass (2026-08-08):** Backend 94% (1,550 tests passing, 1 skipped, over ~4,900 statements), 100% on the critical-module gate (payment + AI response-validation/retry). Frontend: 342 tests passing across 43 suites; global thresholds (statements/branches/functions/lines) hold at the repo-wide `jest.config.js` gate.

No regression from the pre-Phase-17 baseline (backend was 95%/468 tests at the TASK-12.1 baseline before Phase 2 work began; the ratio held through 16 additional phases of Phase 2 work plus this pass's 9 new backend tests and 12 new frontend tests).

---

## 21. Defect Management

No new defects were found in previously-shipped Phase 2 code during this pass — every gap closed in §9 was a **missing test**, not a caught regression. Any future Phase 2 defect follows `TESTING_PLAN.md` §20's existing triage process unchanged.

---

## 22. Testing Constraints Inherited from the Blocker Register

`PHASE2_TASKS.md` §25's Blocked/Open-Decision Register is not duplicated here (`CLAUDE.md` §3.4.3) — only the items this testing pass directly encountered and had to test *around* are cross-referenced:

| Register ID | What it blocks for testing | How this plan handles it |
|---|---|---|
| BLK-06 | Pose-correctness/directional classification methodology | `_default_pose_correctness_classifier` is a confirmed always-pass placeholder in every environment; `TOP_OF_HEAD`'s region check is unconditional. Tested as the documented placeholder behavior, not a defect. |
| BLK-07 | No real Before/After image-generation provider selected | The stub provider's guaranteed failure is used *as the test fixture* for failure-isolation testing (§9, P2-QA-009) — this is intentional reuse, not a workaround masking a bug. |
| BLK-08/09/10/11/12/14 | General per-feature scoring formulas/weights/thresholds | Only the provisional `cheeks` symmetry formula is live; every other feature honestly resolves `insufficient_evidence`. Tested as real behavior (§9, P2-QA-008), not seeded. |
| BLK-11 | Which features (if any) are `structurally_non_scorable` | Cannot be produced by the live pipeline at all today (`structurally_non_scorable_features` defaults empty). The `not_scorable` *mechanism* — API shape, PDF rendering, distinctness from `insufficient_evidence` — is verified with one feature seeded directly on the row, explicitly documented as not claiming BLK-11 is resolved (`test_phase2_scoring_null_state_journey.py`). |
| BLK-20 | Final max-upload-size/format limits for pose images | Phase 1's existing conservative defaults are reused as-is (`P2-API-012`); no new limit was invented for testing. |

---

## 23. Production Validation Checklist

Same checklist as `TESTING_PLAN.md` §23, plus:

- [ ] Confirm `PGOPTIONS`-based schema isolation (`test_migration_upgrade_downgrade.py`) is not required in the production migration path — production runs `alembic upgrade head` directly against the real schema, once, the same as Phase 1; the isolated-schema technique is a **test-only** safety mechanism, never a production migration step.
- [ ] Re-run `test_phase2_full_journey.py`'s style of check manually against staging once real pose photos (not synthetic faces) are available, to catch anything the synthetic-face substitution structurally cannot (e.g., real lighting variance).

---

## 24. Risk Matrix

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| A future scoring-formula change (BLK-10 resolution) silently starts fabricating scores | Medium | Critical | `build_feature_score`'s hard-rule `ValueError` is unit-tested and cannot be bypassed by a caller; §9's E2E test re-verifies the *current* honest-null behavior so a regression here is caught structurally, not just at the unit boundary |
| A migration's `downgrade()` is untested and breaks in a real rollback | Was High, now Low | High | Closed this pass — `test_migration_upgrade_downgrade.py` runs the real cycle |
| Before/After failure ever blocks report/PDF delivery | Was Medium (only unit-tested), now Low | Critical (revenue) | Closed this pass at the E2E/HTTP level — `test_phase2_before_after_failure_isolation_journey.py` |
| Camera capture (`canvas.toBlob`) regresses silently | Medium | Medium | Not automatable in this stack without new tooling — flagged for manual QA (§15), not silently accepted |

---

## 25. Exit Criteria

Phase 2 is release-ready, testing-wise, when:

- ✅ All eleven P2-QA tasks (§23 of `PHASE2_TASKS.md`) have either passing automated coverage or an explicitly documented, blocker-linked reason they cannot yet (this document, §22).
- ✅ `make test` and `make test-coverage` both pass at ≥80% (verified this pass: 94%).
- ✅ Every Cross-Cutting Legacy Regression task (`PHASE2_TASKS.md` §24) continues passing — `test_full_user_journey.py` is unmodified and green.
- 🔴 BLK-01/BLK-05 (retention policy, disclaimer copy) remain open per the register and are **not** testing-plan blockers — they are product/legal decisions outside this document's scope, same posture Phase 15 already recorded.

---

## 26. AI-Assisted Testing Guidelines

Unchanged from `TESTING_PLAN.md` §26 — this document itself was authored by an AI coding assistant (Claude) under the same discipline: never resolve a `BLK-*` item by assumption, cite the register ID when a blocker is relevant, and flag (not silently work around) any gap automation genuinely cannot close.

---

## 27. Mermaid Diagrams Index

- §3 — Testing pyramid (Phase 2, identical shape to Phase 1's)
