"""Rate-limit information reported in HTTP response headers."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class RateLimitStatus:
    """A complete rate-limit window reported by an HTTP response.

    All three fields are integers parsed from the response headers. The client exposes
    None when the latest response has missing or malformed rate-limit headers.
    """

    limit: int
    remaining: int
    reset: int
    """The integer X-RateLimit-Reset value, as reported by the server."""

    @staticmethod
    def from_headers(headers: dict[str, str]) -> Optional["RateLimitStatus"]:
        """Parse a complete snapshot, or return None if any required header is unusable.

        HTTP header names are case-insensitive, including when passed as a plain dict.
        Unusable rate-limit metadata must still allow the caller to read device data.
        """
        headers = {name.lower(): value for name, value in headers.items()}
        try:
            return RateLimitStatus(
                limit=int(headers["x-ratelimit-limit"]),
                remaining=int(headers["x-ratelimit-remaining"]),
                reset=int(headers["x-ratelimit-reset"]),
            )
        except (KeyError, ValueError):
            return None
