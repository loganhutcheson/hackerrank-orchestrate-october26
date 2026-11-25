"""Behavioral tests for the link skill, its tools, and the resulting audit."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from account_links import check_account_link
from investigator import EvidenceIndex, investigate
from main import stamp, validate
from test_proofs import fixture, REQUEST, CAPTURE


def link_fixture(mode='two_hop'):
    audit = fixture()
    audit.facts = [fact for fact in audit.facts if fact['cat'] != 'USER_PROFILE']
    index = EvidenceIndex.__new__(EvidenceIndex)
    def source(file_id, data, captured='2026-06-13T11:00:00Z', **extra):
        return {'file_id':file_id, 'text':json.dumps(data, indent=2), 'captured_at':captured,
            'suffix':'.json', **extra}
    first = {'subject_reference':'user_99001', 'customer_key':'customer-cobalt'}
    second = {'customer_key':'customer-cobalt', 'account_id':'acct-cobalt-7', 'system_id':'account_service'}
    index.sources = {
        'identity-map':source('identity-map', {'mappings':[first]}),
        'account-map':source('account-map', {'mappings':[second]}),
        'fixture':source('fixture', {'snapshots':[{'data_store':'account_service',
            'collection':'customer_profiles', 'complete':True,
            'scope':{'kind':'collection'}, 'records':[]}]}, CAPTURE)}
    chain = [{'evidence_id':'identity-map','source_pointer':'/mappings/0',
              'from_field':'subject_reference','to_field':'customer_key'},
             {'evidence_id':'account-map','source_pointer':'/mappings/0',
              'from_field':'customer_key','to_field':'account_id'}]
    if mode == 'direct':
        direct = {'contact_address':'subject@example.test','profile_id':'acct-cobalt-7','component':'account_service'}
        index.sources['identity-map']=source('identity-map',{'mappings':[direct]})
        del index.sources['account-map']
        chain=[{**chain[0],'from_field':'contact_address','to_field':'profile_id'}]
    elif mode == 'missing':
        del index.sources['account-map']
    elif mode == 'conflict':
        second['subject_reference']='user_88888'
        index.sources['account-map']=source('account-map',{'mappings':[second]})
    request = {**REQUEST, 'case_id':'link-'+mode,
        'request_text':'Delete my account and personal details; retain an internal deleted-account reference if required.'}
    return audit,index,request,chain


class AccountLinkTests(unittest.TestCase):
    def test_two_hop_historical_link_improves_complete_audit(self):
        audit,index,request,chain=link_fixture()
        before=audit.audit(request)
        self.assertEqual(before['deletion_status'],'INCOMPLETE')
        facts=len(audit.facts)
        receipt=check_account_link(audit,index,request,chain)
        self.assertEqual(receipt['result'],'PROVEN')
        self.assertEqual(receipt['resource_id'],'acct-cobalt-7')
        self.assertEqual(len(audit.facts),facts)  # Ownership is not a state observation.
        after=audit.audit(request)
        self.assertEqual(after['deletion_status'],'COMPLETE')
        steps=json.loads(after['steps_json'])
        self.assertEqual([s['operation'] for s in steps],
            ['VERIFY_RECORD_ABSENT','VERIFY_RECORD_PRESENT','VERIFY_RECORD_REDACTED'])
        self.assertEqual(steps[0]['resource_id'],'acct-cobalt-7')
        self.assertEqual(steps[0]['evidence_id'],'fixture')  # Actual absence snapshot, not the link.
        validate([after],[request],[{'file_id':'fixture','captured_at':CAPTURE}],audit.proof_tools.ledgers)

    def test_direct_variant_and_historical_email(self):
        audit,index,request,chain=link_fixture('direct')
        audit.identifiers=lambda request:{'user_99001','subject@example.test','old@example.test'}
        index.sources['identity-map']['text']=index.sources['identity-map']['text'].replace('subject@example.test','old@example.test')
        self.assertEqual(check_account_link(audit,index,request,chain)['result'],'PROVEN')

    def test_checked_link_is_scoped_to_case_and_system(self):
        audit,index,request,chain=link_fixture()
        audit.add('acct-cobalt-7',CAPTURE,'unrelated','PRESENT',{'subject_reference':'user_88888'},
            'support_platform','SUPPORT_MESSAGE',allow_unknown=True)
        self.assertEqual(check_account_link(audit,index,request,chain)['result'],'PROVEN')
        self.assertEqual(audit.proof_tools.checked_account_resources({**request,'case_id':'different-request'}),set())
        answer=audit.audit(request)
        self.assertEqual(answer['deletion_status'],'COMPLETE')
        self.assertFalse(any(s['system_id']=='support_platform' for s in json.loads(answer['steps_json'])))

    def test_missing_or_conflicting_links_do_not_complete(self):
        for mode,expected in [('missing','UNKNOWN'),('conflict','CONFLICT')]:
            with self.subTest(mode=mode):
                audit,index,request,chain=link_fixture(mode)
                self.assertEqual(check_account_link(audit,index,request,chain)['result'],expected)
                self.assertEqual(audit.links,[])
                self.assertEqual(audit.audit(request)['deletion_status'],'INCOMPLETE')

    def test_future_capture_or_nested_timestamp_cannot_ground_link(self):
        for future in ['capture','nested']:
            audit,index,request,chain=link_fixture()
            if future=='capture':index.sources['identity-map']['captured_at']='2026-06-16T00:00:00Z'
            else:
                data=json.loads(index.sources['identity-map']['text'])
                data['mappings'][0]['recorded_at']='2026-06-16T00:00:00Z'
                index.sources['identity-map']['text']=json.dumps(data)
            self.assertEqual(check_account_link(audit,index,request,chain)['result'],'UNKNOWN')
            self.assertEqual(audit.links,[])

    def test_competing_owner_outside_proposed_chain_blocks_acceptance(self):
        audit,index,request,chain=link_fixture()
        index.sources['other-map']={'file_id':'other-map','suffix':'.json','captured_at':CAPTURE,
            'text':json.dumps({'subject_reference':'user_88888','customer_key':'customer-cobalt'})}
        receipt=check_account_link(audit,index,request,chain)
        self.assertEqual(receipt['result'],'CONFLICT')
        self.assertEqual(receipt['conflicting_source']['evidence_id'],'other-map')
        self.assertEqual(audit.links,[])

    def test_cross_row_and_fabricated_joins_fail(self):
        for change in ['pointer','join','field']:
            audit,index,request,chain=link_fixture()
            if change=='pointer':chain[0]['source_pointer']=''
            elif change=='join':index.sources['account-map']['text']=index.sources['account-map']['text'].replace('customer-cobalt','customer-other')
            else:chain[0]['from_field']='reviewer_email'
            self.assertEqual(check_account_link(audit,index,request,chain)['result'],'UNKNOWN')
            self.assertEqual(audit.links,[])

    def test_redacted_placeholder_is_not_a_shared_identity_reference(self):
        for value in ['null','[redacted]','']:
            audit,index,request,chain=link_fixture()
            for source in ['identity-map','account-map']:
                index.sources[source]['text']=index.sources[source]['text'].replace('customer-cobalt',value)
            self.assertEqual(check_account_link(audit,index,request,chain)['result'],'UNKNOWN')
            self.assertEqual(audit.proof_tools.checked_account_resources(request),set())

    def test_activity_search_read_and_checked_mapping(self):
        audit,index,request,_=link_fixture()
        audit.manifest=[];audit.history=[]
        audit.activity=[{'activity_id':'activity-custom','event_time':'2026-06-13T11:00:00Z',
            'event_type':'LINK_RESOURCE_IDENTITY','target_system':'account_service','resource_id':'account_77001',
            'details':'Account account_77001 belongs to user_99001.'}]
        index=EvidenceIndex(audit)
        hit=index.search('user_99001',stamp(request['audit_at']))['matches'][0]
        self.assertEqual(hit['evidence_id'],'activity-custom')
        self.assertIn('account_77001',index.read('activity-custom',stamp(request['audit_at']))['text'])
        chain=[{'evidence_id':'activity-custom','source_pointer':'','from_field':'details','to_field':'resource_id'}]
        self.assertEqual(check_account_link(audit,index,request,chain)['result'],'PROVEN')
        self.assertEqual(audit.facts[-1]['cat'],'SECURITY_AUDIT_LOG')
        audit.activity[0]['event_type']='DELETE_RECORD'
        index=EvidenceIndex(audit)
        self.assertEqual(check_account_link(audit,index,request,chain)['result'],'UNKNOWN')

    def test_search_paginates_past_decoys_and_filters_future(self):
        audit,index,request,_=link_fixture()
        index.sources={f'file-{i}':{'file_id':f'file-{i}','text':'user_99001',
            'captured_at':CAPTURE if i<8 else '2026-06-16T00:00:00Z','suffix':'.json'} for i in range(9)}
        first=index.search('user_99001',stamp(request['audit_at']))
        second=index.search('user_99001',stamp(request['audit_at']),offset=first['next_offset'])
        self.assertEqual(first['total_matches'],8)
        self.assertEqual(len(second['matches']),2)
        self.assertIsNone(second['next_offset'])

    def test_agent_uses_skill_then_checks_state_and_coverage(self):
        audit,index,request,chain=link_fixture()
        calls=[{'tool':'read','arguments':{'evidence_id':'identity-map'}},
            {'tool':'read','arguments':{'evidence_id':'account-map'}},
            {'tool':'check_account_link','arguments':{'chain':chain}},
            {'tool':'check_profile_absence','arguments':{'evidence_id':'fixture'}},
            {'tool':'check_coverage','arguments':{}},
            {'tool':'finish','arguments':{'reason':'Checked link and all required states'}}]
        with patch('investigator.json_call',side_effect=calls) as model:
            trace=investigate(audit,index,request,rounds=6)
        self.assertEqual(trace['skills'],['link-account'])
        self.assertIn('# Link the original account',model.call_args_list[0].args[0])
        self.assertEqual(trace['accepted_links'],1)
        self.assertTrue(trace['coverage']['can_complete'])
        self.assertEqual(audit.audit(request)['deletion_status'],'COMPLETE')

    def test_agent_cannot_submit_unread_link(self):
        audit,index,request,chain=link_fixture()
        with patch('investigator.json_call',return_value={'tool':'check_account_link','arguments':{'chain':chain}}):
            trace=investigate(audit,index,request,rounds=3)
        self.assertEqual(trace['accepted_links'],0)
        self.assertEqual(audit.links,[])
        self.assertIn('Read every cited',trace['actions'][0]['result']['reasons'][0])

    def test_retry_after_reading_missing_source_is_allowed(self):
        audit,index,request,chain=link_fixture('direct')
        proposal={'tool':'check_account_link','arguments':{'chain':chain}}
        calls=[proposal,{'tool':'read','arguments':{'evidence_id':'identity-map'}},proposal]
        with patch('investigator.json_call',side_effect=calls):
            trace=investigate(audit,index,request,rounds=6)
        self.assertEqual(trace['accepted_links'],1)
        self.assertTrue(trace['coverage']['can_complete'])

    def test_wrapper_closes_even_when_model_repeats_search(self):
        audit,index,request,_=link_fixture('missing')
        with patch('investigator.json_call',return_value={'tool':'search','arguments':{'query':'user_99001'}}) as model:
            trace=investigate(audit,index,request,rounds=5)
        self.assertEqual(model.call_count,3)
        self.assertEqual(trace['stop_reason'],'wrapper_closed')
        self.assertEqual([a['tool'] for a in trace['actions'][-2:]],['check_coverage','finish'])
        self.assertEqual(trace['actions'][-1]['origin'],'wrapper')
        self.assertFalse(trace['coverage']['can_complete'])

    def test_link_does_not_override_incomplete_snapshot(self):
        audit,index,request,chain=link_fixture()
        audit.snapshots[0]['complete']=False
        self.assertEqual(check_account_link(audit,index,request,chain)['result'],'PROVEN')
        self.assertFalse(audit.proof_tools.check_coverage(request)['can_complete'])


if __name__=='__main__':unittest.main()
