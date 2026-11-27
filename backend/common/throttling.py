"""Rate limiters that keep working when their shared cache (Redis) is unreachable.

Without this, a Redis outage would turn EVERY request into a 500, because DRF throttles read the
cache on each call. These classes log the problem at ERROR level and let the request through.

Trade-off, stated plainly: while the cache is down, rate limits (including login brute-force
protection) are not enforced. Monitor for the "Rate limiter unavailable" log line.
"""

import logging

from django.conf import settings
from rest_framework import throttling
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)


class FailOpenMixin:
    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except Exception as exc:  # any cache backend failure
            logger.error("Rate limiter unavailable, allowing the request: %s", type(exc).__name__)
            return True


class AnonRateThrottle(FailOpenMixin, throttling.AnonRateThrottle):
    pass


class UserRateThrottle(FailOpenMixin, throttling.UserRateThrottle):
    pass


class ThrottleUnavailable(APIException):
    status_code = 503
    default_code = "rate_limiter_unavailable"
    default_detail = "This operation is temporarily unavailable. Try again shortly."


class ScopedRateThrottle(throttling.ScopedRateThrottle):
    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except Exception as exc:
            logger.error("Scoped rate limiter unavailable: %s", type(exc).__name__)
            if settings.STRICT_SCOPED_THROTTLING:
                raise ThrottleUnavailable() from None
            return True
