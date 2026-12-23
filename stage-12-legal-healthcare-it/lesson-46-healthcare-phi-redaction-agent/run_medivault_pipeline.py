#!/usr/bin/env python3
"""Run the full 4-tool MediVault privacy-first clinical summarization pipeline."""

from pathlib import Path
from medivault_agent import (
    enforce_clinician_signoff_gate,
    generate_deidentified_soap_note,
    scan_and_redact_phi,
    verify_zero_phi_egress_gate,
)

INTAKE_PATH = Path(__file__).parent / "patient_intake_raw.txt"


def main() -> None:
    raw_note = INTAKE_PATH.read_text(encoding="utf-8")

    print("=" * 76)
    print("  MEDIVAULT — 4-TOOL PRIVACY-FIRST HEALTHCARE MCP PIPELINE")
    print("=" * 76)

    # Pre-check: What happens if raw intake hits Tool 2 before redaction?
    raw_gate = verify_zero_phi_egress_gate(raw_note)
    print("\n[PRE-CHECK] Raw Intake -> Tool 2 Egress Gate")
    print(f"  Decision       : {raw_gate['decision']}")
    print(f"  Residual PHI   : {raw_gate['residual_phi_count']} identifiers blocked")

    # Tool 1: Scan & Redact PHI
    redaction = scan_and_redact_phi(raw_note, vault_session_id="MV-2026-046")
    print("\n[TOOL 1] scan_and_redact_phi")
    print(f"  Vault Session  : {redaction['vault_session_id']} (local-only)")
    print(f"  PHI Redacted   : {redaction['phi_entities_redacted']} identifiers")
    print(f"  Classes        : {', '.join(redaction['phi_classes_detected'])}")
    print(f"  Audit SHA-256  : {redaction['redaction_audit_sha256']}")

    # Tool 2: Verify Zero-PHI Egress Gate on redacted text
    cleared_gate = verify_zero_phi_egress_gate(redaction["redacted_text"])
    print("\n[TOOL 2] verify_zero_phi_egress_gate")
    print(f"  Decision       : {cleared_gate['decision']}")
    print(f"  Residual PHI   : {cleared_gate['residual_phi_count']}")
    print(f"  Clearance Token: {cleared_gate['egress_clearance_token']}")

    # Tool 3: Generate De-Identified SOAP Note
    soap_res = generate_deidentified_soap_note(
        redaction["redacted_text"],
        cleared_gate["egress_clearance_token"],
    )
    soap = soap_res["soap_note"]
    print("\n[TOOL 3] generate_deidentified_soap_note")
    print(f"  Status         : {soap_res['status']}")
    print(f"  Patient Token  : {soap['patient_token']} (Raw PHI Exposed: {soap['raw_phi_exposed']})")
    print(f"  Allergy Alert  : {soap['critical_allergy_alert']}")
    print(f"  Vitals         : BP {soap['vitals']['blood_pressure']} | HR {soap['vitals']['heart_rate']} | Temp {soap['vitals']['temperature']}")
    print(f"  Assessment     : {soap['assessment']}")

    # Tool 4 (Before clinician approval): HITL Gate holds write
    gate_hold = enforce_clinician_signoff_gate(soap, clinician_approved=False)
    print("\n[TOOL 4A] enforce_clinician_signoff_gate (Autonomous Attempt)")
    print(f"  Status         : {gate_hold['status']}")
    print(f"  EHR Write      : {gate_hold['ehr_write_permitted']}")
    print(f"  Reason         : {gate_hold['reason']}")

    # Tool 4 (After licensed clinician signs off)
    gate_ok = enforce_clinician_signoff_gate(
        soap,
        clinician_approved=True,
        clinician_id="MD-NPI-1098472615",
        rehydrate_locally=True,
        vault_session_id="MV-2026-046",
    )
    print("\n[TOOL 4B] enforce_clinician_signoff_gate (Clinician Signed)")
    print(f"  Status         : {gate_ok['status']}")
    print(f"  Clinician ID   : {gate_ok['clinician_id']}")
    print(f"  EHR Write      : {gate_ok['ehr_write_permitted']}")
    print(f"  Receipt SHA256 : {gate_ok['signoff_receipt_sha256']}")
    rh = gate_ok["rehydrated_patient_header"]
    print(f"  Local Rehydrate: {rh['patient_name']} ({rh['mrn']}) [{rh['boundary']}]")
    print("=" * 76)


if __name__ == "__main__":
    main()
