"""Seven-pose capture module (PHASE2_ARCHITECTURE.md §3).

Two layers live here, per `PHASE2_TASKS.md`:

- **Persistence layer** (§7, Phase 1 of the Phase 2 doc set):
  `validation_details` helpers (P2-DB-003), the capture-freeze
  transaction (P2-DB-004), the `capture_model` derivation helper
  (P2-DB-012), and the pose-mutation concurrency guards (P2-DB-013).
- **Backend API layer** (§8, Phase 2 of the Phase 2 doc set,
  P2-API-001–012, started 2026-08-06 per explicit human instruction —
  CLAUDE.md §3.4.4): `repository.py`, `storage.py`, `guidance.py`,
  `service.py`, `router.py` — capture-set create/resume/state and
  pose upload/detail/remove.

Everything past this endpoint boundary (pose-correctness/image-quality
CV validation, Phase 4; multi-pose analysis pipeline, Phase 5; enriched
report/scoring, Phase 6+) remains out of scope until its own phase is
explicitly started.
"""
