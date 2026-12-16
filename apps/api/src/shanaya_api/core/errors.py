import logging
from contextvars import ContextVar
from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from shanaya_api.schemas.foundation import ErrorDetail, ErrorInfo, ErrorResponse

request_id_context: ContextVar[str] = ContextVar("request_id", default="")
logger = logging.getLogger("shanaya_api.errors")


class ApiError(Exception):
    """Only explicitly public messages may cross the API boundary."""
    def __init__(self, status: int, code: str, message: str, headers=None):
        self.status, self.code, self.message, self.headers = status, code, message, headers


async def api_error_handler(request: Request, exception: ApiError):
    return error_response(exception.status, exception.code, exception.message, headers=exception.headers)


def error_response(status: int, code: str, message: str,
                   details: list[ErrorDetail] | None = None,
                   headers: dict[str, str] | None = None) -> JSONResponse:
    body = ErrorResponse(error=ErrorInfo(code=code, message=message,
                         details=details or [], request_id=request_id_context.get()))
    return JSONResponse(body.model_dump(mode="json"), status_code=status, headers=headers)


async def http_error_handler(request: Request, exception: HTTPException) -> JSONResponse:
    # Only controlled public text, never arbitrary exception.detail values.
    try:
        message = HTTPStatus(exception.status_code).phrase
    except ValueError:
        message = "Request failed"
    return error_response(exception.status_code, "http_error", message, headers=exception.headers)


async def validation_error_handler(request: Request, exception: RequestValidationError) -> JSONResponse:
    details = [ErrorDetail(code=item["type"], location=list(item["loc"])) for item in exception.errors()]
    return error_response(422, "validation_error", "The request is invalid.", details)


class SafeErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def capture(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, capture)
        except Exception as exception:
            logger.error("request.failed", extra={"request_id": request_id_context.get(),
                         "exception_type": type(exception).__name__})
            if started:
                raise
            await error_response(500, "internal_error", "An internal error occurred.")(scope, receive, send)
