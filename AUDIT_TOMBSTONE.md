# AUDIT_TOMBSTONE

Audit the tombstone and the related deletion request. Read-only tools return checked proof receipts: `PROVEN`, `VIOLATED`, or `UNKNOWN`.

## CSV context prepared by Python

- `deletion_requests.csv`: request, email, audit cutoff (`sample_deletion_requests.csv` for samples).
- `user_identities.csv` and `user_audit_log.csv`: stable reference and current/historical identifiers.
- `deletion_rules.csv`: required treatment; do not invent policy.
- `system_activity.csv`: resource links and operation claims, not proof of successful deletion.
- `evidence_files.csv`: evidence IDs, paths, capture times.

## Calls and decisions

Start from the supplied proof checklist and known record locations. Do not repeat already-proven checks unless another source contradicts them. Do not repeat an identical search without new information; when no grounded next search remains, review coverage and finish with the unresolved gap.

1. Locate the subject, then repeat for current/historical identifiers and grounded resource IDs:
   `{"tool":"search","arguments":{"query":"<user_id_or_identifier>"}}`
2. Inspect matching evidence; paginate if needed:
   `{"tool":"read","arguments":{"evidence_id":"<file_id>","start_line":1}}`
3. Check the tombstone against its captured fields:
   `{"tool":"check_record","arguments":{"evidence_id":"<file_id>","resource_id":"<tombstone_id>"}}`
   The deleted status and permitted stable reference must remain; prohibited direct identifiers must be removed. Null fields can prove redaction without the literal word “redacted.”
   If the original account ID is missing, use [link-account](skills/link-account/SKILL.md): search/read explicit mapping records, follow shared references, then call `check_account_link`. Its checked relationship is separate from proof of deletion; no state is inferred from a successful mapping.
4. Check the original profile, supplying a resource ID only when grounded:
   `{"tool":"check_profile_absence","arguments":{"evidence_id":"<file_id>","system_id":"account_service","collection":"customer_profiles"}}`
   Zero rows alone do not prove absence. Inspect receipt scope, completeness, timestamp, and identity. Partial/unclear coverage or an unlinked account ID means `UNKNOWN`; search for a better source/link. Never derive IDs from case numbers or nearby unrelated activity.
5. Use `check_record` for discovered security/legal records that policy requires retaining. Also investigate any discovered copies, flows or restore risks; do not invent retained records merely because a policy category exists.
6. Review the whole case:
   `{"tool":"check_coverage","arguments":{}}`
   Resolve listed gaps using further searches and checks. One compliant tombstone does not complete the case.
7. Stop with the actual outcome, including remaining gaps:
   `{"tool":"finish","arguments":{"reason":"<proven checks, violations, and unresolved gaps>"}}`

`COMPLETE` requires every applicable obligation to be proven. A `VIOLATED` result requires remediation; `UNKNOWN` blocks certification but is not a fabricated finding. All observations and captures must be eligible at `audit_at`; a clean primary does not clear a known replica. Python reserves the last two rounds for `check_coverage` and `finish`, and may close early after a proven link resolves all obligations. Traces label these wrapper calls separately from agent-selected calls (up to eight rounds for the worked investigation).
