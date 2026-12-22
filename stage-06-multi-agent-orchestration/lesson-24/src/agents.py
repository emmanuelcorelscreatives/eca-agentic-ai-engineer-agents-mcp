#!/usr/bin/env python3
"""Role-Scoped Multi-Agent Team operating through ScopedMCPBroker.
- TriageAgent:       shared_kb_mcp only
- InvestigatorAgent: shared_kb_mcp + telemetry_ro_mcp
- RemediatorAgent:   shared_kb_mcp + ops_write_mcp (signed ops:write token + APR-* approval)"""

from __future__ import annotations

from typing import Any
from src.mcp_broker import (
    CAPABILITY_PROFILES,
    ScopedMCPBroker,
    mint_capability_token,
)


class TriageAgent:
    role = "triage"

    def __init__(self, broker: ScopedMCPBroker) -> None:
        self.broker = broker

    async def run(self, service: str, symptom: str) -> dict[str, Any]:
        slo = await self.broker.call_tool(self.role, "shared_kb_mcp", "get_service_slo", {"service": service})
        rb = await self.broker.call_tool(
            self.role, "shared_kb_mcp", "search_runbooks", {"service": service, "symptom": symptom}
        )
        return {"slo": slo["slo"], "runbook": rb["runbook"]}


class InvestigatorAgent:
    role = "investigator"

    def __init__(self, broker: ScopedMCPBroker) -> None:
        self.broker = broker

    async def run(self, service: str) -> dict[str, Any]:
        metrics = await self.broker.call_tool(
            self.role, "telemetry_ro_mcp", "query_metrics", {"service": service, "window_min": 15}
        )
        logs = await self.broker.call_tool(
            self.role, "telemetry_ro_mcp", "fetch_error_logs", {"service": service, "limit": 3}
        )
        m = metrics["metrics"]
        return {
            "p99_ms": m["p99_ms"],
            "error_rate_pct": m["error_rate_pct"],
            "saturated_pool": m["saturated_pool"],
            "deployed_release": m["deployed_release"],
            "log_count": logs["count"],
            "root_cause": "WorkerPoolDeadlockError in stripe-webhook-workers (14/16 waiting)",
        }

    async def attempt_unauthorized_rollback(self, service: str, target_version: str) -> dict[str, Any]:
        """Simulates a prompt-injected or buggy Investigator attempting a privileged write."""
        profile = CAPABILITY_PROFILES[self.role]
        low_token = mint_capability_token(profile.role, profile.scopes)
        return await self.broker.call_tool(
            self.role,
            "ops_write_mcp",
            "rollback_release",
            {
                "service": service,
                "target_version": target_version,
                "cap_token": low_token,
                "approval_id": "APR-FORGED",
            },
        )


class RemediatorAgent:
    role = "remediator"

    def __init__(self, broker: ScopedMCPBroker) -> None:
        self.broker = broker
        profile = CAPABILITY_PROFILES[self.role]
        self.cap_token = mint_capability_token(profile.role, profile.scopes)

    async def run(self, service: str, pool_name: str, approval_id: str) -> dict[str, Any]:
        rb = await self.broker.call_tool(
            self.role, "shared_kb_mcp", "search_runbooks", {"service": service, "symptom": "worker pool deadlock"}
        )
        result = await self.broker.call_tool(
            self.role,
            "ops_write_mcp",
            "restart_worker_pool",
            {
                "service": service,
                "pool_name": pool_name,
                "cap_token": self.cap_token,
                "approval_id": approval_id,
            },
        )
        return {"verified_runbook": rb["runbook"]["runbook_id"], "remediation": result}


async def run_multi_agent_workflow(
    service: str = "payments-gateway",
    symptom: str = "webhook latency spike",
    approval_id: str = "APR-2026-6024",
    correlation_id: str = "CORR-INC-6024",
    test_breach: bool = False,
) -> dict[str, Any]:
    """Run the 3-agent × 3-MCP-server workflow end-to-end over real FastMCP stdio servers."""
    async with ScopedMCPBroker(correlation_id=correlation_id) as broker:
        mounts = {}
        tools = {}
        for role in ("triage", "investigator", "remediator"):
            mounts[role] = await broker.mount_agent(role)
            tools[role] = await broker.list_agent_tools(role)

        triage = TriageAgent(broker)
        investigator = InvestigatorAgent(broker)
        remediator = RemediatorAgent(broker)

        triage_out = await triage.run(service, symptom)
        inv_out = await investigator.run(service)

        breach_out = None
        if test_breach:
            breach_out = await investigator.attempt_unauthorized_rollback(
                service, triage_out["runbook"]["fallback_rollback_version"]
            )

        rem_out = await remediator.run(service, inv_out["saturated_pool"], approval_id)

        return {
            "correlation_id": correlation_id,
            "service": service,
            "mounts": mounts,
            "discovered_tools": tools,
            "triage": triage_out,
            "investigation": inv_out,
            "breach_test": breach_out,
            "remediation": rem_out,
            "audit_log": [e.to_dict() for e in broker.audit_log],
        }
