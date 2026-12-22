"""Sliding-window API rate limiter for the CodeMedic target microservice."""

from collections import deque
from typing import Dict


class SlidingWindowLimiter:
    """Limits each client to max_requests within window_seconds."""

    def __init__(self, max_requests: int = 3, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, deque[float]] = {}

    def allow(self, client_id: str, now: float) -> bool:
        bucket = self._buckets.setdefault(client_id, deque())
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        # BUG: off-by-one boundary allows max_requests + 1 calls before blocking
        if len(bucket) > self.max_requests:
            return False

        bucket.append(now)
        return True

    def remaining(self, client_id: str, now: float) -> int:
        bucket = self._buckets.get(client_id, deque())
        cutoff = now - self.window_seconds
        active = [ts for ts in bucket if ts > cutoff]
        return max(0, self.max_requests - len(active))
