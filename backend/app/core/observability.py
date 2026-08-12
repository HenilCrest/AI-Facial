"""Phase 16 (P2-OBS-001..006): structured logging/timing/counters shared by
Phase 2 pipeline stages (`PHASE2_ARCHITECTURE.md` §25).

Extends the existing module-boundary logging convention (`core/logging.py`,
`core/middleware.py`'s `time.monotonic()` request-timing pattern,
`CLAUDE.md` §9/§14) rather than introducing a new structured-logging or
metrics framework this codebase doesn't otherwise use. Counters are
in-process only, reset on restart — no queue/metrics backend is
introduced here (`ARCHITECTURE.md` §12/§16: infrastructure is added once a
concrete need is measured, per P2-OBS-006, not preemptively).
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock

_counters_lock = Lock()
_failure_counts: dict[str, int] = defaultdict(int)
_retry_counts: dict[str, int] = defaultdict(int)


def record_stage_failure(stage: str) -> None:
    """Increment the in-process failure counter for `stage` (P2-OBS-005)."""
    with _counters_lock:
        _failure_counts[stage] += 1


def record_stage_retry(stage: str) -> None:
    """Increment the in-process retry counter for `stage` (P2-OBS-005)."""
    with _counters_lock:
        _retry_counts[stage] += 1


def get_stage_metrics() -> dict[str, dict[str, int]]:
    """Snapshot of per-stage failure/retry counts — the "queryable per
    stage" surface P2-OBS-005's acceptance criterion asks for. In-process
    and reset on restart; see module docstring for why no external store
    backs this.
    """
    with _counters_lock:
        stages = set(_failure_counts) | set(_retry_counts)
        return {
            stage: {
                "failures": _failure_counts.get(stage, 0),
                "retries": _retry_counts.get(stage, 0),
            }
            for stage in sorted(stages)
        }


def reset_stage_metrics() -> None:
    """Clear all counters. Test-only — keeps cases from leaking into each other."""
    with _counters_lock:
        _failure_counts.clear()
        _retry_counts.clear()


@contextmanager
def stage_timer(logger: logging.Logger, stage: str, **dimensions: object) -> Iterator[None]:
    """Time one Phase 2 pipeline stage and log its duration plus dimensions.

    Mirrors `core/middleware.py::RequestLoggingMiddleware`'s
    `time.monotonic()` pattern, extended with the stage-boundary
    dimensions `PHASE2_ARCHITECTURE.md` §25 lists (`analysis_id`,
    `user_id` where safe, pose type, `scoring_version`, etc.) — passed as
    keyword arguments and rendered into one greppable log line rather than
    a separate structured-logging dependency.

    Always logs, on both success and failure (the `finally` block), so a
    stage that raises still reports its duration and `outcome=failed`
    before the exception propagates. Never suppresses an exception.
    """
    start = time.monotonic()
    outcome = "success"
    try:
        yield
    except Exception:
        outcome = "failed"
        raise
    finally:
        duration_ms = (time.monotonic() - start) * 1000
        dims = " ".join(f"{key}={value}" for key, value in dimensions.items())
        logger.info("stage=%s outcome=%s duration_ms=%.1f %s", stage, outcome, duration_ms, dims)
