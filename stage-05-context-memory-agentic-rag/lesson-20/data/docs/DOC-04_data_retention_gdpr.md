# DOC-04: Data Retention, PII Redaction & GDPR Erasure Policy
Document-ID: DOC-04

## §1.1 Audit Log & Transcript Retention Windows
Security audit logs are stored for 365d in immutable WORM object storage.
Agent session transcripts expire automatically after 30d unless placed on legal hold.
Before indexing documents, the ingestion pipeline strips email, phone, IP, and SSN fields.

## §2.1 GDPR Right-to-Erasure (DSAR) Deadlines
Verified GDPR erasure requests must purge user records from hot stores within 72h.
Encrypted cold backups must expire or crypto-shred erased user keys within 14d.
Every completed DSAR job emits a signed deletion receipt stored in the compliance ledger.
