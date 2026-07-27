"""Integration tests for the health check endpoint (TASK-3.10)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.dependencies import get_db
from app.main import app


@pytest.fixture()
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_check_returns_200_when_database_is_reachable(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] == "reachable"


def test_health_check_returns_500_when_database_is_unreachable(client: TestClient) -> None:
    class _FailingSession:
        """Stands in for a session whose query fails (DB unreachable)."""

        def execute(self, *args: object, **kwargs: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    def _broken_db() -> Iterator[_FailingSession]:
        yield _FailingSession()

    app.dependency_overrides[get_db] = _broken_db

    response = client.get("/health")

    assert response.status_code == 500
    body = response.json()
    assert body["status"] == "unhealthy"
    assert body["database"] == "unreachable"
