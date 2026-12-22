# Lesson 39: SIEM & Firewall Log Alert Investigation MCP Server + Incident Timeline Correlation Agent (`LogChronicle`)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Stage:** Stage 10 — Industry Track 2: Cybersecurity & SOC Agents (Lesson 3 of 4)  
**Instructor:** Emmanuel Corels — Emmanuel Corels Academy

## What You Build
`LogChronicle` is a deterministic 4-tool **FastMCP** server paired with a real MCP `stdio` incident timeline correlation agent and a live **FastAPI Incident Workbench** on port `8039`:

1. **Failure-First Demo (`naive_siem_triage.py`):** Demonstrates why single-alert `HIGH`/`CRITICAL` SIEM filtering wakes analysts for harmless blocked SYN scans (`ALT-9001`) and authorized Qualys scanners (`ALT-9002`) while silently dropping all 4 `LOW`/`MEDIUM` hops of incident `INC-2026-0839` (`84.6 MB` payroll exfiltration).
2. **4-Tool FastMCP Server (`mcp_siem_server.py`):**
   - `query_siem_alerts` — suppresses authorized scanners (`10.10.0.5`) and pulls chronologically ordered alerts across principal, source/dest IP, and VPN pool IP.
   - `correlate_firewall_flows` — inspects east-west SMB (`445/tcp`) and egress DNS (`53/udp`) + HTTPS (`443/tcp`) flows touching `10.20.9.50`.
   - `reconstruct_incident_timeline` — stitches SIEM alerts and firewall flows into a 4-stage MITRE ATT&CK kill chain (`97/100`, `CRITICAL_CONTAIN_NOW`, dwell time `4m 53s`).
   - `stage_containment_actions` — enforces a blast-radius policy gate: auto-executes single-host EDR isolation (`ACT-01`) and single VPN session token revocation (`ACT-02`), while holding `/24` egress subnet blocking (`ACT-03`, 185 services) and enterprise AD/KRBTGT credential rotation (`ACT-04`, 42 backup jobs & 12 AD trusts) behind `PENDING_HUMAN_APPROVAL`.
3. **Live FastAPI Workbench (`log_chronicle_workbench.py`, port `8039`):** Displays KPI cards, the 4-hop MITRE ATT&CK timeline, correlated firewall flows, interactive human approval controls, and live MCP tool audit trail.
4. **Automated Pytest Verification (`tests/test_log_chronicle.py`):** 8 deterministic tests covering the failure mode, all 4 MCP tools, end-to-end `stdio` client execution, and FastAPI approval endpoints.

## Quickstart
```bash
uv sync
uv run python naive_siem_triage.py
uv run python log_chronicle_agent.py --reset
uv run uvicorn log_chronicle_workbench:app --host 127.0.0.1 --port 8039
uv run pytest -v
```
