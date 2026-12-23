# Lesson 53 — PromptShield: Defending Against Prompt Injection, Indirect Injection & MCP Tool Poisoning Attacks

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 14)  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)  
**Port:** `8053`

## Overview
`PromptShield` implements the **Diplomatic Mailroom & Tamper-Evident Tool Vault** security architecture using **FastMCP** and **FastAPI**:
1. `inspect_and_quarantine_input` — X-rays direct prompts and indirect documents (PDFs, emails, tickets, Base64 smuggling) and seals safe text as `DATA_ONLY` (`INPUT-*` token).
2. `verify_mcp_tool_manifest` — Pins every MCP tool's description and JSON schema with **SHA-256** to stop MCP tool poisoning and rug-pulls (`MANIFEST-*` token).
3. `evaluate_egress_and_secret_dlp` — Enforces an enterprise outbound domain allowlist and blocks SSH/API key exfiltration (`DLP-*` token).
4. `authorize_and_execute_action` — Fail-closed execution gate with dual-key `SEC-APPROVE-*` HITL clearance for high-risk actions, idempotent replay protection, and tamper-evident `SHA-256` audit receipts.

## Quickstart
```bash
python3 naive_doc_agent.py
python3 run_promptshield_pipeline.py
python3 promptshield_workbench.py   # http://127.0.0.1:8053
pytest -v
```
