"""Independent regressions for temporal, policy, identity and evidence behavior."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evidence import enabled, log_events
from intent import rule_intent
from main import Auditor


def engine():
    result = Auditor.__new__(Auditor)
    result.facts = []; result.links = []; result.unresolved = []
    result.policy = {'USER_PROFILE': 'DELETE', 'SUPPORT_MESSAGE': 'REDACT',
        'SUPPORT_ATTACHMENT': 'DELETE', 'SECONDARY_IDENTIFIER': 'DELETE',
        'ANALYTICS_PROFILE': 'ANONYMIZE', 'ACCOUNT_TOMBSTONE': 'REDACT',
        'SECURITY_AUDIT_LOG': 'RETAIN', 'BACKUP_ARCHIVE': 'RETAIN'}
    result.identifiers = lambda request: {'user_99001', 'subject@example.test'}
    return result


REQUEST = {'case_id': 'custom', 'audit_at': '2026-06-15T12:00:00Z'}


class EvidenceTests(unittest.TestCase):
    def test_all_log_formats(self):
        fields = 'trace_id=tr-test event=profile_lookup_completed resource_id=account_99001 rows=0 lookup_key=subject@example.test'
        variants = [
            f'2026-06-15T11:00:00Z level=INFO service=account_service {fields}',
            '2026-06-15T11:00:00Z [INFO] [account_service] [tr-test] profile_lookup_completed: resource_id="account_99001" rows="0" lookup_key="subject@example.test"',
            '2026-06-15T11:00:00Z | INFO | account_service | tr-test | profile_lookup_completed | resource_id="account_99001" rows="0" lookup_key="subject@example.test"',
            '2026-06-15T11:00:00Z <14>1 node account_service tr-test - - event="profile_lookup_completed" resource_id="account_99001" rows="0" lookup_key="subject@example.test"',
            '2026-06-15T11:00:00Z ' + json.dumps({'service':'account_service','trace_id':'tr-test','event':'profile_lookup_completed','resource_id':'account_99001','rows':'0','lookup_key':'subject@example.test'}),
            '2026-06-15T11:00:00Z requestId=tr-test function=account_service message=' + json.dumps('event="profile_lookup_completed" resource_id="account_99001" rows="0" lookup_key="subject@example.test"'),
        ]
        for text in variants:
            with self.subTest(text=text):
                audit = engine(); audit.text_facts(text, 'test-evidence', '2026-06-15T11:00:00Z', '.log')
                self.assertEqual(len(audit.facts), 1)
                answer = audit.audit(REQUEST)
                self.assertEqual(answer['deletion_status'], 'COMPLETE')
                self.assertEqual(json.loads(answer['steps_json'])[0]['operation'], 'VERIFY_RECORD_ABSENT')

    def test_trace_correlation_and_unrelated_subject(self):
        text = '\n'.join([
            '2026-06-15T10:00:00Z service=account_service trace_id=a event=profile_lookup_started lookup_key=subject@example.test',
            '2026-06-15T10:00:01Z service=account_service trace_id=b event=profile_lookup_started lookup_key=unrelated@example.test',
            '2026-06-15T10:00:02Z service=account_service trace_id=b event=profile_lookup_completed resource_id=account_99002 rows=1',
            '2026-06-15T10:00:03Z service=account_service trace_id=a event=profile_lookup_completed resource_id=account_99001 rows=0',
        ])
        audit=engine();audit.text_facts(text,'test','2026-06-15T11:00:00Z','.log')
        self.assertEqual([s['resource_id'] for s in json.loads(audit.audit(REQUEST)['steps_json'])], ['account_99001'])

    def test_standalone_lookup(self):
        audit=engine();audit.text_facts('2026-06-15T11:00:00Z INFO service=export event=record_lookup system="account_service" resource_id="account_99001" record_type="USER_PROFILE" result="NOT_FOUND" subject_reference="subject@example.test"','test','2026-06-15T11:00:00Z','.log')
        self.assertEqual(audit.audit(REQUEST)['deletion_status'],'COMPLETE')

    def test_workflow_claim_is_not_state_proof(self):
        audit=engine();audit.text_facts('2026-06-15T11:00:00Z service=worker trace_id=a event=delete_completed resource_id=account_99001 lookup_key=subject@example.test result=SUCCESS','test','2026-06-15T11:00:00Z','.log')
        self.assertEqual(audit.facts,[])
        self.assertEqual(audit.audit(REQUEST)['deletion_status'],'INCOMPLETE')

    def test_late_capture_does_not_link_earlier_fact(self):
        audit=engine();audit.add('account_99001','2026-06-15T10:00:00Z','earlier','ABSENT',{})
        audit.text_facts('2026-06-15T10:00:00Z service=account_service trace_id=a event=profile_lookup_completed resource_id=account_99001 rows=0 lookup_key=subject@example.test','late','2026-06-16T00:00:00Z','.log')
        self.assertEqual(json.loads(audit.audit(REQUEST)['steps_json']),[])


class PolicyTests(unittest.TestCase):
    def test_future_identity_change_is_rewound(self):
        audit=engine()
        audit.identities=[{'user_id':'user_99001','email':'future@example.test','phone':'+1 (555) 111-2222','email_hash':'futurehash','name':'Fictional Person'}]
        audit.history=[{'user_id':'user_99001','field_name':'email','old_value':'subject@example.test','new_value':'future@example.test','event_time':'2026-06-16T00:00:00Z'},
            {'user_id':'user_99001','field_name':'email_hash','old_value':'oldhash','new_value':'futurehash','event_time':'2026-06-16T00:00:00Z'}]
        request={**REQUEST,'email':'subject@example.test'}
        identifiers=Auditor.identifiers(audit,request)
        self.assertIn('oldhash',identifiers)
        self.assertIn('phone:15551112222',identifiers)
        self.assertNotIn('future@example.test',identifiers)
        self.assertNotIn('futurehash',identifiers)

    def test_primary_absence_does_not_clear_replica(self):
        audit=engine()
        audit.add('account_99001','2026-06-14T10:00:00Z','replica','PRESENT',{'email':'subject@example.test'},copy='regional-replica')
        audit.add('account_99001','2026-06-15T10:00:00Z','primary','ABSENT',{'email':'subject@example.test'})
        answer=audit.audit(REQUEST);steps=json.loads(answer['steps_json'])
        self.assertEqual(answer['deletion_status'],'INCOMPLETE')
        self.assertEqual(steps[0]['evidence_id'],'replica')

    def test_pre_request_replica_needs_post_request_treatment_proof(self):
        audit=engine()
        audit.add('account_99001','2026-06-14T10:00:00Z','replica','PRESENT',{'email':'subject@example.test'},copy='regional-replica')
        audit.add('account_99001','2026-06-15T10:00:00Z','primary','ABSENT',{'email':'subject@example.test'})
        answer=audit.audit({**REQUEST,'requested_at':'2026-06-15T00:00:00Z'})
        self.assertEqual(answer['deletion_status'],'INCOMPLETE')
        self.assertTrue(audit.unresolved)

    def test_sql_boolean_strings(self):
        audit=engine()
        self.assertEqual(audit.infer('backup_99001',{'restore_allowed':'0'}),'BLOCKED')
        self.assertEqual(audit.infer('data_flow_99001',{'enabled':'0'}),'DISABLED')
        self.assertEqual(audit.infer('data_flow_99001',{'enabled':'1'}),'ACTIVE')

    def test_tombstone_preserves_stable_reference(self):
        audit=engine();audit.add('tombstone_99001','2026-06-15T10:00:00Z','test','REDACTED',{'user_id':'user_99001'})
        answer=audit.audit(REQUEST)
        self.assertEqual(answer['deletion_status'],'COMPLETE')
        self.assertEqual(json.loads(answer['steps_json'])[0]['operation'],'VERIFY_RECORD_REDACTED')

    def test_missing_retained_record_is_not_verified_present(self):
        audit=engine();audit.add('audit_record_99001','2026-06-15T10:00:00Z','test','ABSENT',{'subject_reference':'user_99001'})
        answer=audit.audit(REQUEST)
        self.assertEqual(answer['deletion_status'],'INCOMPLETE')
        self.assertNotIn('VERIFY_RECORD_PRESENT',answer['steps_json'])

    def test_flow_stops_before_record_changes(self):
        audit=engine()
        audit.add('account_99001','2026-06-15T10:00:00Z','test','PRESENT',{'email':'subject@example.test'})
        audit.add('data_flow_99001','2026-06-15T10:00:00Z','test','ACTIVE',{'email':'subject@example.test'})
        steps=json.loads(audit.audit(REQUEST)['steps_json'])
        operations=[s['operation'] for s in steps if s['phase']=='REMEDIATION']
        self.assertEqual(operations,['DISABLE_DATA_FLOW','DELETE_RECORD'])


class IntentTests(unittest.TestCase):
    def test_explicit_refusal_after_first_sentence(self):
        self.assertFalse(rule_intent('Can you tell me what personal information you hold? This is not a request to erase it.'))
        self.assertFalse(rule_intent("Please don't delete my account."))

    def test_combined_marketing_and_deletion(self):
        self.assertTrue(rule_intent('Please stop promotional emails and delete my account.'))
        self.assertFalse(rule_intent('Please stop promotional emails only.'))

    def test_multilingual_and_followup_are_deferred_to_model(self):
        self.assertIsNone(rule_intent('Je demande la suppression de mon compte.'))
        self.assertIsNone(rule_intent('My account was deleted. Can you verify nothing remains?'))


class InvestigationTests(unittest.TestCase):
    def test_novel_schema_fact_is_admitted_only_with_grounding(self):
        from investigator import accept_fact
        from check_agent import fixture
        index,candidate,request=fixture();audit=engine()
        self.assertTrue(accept_fact(audit,index,request,candidate).startswith('Accepted'))
        self.assertEqual(audit.facts[0]['rid'],'crm-variance-001')
        self.assertEqual(audit.audit(request)['deletion_status'],'INCOMPLETE')

    def test_rejects_fabrication_future_and_wrong_subject(self):
        from investigator import accept_fact
        from check_agent import fixture
        index,candidate,request=fixture()
        for change in [{'resource_id':'fabricated-77'}, {'observed_at':'2027-01-01T00:00:00Z'},
                       {'supporting_quote':'This record definitely exists.'}, {'system_id':'made_up_system'}]:
            self.assertTrue(accept_fact(engine(),index,request,{**candidate,**change}).startswith('Rejected'))
        audit=engine();audit.identifiers=lambda r:{'unrelated@example.test','user_99'}
        self.assertTrue(accept_fact(audit,index,request,candidate).startswith('Rejected'))

    def test_agent_must_read_before_submitting_and_has_round_budget(self):
        from investigator import investigate
        from check_agent import fixture
        index,candidate,request=fixture();audit=engine()
        responses=[{'tool':'submit_fact','arguments':candidate}, {'tool':'read','arguments':{'evidence_id':'custom_evidence_1'}},
                   {'tool':'submit_fact','arguments':candidate}]
        with patch('investigator.json_call',side_effect=responses) as mocked:
            trace=investigate(audit,index,request,rounds=3)
        self.assertEqual(mocked.call_count,3)
        self.assertEqual(trace['accepted_facts'],1)
        self.assertIn('read the source',trace['actions'][0]['result']['result'])

    def test_unresolved_variance_prevents_false_complete(self):
        from investigator import run_investigations
        from check_agent import fixture
        index,_,request=fixture();audit=engine()
        audit.add('account_99001','2026-06-15T10:00:00Z','known','ABSENT',{'email':'subject@example.test'})
        self.assertEqual(audit.audit(request)['deletion_status'],'COMPLETE')
        with patch('investigator.EvidenceIndex',return_value=index), patch('investigator.json_call',return_value={'tool':'finish','arguments':{'reason':'Unknown schema'}}):
            run_investigations(audit,[request],{'custom':True},rounds=1)
        self.assertEqual(audit.audit(request)['deletion_status'],'INCOMPLETE')


if __name__ == '__main__':
    unittest.main()
