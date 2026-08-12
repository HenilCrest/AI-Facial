"""Tests for the Before/After provider abstraction (P2-BA-002/006).

BLK-07 (image-generation provider selection) is unresolved — these tests
verify the mechanism-only stub behaves as documented, never that a real
image is generated.
"""

from app.core.config import Settings
from app.modules.analysis.before_after_provider import (
    ALLOWED_TRANSFORMATION_CATEGORIES,
    BeforeAfterGenerationRequest,
    StubBeforeAfterProvider,
    build_before_after_provider,
)


def _make_request(**overrides: object) -> BeforeAfterGenerationRequest:
    defaults: dict[str, object] = {
        "feature": "hair",
        "recommendation_text": "Try a shorter, textured cut.",
        "source_image_bytes": b"fake-image-bytes",
    }
    defaults.update(overrides)
    return BeforeAfterGenerationRequest(**defaults)  # type: ignore[arg-type]


class TestBuildBeforeAfterProvider:
    def test_always_returns_the_stub_pending_blk_07(self) -> None:
        settings = Settings(database_url="unused", session_secret="unused")

        provider = build_before_after_provider(settings)

        assert isinstance(provider, StubBeforeAfterProvider)


class TestStubBeforeAfterProvider:
    def test_generate_never_raises(self) -> None:
        provider = StubBeforeAfterProvider()

        outcome = provider.generate(_make_request())

        assert outcome is not None

    def test_generate_always_reports_failure(self) -> None:
        provider = StubBeforeAfterProvider()

        outcome = provider.generate(_make_request())

        assert outcome.success is False
        assert outcome.image_bytes is None
        assert outcome.failure_reason

    def test_generate_reports_the_requested_allowed_categories(self) -> None:
        provider = StubBeforeAfterProvider()

        outcome = provider.generate(_make_request())

        assert outcome.generation_params["allowed_categories"] == list(
            ALLOWED_TRANSFORMATION_CATEGORIES
        )


class TestBeforeAfterGenerationRequest:
    def test_defaults_to_the_confirmed_allowed_categories(self) -> None:
        request = _make_request()

        assert request.allowed_categories == ALLOWED_TRANSFORMATION_CATEGORIES

    def test_excludes_broad_reshaping_or_medical_categories(self) -> None:
        forbidden_terms = ("reshap", "medical", "surg", "clinical", "disease")

        for category in ALLOWED_TRANSFORMATION_CATEGORIES:
            assert not any(term in category for term in forbidden_terms)
