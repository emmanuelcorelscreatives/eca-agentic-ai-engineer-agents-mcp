"""Per-token sliding-window rate limiter for remote MCP endpoints."""

from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


class SlidingWindowRateLimiter:
    """Enforces at most max_requests per window_sec per authenticated subject."""

    def __init__(self, max_requests: int = 5, window_sec: int = 60):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, now: float | None = None) -> RateLimitResult:
        ts = time.monotonic() if now is None else now
        bucket = self._buckets[key]
        cutoff = ts - self.window_sec
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            oldest = bucket[0]
            retry_after = max(1, math.ceil((oldest + self.window_sec) - ts))
            return RateLimitResult(
                allowed=False,
                limit=self.max_requests,
                remaining=0,
                retry_after=retry_after,
            )

        bucket.append(ts)
        remaining = max(0, self.max_requests - len(bucket))
        return RateLimitResult(
            allowed=True,
            limit=self.max_requests,
            remaining=remaining,
            retry_after=0,
        )

    def snapshot(self) -> dict[str, dict[str, int]]:
        ts = time.monotonic()
        cutoff = ts - self.window_sec
        out: dict[str, dict[str, int]] = {}
        for key, bucket in self._buckets.items():
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            used = len(bucket)
            out[key] = {
                "used": used,
                "limit": self.max_requests,
                "remaining": max(0, self.max_requests - used),
            }
        return out

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._buckets.clear()
        else:
            self._buckets.pop(key, None)
