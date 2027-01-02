import logging
import secrets
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from punch_clock.shared.exceptions import (
    AppError,
    BusinessRuleError,
    ConflictError,
    ExternalServiceError,
    ForbiddenError,
    NotFoundError,
    ProblemParams,
    TooManyRequestsError,
    UnauthorizedError,
    UnprocessableError,
)

PROBLEM_MEDIA_TYPE = "application/problem+json"

logger = logging.getLogger(__name__)

TRACE_ID_BYTES = 4

STATUS_BY_ERROR: tuple[tuple[type[AppError], HTTPStatus], ...] = (
    (NotFoundError, HTTPStatus.NOT_FOUND),
    (ConflictError, HTTPStatus.CONFLICT),
    (UnauthorizedError, HTTPStatus.UNAUTHORIZED),
    (ForbiddenError, HTTPStatus.FORBIDDEN),
    (BusinessRuleError, HTTPStatus.BAD_REQUEST),
    (UnprocessableError, HTTPStatus.UNPROCESSABLE_ENTITY),
    (TooManyRequestsError, HTTPStatus.TOO_MANY_REQUESTS),
    (ExternalServiceError, HTTPStatus.SERVICE_UNAVAILABLE),
)


class ProblemError(BaseModel):
    field: str
    message: str


class ProblemDetails(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    errors: list[ProblemError] | None = None
    code: str | None = None
    params: ProblemParams | None = None
    trace_id: str | None = Field(default=None, serialization_alias="traceId")


def problem_response(
    status: int,
    detail: str | None,
    errors: list[ProblemError] | None = None,
    headers: dict[str, str] | None = None,
    code: str | None = None,
    params: ProblemParams | None = None,
    trace_id: str | None = None,
) -> JSONResponse:
    http_status = HTTPStatus(status)
    problem = ProblemDetails(
        title=http_status.phrase,
        status=http_status.value,
        detail=detail,
        errors=errors,
        code=code,
        params=params or None,
        trace_id=trace_id,
    )
    return JSONResponse(
        status_code=http_status.value,
        content=problem.model_dump(exclude_none=True, by_alias=True),
        media_type=PROBLEM_MEDIA_TYPE,
        headers=headers,
    )


def resolve_status(error: AppError) -> HTTPStatus:
    return next(
        (status for error_type, status in STATUS_BY_ERROR if isinstance(error, error_type)),
        HTTPStatus.BAD_REQUEST,
    )


def field_name(location: tuple[Any, ...]) -> str:
    parts = [str(part) for part in location[1:]]
    return ".".join(parts) if parts else "body"


def error_headers(error: AppError, status: HTTPStatus) -> dict[str, str] | None:
    if status == HTTPStatus.UNAUTHORIZED:
        return {"WWW-Authenticate": "Bearer"}
    if isinstance(error, TooManyRequestsError):
        return {"Retry-After": str(error.retry_after_seconds)}
    return None


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    status = resolve_status(exc)
    headers = error_headers(exc, status)
    errors = [ProblemError(field=exc.field, message=exc.message)] if exc.field else None
    return problem_response(
        status.value, exc.message, errors, headers=headers, code=exc.code, params=exc.params
    )


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        ProblemError(
            field=field_name(tuple(error["loc"])),
            message=str(error["msg"]).removeprefix("Value error, "),
        )
        for error in exc.errors()
    ]
    return problem_response(
        HTTPStatus.UNPROCESSABLE_ENTITY.value,
        "One or more validation errors occurred.",
        errors,
    )


async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    headers = {key: str(value) for key, value in (exc.headers or {}).items()}
    return problem_response(exc.status_code, str(exc.detail), headers=headers or None)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    trace_id = secrets.token_hex(TRACE_ID_BYTES)
    logger.exception(
        "Unhandled error while processing %s %s (traceId %s)",
        request.method,
        request.url.path,
        trace_id,
    )
    return problem_response(
        HTTPStatus.INTERNAL_SERVER_ERROR.value,
        "An unexpected error occurred.",
        trace_id=trace_id,
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(Exception, handle_unexpected_error)
