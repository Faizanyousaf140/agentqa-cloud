import logging
import re
import uuid
from time import monotonic

logger = logging.getLogger("agentqa.http")
REQUEST_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}\Z")


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        start = monotonic()
        response = self.get_response(request)
        response["X-Request-ID"] = request_id
        if request.path.startswith("/api/"):
            logger.info(
                "API request completed",
                extra={
                    "request_id": request_id,
                    "route": request.resolver_match.route if request.resolver_match else "unmatched",
                    "method": request.method,
                    "status_code": response.status_code,
                    "duration_ms": round((monotonic() - start) * 1000),
                },
            )
        return response
