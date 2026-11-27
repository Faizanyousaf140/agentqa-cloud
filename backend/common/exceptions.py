"""One consistent error shape for every API failure:

{"error": {"code": "<machine_code>", "message": "<human text>", "details": <field errors or null>}}
"""

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler

_DEFAULT_CODES = {
    400: "invalid",
    401: "not_authenticated",
    403: "permission_denied",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    415: "unsupported_media_type",
    429: "throttled",
}


class Conflict(APIException):
    """The request is valid but clashes with the current state of the resource."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "This action is not allowed in the current state."
    default_code = "invalid_state"


def _flatten(value) -> str:
    """Join nested lists/dicts of error strings into one readable sentence."""
    if isinstance(value, (list, tuple)):
        return " ".join(part for part in (_flatten(v) for v in value) if part)
    if isinstance(value, dict):
        return " ".join(part for part in (_flatten(v) for v in value.values()) if part)
    return str(value)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None  # unexpected errors become a plain 500 and are logged by Django

    data = response.data
    code = getattr(exc, "default_code", None) or _DEFAULT_CODES.get(response.status_code, "error")
    details = None

    if isinstance(exc, ValidationError):
        details = data
        # Errors not tied to a single field (e.g. "Unsupported file type") carry their reason
        # in `message`. Field errors stay in `details`, keyed by field name.
        only_general = isinstance(data, list) or (isinstance(data, dict) and set(data) == {"non_field_errors"})
        message = _flatten(data) if only_general else "Invalid input."
    elif isinstance(data, dict) and "detail" in data:
        message = str(data["detail"])
        code = str(data.get("code", code))
    else:
        message = str(data)

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
