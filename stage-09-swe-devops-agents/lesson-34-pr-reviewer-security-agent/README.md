# Lesson 34: Automated Pull-Request Code Reviewer & Security Static-Analysis Agent with MCP (SentinelPR)

**Stage 9 — Software Engineering, Coding & DevOps/SRE Agents**  
**Emmanuel Corels Academy** · *Agentic AI Engineer: The Complete AI Agents & MCP Course*

## What You Build
**SentinelPR** is a 100% local, deterministic Pull-Request Code Reviewer & Security Static-Analysis Agent powered by a real **4-Tool MCP Server** (`mcp_pr_security_server.py` over stdio) and a live **FastAPI Security Triage Dashboard** (`review_dashboard.py` on port `8034`).

### MCP Tools Exposed (`mcp_pr_security_server.py`)
1. `parse_pr_diff` — Parses unified pull-request diffs into changed files, hunk line numbers, and added lines.
2. `run_security_scan` — Runs deterministic Python AST + regex static analysis detecting:
   - **CRITICAL (`CWE-798`)**: Hardcoded API secret key (`payments_api.py:6`)
   - **HIGH (`CWE-89`)**: SQL injection via f-string query (`payments_api.py:11`)
   - **HIGH (`CWE-78`)**: Unsafe `subprocess.run(..., shell=True)` (`auth_utils.py:8`)
   - **MEDIUM (`CWE-400`)**: Missing `timeout=` on outbound `requests.post(...)` (`payments_api.py:18`)
3. `evaluate_merge_gate` — Applies policy-as-code (`block_on: ["CRITICAL", "HIGH"]`), returning `REQUEST_CHANGES` (`BLOCKED`, score `15/100`) on the vulnerable PR and `APPROVE` (`PASSED`, score `100/100`) on the remediated PR.
4. `generate_review_report` — Writes SARIF 2.1.0-style `reports/review_report.json` and Markdown `reports/pr_review_summary.md`.

## Quick Start
```bash
uv sync
uv run python pr_reviewer_agent.py
uv run pytest -v
uv run uvicorn review_dashboard:app --host 127.0.0.1 --port 8034
```
Open `http://127.0.0.1:8034` in your browser to inspect live diffs, CWE triage cards, merge-gate transitions, and SARIF audit logs.
