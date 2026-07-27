"""Unit tests for the global exception handler (TASK-3.6)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitedError,
    ValidationError,
    register_exception_handlers,
)


@pytest.fixture()
def app() -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    @application.get("/not-found")
    def _not_found() -> None:
        raise NotFoundError("The requested resource was not found.")

    @application.get("/forbidden")
    def _forbidden() -> None:
        raise ForbiddenError()

    @application.get("/conflict")
    def _conflict() -> None:
        raise ConflictError("Duplicate succeeded payment.")

    @application.get("/validation-error")
    def _validation_error() -> None:
        raise ValidationError("Bad field.", errors=[{"field": "email", "code": "INVALID_FORMAT"}])

    @application.get("/rate-limited")
    def _rate_limited() -> None:
        raise RateLimitedError()

    @application.post("/echo")
    def _echo(payload: dict[str, str]) -> dict[str, str]:
        return payload

    @application.get("/boom")
    def _boom() -> None:
        raise RuntimeError("something exploded internally, with a stack trace")

    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def test_not_found_error_maps_to_404_with_standard_envelope(client: TestClient) -> None:
    response = client.get("/not-found")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["message"] == "The requested resource was not found."
    assert body["errors"] == []


def test_forbidden_error_maps_to_403(client: TestClient) -> None:
    response = client.get("/forbidden")
    assert response.status_code == 403
    assert response.json()["success"] is False


def test_conflict_error_maps_to_409(client: TestClient) -> None:
    response = client.get("/conflict")
    assert response.status_code == 409
    assert response.json()["message"] == "Duplicate succeeded payment."


def test_validation_error_maps_to_422_and_carries_error_details(client: TestClient) -> None:
    response = client.get("/validation-error")
    assert response.status_code == 422
    assert response.json()["errors"] == [{"field": "email", "code": "INVALID_FORMAT"}]


def test_rate_limited_error_maps_to_429(client: TestClient) -> None:
    response = client.get("/rate-limited")
    assert response.status_code == 429


def test_fastapi_request_validation_error_maps_to_422(client: TestClient) -> None:
    response = client.post("/echo", content="not valid json")

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert isinstance(body["errors"], list)
    assert len(body["errors"]) >= 1


def test_unhandled_exception_maps_to_generic_500_without_leaking_detail(
    client: TestClient,
) -> None:
    response = client.get("/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["success"] is False
    assert "stack trace" not in body["message"]
    assert "RuntimeError" not in body["message"]
