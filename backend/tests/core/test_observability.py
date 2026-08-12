"""Unit tests for `core/observability.py` (Phase 16, P2-OBS-001/005)."""

import logging

import pytest

from app.core.observability import (
    get_stage_metrics,
    record_stage_failure,
    record_stage_retry,
    reset_stage_metrics,
    stage_timer,
)


@pytest.fixture(autouse=True)
def _clean_counters() -> None:
    reset_stage_metrics()
    yield
    reset_stage_metrics()


class TestStageTimer:
    def test_logs_duration_and_dimensions_on_success(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        logger = logging.getLogger("test.observability")
        with caplog.at_level(logging.INFO, logger="test.observability"):
            with stage_timer(logger, "some_stage", analysis_id="abc", pose_type="FRONT_FACE"):
                pass

        assert len(caplog.records) == 1
        message = caplog.records[0].getMessage()
        assert "stage=some_stage" in message
        assert "outcome=success" in message
        assert "duration_ms=" in message
        assert "analysis_id=abc" in message
        assert "pose_type=FRONT_FACE" in message

    def test_logs_outcome_failed_and_reraises_on_exception(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        logger = logging.getLogger("test.observability")
        with caplog.at_level(logging.INFO, logger="test.observability"):
            with pytest.raises(ValueError):
                with stage_timer(logger, "some_stage"):
                    raise ValueError("boom")

        assert len(caplog.records) == 1
        assert "outcome=failed" in caplog.records[0].getMessage()

    def test_duration_is_non_negative(self, caplog: pytest.LogCaptureFixture) -> None:
        logger = logging.getLogger("test.observability")
        with caplog.at_level(logging.INFO, logger="test.observability"):
            with stage_timer(logger, "some_stage"):
                pass

        message = caplog.records[0].getMessage()
        duration_str = message.split("duration_ms=")[1].split(" ")[0]
        assert float(duration_str) >= 0.0


class TestStageMetrics:
    def test_no_counters_recorded_initially(self) -> None:
        assert get_stage_metrics() == {}

    def test_record_stage_failure_increments_that_stage_only(self) -> None:
        record_stage_failure("phase2_cv_fusion")

        metrics = get_stage_metrics()
        assert metrics == {"phase2_cv_fusion": {"failures": 1, "retries": 0}}

    def test_record_stage_retry_increments_that_stage_only(self) -> None:
        record_stage_retry("llm_narrative")

        metrics = get_stage_metrics()
        assert metrics == {"llm_narrative": {"failures": 0, "retries": 1}}

    def test_failures_and_retries_accumulate_independently_per_stage(self) -> None:
        record_stage_failure("pose_validation")
        record_stage_failure("pose_validation")
        record_stage_retry("pose_validation")
        record_stage_failure("phase2_scoring")

        metrics = get_stage_metrics()
        assert metrics == {
            "pose_validation": {"failures": 2, "retries": 1},
            "phase2_scoring": {"failures": 1, "retries": 0},
        }

    def test_reset_stage_metrics_clears_everything(self) -> None:
        record_stage_failure("pdf_generation")
        reset_stage_metrics()

        assert get_stage_metrics() == {}
