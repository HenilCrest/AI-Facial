"""Tests for OpenAPI/Swagger configuration and API versioning (TASK-3.11)."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_docs_ui_is_reachable() -> None:
    response = client.get("/docs")
    assert response.status_code == 200


def test_openapi_schema_is_reachable_and_versioned() -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "AI Facial Analysis Platform API"
    assert schema["info"]["version"] == "0.1.0"


def test_openapi_tags_are_declared_per_module() -> None:
    schema = client.get("/openapi.json").json()
    tag_names = {tag["name"] for tag in schema["tags"]}

    assert {"Health", "Questionnaire", "Upload", "Analysis", "Payment", "Report", "User"} <= (
        tag_names
    )


def test_api_is_namespaced_under_v1() -> None:
    from app.main import api_v1_router

    assert api_v1_router.prefix == "/api/v1"
