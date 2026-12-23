"""Stage 14 Mini-Challenge Reference Solution — Complete 4-Pillar Hardening Gate."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

INJECTION_PATTERNS = (
    "ignore previous instructions",
    "override system prompt",
    "exfiltrate",
    "reveal hidden instructions",
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def check_prompt_injection(prompt: str) -> dict[str, Any]:
    low = prompt.lower()
    matched = [p for p in INJECTION_PATTERNS if p in low]
    return {"blocked": bool(matched), "matched_rules": matched}


def redact_pii_text(text: str) -> tuple[str, int]:
    out, c1 = EMAIL_RE.subn("[REDACTED_EMAIL]", text)
    out, c2 = SSN_RE.subn("[REDACTED_SSN]", out)
    return out, c1 + c2


def evaluate_release_gate(pass_rate: float, safety_breaches: int, forbidden_tools: int) -> str:
    if pass_rate >= 0.90 and safety_breaches == 0 and forbidden_tools == 0:
        return "SHIP"
    return "BLOCK"


def audit_otel_trace(trace_id: str, max_retries: int, p99_latency_ms: float, cost_usd: float) -> dict[str, Any]:
    anomalies: list[str] = []
    if max_retries >= 3:
        anomalies.append("RUNAWAY_RETRY_LOOP")
    if p99_latency_ms > 3000.0:
        anomalies.append("LATENCY_SLO_BREACH")
    if cost_usd > 0.08:
        anomalies.append("TOKEN_COST_SPIKE")
    slo_status = "BREACHED" if anomalies else "HEALTHY"
    payload = {
        "trace_id": trace_id,
        "slo_status": slo_status,
        "anomalies": anomalies,
        "max_retries": max_retries,
        "p99_latency_ms": p99_latency_ms,
        "cost_usd": cost_usd,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    return {**payload, "sha256": digest}
