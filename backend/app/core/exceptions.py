"""Shared exception types and global exception handler (TASK-3.6).

Domain code raises the `AppError` subclasses below instead of a raw
`HTTPException`; `register_exception_handlers` maps each one to its
documented HTTP status code and the standard error envelope from
`core/responses.py`, per the status-code table in `API_SPEC.md` §10.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.responses import ApiErrorDetail, error_response

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for domain exceptions mapped to the API_SPEC.md §10 envelope."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_message: str = "An unexpected error occurred."

    def __init__(
        self, message: str | None = None, errors: list[ApiErrorDetail] | None = None
    ) -> None:
        resolved_message = message or self.default_message
        super().__init__(resolved_message)
        self.message = resolved_message
        self.errors: list[ApiErrorDetail] = errors or []


class BadRequestError(AppError):
    """Malformed request body/payload (API_SPEC.md §10, `400`)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "The request could not be understood."


class UnauthorizedError(AppError):
    """Missing or invalid identity credential (API_SPEC.md §10, `401`)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_message = "Authentication is required."


class ForbiddenError(AppError):
    """Authenticated but not the resource owner (API_SPEC.md §10, `403`)."""

    status_code = status.HTTP_403_FORBIDDEN
    default_message = "You do not have access to this resource."


class NotFoundError(AppError):
    """Resource does not exist, or is hidden from a non-owner (API_SPEC.md §10, `404`)."""

    status_code = status.HTTP_404_NOT_FOUND
    default_message = "The requested resource was not found."


class ConflictError(AppError):
    """Action attempted against a resource in the wrong state (API_SPEC.md §10, `409`)."""

    status_code = status.HTTP_409_CONFLICT
    default_message = "The request conflicts with the resource's current state."


class PayloadTooLargeError(AppError):
    """Uploaded file exceeds the size limit (API_SPEC.md §10, `413`)."""

    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    default_message = "The uploaded file exceeds the maximum allowed size."


class UnsupportedMediaTypeError(AppError):
    """Uploaded file is not an accepted format (API_SPEC.md §10, `415`)."""

    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    default_message = "The uploaded file type is not supported."


class ValidationError(AppError):
    """Well-formed body fails field/business validation (API_SPEC.md §10, `422`)."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_message = "The request failed validation."


class RateLimitedError(AppError):
    """Rate limit exceeded (API_SPEC.md §10, `429`)."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_message = "Too many requests. Please try again later."


def register_exception_handlers(app: FastAPI) -> None:
    """Register the global exception handlers on `app`."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning("Request failed: %s (%s)", exc.message, type(exc).__name__)
        return JSONResponse(
            status_code=exc.status_code, content=error_response(exc.message, exc.errors)
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors: list[ApiErrorDetail] = [
            {"field": ".".join(str(part) for part in error["loc"]), "code": error["type"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_response("The request failed validation.", errors),
        )

    @app.exception_handler(Exception)
    async def handle_unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response("An unexpected error occurred.", []),
        )
