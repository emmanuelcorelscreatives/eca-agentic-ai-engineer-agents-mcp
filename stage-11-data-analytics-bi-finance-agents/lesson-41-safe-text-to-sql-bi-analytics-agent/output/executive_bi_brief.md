# QueryVault Executive BI Brief
- **Question:** Monthly Paid Revenue Trend (2026 H2)
- **Verdict:** SAFE_SELECT (Auto-injected LIMIT 50)
- **Audit Hash (SHA-256):** `91ec5164fce3f6ea`
- **Rows Returned:** 6 in 0.27 ms

## Verified SQL
```sql
SELECT billing_month, ROUND(SUM(amount_usd), 2) AS paid_revenue_usd FROM invoices WHERE status = 'paid' GROUP BY billing_month ORDER BY billing_month ASC LIMIT 50
```

## Key Findings
- **billing_month**: 2026-07 | **paid_revenue_usd**: 108328.0
- **billing_month**: 2026-08 | **paid_revenue_usd**: 113252.0
- **billing_month**: 2026-09 | **paid_revenue_usd**: 118176.0
- **billing_month**: 2026-10 | **paid_revenue_usd**: 122150.0
- **billing_month**: 2026-11 | **paid_revenue_usd**: 123847.5
- **billing_month**: 2026-12 | **paid_revenue_usd**: 110330.0

**Chart Artifact:** `/workspace/agentic-ai-course/lesson-41/lab/output/charts/monthly_paid_revenue_trend_2026_h2.svg`
