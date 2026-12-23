# Stage 11 Mini-Challenge — End-to-End Finance & Analytics Trust Pipeline

Combine every deterministic guardrail from **Stage 11 (Lessons 41–44)**:
1. **QueryVault (L41):** Read-only SQLite BI query guard (rejects DDL/DML writes).
2. **LedgerLens (L42):** Exact Decimal invoice line-item + tax subtotal verification.
3. **ReconGuard (L43):** Duplicate receipt & split-transaction structuring detector.
4. **MarketBrief (L44):** Multi-source citation grounding gate with SHA-256 exhibit hash verification.

## Your Task (challenge/)
Open challenge/finance_trust_challenge.py and complete the 4 TODO functions so all 4 tests pass:
    pytest challenge/test_challenge.py -v

## Reference Solution (solution/)
Compare your implementation against solution/finance_trust_solution.py and run:
    pytest solution/test_solution.py -v
