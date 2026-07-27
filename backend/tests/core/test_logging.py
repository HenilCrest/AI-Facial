"""Unit tests for structured logging setup (TASK-3.2)."""

import logging

from app.core.logging import (
    CorrelationIdFilter,
    configure_logging,
    get_correlation_id,
    set_correlation_id,
)


def test_set_and_get_correlation_id_round_trip() -> None:
    set_correlation_id("abc-123")
    assert get_correlation_id() == "abc-123"


def test_correlation_id_filter_injects_id_onto_record() -> None:
    set_correlation_id("req-42")
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    assert CorrelationIdFilter().filter(record) is True
    assert record.correlation_id == "req-42"  # type: ignore[attr-defined]


def test_configure_logging_sets_level_and_format() -> None:
    configure_logging("WARNING")
    root = logging.getLogger()
    assert root.level == logging.WARNING
    assert len(root.handlers) == 1

    handler = root.handlers[0]
    assert handler.formatter is not None

    set_correlation_id("fmt-test")
    record = logging.LogRecord(
        name="test",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="plain message, no secrets",
        args=(),
        exc_info=None,
    )
    CorrelationIdFilter().filter(record)
    formatted = handler.formatter.format(record)

    assert "fmt-test" in formatted
    assert "WARNING" in formatted
    assert "plain message, no secrets" in formatted

    # Restore INFO so other tests in the same process aren't affected.
    configure_logging("INFO")
