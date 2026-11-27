import base64
import binascii
from dataclasses import dataclass

import httpx
from django.conf import settings
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class RunnerError(Exception):
    def __init__(self, message: str, *, transient: bool = False):
        super().__init__(message)
        self.transient = transient


class RunnerResponse(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    status: str
    duration_ms: int = Field(ge=0, le=60_000)
    logs: str = Field(max_length=17_000)
    screenshot: str = Field(max_length=1_024_000)


@dataclass(frozen=True)
class Result:
    status: str
    duration_ms: int | None
    logs: str
    screenshot: bytes = b""


def run_check(check: str) -> Result:
    if not settings.EXECUTION_RUNNER_URL:
        raise RunnerError("The execution runner is disabled.")
    headers = {}
    if settings.EXECUTION_RUNNER_TOKEN:
        headers["Authorization"] = f"Bearer {settings.EXECUTION_RUNNER_TOKEN}"
    try:
        with (
            httpx.Client(timeout=53, trust_env=False) as client,
            client.stream(
                "POST", f"{settings.EXECUTION_RUNNER_URL.rstrip('/')}/run", json={"check": check}, headers=headers
            ) as response,
        ):
            if response.status_code == 503:
                raise RunnerError("The execution runner is busy. Try again.", transient=True)
            if response.status_code != 200:
                raise RunnerError("The execution runner could not complete the request.")
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > 1_160_000:
                    raise RunnerError("The runner returned too much data.")
                body.extend(chunk)
    except httpx.TransportError as exc:
        raise RunnerError("The execution runner is temporarily unavailable.", transient=True) from exc

    try:
        result = RunnerResponse.model_validate_json(bytes(body))
        png = base64.b64decode(result.screenshot, validate=True)
        if png and not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError
        if result.status not in {"passed", "failed", "skipped", "error"}:
            raise ValueError
    except (ValidationError, binascii.Error, ValueError) as exc:
        raise RunnerError("The execution runner returned an invalid result.") from exc
    return Result(result.status, result.duration_ms, result.logs.replace("\x00", ""), png)
