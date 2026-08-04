"""Shared API response envelope conventions (API_SPEC.md §6).

Every endpoint returns exactly one of these two shapes. `data` is always an
object or `null` — never a bare array; list endpoints must wrap their array
under a named key in `data` themselves. `errors` is always an array, even
for a single error, so client-side handling never branches on cardinality.
"""

from typing import Any, TypedDict


class ApiErrorDetail(TypedDict, total=False):
    """A single machine-readable error entry (API_SPEC.md §6)."""

    field: str
    code: str
    # Optional human detail (e.g. per-guideline failure text when a photo
    # upload is rejected without persisting a row).
    message: str


def success_response(data: dict[str, Any] | None, message: str) -> dict[str, Any]:
    """Build the standard success envelope.

    Args:
        data: The response payload, or `None` for endpoints with no payload
            (e.g. an accepted webhook).
        message: Human-readable summary suitable for direct display.

    Returns:
        `{"success": true, "message": message, "data": data}`.
    """
    return {"success": True, "message": message, "data": data}


def error_response(message: str, errors: list[ApiErrorDetail]) -> dict[str, Any]:
    """Build the standard error envelope.

    Args:
        message: Human-readable summary suitable for direct display.
        errors: Machine-readable error details; always a list, even when
            there is exactly one error.

    Returns:
        `{"success": false, "message": message, "errors": errors}`.
    """
    return {"success": False, "message": message, "errors": errors}
