# Agentic AI Engineer: The Complete AI Agents & MCP Course

**By Emmanuel Corels — Emmanuel Corels Academy** · [www.emmanuelcorels.com](https://www.emmanuelcorels.com)

Official lab resources repository for the rebuilt **15-Stage, 60-Lesson** course. Each lesson folder contains the exact code, lab files, and commands demonstrated in that lesson.

> **Full course on Udemy:** [Agentic AI Engineer: The Complete AI Agents & MCP Course](https://www.udemy.com/course/agentic-ai-engineer-the-complete-ai-agents-mcp-course/?referralCode=8BB9A34E123EB4F6AE42)

---

## Quick-Start Setup

The labs run on Linux, macOS, or Windows (WSL2 recommended).

### 1. Install `uv` and Python 3.12
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv --version
uv python install 3.12
```

### 2. Install Node.js LTS (for TypeScript MCP labs)
```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
source "$HOME/.nvm/nvm.sh"
nvm install --lts
node -v && npm -v
npm install -g typescript tsx
```

### 3. Install Ollama (local models, from Lesson 3)
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
ollama pull qwen2.5:0.5b
```

### 4. Get the resources and run a lesson
```bash
git clone https://github.com/emmanuelcorelscreatives/eca-agentic-ai-engineer-agents-mcp.git
cd eca-agentic-ai-engineer-agents-mcp/stage-01-foundations/lesson-01
python3 deterministic_workflow.py "ORD-1042"
```

For lessons that use `uv` projects:
```bash
cd stage-02-agents-from-scratch/lesson-06
uv sync
uv run python react_agent.py
```

### API keys (secret hygiene)
Several labs call a cloud model through an OpenAI-compatible API (xAI). Each lesson that needs a key ships a `.env.example` placeholder or shows how to export it:
```bash
cp .env.example .env
# then edit .env and paste your own key
export XAI_API_KEY="your-xai-api-key-here"
```
Never commit your real `.env` file or paste real keys into source code. Local Ollama labs need no API key.

---

## Course Roadmap (15 Stages · 60 Lessons)

**All 15 Stages (Lessons 1–60) are 100% complete and available now!** Every lesson includes runnable Python/MCP code, automated `pytest` verification suites, stage mini-challenges, and 1-page PDF cheat sheets.

### Stage 1: Foundations & Clean From-Scratch Lab Setup — `stage-01-foundations/`
| Lesson | Title | Status |
|---|---|---|
| [L1](stage-01-foundations/lesson-01/) | Workflows vs. Autonomous Agents: Real-World Agentic Architectures & Where Agents Actually Win | ✅ Available |
| [L2](stage-01-foundations/lesson-02/) | Clean From-Scratch Dev Environment: Installing Python (`uv`), Node.js, TypeScript, Git & Docker | ✅ Available |
| [L3](stage-01-foundations/lesson-03/) | Local & Cloud Model Backends: Installing Ollama from Scratch + Configuring OpenAI-Compatible APIs | ✅ Available |
| [L4](stage-01-foundations/lesson-04/) | LLM Mechanics for Agents: System Prompts, Context Windows, Tokens, Structured Outputs & JSON Schema | ✅ Available |

### Stage 2: Building AI Agents from Scratch — No Frameworks — `stage-02-agents-from-scratch/`
| Lesson | Title | Status |
|---|---|---|
| [L5](stage-02-agents-from-scratch/lesson-05/) | Function & Tool Calling Under the Hood: Tool Schemas, Dispatchers & Execution Loops | ✅ Available |
| [L6](stage-02-agents-from-scratch/lesson-06/) | Building a Complete ReAct Agent in Pure Python (Reason → Act → Observe → Self-Correct) | ✅ Available |
| [L7](stage-02-agents-from-scratch/lesson-07/) | Multi-Tool Agents: Safely Wiring File, Shell, SQL & HTTP API Tools Together | ✅ Available |
| [L8](stage-02-agents-from-scratch/lesson-08/) | Production Loop Resilience: Retries, Timeouts, Max-Step Budgets, Streaming & Terminal Telemetry | ✅ Available |

### Stage 3: Model Context Protocol (MCP) Core Mastery — `stage-03-mcp-core-mastery/`
| Lesson | Title | Status |
|---|---|---|
| [L9](stage-03-mcp-core-mastery/lesson-09/) | MCP Architecture Explained: Hosts, Clients, Servers, JSON-RPC 2.0 & Why MCP Replaces Custom Glue | ✅ Available |
| [L10](stage-03-mcp-core-mastery/lesson-10/) | Building Your First Python MCP Server (`FastMCP`): Exposing Real Tools Live | ✅ Available |
| [L11](stage-03-mcp-core-mastery/lesson-11/) | MCP Primitives Deep Dive: Implementing Resources, Dynamic Resource Templates & Reusable Prompts | ✅ Available |
| [L12](stage-03-mcp-core-mastery/lesson-12/) | Live Protocol Debugging & Testing with the Official MCP Inspector | ✅ Available |

### Stage 4: Advanced & Production MCP Engineering — `stage-04-advanced-production-mcp/` ✅ Complete
| Lesson | Title | Status |
|---|---|---|
| [L13](stage-04-advanced-production-mcp/lesson-13/) | Building a TypeScript MCP Server & Comparing STDIO vs. Streamable HTTP Transports | ✅ Available |
| [L14](stage-04-advanced-production-mcp/lesson-14/) | Building a Custom Multi-Server MCP Client: Dynamic Tool Discovery & Routing Across Servers | ✅ Available |
| [L15](stage-04-advanced-production-mcp/lesson-15/) | Connecting Your Custom MCP Servers to Real Hosts (Cursor, Claude Desktop & Custom CLI Agents) | ✅ Available |
| [L16](stage-04-advanced-production-mcp/lesson-16/) | Production Remote MCP Servers: OAuth/Bearer Auth, Scoped Permissions, Rate Limiting & Docker | ✅ Available |

### Stage 5: Context Engineering, Memory & Agentic RAG — `stage-05-context-memory-agentic-rag/` ✅ Complete

| Lesson | Topic | Status |
|---|---|---|
| [L17](stage-05-context-memory-agentic-rag/lesson-17/) | Context Engineering & Token Budgeting: Stopping Context Rot with Sliding Windows & Compaction | ✅ Available |
| [L18](stage-05-context-memory-agentic-rag/lesson-18/) | Persistent Agent Memory: Short-Term Session State + Long-Term SQLite & Semantic Memory | ✅ Available |
| [L19](stage-05-context-memory-agentic-rag/lesson-19/) | Classic RAG vs. Agentic RAG: Building a Local Hybrid Search Engine (BM25 + Embeddings) | ✅ Available |
| [L20](stage-05-context-memory-agentic-rag/lesson-20/) | Self-Correcting Agentic RAG with Verified Citations — Exposed as a Reusable MCP Server | ✅ Available |

### Stage 6: Multi-Agent Patterns & Stateful Orchestration (Lessons 21–24) — ✅ Complete
- **[L21](stage-06-multi-agent-orchestration/lesson-21/):** Core Multi-Agent Patterns: Router, Parallel Fan-Out, Orchestrator-Worker & Evaluator-Optimizer — ✅ Available
- **[L22](stage-06-multi-agent-orchestration/lesson-22/):** Building a Multi-Agent Team from Scratch (Planner, Researcher, Executor & Reviewer) — ✅ Available
- **Lesson 23 — Stateful Agent Graphs with LangGraph: Nodes, Conditional Edges, State Reducers & Checkpointing:** [`stage-06-multi-agent-orchestration/lesson-23/`](stage-06-multi-agent-orchestration/lesson-23/)
- **Lesson 24 — Multi-Agent MCP Architecture: Shared & Scoped MCP Servers (Stage 6 Finale):** [`stage-06-multi-agent-orchestration/lesson-24/`](stage-06-multi-agent-orchestration/lesson-24/)

### Stage 7: Modern Agent SDKs & Architecture Selection (Lessons 25–28) — ✅ Complete
- **[L25](stage-07-modern-agent-sdks/lesson-25/):** OpenAI Agents SDK: Handoffs, Guardrails, Sessions & Native MCP Integration — ✅ Available
- **[L26](stage-07-modern-agent-sdks/lesson-26-anthropic-claude-agent-patterns/):** Anthropic / Claude Agent Patterns: Tool Use, Subagent Delegation & Computer-Use Workflows — ✅ Available
- **[L27](stage-07-modern-agent-sdks/lesson-27-crewai-role-based-pipelines/):** Role-Based Multi-Agent Collaboration with CrewAI & Structured Task Pipelines — ✅ Available
- **[L28](stage-07-modern-agent-sdks/lesson-28-framework-decision-matrix-benchmark/):** Framework Decision Matrix: Pure Python vs. LangGraph vs. Agents SDK vs. CrewAI (Live Benchmark) — ✅ Available

### Stage 8: Browser, Document & Sandboxed Execution Agents (Lessons 29–32) — ✅ Complete
- **L29:** [Headless Browser & Web-Automation Agents with Playwright + MCP](stage-08-browser-document-sandbox-agents/lesson-29-playwright-mcp-browser-agents/) — ✅ Live
- **[L30](stage-08-browser-document-sandbox-agents/lesson-30-multimodal-document-intelligence-agents/):** Multimodal & Document-Intelligence Agents: Extracting Structured Data from PDFs, Tables & Images — ✅ Live
- ✅ **L31:** [Safe Code-Execution Sandboxing: Running Agent-Generated Code in Ephemeral Docker Containers](./stage-08-browser-document-sandbox-agents/lesson-31-safe-code-execution-sandboxing/)
- ✅ **L32:** [Event-Driven & Scheduled Agents: Webhooks, Cron Triggers & Long-Running Background Workers](./stage-08-browser-document-sandbox-agents/lesson-32-event-driven-scheduled-agents/) — *(Stage 8 Finale)*

### Stage 9: Industry Track 1 — Software Engineering, Coding & DevOps/SRE Agents (Lessons 33–36) — ✅ Complete
- ✅ **L33:** [Autonomous Terminal Coding Agent: Codebase Search, Patch Diffs & Test-Driven Self-Repair](./stage-09-swe-devops-agents/lesson-33-autonomous-coding-agent/)
- **Lesson 34:** [Automated Pull-Request Code Reviewer & Security Static-Analysis Agent with MCP (SentinelPR)](stage-09-swe-devops-agents/lesson-34-pr-reviewer-security-agent/)
- **L34:** Automated Pull-Request Code Reviewer & Security Static-Analysis Agent (Git + MCP)
- **L35:** CI/CD Pipeline Failure Triage Agent: Reading Build Logs, Pinpointing Root Cause & Proposing Fixes
- **L36:** DevOps / SRE Incident Response Agent: Live Log/Metrics Investigation & Runbook Execution with HITL

### Stage 10: Industry Track 2 — Cybersecurity & SOC Operations Agents (Lessons 37–40) — ✅ Complete
- ✅ **L37:** [Threat-Intelligence & IOC Enrichment MCP Server + Automated Triage Agent (ThreatPulse)](./stage-10-cybersecurity-soc-agents/lesson-37-threat-intel-ioc-enrichment-agent/)
- ✅ **L38:** [Phishing Email & Suspicious URL Investigation Agent (PhishLens)](./stage-10-cybersecurity-soc-agents/lesson-38-phishing-email-url-investigation-agent/)
- ✅ **L39:** [SIEM & Firewall Log Alert Investigation Agent (LogChronicle)](./stage-10-cybersecurity-soc-agents/lesson-39-siem-firewall-log-timeline-agent/)
- ✅ **L40:** [Automated SOC Playbook & Executive Incident Report Generator with MCP — Evaluator-Optimizer Loop (PlaybookForge)](./stage-10-cybersecurity-soc-agents/lesson-40-soc-playbook-executive-report-agent/) — *(Stage 10 Finale)*
- 🧩 **Stage 10 Mini-Challenge:** [End-to-End SOC Incident Chain & Rubric Gate (`challenge/` + `solution/`)](./stage-10-cybersecurity-soc-agents/stage-10-mini-challenge/)
- 📄 **Stage 10 1-Page Cheat Sheet:** [Cybersecurity & SOC Operations Agents Reference PDF](./stage-10-cybersecurity-soc-agents/stage-10-cheatsheet.pdf)

### Stage 11: Industry Track 3 — Data Analytics, BI & Finance Agents (Lessons 41–44) — ✅ Complete
- ✅ **L41:** [Safe Text-to-SQL & BI Analytics Agent — Read-Only Database MCP + Chart Generation (QueryVault)](./stage-11-data-analytics-bi-finance-agents/lesson-41-safe-text-to-sql-bi-analytics-agent/)
- ✅ **L42:** [Invoice, Receipt & Financial Statement Extraction Agent — PDF → Validated Accounting Ledger (LedgerLens)](./stage-11-data-analytics-bi-finance-agents/lesson-42-invoice-financial-pdf-extraction-agent/)
- ✅ **L43:** [Automated Expense Reconciliation & Anomaly-Detection Agent with Audit Trail (ReconGuard)](./stage-11-data-analytics-bi-finance-agents/lesson-43-automated-expense-reconciliation-anomaly-agent/)
- ✅ **L44:** [Financial & Market Research Analyst Agent: Multi-Source Synthesis with Verifiable Citations (MarketBrief)](./stage-11-data-analytics-bi-finance-agents/lesson-44-financial-market-research-analyst-agent/)
- 🏆 **Stage 11 Mini-Challenge & 1-Page Cheat Sheet:** [stage-11-mini-challenge](./stage-11-data-analytics-bi-finance-agents/stage-11-mini-challenge/) · [stage-11-cheatsheet.pdf](./stage-11-data-analytics-bi-finance-agents/stage-11-cheatsheet.pdf)

### Stage 12: Industry Track 4 — Legal, Compliance, Healthcare & Enterprise IT Agents (Lessons 45–48) — ✅ Complete
- ✅ **L45 — ClauseGuard: Contract & Policy Compliance Review MCP Agent:** [lesson-45-contract-compliance-agent](./stage-12-legal-healthcare-it/lesson-45-contract-compliance-agent/)
- **L45:** Contract & Policy Compliance Review Agent: Clause Extraction, Risk Scoring & Redline Notes
- ✅ **L46:** [Privacy-First Healthcare Intake & Clinical Note Summarization Agent — Strict PII/PHI Redaction (MediVault)](./stage-12-legal-healthcare-it/lesson-46-healthcare-phi-redaction-agent/)
- **[L47](stage-12-legal-healthcare-it/lesson-47-enterprise-it-helpdesk-agent/):** **DeskPilot** — Enterprise IT Helpdesk & Ticketing MCP Agent: KB Grounding, Diagnostics & Escalation Routing (Port 8047) — ✅ Available
- **L47:** Enterprise IT Helpdesk & Ticketing Agent: KB Grounding, Diagnostics & Escalation Routing
- **L48:** HR Recruiting & Technical Resume-Screening Assistant with Bias-Control Rubrics & HITL

### Stage 13: Industry Track 5 — Customer Support, E-Commerce, Sales & Marketing Agents (Lessons 49–52) — ✅ Complete
- ✅ **L49:** [SupportShield — Omnichannel Customer Support & Refund/RMA Policy MCP Agent (Port 8049)](./stage-13-support-ecommerce-sales-marketing/lesson-49-supportshield-customer-support-agent/)
- ✅ **L50:** [CartPilot — E-Commerce Catalog, Inventory & Dynamic Order-Fulfillment MCP Agent (Port 8050)](./stage-13-support-ecommerce-sales-marketing/lesson-50-cartpilot-ecommerce-fulfillment-agent/)
| 51 | `DealPulse` — B2B Sales Pipeline, CRM Lead Qualification & Proposal-Approval MCP Agent | [`lesson-51-sales-pipeline-dealpulse`](./stage-13-support-ecommerce-sales-marketing/lesson-51-sales-pipeline-dealpulse/) |
- **L51:** B2B Sales Research, Lead-Enrichment & Personalized Outreach Drafter (Human-Approved Sends)
- **L52:** Content & Marketing Research Pipeline: Multi-Agent Brief, Fact-Check & Editorial QA System

### Stage 14: Agent Security, Guardrails, Rigorous Evals & Observability (Lessons 53–56) — ✅ Complete
- **L53:** Defending Against Prompt Injection, Indirect Injection & MCP Tool Poisoning Attacks
- **L54:** Input/Output Guardrails, PII Scrubbing, Secret Redaction & Tool-Policy Enforcement
- **L55:** Evaluating Agents Like a Pro: Deterministic Tool-Call Suites & LLM-as-a-Judge Regression Evals
- **L56:** Production Observability & Cost Engineering: Structured Tracing, Latency & Hybrid Local/Cloud Routing

### Stage 15: Production Deployment & Flagship Multi-MCP Capstone (Lessons 57–60) — ✅ Complete
- ✅ **[L57 — StreamCore](stage-15-production-deployment-capstone/lesson-57-production-agent-backend-fastapi-sse-auth-streamcore/):** Building a Production Agent Backend: FastAPI, Async Streaming (SSE), Auth & Session Persistence (Port `8057`)
- ✅ **[L58 — ComposeStack](stage-15-production-deployment-capstone/lesson-58-composestack-docker-compose/):** Containerizing the Full Stack: Docker Compose with Multi-MCP Servers, Vector DB & Worker Queue (Port `8058`)
- ✅ **[L59 — OpsMesh](stage-15-production-deployment-capstone/lesson-59-opsmesh-enterprise-platform/):** Flagship Capstone Part 1 — Architecting & Building a Multi-Agent Enterprise Operations Platform (Port `8059`)
- ✅ **[L60 — OpsMesh LaunchGate](stage-15-production-deployment-capstone/lesson-60-opsmesh-security-eval-launch/):** Flagship Capstone Part 2 — End-to-End Security Audit, Automated Eval Gate & Production Launch (Port `8060`)
- ✅ **Stage 15 Finale Deliverables:** [`stage-15-challenge/`](stage-15-production-deployment-capstone/stage-15-challenge/) (starter `challenge/` + verified `solution/`) & [`stage-15-production-deployment-cheat-sheet.pdf`](stage-15-production-deployment-capstone/stage-15-production-deployment-cheat-sheet.pdf)

---

## Repository Layout
```
.
├── README.md
├── stage-01-foundations/
│   ├── lesson-01/   lesson-02/   lesson-03/   lesson-04/
├── stage-02-agents-from-scratch/
│   ├── lesson-05/   lesson-06/   lesson-07/   lesson-08/
├── stage-03-mcp-core-mastery/
    ├── lesson-09/   lesson-10/   lesson-11/   lesson-12/
├── stage-04-advanced-production-mcp/
│   ├── lesson-13/   lesson-14/   lesson-15/   lesson-16/
└── stage-05-context-memory-agentic-rag/
    └── lesson-17/
```

Every lesson folder has a `README.md` describing its files and the commands covered, plus the exact lab scripts used in the video.

---

© Emmanuel Corels Academy · [www.emmanuelcorels.com](https://www.emmanuelcorels.com)

- **Lesson 39 — SIEM & Firewall Log Alert Investigation MCP Server + Incident Timeline Correlation Agent (LogChronicle):** [`stage-10-cybersecurity-soc-agents/lesson-39-siem-firewall-log-timeline-agent/`](stage-10-cybersecurity-soc-agents/lesson-39-siem-firewall-log-timeline-agent/) — ✅ Available
- [Lesson 48: TalentGate — HR Recruiting & Technical Resume-Screening MCP Agent (Port 8048)](stage-12-legal-healthcare-it/lesson-48-talentgate-hr-recruiting-agent/)
- [Stage 12 Mini-Challenge — Unified Enterprise Trust & HITL Gate](stage-12-legal-healthcare-it/stage-12-mini-challenge/)
- [Stage 12 Cheat Sheet (1-Page PDF)](stage-12-legal-healthcare-it/stage-12-cheatsheet.pdf)

- **Lesson 52 (Stage 13 Finale) — CampaignPulse** (`stage-13-support-ecommerce-sales-marketing/lesson-52-marketing-campaign-campaignpulse/`, port `8052`): Multi-Channel Marketing Campaign, Attribution & Brand-Compliance MCP Agent (GDPR/CAN-SPAM Consent Gate, Brand Legal Red-Pen Desk, Ad Budget Circuit Breaker, Dual-Key `CMO-APPROVE-*` Switch, Idempotency & SHA-256 receipts).
- **Stage 13 Finale Deliverables**: `stage-13-support-ecommerce-sales-marketing/stage-13-cheat-sheet.pdf` (1-Page Stage 13 Cheat Sheet) and `stage-13-support-ecommerce-sales-marketing/stage-13-mini-challenge/` (starter `challenge/` + verified `solution/`).

## Stage 14 — Security Guardrails, Evals & Observability
- **Lesson 53 — PromptShield** (`stage-14-security-guardrails-evals-observability/lesson-53-prompt-injection-tool-poisoning-promptshield/`, port `8053`): Defending Against Prompt Injection, Indirect Injection & MCP Tool Poisoning Attacks (Diplomatic Mailroom X-Ray `inspect_and_quarantine_input`, SHA-256 Tool Vault `verify_mcp_tool_manifest`, Secret DLP & Egress Allowlist `evaluate_egress_and_secret_dlp`, Dual-Key `SEC-APPROVE-*` Gate `authorize_and_execute_action`, idempotency & SHA-256 audit receipts).
- **Lesson 54 — GuardRail** (`stage-14-security-guardrails-evals-observability/lesson-54-input-output-guardrails-pii-policy-guardrail/`, port `8054`): Input/Output Guardrails, PII Scrubbing, Secret Redaction & Tool-Policy Enforcement (Luhn-Verified `scrub_and_classify_input`, Fail-Closed RBAC + Refund Caps + Dual-Key `POL-APPROVE-*` `enforce_tool_policy`, Policy-Tagged `redact_output_secrets`, SHA-256 Tamper-Evident Compliance Chain `execute_guarded_tool`, idempotency & 10/10 pytest suite).

- **Lesson 55 — EvalForge** (`stage-14-security-guardrails-evals-observability/lesson-55-agent-evals-llm-judge-evalforge/`, port `8055`): Evaluating Agents Like a Pro — Deterministic Tool-Call Suites & LLM-as-a-Judge Regression Evals (10-case `GOLDEN-SUPPORT-v2.1` `run_deterministic_tool_suite`, 4-Dimension Pairwise A/B Swap & Human Anchor `score_with_rubric_judge`, Fail-Closed `SHIP`/`BLOCK` `evaluate_release_gate` with signed `EVAL-*` receipts, Tamper-Evident SHA-256 CI Ledger `record_eval_run`, FastAPI Workbench & 10/10 pytest suite).
- **Lesson 56 (Stage 14 Finale) — TraceLens** (`stage-14-security-guardrails-evals-observability/lesson-56-agent-observability-otel-tracelens/`, port `8056`): Production Agent Observability — OpenTelemetry Spans, Cost/Latency Dashboards & Incident Replay (W3C `trace_id`/`span_id` Span Tree + GenAI Semantic Conventions + PII Redaction `ingest_otel_span_tree`, Per-Model USD Pricing & P50/P95/P99 Latency with Runaway Retry, Cost Spike & SLO Breach Detection `analyze_cost_and_latency`, Step-by-Step Incident Timeline Diff vs Healthy Baseline `replay_incident_trace`, Tamper-Evident SHA-256 Hash-Chained `OBS-*` Receipts `export_slo_audit_report`, FastAPI Workbench & 12/12 pytest suite).
- **Stage 14 Finale Deliverables**: `stage-14-security-guardrails-evals-observability/stage-14-cheat-sheet.pdf` (1-Page Stage 14 Cheat Sheet) and `stage-14-security-guardrails-evals-observability/stage-14-mini-challenge/` (starter `challenge/` + verified `solution/` combining PromptShield, GuardRail, EvalForge & TraceLens).

## Stage 15 — Production Deployment & Capstone
- **Lesson 57 — StreamCore** (`stage-15-production-deployment-capstone/lesson-57-production-agent-backend-fastapi-sse-auth-streamcore/`, port `8057`): Building a Production Agent Backend — FastAPI, Async Streaming (SSE), HMAC-SHA256 Tenant Auth, Per-Tenant Token-Bucket Rate Limiting & SQLite WAL Session Persistence (`issue_tenant_token`, `create_or_resume_session`, `stream_agent_turn` with `X-Accel-Buffering: no` & `Last-Event-ID` reconnect replay, `audit_session_checkpoint` with tamper-evident SHA-256 restart-survival receipts, Live FastAPI SSE Workbench & 12/12 pytest suite).
- **Lesson 58 — ComposeStack** (`stage-15-production-deployment-capstone/lesson-58-composestack-docker-compose/`, port `8058`): Containerizing the Full Stack with Docker Compose — 5-Service Topology (Multi-MCP Servers, Vector DB, Redis Worker Queue & FastAPI Gateway), `depends_on: condition: service_healthy` Boot Ordering, Non-Root Least-Privilege Containers, Named Volume Persistence & Automated Pytest Suite.
- **Lesson 59 — OpsMesh** (`stage-15-production-deployment-capstone/lesson-59-opsmesh-enterprise-platform/`, port `8059`): Flagship Capstone Part 1 — Multi-Agent Enterprise Operations Platform with Scoped Specialist Agents (Triage, Diagnostics, Remediation & Comms), Multi-MCP Server Mesh, Approval Gates, Live Command Center GUI & Automated Pytest Suite.
- **Lesson 60 — OpsMesh LaunchGate** (`stage-15-production-deployment-capstone/lesson-60-opsmesh-security-eval-launch/`, port `8060`): Flagship Capstone Part 2 (Final Core Lesson #60/60) — End-to-End 3-Gate Production Launch Pipeline (Gate 1: 6 Red-Team Security Probes + SHA-256 MCP Schema Pin; Gate 2: 10 Golden Eval Benchmarks enforcing >=95% Accuracy & <=1,500ms p95; Gate 3: 10%/50%/100% Canary Rollout with 180ms Auto-Rollback & Signed 64-char SHA-256 Release Certificate), FastMCP Server, Live Launch Control Center GUI & 16/16 Pytest Suite.
- **Stage 15 Finale Deliverables**: `stage-15-production-deployment-capstone/stage-15-production-deployment-cheat-sheet.pdf` (1-Page Stage 15 Cheat Sheet) and `stage-15-production-deployment-capstone/stage-15-challenge/` (starter `challenge/` + verified `solution/`).
