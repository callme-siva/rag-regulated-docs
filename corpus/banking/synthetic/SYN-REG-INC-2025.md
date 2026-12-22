---
doc_id: SYN-REG-INC-2025
version: "1.0"
content_label: SYNTHETIC
language: en
effective_from: "2025-01-01"
effective_to: null
allowed_roles:
  - security_team
title: Polder Bank 2025 Severe ICT Incident Register
---

# Polder Bank 2025 Severe ICT Incident Register

## Section 1 Restricted Incident Records

1. INC-2025-001 (Severity Major): On 14 January 2025, redundant routing hardware in Amsterdam Datacenter DC2 experienced transient BGP route flapping, affecting payment batch transmission for 42 minutes. Failover to DC1 completed successfully. No data loss occurred.

2. INC-2025-002 (Severity High): On 18 March 2025, an external distributed denial-of-service (DDoS) attack targeting the external corporate API gateway was mitigated by upstream scrubbers within 18 minutes. All customer session states remained protected.

3. INC-2025-003 (Severity Critical): On 02 June 2025, a critical patch failure on database cluster DB-CORE-4 caused temporary ledger lockouts lasting 27 minutes. Reversion was executed cleanly.

