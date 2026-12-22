"""Restore target_repo files to their initial buggy state for clean repeatable demos."""

from pathlib import Path

TARGET = Path(__file__).resolve().parent / "target_repo"

RATE_LIMITER_BUGGY = "\"\"\"Sliding-window API rate limiter for the CodeMedic target microservice.\"\"\"\n\nfrom collections import deque\nfrom typing import Dict\n\n\nclass SlidingWindowLimiter:\n    \"\"\"Limits each client to max_requests within window_seconds.\"\"\"\n\n    def __init__(self, max_requests: int = 3, window_seconds: float = 60.0) -> None:\n        self.max_requests = max_requests\n        self.window_seconds = window_seconds\n        self._buckets: Dict[str, deque[float]] = {}\n\n    def allow(self, client_id: str, now: float) -> bool:\n        bucket = self._buckets.setdefault(client_id, deque())\n        cutoff = now - self.window_seconds\n        while bucket and bucket[0] <= cutoff:\n            bucket.popleft()\n\n        # BUG: off-by-one boundary allows max_requests + 1 calls before blocking\n        if len(bucket) > self.max_requests:\n            return False\n\n        bucket.append(now)\n        return True\n\n    def remaining(self, client_id: str, now: float) -> int:\n        bucket = self._buckets.get(client_id, deque())\n        cutoff = now - self.window_seconds\n        active = [ts for ts in bucket if ts > cutoff]\n        return max(0, self.max_requests - len(active))\n"

BILLING_BUGGY = "\"\"\"Tiered invoice calculator for the CodeMedic target microservice.\"\"\"\n\nfrom dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass InvoiceSummary:\n    subtotal: float\n    discount: float\n    tax: float\n    total: float\n\n\ndef calculate_invoice(\n    subtotal: float,\n    tier: str = \"standard\",\n    tax_rate: float = 0.08,\n) -> InvoiceSummary:\n    \"\"\"Calculate discount, tax, and rounded total for a customer invoice.\"\"\"\n    if subtotal <= 0.0:\n        return InvoiceSummary(subtotal=0.0, discount=0.0, tax=0.0, total=0.0)\n\n    discount_rate = 0.0\n    # BUG: pro tier boundary uses > 500 instead of >= 500, and tax uses pre-discount subtotal\n    if tier == \"pro\" and subtotal > 500.0:\n        discount_rate = 0.10\n    elif tier == \"enterprise\" and subtotal >= 1000.0:\n        discount_rate = 0.20\n\n    discount = round(subtotal * discount_rate, 2)\n    discounted_subtotal = round(subtotal - discount, 2)\n    tax = round(subtotal * tax_rate, 2)\n    total = round(discounted_subtotal + tax, 2)\n\n    return InvoiceSummary(\n        subtotal=round(subtotal, 2),\n        discount=discount,\n        tax=tax,\n        total=total,\n    )\n"


def reset_target_repo() -> dict:
    TARGET.mkdir(parents=True, exist_ok=True)
    (TARGET / "rate_limiter.py").write_text(RATE_LIMITER_BUGGY, encoding="utf-8")
    (TARGET / "billing.py").write_text(BILLING_BUGGY, encoding="utf-8")
    return {
        "status": "reset",
        "files": ["rate_limiter.py", "billing.py"],
        "target_dir": str(TARGET),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(reset_target_repo(), indent=2))
