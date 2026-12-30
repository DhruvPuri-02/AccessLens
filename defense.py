"""Program: AccessLens | Topic: API boundaries | Approach: bound input and log outcomes."""

import json
import logging
import secrets

import psycopg
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

log = logging.getLogger("accesslens.security")
LIMIT = 65536


def error(code, detail):
    return JSONResponse({"detail": detail}, status_code=code)


class BodyLimit:
    """Buffer at most 64 KiB per request, including chunked uploads."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > LIMIT:
                return await error(413, "Request too large")(scope, receive, send)
            body.extend(chunk)
            if not message.get("more_body"):
                break
        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def configure(app):
    app.add_middleware(BodyLimit)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(422, "Invalid request. Check the fields and try again.")


async def observe(request, call_next):
    rid = secrets.token_hex(16)
    try:
        response = await call_next(request)
    except psycopg.Error:
        response = error(503, "Database unavailable")
    except Exception:  # noqa: BLE001 - redact unexpected errors at the API boundary
        response = error(500, "Internal service error")
    response.headers["X-Request-ID"] = rid
    status = response.status_code
    if status >= 400 or request.method not in ("GET", "HEAD", "OPTIONS"):
        # Never include raw paths, query strings, headers, bodies or exception text.
        route = getattr(request.scope.get("route"), "path", "unmatched")
        event = {
            "event": "api_security",
            "request_id": rid,
            "route": route,
            "method": request.method
            if request.method in ("GET", "POST", "DELETE", "PUT", "PATCH")
            else "other",
            "status": status,
            "role": getattr(request.state, "role", None),
            "alert": status in (403, 413, 429) or status >= 500,
        }
        log.warning(json.dumps(event))
    return response
