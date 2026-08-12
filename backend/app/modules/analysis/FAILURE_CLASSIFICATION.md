# Phase 2 Failure Classification (P2-ERR-008)

Internal on-call/support reference only — not a Phase 2 specification
document, and not one of the documents listed in `CLAUDE.md` §3.4.1. The
authoritative source is `PHASE2_ARCHITECTURE.md` §21 ("Failure Handling")
and §22 ("Idempotency / Retry Model"); this table restates it alongside
the code that actually implements each row, verified by the Phase 14
(`PHASE2_TASKS.md` §20, P2-ERR-001..007) test suite.

**Core rule:** a single unsupported feature score, or a single failed
generation, degrades that one part of the report — it never invalidates
the rest.

## Core failures

A core failure means the whole analysis stops making forward progress
(`facial_analyses.status` becomes `failed`, or the row was never going to
complete without it). These are never silently swallowed.

| Stage | Failure | `facial_analyses.status` effect | Code | Verified by |
|---|---|---|---|---|
| Capture/validation | A pose slot's own upload/validation fails | None — only that slot is `REJECTED`/stays incomplete; the capture set itself is unaffected | `capture/service.py::submit_pose`, `run_validation_pipeline` | `tests/modules/capture/test_phase14_error_recovery.py` (P2-ERR-001) |
| CV (all/enough poses) | Pose load or extraction failure, `cv_single_pose_exception_policy=fail_analysis` (BLK-22) | `-> failed` | `analysis/service.py::_run_phase2_cv_stage` | `tests/modules/analysis/test_analysis_service_phase2_cv_stage.py`, `tests/modules/analysis/test_phase14_error_recovery.py` (P2-ERR-003) |
| CV (single pose, default policy) | One pose's load/extraction fails, `graceful_degrade` (default) | None — analysis proceeds on reduced evidence | `analysis/service.py::_run_phase2_cv_stage` | `test_analysis_service_phase2_cv_stage.py` |
| Scoring (whole stage) | Unexpected exception in `run_phase2_scoring_pipeline` (a bug, not a per-feature evidence gap) | `-> failed` — CV output (`measurements`/`measurement_version`/`fusion_version`) already committed is **not** cleared, so a future attempt would not need to re-run CV | `analysis/service.py::_run_phase2_scoring_stage` | `test_phase14_error_recovery.py` (P2-ERR-003) |
| Scoring (single feature) | No formula configured / insufficient evidence for one feature | None — resolves to `insufficient_evidence`/`score: null`; overall-score aggregation excludes it | `phase2_scoring_pipeline.py` | `test_phase2_scoring_pipeline.py` |
| LLM narrative (legacy path) | Both the initial attempt and the single retry fail (`LLMStageExhaustedError`) | `-> failed` | `analysis/service.py::run_pipeline` (legacy branch), `ai/retry.py` | `tests/modules/analysis/test_analysis_service.py`, `test_phase14_error_recovery.py` |
| Payment/webhook | Any (unchanged from Phase 1) | Never sets `is_unlocked` without a `succeeded` payment; never ambiguous | `payment/webhook_handler.py`, `payment/unlock.py` | `test_phase14_webhook_regression.py` (P2-ERR-005) |

## Optional-enhancement failures

These never touch `facial_analyses.status` and never block report
generation or unlock — a `'failed'` row on their own table is the full
extent of the failure.

| Stage | Failure | Isolation mechanism | Code | Verified by |
|---|---|---|---|---|
| Derived evidence (crop/annotation) | Any per-(feature, asset_type) failure | `analysis_derived_assets` row -> `'failed'`; the other 21 assets are unaffected | `analysis/derived_asset_generation.py` | `test_derived_asset_generation.py`, `test_phase14_optional_enhancement_isolation.py` (P2-ERR-004) |
| Before/After generation | Provider failure (today: always, BLK-07 stub) | `before_after_assets` row -> `'failed'`; base analysis/report untouched (§15.1) | `analysis/before_after_generation.py` | `test_before_after_generation.py`, `test_phase14_optional_enhancement_isolation.py` (P2-ERR-004) |
| PDF generation | Rendering or storage exception | `report_files` row -> `'failed'`; on-screen report (`get_report_detail`) keeps reading `facial_analyses` directly, independent of `report_files` | `report/service.py::render_and_store` | `test_report_service.py`, `test_phase14_pdf_failure_regression.py` (P2-ERR-006) |

## Retry / idempotency guarantees (P2-ERR-007 exit gate)

| Guarantee | Mechanism | Verified by |
|---|---|---|
| No duplicate `facial_analyses` row per capture set | `ix_facial_analyses_pose_capture_set_id_unique` + `create_phase2_analysis`'s idempotent-replay return | `test_phase14_idempotency.py::TestStartAnalysisNeverDuplicatesAnalysisRecords` |
| No duplicate CV/scoring execution, no mixed `scoring_version` | `run_pipeline`'s `status == "pending"` entry guard makes re-invocation a no-op once processing has started | `test_phase14_idempotency.py::TestPipelineReentryNeverProducesInconsistentScoringVersions` |
| No duplicate Before/After generation in flight | `request_before_after_retry`'s status-check-before-insert (`generating` -> idempotent no-op) | `test_phase14_idempotency.py::TestBeforeAfterRetryNeverDuplicatesGeneratedAssets` |
| No duplicate `report_files` render for an already-`generated`/`pending` row | `get_download`'s latest-row check before creating a new `pending` row | `test_phase14_idempotency.py::TestPdfRegenerationNeverDuplicatesGeneratedReportFiles` |
| No duplicate payment unlock | `payment.status == "succeeded"` short-circuit + `ix_payments_one_succeeded_per_analysis` partial-unique index | `test_phase14_idempotency.py::TestWebhookDuplicateDeliveryNeverDuplicatesPaymentUnlocks` |

## Using this table

- **A user reports a report stuck "processing" forever with no error”:**
  check `facial_analyses.feature_scores`/`scoring_version` — if
  `measurements` is populated but `feature_scores` is null, that was a
  pre-`P2-ERR-003` scoring-stage crash; after this fix it should instead
  show `status = 'failed'` with `measurements` still intact.
- **A user reports a missing Before/After image or feature crop:** this
  is expected to never affect the report itself — check the relevant
  `before_after_assets`/`analysis_derived_assets` row's
  `status`/`failure_reason` rather than treating it as a report-wide
  incident.
- **A user reports a broken PDF download:** the on-screen report is
  unaffected by design — check `report_files.status` and have them
  retry the download, which starts a fresh render without re-running CV,
  scoring, or the narrative.
