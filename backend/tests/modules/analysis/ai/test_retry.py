"""Unit tests for the LLM stage's retry-once-with-backoff wrapper (TASK-8.8)."""

import pytest

from app.modules.analysis.ai.llm_client import LLMTimeoutError
from app.modules.analysis.ai.response_validator import InvalidLLMResponseError
from app.modules.analysis.ai.retry import LLMStageExhaustedError, call_with_retry


def _no_sleep(_seconds: float) -> None:
    """Injected in place of `time.sleep` so tests don't actually wait."""


class TestCallWithRetry:
    def test_returns_result_on_first_success_without_retrying(self) -> None:
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            return "ok"

        result = call_with_retry(attempt, sleep=_no_sleep)

        assert result == "ok"
        assert call_count == 1

    def test_retries_once_after_a_failure_then_succeeds(self) -> None:
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise LLMTimeoutError("timed out")
            return "ok on retry"

        result = call_with_retry(attempt, sleep=_no_sleep)

        assert result == "ok on retry"
        assert call_count == 2

    def test_retries_once_on_invalid_response_then_succeeds(self) -> None:
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise InvalidLLMResponseError("malformed")
            return "ok on retry"

        result = call_with_retry(attempt, sleep=_no_sleep)

        assert result == "ok on retry"
        assert call_count == 2

    def test_raises_exhausted_error_after_both_attempts_fail(self) -> None:
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            raise LLMTimeoutError("timed out")

        with pytest.raises(LLMStageExhaustedError):
            call_with_retry(attempt, sleep=_no_sleep)

        assert call_count == 2

    def test_does_not_retry_more_than_once(self) -> None:
        """No unbounded retry loop — exactly two calls total, ever."""
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            raise InvalidLLMResponseError("still malformed")

        with pytest.raises(LLMStageExhaustedError):
            call_with_retry(attempt, sleep=_no_sleep)

        assert call_count == 2

    def test_uses_the_provided_backoff_before_retrying(self) -> None:
        sleep_calls: list[float] = []
        call_count = 0

        def attempt() -> str:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise LLMTimeoutError("timed out")
            return "ok"

        call_with_retry(attempt, backoff_seconds=5.0, sleep=sleep_calls.append)

        assert sleep_calls == [5.0]

    def test_non_retryable_exception_propagates_immediately(self) -> None:
        def attempt() -> str:
            raise ValueError("unrelated bug")

        with pytest.raises(ValueError):
            call_with_retry(attempt, sleep=_no_sleep)
