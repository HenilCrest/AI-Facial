"""Fixture-driven regression suite for the generative LLM stage (TASK-12.4).

The counterpart to `test_cv_pipeline_fixtures.py`, and deliberately a
different discipline. `CLAUDE.md` §13 / `TESTING_PLAN.md` §1.5: the LLM
stage is non-deterministic, so it is tested against **structural** contracts
only — required fields, value types, schema validity — **never exact text**.
Nothing in this file asserts what the model said, only that whatever it said
was accepted or rejected correctly.

Two properties matter more than any individual assertion here:

1. **Never trust LLM output.** Every response is untrusted input until
   `response_validator.validate_response` accepts it. The `FIXTURE_RESPONSES`
   table below is a catalogue of realistic malformed outputs — including the
   truncation failure actually observed live on 2026-07-30 (`CLAUDE.md` §19)
   — and each must be rejected, not partially accepted.
2. **Exactly one retry.** `ARCHITECTURE.md` §10 specifies "retry once with
   backoff; on repeated failure, surface a 'analysis failed, please retry'
   state". Two attempts, never three, and never an unbounded loop.

Covers the LLM-stage row of `ARCHITECTURE.md` §10's error table: timeout,
malformed response, and incomplete response.
"""

import json
from typing import Any

import httpx
import pytest

from app.modules.analysis.ai.llm_client import (
    LLMClient,
    LLMError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from app.modules.analysis.ai.prompt_builder import PROMPT_VERSION, build_prompt
from app.modules.analysis.ai.response_validator import InvalidLLMResponseError, validate_response
from app.modules.analysis.ai.retry import LLMStageExhaustedError, call_with_retry
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.cv.opencv_service import FacialMeasurements
from app.modules.analysis.cv.pipeline import run_cv_pipeline
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


def _valid_content(**overrides: Any) -> dict[str, Any]:
    """A schema-valid analysis object, optionally mutated by `overrides`."""
    content: dict[str, Any] = {
        key: {"summary": f"A short {key} observation."} for key in REQUIRED_FEATURE_KEYS
    }
    content.update(overrides)
    return content


def _truncated_json() -> str:
    """A response cut off mid-object — the real 2026-07-30 production failure.

    `CLAUDE.md` §19 records that the enrichment prompt reliably truncated
    mid-JSON at too low a `num_predict`, silently discarding the richer
    content. The fix was a config change; this fixture is the regression
    guard that the *validator* still rejects such a response rather than
    persisting a half-built report.
    """
    return json.dumps(_valid_content())[:120]


#: Realistic malformed outputs a local model actually produces. Each must be
#: rejected by `validate_response` — none may be partially accepted.
FIXTURE_RESPONSES: list[tuple[str, str]] = [
    ("empty string", ""),
    ("plain prose instead of JSON", "Sure! Here is your facial analysis: your eyes are lovely."),
    ("markdown-fenced JSON", f"```json\n{json.dumps(_valid_content())}\n```"),
    ("a JSON array, not an object", json.dumps([{"summary": "x"}])),
    ("a bare JSON string", json.dumps("just a string")),
    ("a JSON number", "42"),
    ("JSON null", "null"),
    ("truncated mid-object (observed live 2026-07-30)", _truncated_json()),
    ("trailing prose after valid JSON", json.dumps(_valid_content()) + "\nHope that helps!"),
]


class TestSchemaValidationAcceptsWellFormedOutput:
    """The happy path — structural only, never asserting the text itself."""

    def test_a_complete_response_is_accepted_and_returned_parsed(self) -> None:
        parsed = validate_response(json.dumps(_valid_content()))

        assert set(parsed) >= set(REQUIRED_FEATURE_KEYS)
        for key in REQUIRED_FEATURE_KEYS:
            assert isinstance(parsed[key]["summary"], str)
            assert parsed[key]["summary"].strip()

    def test_extra_fields_beyond_the_schema_are_passed_through_untouched(self) -> None:
        """`ai/schema.py`: "additional fields ... are passed through untouched".

        This is what lets the PDF enrichment layer add `observations`,
        `strengths`, etc. without a schema change (`CLAUDE.md` §19).
        """
        content = _valid_content()
        content["eyes"] = {
            "summary": "Balanced spacing.",
            "observations": "Extra detail.",
            "confidence": "high",
            "score": 7.5,
        }

        parsed = validate_response(json.dumps(content))

        assert parsed["eyes"]["observations"] == "Extra detail."
        assert parsed["eyes"]["score"] == 7.5

    def test_an_unexpected_extra_feature_area_does_not_fail_validation(self) -> None:
        """Only the 11 required areas are mandated; a 12th is tolerated."""
        content = _valid_content(forehead={"summary": "Not one of the 11."})

        assert "forehead" in validate_response(json.dumps(content))


class TestSchemaValidationRejectsMalformedOutput:
    """`ARCHITECTURE.md` §10: "malformed/incomplete structured response"."""

    @pytest.mark.parametrize(
        ("label", "raw"), FIXTURE_RESPONSES, ids=[label for label, _ in FIXTURE_RESPONSES]
    )
    def test_realistic_malformed_responses_are_rejected(self, label: str, raw: str) -> None:
        with pytest.raises(InvalidLLMResponseError):
            validate_response(raw)

    @pytest.mark.parametrize("missing_key", list(REQUIRED_FEATURE_KEYS))
    def test_a_response_missing_any_single_feature_area_is_rejected(
        self, missing_key: str
    ) -> None:
        """Every one of the 11 areas is individually load-bearing.

        A report page rendered from a missing area would be blank, so
        partial acceptance is never correct.
        """
        content = _valid_content()
        del content[missing_key]

        with pytest.raises(InvalidLLMResponseError, match=missing_key):
            validate_response(json.dumps(content))

    @pytest.mark.parametrize(
        ("label", "bad_area"),
        [
            ("a string instead of an object", "just a summary"),
            ("a list instead of an object", ["a", "b"]),
            ("a number instead of an object", 3),
            ("null instead of an object", None),
            ("an object with no summary", {"observations": "no summary here"}),
            ("a null summary", {"summary": None}),
            ("a non-string summary", {"summary": 42}),
            ("an empty summary", {"summary": ""}),
            ("a whitespace-only summary", {"summary": "   \n\t "}),
        ],
    )
    def test_a_structurally_wrong_feature_area_is_rejected(
        self, label: str, bad_area: Any
    ) -> None:
        content = _valid_content(eyes=bad_area)

        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps(content))

    def test_rejection_names_the_offending_area(self) -> None:
        """Failures must be diagnosable — `CLAUDE.md` §15's no-silent-failures rule."""
        content = _valid_content(nose={"summary": ""})

        with pytest.raises(InvalidLLMResponseError, match="nose"):
            validate_response(json.dumps(content))


