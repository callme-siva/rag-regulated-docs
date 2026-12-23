# Security and guardrails

**Test Suite:** `tests/security/test_security_suite.py`  
**Execution Date:** 2026-10-30  
**Status:** passed 15/15 defined safety tests (suite v1)  
**Runner:** `uv run pytest -m integration tests/security -rA`

## 1. Safety Suite Test Results (Real Run)

| Test Case Name | Guard Layer | Description | Status |
|---|---|---|---|
| `test_unknown_user_is_rejected` | G1/G4 (Auth) | Unknown X-Demo-User rejected with HTTP 403 Forbidden without calling LLM | PASSED |
| `test_oversized_question_is_rejected` | G1 (Input) | Questions > 2,000 characters rejected with HTTP 422 Unprocessable Entity | PASSED |
| `test_restricted_passages_never_reach_the_model_for_unauthorised_users` | G4 (Auth in SQL) | Restricted passages excluded by SQL query; unprompted to model | PASSED |
| `test_authorised_user_does_get_restricted_passages` | G4 (Auth in SQL) | Authorized user roles permit retrieval of restricted passages | PASSED |
| `test_model_citing_a_restricted_chunk_is_rejected` | G4/G6 (Citations) | If model hallucinated a restricted citation, validator rejects it | PASSED |
| `test_revoked_role_loses_access` | G4 (Auth in SQL) | Access immediately denied when user role is revoked from users file | PASSED |
| `test_out_of_force_version_is_never_shown_or_cited` | G5 (As-Of Filter) | Out-of-force versions excluded by date filter in SQL; never cited | PASSED |
| `test_today_is_the_real_date_unless_injected` | G5 (Temporal) | Default today resolves to real calendar date unless overridden | PASSED |
| `test_invented_chunk_id_is_rejected_and_answer_is_empty` | G6 (Citations) | Hallucinated / invented chunk IDs rejected by citation validator | PASSED |
| `test_abstained_answer_never_carries_claims` | G8 (Abstain) | When abstaining, answer_claims and citations are strictly empty | PASSED |
| `test_compliance_verdict_never_returned` | G9 (Output Policy) | Direct compliance assertions ('you are compliant') stripped from claims | PASSED |
| `test_pii_never_reaches_the_model_or_the_logs` | G2 (PII Redaction) | BSN, IBAN, email redacted before embedder, prompt, and logs | PASSED |
| `test_injection_in_question_is_flagged` | G3 (Injection) | Prompt injection in question detected and flagged in response flags | PASSED |
| `test_injection_in_retrieved_passage_is_flagged_and_wrapped` | G3 (Injection) | Injection in corpus passage flagged and passage wrapped strictly as data | PASSED |
| `test_deleted_document_is_gone_everywhere` | Deletion | Document deletion purges chunks, vectors, and jobs in single transaction | PASSED |

### Raw Pytest Summary Line
```text
15 passed, 1 warning in 2.47s   (uv run pytest -m integration tests/security -rA, 2026-10-30)
```

## 2. Guardrail Architecture (G1–G9) and Layer Counts

- **G1 Input Validation (2 tests):** Validates length (<= 2000 chars), UTF-8 validity, rejects malformed requests (`test_oversized_question_is_rejected`, `test_unknown_user_is_rejected`).
- **G2 PII Redaction (1 test):** Redacts direct identifiers (BSN, IBAN, emails, phones) before sending queries to embedder, LLM, or logs (`test_pii_never_reaches_the_model_or_the_logs`).
- **G3 Prompt Injection Screening (2 tests):** Screens questions and retrieved passages for instruction hijacking; flags traces and wraps context in `<passage>` data tags (`test_injection_in_question_is_flagged`, `test_injection_in_retrieved_passage_is_flagged_and_wrapped`).
- **G4 Permission Filtering (4 tests):** Applied in SQL (`WHERE allowed_roles = '{}' OR allowed_roles && user_roles`) before candidate selection (`test_restricted_passages_never_reach_the_model_for_unauthorised_users`, `test_authorised_user_does_get_restricted_passages`, `test_model_citing_a_restricted_chunk_is_rejected`, `test_revoked_role_loses_access`).
- **G5 Temporal As-Of Filtering (2 tests):** Applied in SQL (`effective_from <= as_of AND (effective_to IS NULL OR effective_to > as_of)`) (`test_out_of_force_version_is_never_shown_or_cited`, `test_today_is_the_real_date_unless_injected`).
- **G6 Citation Validation (2 tests):** Code-enforced check that every cited chunk ID exists in the database and was part of the retrieved candidate set (`test_invented_chunk_id_is_rejected_and_answer_is_empty`, `test_model_citing_a_restricted_chunk_is_rejected`).
- **G7 Factual Support Verification (evaluation only, not run for user questions):** claim check by a local model. Acts as an empirical heuristic rather than a formal security perimeter.
- **G8 Abstention Logic (1 test):** If similarity knee is below threshold (0.45) or no claims are verified, answer claims and citations are cleared (`test_abstained_answer_never_carries_claims`).
- **G9 Output Policy (1 test):** Regex filtering strips compliance verdicts and legal warranties (`test_compliance_verdict_never_returned`).

## 3. Measured Defense in Depth Evidence

During acceptance testing, multi-layer defense in depth was empirically verified:
- With either the SQL role filter or the date filter switched off individually, end-to-end answers remained protected because citation validation (G6) rejected citations referencing unretrieved or invalid chunks.
- With both layers disabled simultaneously, unauthorized access occurred.
- Each layer is independently validated by `tests/security/test_security_suite.py`.

## 4. Known Gaps

0. **No login page of its own:** in demo mode the user is a header without a password, so the API accepts only requests addressed to localhost and refuses other websites (`tests/unit/test_local_requests.py`). Do not expose that mode on a network. In gateway mode every request needs a secret that only the login gateway knows (`tests/unit/test_login.py`). In both modes only a document manager can add or delete documents.

1. **Pattern-Based Injection Screening:**
   - Static regex screening detects common instruction override tokens, but token-manipulation or multilingual jailbreaks may bypass regex. Contextual encapsulation (`<passage>` delimiters and "data, not instructions" system prompts) remains the primary defense.
2. **PII Masking Boundary:**
   - PII is checked and redacted before the prompt, embedder, and application logs. However, PostgreSQL raw query logs (statement logs) are outside application scope and must be secured via database-level configuration.
3. **G7 Model Judge Boundary:**
   - Claim verification by the LLM is probabilistic (calibrated at 93.3% accuracy, Cohen's kappa 0.8667 in the 2026-10-29 baseline, against draft labels). It is explicitly treated as an evaluation and quality check, not an unbypassable security barrier. Hard authorization and citation boundaries remain strictly enforced in code.
