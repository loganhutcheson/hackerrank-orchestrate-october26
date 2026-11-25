"""Evaluate public samples without exposing sample labels to the predictor."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from main import Auditor, ROOT, rows, validate

def canonical(step):return tuple(sorted((k,v) for k,v in step.items() if k!='step_no'))

def evaluate():
    with (ROOT/'sample_predictions.csv').open() as f:pred={r['case_id']:r for r in csv.DictReader(f)}
    gold=rows('sample_output.csv');status=sequence=exact_row=fields=field_total=tp=fp=fn=0;failures=[]
    for g in gold:
        p=pred[g['case_id']];a=json.loads(p['steps_json']);b=json.loads(g['steps_json'])
        status+=p['deletion_status']==g['deletion_status'];sequence+=a==b;exact_row+=a==b and p['deletion_status']==g['deletion_status']
        ca=Counter(canonical(s) for s in a);cb=Counter(canonical(s) for s in b)
        tp+=sum((ca&cb).values());fp+=sum((ca-cb).values());fn+=sum((cb-ca).values())
        for i in range(max(len(a),len(b))):
            x=a[i] if i<len(a) else {};y=b[i] if i<len(b) else {}
            for key in ['step_no','phase','system_id','resource_id','operation','state','evidence_id']:
                fields+=key in x and key in y and x[key]==y[key];field_total+=1
        if a!=b or p['deletion_status']!=g['deletion_status']:
            failures.append({'case_id':g['case_id'],'predicted_status':p['deletion_status'],'expected_status':g['deletion_status'],
                             'missing':[dict(s) for s,n in (cb-ca).items() for _ in range(n)],
                             'extra':[dict(s) for s,n in (ca-cb).items() for _ in range(n)]})
    # Participant-created tests exercise policy and time logic independently of sample answers.
    engine=Auditor.__new__(Auditor);engine.policy={'USER_PROFILE':'DELETE','ACCOUNT_TOMBSTONE':'REDACT','SECURITY_AUDIT_LOG':'RETAIN'}
    engine.identifiers=lambda request:{'fiction@example.test','user_99999'}
    engine.links=[];engine.facts=[]
    request={'case_id':'custom','audit_at':'2026-01-02T00:00:00Z'}
    tests=[]
    tests.append(('Export does not authorize deletion',engine.audit(request,False)['steps_json']=='[]'))
    engine.add('account_99999','2026-01-03T00:00:00Z','fictional','PRESENT',{'email':'fiction@example.test'})
    tests.append(('Future evidence is excluded',not json.loads(engine.audit(request)['steps_json'])))
    from test_proofs import fixture, REQUEST as proof_request
    proof_engine=fixture(False)
    receipt=proof_engine.proof_tools.check_record(proof_request,'fixture','tombstone_99001')
    tests.append(('Stable-reference tombstone is proven redacted, but missing profile proof blocks completion',
        receipt['result']=='PROVEN' and receipt['state']=='REDACTED' and proof_engine.audit(proof_request)['deletion_status']=='INCOMPLETE'))
    report=Path(__file__).parent
    (report/'sample_failures.json').write_text(json.dumps(failures,indent=2))
    metrics={'status_accuracy':status/len(gold),'sequence_accuracy':sequence/len(gold),'exact_row_accuracy':exact_row/len(gold),'field_accuracy':fields/field_total,
             'step_precision':tp/(tp+fp) if tp+fp else 0,'step_recall':tp/(tp+fn) if tp+fn else 0,'custom_tests':tests}
    (report/'evaluation_report.md').write_text(f'''# Baseline evaluation

Evaluated against all {len(gold)} public samples. Evaluation labels are read only by this evaluator, never by the prediction pipeline. No hidden evaluation labels are available.

| Metric | Result |
|---|---:|
| Case-level deletion-status accuracy | {status}/{len(gold)} ({status/len(gold):.2%}) |
| Exact complete prediction-row accuracy | {exact_row}/{len(gold)} ({exact_row/len(gold):.2%}) |
| Exact ordered step-sequence accuracy | {sequence}/{len(gold)} ({sequence/len(gold):.2%}) |
| Step precision (all fields except step number, multiset matching) | {metrics['step_precision']:.2%} |
| Step recall (same matching) | {metrics['step_recall']:.2%} |
| Positional field accuracy (seven fields, missing/extra steps penalized) | {metrics['field_accuracy']:.2%} |

## Additional participant-created cases

'''+ '\n'.join(f'- {name}: **{"PASS" if passed else "FAIL"}**.' for name,passed in tests)+f'''

## Failures and improvements

{len(failures)} samples have a status or step mismatch. Per-case missing and extra steps are saved in `sample_failures.json` for local debugging. These development-sample metrics do not measure hidden-test accuracy.

The baseline reconstructs identity history, correlates multi-line traces, parses primary and replica SQL snapshots, applies supplied policy, excludes evidence captured after the audit cutoff, and validates serialization. Model JSON is independently checked because the local MLX runner rejects structured-output enforcement.

The improved pipeline supports all six supplied event-log formats, validates screenshot resource IDs against source text, keeps table-row identities separate, resolves catalog aliases, checks SQL boolean encodings and preserves replica state independently of a clean primary. Older pre-request artifacts support discovery but cannot alone establish that a copy survived the new deletion request. Explicit refusals and clear English requests use full-text rules; ambiguous/multilingual requests are model-interpreted.

A bounded investigation agent handles missing coverage or unfamiliar structured sources. It can search and read only participant evidence and submit candidate observations. Python checks timestamps, literal resource IDs, exact quotes, subject linkage, policy categories and state support; it can reject proposals. The real local-model variance demonstration is documented in agent_variance_report.md, including unfamiliar field names and a nonstandard ID. Deterministic regressions also exercise rejected fabricated/future/wrong-subject observations and the tool-round budget.

Known limitations: some public-sample resources are absent or anonymized without a pre-cutoff identity link that the solver can establish. The solver leaves those links unresolved rather than constructing IDs from case numbers or assuming neighboring activity belongs to the subject. Exact sequence completeness therefore remains lower than deletion-status accuracy. Conditional policy interpretation, unobserved copies and conflicts across imperfect business documents remain practical limits. These are development-sample results, not hidden-answer accuracy. The three original custom cases above and the additional regressions are participant-created.

''')
    with (report/'evaluation_report.md').open('a') as f:
        f.write('\n## Per-case mismatches\n\n| Case | Predicted status | Expected status | Missing steps | Extra steps |\n|---|---|---|---:|---:|\n')
        for row in failures:
            f.write(f"| {row['case_id']} | {row['predicted_status']} | {row['expected_status']} | {len(row['missing'])} | {len(row['extra'])} |\n")
        f.write('''
## Structured tombstone proof tools

The parser now preserves empty collection captures with source pointers and declared scope metadata. check_record validates raw fields, including redaction from null identifiers; check_profile_absence checks time, scope, coverage and grounded resource identity; check_coverage blocks completion when a required obligation is unknown or violated. The agent loads AUDIT_TOMBSTONE.md and can call these tools directly. A clean primary cannot clear a known unverified replica.

The tombstone replay does not read sample answers. Its actual tool calls and proof results are recorded in tombstone_replay.md. The implementation deliberately does not construct the expected account ID from the sample answer, neighboring activity or a case number.

The current source bundle for the worked case has no explicit completeness declaration or grounded account-resource identity link that this toolchain establishes. The stricter wrapper therefore leaves profile absence UNKNOWN and maps the case to conservative INCOMPLETE, even though the canonical sample status is COMPLETE. This fixes unsupported certification, but does not yet recover that missing verification step. UNKNOWN is an internal evidence state, not a new submission label or a fabricated finding. Status/step metrics above include this tradeoff.
''')
        link_results=report/'link_skill_result.json'
        if link_results.exists():
            trials=json.loads(link_results.read_text())['results']
            passed=sum(trial['passed'] for trial in trials)
            baseline=sum(trial['before']['deletion_status']==trial['expected_status'] for trial in trials)
            f.write(f'''\n## Account-link investigation skill\n\nThe agent loads `skills/link-account/SKILL.md` when an account link is missing. It can now search activity/history CSV rows, paginate matches, and propose cited mapping chains. Python validates field roles, exact joins, timestamps and conflicting owners; a checked link establishes ownership only. The wrapper checks final policy coverage and terminates within the tool budget, with its actions distinguished from model choices.\n\nOn {len(trials)} participant-created live local-model cases, the deterministic baseline matched {baseline}/{len(trials)} expected conservative decisions; the completed loop passed {passed}/{len(trials)} behavioral checks, including exact absence verification for recovered links and refusal of missing/conflicting links. This measures controlled-case capability, not a gain in public-sample or hidden-test accuracy. Full calls and failures found during development appear in `link_skill_report.md`.\n''')
            for trial in trials:
                f.write(f"- {trial['case']}: **{'PASS' if trial['passed'] else 'FAIL'}** ({trial['before']['deletion_status']} → {trial['after']['deletion_status']}).\n")
    print(json.dumps(metrics,indent=2))
    assert all(v for _,v in tests)

if __name__=='__main__':evaluate()
