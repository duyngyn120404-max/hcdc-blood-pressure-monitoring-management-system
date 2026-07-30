"""Per-request timing and logging middleware."""
import json
import logging
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from utils.context import request_id_var

logger = logging.getLogger(__name__)

_LOG_BODY_PATHS = {
    "/api/v1/conversations",
    "/api/v1/ingest",
    "/api/v1/stage1",
    "/api/v1/stage2",
    "/api/v1/generate_healthcare_report",
}
_MAX_BODY_LOG = 4096  # chars


def _should_log_body(path: str) -> bool:
    if path.endswith("/messages"):
        return True
    for prefix in _LOG_BODY_PATHS:
        if path.startswith(prefix):
            return True
    return False


def _truncate(value: object, limit: int = _MAX_BODY_LOG) -> str:
    s = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    return s if len(s) <= limit else s[:limit] + "…[truncated]"


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = request_id
        token = request_id_var.set(request_id)

        try:
            if _should_log_body(request.url.path):
                body_bytes = await request.body()
                try:
                    body = json.loads(body_bytes) if body_bytes else None
                except Exception:
                    body = body_bytes.decode(errors="replace")
                logger.info(
                    "request_id=%s INPUT method=%s path=%s body=%s",
                    request_id,
                    request.method,
                    request.url.path,
                    _truncate(body) if body is not None else "{}",
                )

            start = time.perf_counter()
            response = await call_next(request)
            latency_ms = (time.perf_counter() - start) * 1000

            response.headers["x-request-id"] = request_id

            msg = "request_id=%s method=%s path=%s status=%s latency_ms=%.2f"
            args = (request_id, request.method, request.url.path, response.status_code, latency_ms)

            if response.status_code >= 500:
                logger.error(msg, *args)
            elif response.status_code >= 400:
                logger.warning(msg, *args)
            else:
                logger.info(msg, *args)

            return response
        finally:
            request_id_var.reset(token)
