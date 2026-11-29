"""Rate-limit information reported in HTTP response headers."""

from dataclasses import dataclass
from typing import Mapping, Optional


@dataclass
class RateLimitStatus:
    """The rate-limit window reported by the latest HTTP response.

    These headers describe the server's current window, not a daily usage count.
    Missing or malformed header values are None.
    """

    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset: Optional[int] = None
    """The integer X-RateLimit-Reset value, as reported by the server."""


def _integer_header(headers: Mapping[str, str], name: str) -> Optional[int]:
    """Read an optional integer without making telemetry depend on valid headers."""
    try:
        return int(headers[name])
    except (KeyError, ValueError):
        return None


def _headers_to_rate_limit_status(headers: Mapping[str, str]) -> RateLimitStatus:
    """Convert the response's rate-limit headers into a snapshot."""
    return RateLimitStatus(
        limit=_integer_header(headers, "X-RateLimit-Limit"),
        remaining=_integer_header(headers, "X-RateLimit-Remaining"),
        reset=_integer_header(headers, "X-RateLimit-Reset"),
    )
