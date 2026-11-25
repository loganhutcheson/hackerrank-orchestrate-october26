# Agent-in-the-loop variance demonstration

Participant-created case: an unfamiliar CRM JSON schema uses entity_key and contact_address rather than resource_id and email. Its record ID, crm-variance-001, also differs from the starter's numeric underscore IDs. The deterministic extractors do not recognize this shape.

The local investigation agent must search the participant evidence, read the source, and submit an exact quoted observation. Python checks source membership, cutoff time, subject association, state support and policy category before accepting it. Python then emits REPORT_REMAINING_RECORD, DELETE_RECORD and VERIFY_RECORD_ABSENT.

Actual local-model demonstration: **PASS**. Accepted facts: 1. Tool actions: search, read, submit_fact, search. No source files, schemas or prediction labels were changed to make this fixture recognizable.

This demonstration has a four-round budget. The investigator can search, read, submit candidate observations, request checked identity/policy proofs or finish; this fixture exercises search/read/submit. It has no shell, file-write, messaging or deletion tool. An unresolved investigation is recorded as uncertainty, never converted into a fabricated fact.
