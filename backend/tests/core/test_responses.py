"""Unit tests for the standard response envelope (TASK-3.5)."""

from app.core.responses import error_response, success_response


def test_success_response_shape_matches_api_spec() -> None:
    envelope = success_response({"id": "abc"}, "Analysis created successfully.")

    assert envelope == {
        "success": True,
        "message": "Analysis created successfully.",
        "data": {"id": "abc"},
    }


def test_success_response_allows_null_data_for_no_payload_endpoints() -> None:
    envelope = success_response(None, "Webhook accepted.")

    assert envelope["data"] is None


def test_error_response_shape_matches_api_spec() -> None:
    envelope = error_response(
        "The uploaded file exceeds the maximum allowed size.",
        [{"field": "file", "code": "FILE_TOO_LARGE"}],
    )

    assert envelope == {
        "success": False,
        "message": "The uploaded file exceeds the maximum allowed size.",
        "errors": [{"field": "file", "code": "FILE_TOO_LARGE"}],
    }


def test_error_response_errors_is_always_a_list_even_for_generic_failure() -> None:
    envelope = error_response("An unexpected error occurred.", [])

    assert isinstance(envelope["errors"], list)
    assert envelope["errors"] == []
