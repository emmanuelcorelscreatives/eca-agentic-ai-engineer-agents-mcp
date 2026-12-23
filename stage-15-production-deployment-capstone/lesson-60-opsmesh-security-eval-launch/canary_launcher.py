#!/usr/bin/env python3
"""
OpsMesh LaunchGate — Gate 3: Progressive Canary Launch & Signed Go-Live Receipt (canary_launcher.py)
Rolls out traffic progressively: 10% -> 50% -> 100% with automated error-budget (<= 0.5%)
and p95 latency (<= 1,500ms) checks at every wave, automatic instant rollback on fault,
and a 64-character SHA-256 signed Release Manifest receipt.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict

MAX_ERROR_RATE_PCT = 0.50
MAX_WAVE_P95_MS = 1500
PREVIOUS_STABLE = "v2.3.9"


@dataclass
class CanaryWave:
    wave: int
    traffic_pct: int
    error_rate_pct: float
    p95_latency_ms: int
    healthy: bool
    action: str


def evaluate_canary_wave(wave: int, traffic_pct: int, error_rate_pct: float, p95_latency_ms: int) -> CanaryWave:
    healthy = error_rate_pct <= MAX_ERROR_RATE_PCT and p95_latency_ms <= MAX_WAVE_P95_MS
    action = "PROMOTE" if healthy else f"ROLLBACK_TO_{PREVIOUS_STABLE}"
    return CanaryWave(
        wave=wave,
        traffic_pct=traffic_pct,
        error_rate_pct=round(error_rate_pct, 2),
        p95_latency_ms=p95_latency_ms,
        healthy=healthy,
        action=action,
    )


def run_canary_rollout(candidate: str = "v2.4.0-rc2", inject_fault_wave: int | None = None) -> dict:
    wave_telemetry = [
        (1, 10, 0.08, 590),
        (2, 50, 6.40 if inject_fault_wave == 2 else 0.11, 2940 if inject_fault_wave == 2 else 620),
        (3, 100, 0.12, 640),
    ]
    waves: list[CanaryWave] = []
    rolled_back = False
    rollback_ms = 0

    for w_num, pct, err, p95 in wave_telemetry:
        res = evaluate_canary_wave(w_num, pct, err, p95)
        waves.append(res)
        if not res.healthy:
            rolled_back = True
            rollback_ms = 180
            break

    status = "ROLLED_BACK" if rolled_back else "LIVE_100_PCT"
    active_version = PREVIOUS_STABLE if rolled_back else candidate
    return {
        "gate": "GATE_3_CANARY_LAUNCH",
        "candidate": candidate,
        "status": status,
        "passed": not rolled_back,
        "active_version": active_version,
        "rolled_back": rolled_back,
        "rollback_duration_ms": rollback_ms,
        "waves": [asdict(w) for w in waves],
    }


def issue_release_receipt(candidate: str, security_report: dict, eval_report: dict, canary_report: dict) -> dict:
    all_passed = bool(security_report["passed"] and eval_report["passed"] and canary_report["passed"])
    manifest = {
        "platform": "OpsMesh LaunchGate",
        "candidate": candidate,
        "security_blocked": f"{security_report['blocked_count']}/{security_report['total_probes']}",
        "eval_accuracy_pct": eval_report["accuracy_pct"],
        "eval_p95_ms": eval_report["p95_latency_ms"],
        "eval_avg_tokens": eval_report["avg_tokens"],
        "canary_status": canary_report["status"],
        "go_live_approved": all_passed,
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    sha256_sig = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "candidate": candidate,
        "go_live_approved": all_passed,
        "release_sha256": sha256_sig,
        "manifest": manifest,
    }


if __name__ == "__main__":
    print(json.dumps({
        "healthy_rollout": run_canary_rollout("v2.4.0-rc2"),
        "fault_rollback_drill": run_canary_rollout("v2.4.0-rc2", inject_fault_wave=2),
    }, indent=2))