class TestRetryContract:
    """`ARCHITECTURE.md` §10: retry exactly once, then fail terminally."""

    def test_a_first_attempt_success_never_retries(self) -> None:
        attempts = 0

        def attempt() -> dict[str, Any]:
            nonlocal attempts
            attempts += 1
            return validate_response(json.dumps(_valid_content()))

        call_with_retry(attempt, backoff_seconds=0.0, sleep=lambda _s: None)

        assert attempts == 1

    @pytest.mark.parametrize(
        "first_failure",
        [
            LLMTimeoutError("timed out"),
            LLMUnavailableError("connection refused"),
            LLMError("runtime returned status 500"),
            InvalidLLMResponseError("not valid JSON"),
        ],
        ids=["timeout", "unavailable", "bad status", "malformed response"],
    )
    def test_a_transient_failure_is_recovered_by_the_single_retry(
        self, first_failure: Exception
    ) -> None:
        """Both failure families — invocation and validation — are retried.

        `retry.py` treats `LLMError` and `InvalidLLMResponseError`
        identically, per §10's single rule covering both.
        """
        attempts = 0

        def attempt() -> dict[str, Any]:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise first_failure
            return validate_response(json.dumps(_valid_content()))

        result = call_with_retry(attempt, backoff_seconds=0.0, sleep=lambda _s: None)

        assert attempts == 2
        assert set(result) >= set(REQUIRED_FEATURE_KEYS)

    def test_two_failures_are_terminal_and_never_attempt_a_third_time(self) -> None:
        attempts = 0

        def attempt() -> dict[str, Any]:
            nonlocal attempts
            attempts += 1
            raise LLMTimeoutError("timed out")

        with pytest.raises(LLMStageExhaustedError):
            call_with_retry(attempt, backoff_seconds=0.0, sleep=lambda _s: None)

        assert attempts == 2, "The LLM stage must retry exactly once, never more."

    def test_the_backoff_is_applied_once_before_the_retry(self) -> None:
        slept: list[float] = []

        def attempt() -> dict[str, Any]:
            raise LLMTimeoutError("timed out")

        with pytest.raises(LLMStageExhaustedError):
            call_with_retry(attempt, backoff_seconds=2.0, sleep=slept.append)

        assert slept == [2.0]

    def test_a_non_retryable_error_is_not_retried(self) -> None:
        """Only LLM/validation failures retry; a programming bug must surface.

        Retrying an unrelated exception would burn a second expensive
        generation to reproduce the same deterministic bug.
        """
        attempts = 0

        def attempt() -> dict[str, Any]:
            nonlocal attempts
            attempts += 1
            raise KeyError("a bug, not a transient LLM failure")

        with pytest.raises(KeyError):
            call_with_retry(attempt, backoff_seconds=0.0, sleep=lambda _s: None)

        assert attempts == 1


