# Baseline evaluation

Evaluated against all 32 public samples. Evaluation labels are read only by this evaluator, never by the prediction pipeline. No hidden evaluation labels are available.

| Metric | Result |
|---|---:|
| Case-level deletion-status accuracy | 28/32 (87.50%) |
| Exact complete prediction-row accuracy | 9/32 (28.12%) |
| Exact ordered step-sequence accuracy | 9/32 (28.12%) |
| Step precision (all fields except step number, multiset matching) | 98.73% |
| Step recall (same matching) | 80.83% |
| Positional field accuracy (seven fields, missing/extra steps penalized) | 70.91% |

## Additional participant-created cases

- Export does not authorize deletion: **PASS**.
- Future evidence is excluded: **PASS**.
- Stable-reference tombstone is proven redacted, but missing profile proof blocks completion: **PASS**.

## Failures and improvements

23 samples have a status or step mismatch. Per-case missing and extra steps are saved in `sample_failures.json` for local debugging. These development-sample metrics do not measure hidden-test accuracy.

The baseline reconstructs identity history, correlates multi-line traces, parses primary and replica SQL snapshots, applies supplied policy, excludes evidence captured after the audit cutoff, and validates serialization. Model JSON is independently checked because the local MLX runner rejects structured-output enforcement.

The improved pipeline supports all six supplied event-log formats, validates screenshot resource IDs against source text, keeps table-row identities separate, resolves catalog aliases, checks SQL boolean encodings and preserves replica state independently of a clean primary. Older pre-request artifacts support discovery but cannot alone establish that a copy survived the new deletion request. Explicit refusals and clear English requests use full-text rules; ambiguous/multilingual requests are model-interpreted.

A bounded investigation agent handles missing coverage or unfamiliar structured sources. It can search and read only participant evidence and submit candidate observations. Python checks timestamps, literal resource IDs, exact quotes, subject linkage, policy categories and state support; it can reject proposals. The real local-model variance demonstration is documented in agent_variance_report.md, including unfamiliar field names and a nonstandard ID. Deterministic regressions also exercise rejected fabricated/future/wrong-subject observations and the tool-round budget.

Known limitations: some public-sample resources are absent or anonymized without a pre-cutoff identity link that the solver can establish. The solver leaves those links unresolved rather than constructing IDs from case numbers or assuming neighboring activity belongs to the subject. Exact sequence completeness therefore remains lower than deletion-status accuracy. Conditional policy interpretation, unobserved copies and conflicts across imperfect business documents remain practical limits. These are development-sample results, not hidden-answer accuracy. The three original custom cases above and the additional regressions are participant-created.


## Per-case mismatches

| Case | Predicted status | Expected status | Missing steps | Extra steps |
|---|---|---|---:|---:|
| case_01 | INCOMPLETE | COMPLETE | 1 | 0 |
| case_02 | INCOMPLETE | COMPLETE | 1 | 0 |
| case_03 | COMPLETE | COMPLETE | 1 | 0 |
| case_04 | INCOMPLETE | COMPLETE | 2 | 0 |
| case_06 | INCOMPLETE | INCOMPLETE | 1 | 0 |
| case_07 | INCOMPLETE | INCOMPLETE | 1 | 0 |
| case_08 | INCOMPLETE | INCOMPLETE | 1 | 0 |
| case_09 | INCOMPLETE | INCOMPLETE | 2 | 0 |
| case_10 | INCOMPLETE | INCOMPLETE | 1 | 0 |
| case_18 | INCOMPLETE | INCOMPLETE | 2 | 0 |
| case_20 | INCOMPLETE | INCOMPLETE | 2 | 0 |
| case_21 | COMPLETE | COMPLETE | 2 | 0 |
| case_22 | INCOMPLETE | INCOMPLETE | 1 | 0 |
| case_23 | INCOMPLETE | INCOMPLETE | 2 | 0 |
| case_24 | INCOMPLETE | INCOMPLETE | 1 | 0 |
| case_25 | COMPLETE | COMPLETE | 2 | 0 |
| case_26 | COMPLETE | COMPLETE | 2 | 0 |
| case_27 | COMPLETE | COMPLETE | 2 | 0 |
| case_28 | COMPLETE | COMPLETE | 2 | 0 |
| case_29 | INCOMPLETE | INCOMPLETE | 2 | 0 |
| case_30 | INCOMPLETE | INCOMPLETE | 2 | 0 |
| case_31 | INCOMPLETE | COMPLETE | 3 | 2 |
| case_32 | INCOMPLETE | INCOMPLETE | 1 | 0 |

## Structured tombstone proof tools

The parser now preserves empty collection captures with source pointers and declared scope metadata. check_record validates raw fields, including redaction from null identifiers; check_profile_absence checks time, scope, coverage and grounded resource identity; check_coverage blocks completion when a required obligation is unknown or violated. The agent loads AUDIT_TOMBSTONE.md and can call these tools directly. A clean primary cannot clear a known unverified replica.

The tombstone replay does not read sample answers. Its actual tool calls and proof results are recorded in tombstone_replay.md. The implementation deliberately does not construct the expected account ID from the sample answer, neighboring activity or a case number.

The current source bundle for the worked case has no explicit completeness declaration or grounded account-resource identity link that this toolchain establishes. The stricter wrapper therefore leaves profile absence UNKNOWN and maps the case to conservative INCOMPLETE, even though the canonical sample status is COMPLETE. This fixes unsupported certification, but does not yet recover that missing verification step. UNKNOWN is an internal evidence state, not a new submission label or a fabricated finding. Status/step metrics above include this tradeoff.

## Account-link investigation skill

The agent loads `skills/link-account/SKILL.md` when an account link is missing. It can now search activity/history CSV rows, paginate matches, and propose cited mapping chains. Python validates field roles, exact joins, timestamps and conflicting owners; a checked link establishes ownership only. The wrapper checks final policy coverage and terminates within the tool budget, with its actions distinguished from model choices.

On 4 participant-created live local-model cases, the deterministic baseline matched 2/4 expected conservative decisions; the completed loop passed 4/4 behavioral checks, including exact absence verification for recovered links and refusal of missing/conflicting links. This measures controlled-case capability, not a gain in public-sample or hidden-test accuracy. Full calls and failures found during development appear in `link_skill_report.md`.
- direct: **PASS** (INCOMPLETE → COMPLETE).
- two_hop: **PASS** (INCOMPLETE → COMPLETE).
- missing: **PASS** (INCOMPLETE → INCOMPLETE).
- conflict: **PASS** (INCOMPLETE → INCOMPLETE).
