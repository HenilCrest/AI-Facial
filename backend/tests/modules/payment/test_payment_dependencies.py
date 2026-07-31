"""Tests for the payment router's DI factories (TASK-12.1).

The last uncovered lines in the payment module — `TESTING_PLAN.md` §19 holds
this module to 100%. These factories are small but not trivial: the rate
limiter must be a process-wide singleton (a fresh instance per request would
accumulate no state and silently disable rate limiting entirely), and the
Stripe client must tolerate unset credentials at import/DI time so that a
missing `STRIPE_SECRET_KEY` fails at the payment endpoint only, rather than
preventing the whole app from booting (`payment/router.py`).
"""

from app.core.config import Settings
from app.modules.payment.router import (
    get_checkout_rate_limiter_dependency,
    get_stripe_client,
)
from app.modules.payment.stripe_client import StripeClient


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "database_url": "unused-in-these-tests",
        "session_secret": "test-secret",
        "stripe_secret_key": None,
        "stripe_webhook_secret": None,
        "llm_runtime_url": None,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


class TestGetStripeClient:
    def test_builds_a_client_from_the_configured_keys(self) -> None:
        client = get_stripe_client(
            _settings(stripe_secret_key="sk_test_x", stripe_webhook_secret="whsec_x")
        )

        assert isinstance(client, StripeClient)

    def test_tolerates_unset_credentials_instead_of_failing_at_startup(self) -> None:
        """Unset keys become `""`, not a crash.

        Every non-payment module keeps working in an environment where
        Stripe was never provisioned; only the payment endpoints fail, and
        they fail at call time with the actionable `400` covered in
        `test_payment_failure_paths.py`.
        """
        client = get_stripe_client(_settings())

        assert isinstance(client, StripeClient)


class TestGetCheckoutRateLimiterDependency:
    def test_returns_the_same_instance_across_calls(self) -> None:
        """Must be a singleton — a per-request limiter would never rate-limit.

        `ARCHITECTURE.md` §9 requires checkout-session creation to be rate
        limited for abuse control; that only works if the counter survives
        between requests.
        """
        settings = _settings()

        first = get_checkout_rate_limiter_dependency(settings)
        second = get_checkout_rate_limiter_dependency(settings)

        assert first is second
