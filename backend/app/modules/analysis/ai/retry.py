"""Bounded retry/backoff for the generative LLM stage (TASK-8.8).

`ARCHITECTURE.md` §10: "AI failure — LLM stage (timeout, malformed/
incomplete structured response): Retry once with backoff; on repeated
failure, surface a 'analysis failed, please retry' state." Exactly one
retry — never an unbounded loop; a second failure is terminal.
"""

import logging
import time
from collections.abc import Callable
from typing import TypeVar

from app.core.observability import record_stage_failure, record_stage_retry
from app.modules.analysis.ai.llm_client import LLMError
from app.modules.analysis.ai.response_validator import InvalidLLMResponseError

logger = logging.getLogger(__name__)

T = TypeVar("T")

DEFAULT_BACKOFF_SECONDS = 2.0

# Both the invocation failure mode (LLMError: timeout/unavailable/bad
# status) and the validation failure mode (InvalidLLMResponseError:
# malformed/incomplete structured response) are retried identically, per
# ARCHITECTURE.md §10's single failure-handling rule covering both.
_RETRYABLE_EXCEPTIONS = (LLMError, InvalidLLMResponseError)


class LLMStageExhaustedError(Exception):
    """Raised when both the initial attempt and the single retry have failed."""


def call_with_retry(
    attempt: Callable[[], T],
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Call `attempt()`, retrying exactly once (after `backoff_seconds`) on failure.

    Args:
        attempt: A zero-arg callable performing one full LLM
            invocation-plus-validation attempt (e.g. `llm_client.generate`
            followed by `response_validator.validate_response`) — a retry
            re-runs the whole thing, since a fresh LLM call is what might
            succeed where the last one didn't.
        backoff_seconds: Delay before the single retry.
        sleep: Injectable sleep function, so tests don't actually wait.

    Returns:
        Whatever `attempt()` returns on success (first or second try).

    Raises:
        LLMStageExhaustedError: Both the initial attempt and the retry
            failed — the terminal, no-further-retry outcome.
    """
    try:
        return attempt()
    except _RETRYABLE_EXCEPTIONS:
        logger.warning("LLM stage: initial attempt failed, retrying once.", exc_info=True)
        record_stage_retry("llm_narrative")
        sleep(backoff_seconds)
        try:
            return attempt()
        except _RETRYABLE_EXCEPTIONS as second_error:
            record_stage_failure("llm_narrative")
            raise LLMStageExhaustedError(
                "LLM stage failed on both the initial attempt and the retry."
            ) from second_error
