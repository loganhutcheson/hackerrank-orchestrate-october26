"""Real local-model variance demonstration; fixtures are participant-created."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from investigator import EvidenceIndex, investigate
from test_auditor import engine, REQUEST


def fixture():
    record={'entity_key':'crm-variance-001','component':'crm_service','kind':'customer profile',
            'contact_address':'subject@example.test','present':True,'captured_at':'2026-06-15T11:00:00Z'}
    text=json.dumps(record)
    index=EvidenceIndex.__new__(EvidenceIndex)
    index.sources={'custom_evidence_1':{'file_id':'custom_evidence_1','captured_at':'2026-06-15T11:00:00Z',
        'text':text,'suffix':'.json','origin':'custom_crm_export'}}
    candidate={'resource_id':'crm-variance-001','system_id':'crm_service','category':'USER_PROFILE',
        'state':'PRESENT','observed_at':'2026-06-15T11:00:00Z','evidence_id':'custom_evidence_1','supporting_quote':text}
    request={**REQUEST,'email':'subject@example.test','requested_at':'2026-06-14T00:00:00Z',
        'request_text':'Please delete my account and personal data.'}
    return index,candidate,request


def main():
    index,candidate,request=fixture();audit=engine()
    trace=investigate(audit,index,request,rounds=4)
    answer=audit.audit(request)
    passed=trace['accepted_facts']>=1 and answer['deletion_status']=='INCOMPLETE' and 'crm-variance-001' in answer['steps_json']
    result={'passed':passed,'trace':trace,'answer':answer}
    report=Path(__file__).parent
    (report/'agent_variance_result.json').write_text(json.dumps(result,indent=2)+'\n')
    (report/'agent_variance_report.md').write_text(f'''# Agent-in-the-loop variance demonstration

Participant-created case: an unfamiliar CRM JSON schema uses entity_key and contact_address rather than resource_id and email. Its record ID, crm-variance-001, also differs from the starter's numeric underscore IDs. The deterministic extractors do not recognize this shape.

The local investigation agent must search the participant evidence, read the source, and submit an exact quoted observation. Python checks source membership, cutoff time, subject association, state support and policy category before accepting it. Python then emits REPORT_REMAINING_RECORD, DELETE_RECORD and VERIFY_RECORD_ABSENT.

Actual local-model demonstration: **{'PASS' if passed else 'FAIL'}**. Accepted facts: {trace['accepted_facts']}. Tool actions: {', '.join(action['tool'] for action in trace['actions'])}. No source files, schemas or prediction labels were changed to make this fixture recognizable.

This demonstration has a four-round budget. The investigator can search, read, submit candidate observations, request checked identity/policy proofs or finish; this fixture exercises search/read/submit. It has no shell, file-write, messaging or deletion tool. An unresolved investigation is recorded as uncertainty, never converted into a fabricated fact.
''')
    print(json.dumps({'passed':passed,'accepted_facts':trace['accepted_facts'],'tools':[a['tool'] for a in trace['actions']]},indent=2))
    raise SystemExit(0 if passed else 1)


if __name__=='__main__':main()
