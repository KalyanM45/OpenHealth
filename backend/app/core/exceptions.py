"""Domain exception hierarchy and FastAPI handlers that turn them into a consistent JSON error envelope."""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger, request_id_var

logger = get_logger("errors")


class OpenHealthError(Exception):
    """Base class for every error the API reports deliberately."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "internal_error"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class DiseaseNotFoundError(OpenHealthError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "disease_not_found"


class JobNotFoundError(OpenHealthError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "job_not_found"


class SampleNotFoundError(OpenHealthError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "sample_not_found"


class InvalidInputError(OpenHealthError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "invalid_input"


class PayloadTooLargeError(OpenHealthError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    code = "payload_too_large"


class QueueFullError(OpenHealthError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "queue_full"


class ModelUnavailableError(OpenHealthError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "model_unavailable"


class InferenceError(OpenHealthError):
    code = "inference_failed"


class InsightGenerationError(OpenHealthError):
    status_code = status.HTTP_502_BAD_GATEWAY
    code = "insight_generation_failed"


def _envelope(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id_var.get(),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(OpenHealthError)
    async def _openhealth_error(_: Request, exc: OpenHealthError) -> JSONResponse:
        log = logger.error if exc.status_code >= 500 else logger.warning
        log("%s: %s", exc.code, exc.message, extra={"details": exc.details})
        return JSONResponse(status_code=exc.status_code, content=_envelope(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"field": ".".join(map(str, e["loc"][1:])), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_envelope("validation_error", "Request validation failed", {"errors": errors}),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_envelope("internal_error", "An unexpected error occurred"),
        )
