"""Structured logging setup for module-boundary logging per ARCHITECTURE.md §10.

Configures level/format and injects a per-request correlation ID into every
log record (TASK-3.2). Callers remain responsible for never passing image
bytes, payment identifiers beyond opaque IDs, or `analysis_content` as log
arguments — this module controls format/level/correlation ID only, it
cannot redact caller-supplied content.
"""

import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

_NO_CORRELATION_ID = "-"

_correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default=_NO_CORRELATION_ID)

# Always-on transcript for webhook/pipeline markers — survives cases
# where the user is watching a uvicorn terminal that is *not* the process
# actually bound to port 8000 (a recurring local-dev issue on Windows).
_PIPELINE_DEBUG_LOG = Path(__file__).resolve().parents[2] / "var" / "pipeline_debug.log"


def get_correlation_id() -> str:
    """Return the current request's correlation ID, or a placeholder if none is set."""
    return _correlation_id_ctx.get()


def set_correlation_id(correlation_id: str) -> None:
    """Bind `correlation_id` to the current request context."""
    _correlation_id_ctx.set(correlation_id)


def pipeline_trace(message: str) -> None:
    """Print + append `message` to `var/pipeline_debug.log` (no secrets)."""
    line = f"{datetime.now(UTC).isoformat()} {message}"
    print(message, flush=True)
    try:
        _PIPELINE_DEBUG_LOG.parent.mkdir(parents=True, exist_ok=True)
        with _PIPELINE_DEBUG_LOG.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


class CorrelationIdFilter(logging.Filter):
    """Injects the current request's correlation ID into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = get_correlation_id()
        return True


def configure_logging(log_level: str) -> None:
    """Configure root logging: level, format, and correlation-ID injection.

    Uses `force=True` so a later uvicorn/logging re-config does not leave
    our app loggers writing nowhere (a common cause of "no console output"
    under `uvicorn --reload`).
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(CorrelationIdFilter())
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)s [%(correlation_id)s] %(name)s: %(message)s"
        )
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(log_level.upper())
    # Keep module loggers at least INFO so pipeline markers always show.
    logging.getLogger("app").setLevel(logging.INFO)

    # Also mirror app INFO+ into the always-on pipeline debug file.
    try:
        _PIPELINE_DEBUG_LOG.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(_PIPELINE_DEBUG_LOG, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_handler.addFilter(CorrelationIdFilter())
        file_handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s %(levelname)s [%(correlation_id)s] %(name)s: %(message)s"
            )
        )
        logging.getLogger("app").addHandler(file_handler)
    except OSError:
        pass
