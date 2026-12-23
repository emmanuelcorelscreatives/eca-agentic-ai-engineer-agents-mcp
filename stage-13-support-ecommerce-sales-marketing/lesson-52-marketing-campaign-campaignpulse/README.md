# Lesson 52 (Stage 13 Finale): CampaignPulse — Multi-Channel Marketing Campaign, Attribution & Brand-Compliance MCP Agent

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels** (**Emmanuel Corels Academy**).

## Everyday Mental Picture
**Broadcast Network Standards & Practices Studio Control Room**:
1. **Consent Roster Gate** (`verify_audience_consent_and_segment`) — enforces GDPR explicit EU opt-in, CAN-SPAM global suppression, and 7-day frequency fatigue caps.
2. **Brand Legal Red-Pen Desk** (`audit_brand_copy_and_compliance`) — strips prompt-injected copy overrides, blocks banned regulatory/medical/ROI claims, enforces discount ceilings (30% standard / 40% seasonal), and requires an unsubscribe footer.
3. **Ad Budget Circuit Breaker** (`validate_budget_and_attribution_plan`) — enforces a $5,000 autonomous daily cap, $25,000 hard cap, complete UTM attribution tags, and a 2.0x minimum ROAS floor.
4. **Dual-Key Broadcast Launch Switch** (`launch_campaign_and_approval_gate`) — requires `CMO-APPROVE-*` HITL approval for high-spend/high-reach/seasonal campaigns, guarantees idempotent replay, and emits a SHA-256 audit receipt.

## Quick Start
```bash
python3 naive_marketing_bot.py
python3 run_campaignpulse_pipeline.py
python3 campaignpulse_workbench.py   # http://127.0.0.1:8052
pytest -v
```
