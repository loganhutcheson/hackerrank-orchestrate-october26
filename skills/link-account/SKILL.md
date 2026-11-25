---
name: link-account
description: Find and validate the evidence chain connecting a deletion subject to an original account ID when that link is missing from an audit.
---

# Link the original account

Input: resolved current/historical identifiers, `audit_at`, known resources and the proof checklist. Output: a checked account link with cited records, or the precise unresolved/conflicting link. A link proves ownership, never presence or deletion.

Use a supplied priority evidence file first. **After reading a record that directly maps a known subject identifier to an account ID, your next call is `check_account_link`.** Do not search that account ID again to confirm a mapping already visible in the record. Only search an intermediate reference when its next mapping is still missing.

CSV context: `user_identities.csv` + `user_audit_log.csv` supply identity history; `system_activity.csv` supplies explicit resource mappings; `evidence_files.csv` locates snapshots. Request and cutoff come from `deletion_requests.csv` (or the sample requests). Never consult sample answers.

1. Search a stable ID or historical email, then read matches:
   `{"tool":"search","arguments":{"query":"<identifier>","offset":0}}`
   `{"tool":"read","arguments":{"evidence_id":"<file_id_or_activity_id>","start_line":1}}`
   Search returns `next_offset` when more matches remain. Read around the returned line. Do not repeat exhausted searches.
2. Follow a printed intermediate reference by searching its exact value. A chain must join the same reference across records; nearby timestamps, names alone and neighboring rows do not establish ownership.
3. Validate a direct mapping or up to four edges in one call:
   Direct example after reading a row with `contact_address` and `profile_id`:
   `{"tool":"check_account_link","arguments":{"chain":[{"evidence_id":"<file_id>","source_pointer":"/mappings/0","from_field":"contact_address","to_field":"profile_id"}]}}`
   Two-edge example:
   `{"tool":"check_account_link","arguments":{"chain":[{"evidence_id":"<file_id>","source_pointer":"/mappings/0","from_field":"subject_reference","to_field":"customer_key"},{"evidence_id":"<other_file_id>","source_pointer":"/mappings/1","from_field":"customer_key","to_field":"account_id"}]}}`
   Select one flat JSON record per edge. CSV activity rows use `source_pointer:""`, `from_field:"details"`, `to_field:"resource_id"` only for `LINK_RESOURCE_IDENTITY` events. Read every cited source first.
   Supported identity fields include `user_id`, `subject_reference`, `customer_reference`, `email`, `customer_email`, `owner_email`, `contact_address`, `lookup_key`, `email_hash`; bridges use `customer_key`, `legacy_customer_key`, `subject_key`, `identity_key`; account fields use `account_id`, `profile_id`, `resource_id`, `entity_key`. Unsupported field semantics remain UNKNOWN. Nonstandard account IDs need a printed `account_service` system field.
4. `PROVEN` registers the relationship. Continue with `check_profile_absence` against the relevant snapshot; no `submit_fact` is needed to register the link. `CONFLICT` or `UNKNOWN` means investigate another source, or finish with that gap. Never change snapshot completeness or invent an ID to force success.

Reuse existing checked state receipts. Preserve enough rounds for the absence check, `check_coverage`, then `finish`. If no grounded next search remains, stop; a skill cannot supply evidence missing from the inputs.
