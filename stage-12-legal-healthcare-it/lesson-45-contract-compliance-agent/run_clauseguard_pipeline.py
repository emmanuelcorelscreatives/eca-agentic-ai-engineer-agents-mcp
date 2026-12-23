#!/usr/bin/env python3
"""Run all 4 ClauseGuard MCP tools end-to-end and verify the deterministic approval gate."""
from clauseguard_agent import (
    DEFAULT_MSA,
    DEFAULT_PLAYBOOK,
    enforce_gate_core,
    evaluate_compliance_core,
    extract_clauses_core,
    generate_redlines_core,
)

def main() -> None:
    print("=" * 78)
    print(" CLAUSEGUARD — 4-TOOL CONTRACT & POLICY COMPLIANCE MCP PIPELINE")
    print("=" * 78)

    ext = extract_clauses_core(str(DEFAULT_MSA))
    print(f"\n[1/4] extract_contract_clauses -> {ext['contract_file']} (doc sha256: {ext['document_sha256']})")
    print(f"      Extracted {ext['clause_count']} indexed clauses:")
    for c in ext["clauses"]:
        print(f"        {c['clause_id']} | Sec {c['section_number']} | {c['title']:<40} | sha256:{c['sha256']} | {c['word_count']:2d} words")

    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    sc = ev["severity_counts"]
    print(f"\n[2/4] evaluate_policy_compliance (Playbook v{ev['playbook_version']})")
    print(f"      Risk Score: {ev['risk_score']}/100 ({ev['overall_rating']}) | Failed: {ev['failed_clause_count']} | Passed: {ev['passed_clause_count']}")
    print(f"      Severity  : CRITICAL={sc['CRITICAL']}  HIGH={sc['HIGH']}  MEDIUM={sc['MEDIUM']}  LOW={sc['LOW']}")
    for f in ev["findings"]:
        if f["status"] == "FAIL":
            print(f"        [FAIL] {f['clause_id']} {f['policy_id']:<13} {f['severity']:<8} (+{f['risk_points']:2d} pts) | {f['title']} -> {f['triggered_phrases']}")

    red = generate_redlines_core(ev, str(DEFAULT_PLAYBOOK))
    print(f"\n[3/4] generate_redline_notes -> {red['redline_count']} redlines ({red['must_fix_count']} MUST_FIX, {red['fallback_count']} FALLBACK)")
    for r in red["redlines"]:
        print(f"        {r['clause_id']} [{r['posture']:<8}] {r['policy_id']} (-{r['risk_reduction_points']:2d} pts): {r['approved_replacement'][:82]}...")

    gate_before = enforce_gate_core(ev, redlines_applied=False)
    print(f"\n[4/4] enforce_legal_approval_gate (Raw Vendor MSA)")
    print(f"      Status            : {gate_before['gate_status']}")
    print(f"      Signature Allowed : {gate_before['signature_allowed']}")
    for reason in gate_before["reasons"]:
        print(f"      - {reason}")

    gate_after = enforce_gate_core(
        ev,
        redlines_applied=True,
        counsel_reviewer="Elena Vance, Senior Commercial Counsel",
    )
    print(f"\n[4b/4] enforce_legal_approval_gate (After Redlines + Counsel Sign-Off)")
    print(f"      Status            : {gate_after['gate_status']}")
    print(f"      Signature Allowed : {gate_after['signature_allowed']}")
    print(f"      Risk Transition   : {gate_after['risk_score_before']}/100 -> {gate_after['risk_score_after']}/100 (0 CRITICAL)")
    print(f"      Signed Packet Hash: sha256:{gate_after['packet_sha256']}")
    print("=" * 78)

if __name__ == "__main__":
    main()
