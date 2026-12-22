# DOC-01: JWT & API Key Rotation Runbook
Document-ID: DOC-01

## §1.1 Token Lifetimes & Refresh Policy
Production access tokens expire after 15m and must be signed with RS256.
Refresh tokens remain valid for 7d and require rotation on every single use.
Service-to-service API keys rotate automatically every 30d via Vault Transit.
All auth gateways reject unsigned tokens and log failed signatures to SIEM.

## §2.1 Emergency Revocation & JWKS Rollover
During a credential compromise, call POST /v2/auth/revoke-all to invalidate active sessions.
Zero-downtime JWKS key rollover keeps the previous public key active for a 60m grace period.
Security engineering must confirm zero active sessions on the compromised kid within 10m.