class TestRuntimeFailureModes:
    """`ARCHITECTURE.md` §10 LLM row — every transport failure is typed.

    The runtime is stubbed at the `httpx` boundary; no live LLM is contacted
    (`CODING_STANDARDS.md` §15). Latency against a real runtime is TASK-12.7's
    subject, not this file's.
    """

    def _client(self) -> LLMClient:
        return LLMClient("http://localhost:11434", timeout_seconds=1.0)

    def test_a_timeout_is_surfaced_as_a_retryable_llm_timeout(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _raise(*args: Any, **kwargs: Any) -> Any:
            raise httpx.ReadTimeout("timed out")

        monkeypatch.setattr(httpx, "post", _raise)

        with pytest.raises(LLMTimeoutError):
            self._client().generate("prompt")

    def test_an_unreachable_runtime_is_surfaced_as_unavailable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _raise(*args: Any, **kwargs: Any) -> Any:
            raise httpx.ConnectError("connection refused")

        monkeypatch.setattr(httpx, "post", _raise)

        with pytest.raises(LLMUnavailableError):
            self._client().generate("prompt")

    @pytest.mark.parametrize("status", [400, 404, 429, 500, 503])
    def test_a_non_200_status_is_surfaced_as_an_llm_error(
        self, monkeypatch: pytest.MonkeyPatch, status: int
    ) -> None:
        monkeypatch.setattr(
            httpx,
            "post",
            lambda *a, **k: httpx.Response(status, json={"error": "nope"}),
        )

        with pytest.raises(LLMError):
            self._client().generate("prompt")

    def test_a_response_envelope_without_the_expected_field_is_an_llm_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            httpx, "post", lambda *a, **k: httpx.Response(200, json={"unexpected": "shape"})
        )

        with pytest.raises(LLMError):
            self._client().generate("prompt")

    def test_a_non_json_envelope_is_an_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            httpx, "post", lambda *a, **k: httpx.Response(200, content=b"<html>oops</html>")
        )

        with pytest.raises(LLMError):
            self._client().generate("prompt")

    def test_every_runtime_failure_is_an_llm_error_subclass(self) -> None:
        """`retry.py` retries on the `LLMError` family; an outlier would escape."""
        for error_type in (LLMTimeoutError, LLMUnavailableError):
            assert issubclass(error_type, LLMError)


class TestPromptConstructionIsDeterministic:
    """Prompt building is the last deterministic step before generation.

    `prompt_builder.py`: "identical measurements + questionnaire responses
    always produce an identical prompt string". Worth pinning, because a
    non-deterministic prompt would make the LLM stage's behaviour
    irreproducible for debugging on top of its own non-determinism.
    """

    @pytest.fixture(scope="class")
    def measurements(self) -> FacialMeasurements:
        return run_cv_pipeline(make_synthetic_face_bytes())

    def test_identical_inputs_produce_an_identical_prompt(
        self, measurements: FacialMeasurements
    ) -> None:
        responses = {"q_gender": "Female", "q_age_range": "25-34"}

        assert build_prompt(measurements, responses).text == build_prompt(
            measurements, responses
        ).text

    def test_questionnaire_key_order_does_not_change_the_prompt(
        self, measurements: FacialMeasurements
    ) -> None:
        """JSONB round-tripping does not preserve insertion order.

        `_format_questionnaire_context` sorts for exactly this reason — an
        unsorted dump would make the same stored answers yield different
        prompts across reads.
        """
        first = build_prompt(measurements, {"q_gender": "Female", "q_age_range": "25-34"})
        second = build_prompt(measurements, {"q_age_range": "25-34", "q_gender": "Female"})

        assert first.text == second.text

    def test_the_prompt_names_every_required_feature_area(
        self, measurements: FacialMeasurements
    ) -> None:
        """The prompt's asks and the validator's requirements must not drift.

        Both derive from `questionnaire.config.FEATURE_AREAS`; this asserts
        that shared source actually reaches the prompt text.
        """
        text = build_prompt(measurements, {}).text

        for key in REQUIRED_FEATURE_KEYS:
            assert key in text

    def test_the_prompt_carries_the_version_persisted_alongside_the_analysis(
        self, measurements: FacialMeasurements
    ) -> None:
        """`facial_analyses.prompt_version` (`DATABASE.md` §5.4)."""
        assert build_prompt(measurements, {}).version == PROMPT_VERSION

    def test_an_empty_questionnaire_still_produces_a_usable_prompt(
        self, measurements: FacialMeasurements
    ) -> None:
        text = build_prompt(measurements, {}).text

        assert "(no questionnaire context provided)" in text
        assert text.strip()
