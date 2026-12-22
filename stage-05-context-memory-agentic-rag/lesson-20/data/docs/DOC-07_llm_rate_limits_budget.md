# DOC-07: Model Gateway Rate Limits & Token Cost Guardrails
Document-ID: DOC-07

## §1.1 Context Budgeting & Output Caps
Default agent sessions enforce an 8192 token context window budget with 1024 max output tokens.
Trigger sliding-window compaction once conversation history consumes 75% of the context budget.
Always reserve at least 2000 tokens for retrieved grounded evidence chunks and citations.

## §2.1 Spend Circuit Breaker & Local Fallback
The model gateway trips an automatic spend circuit breaker if hourly spend exceeds $250/hr.
When cloud quotas trip, non-critical batch agents fail over to the local-8b inference tier.
