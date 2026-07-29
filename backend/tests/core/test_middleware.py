"""Integration tests for CORS, request logging, and correlation IDs (TASK-3.9)."""

from fastapi.testclient import TestClient

from app.core.middleware import CORRELATION_ID_HEADER
from app.main import app

client = TestClient(app)


def test_cors_preflight_allows_configured_frontend_origin() -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3001",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3001"


def test_cors_rejects_an_unconfigured_origin() -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers


def test_response_carries_a_correlation_id_header() -> None:
    response = client.get("/health")

    assert CORRELATION_ID_HEADER in response.headers
    assert len(response.headers[CORRELATION_ID_HEADER]) > 0


def test_client_supplied_correlation_id_is_propagated() -> None:
    response = client.get("/health", headers={CORRELATION_ID_HEADER: "my-trace-id"})

    assert response.headers[CORRELATION_ID_HEADER] == "my-trace-id"


def test_two_requests_without_a_supplied_id_get_different_correlation_ids() -> None:
    first = client.get("/health")
    second = client.get("/health")

    assert first.headers[CORRELATION_ID_HEADER] != second.headers[CORRELATION_ID_HEADER]
