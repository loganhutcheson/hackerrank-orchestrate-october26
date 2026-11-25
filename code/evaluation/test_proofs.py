"""Independent tests for structured proof tools and the completeness wrapper."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import Auditor
from proofs import ProofTools
from test_auditor import engine

REQUEST = {'case_id':'proof-custom','email':'subject@example.test',
    'requested_at':'2026-06-14T12:00:00Z','audit_at':'2026-06-15T12:00:00Z'}
CAPTURE = '2026-06-15T11:00:00Z'


def fixture(complete=True):
    audit=engine()
    audit.snapshots=[];audit.record_sources=[];audit.warnings=[]
    tombstone={'resource_id':'tombstone_99001','subject_reference':'user_99001',
        'name':None,'email':None,'phone':None,'email_hash':None,'account_status':'DELETED'}
    security={'resource_id':'audit_record_99001','subject_reference':'user_99001',
        'event_name':'ACCOUNT_DELETION_REVIEWED','retention_until':'2030-01-01T00:00:00Z'}
    for record,system,category in [(tombstone,'identity_service','ACCOUNT_TOMBSTONE'),
                                    (security,'security_service','SECURITY_AUDIT_LOG')]:
        audit.record_sources.append({'evidence_id':'fixture','record':record,'observed_at':CAPTURE,
            'captured_at':CAPTURE,'source_pointer':'/records/'+record['resource_id'],
            'system_id':system,'category':category,'copy':'primary'})
        audit.add(record['resource_id'],CAPTURE,'fixture',audit.infer(record['resource_id'],record),record,system,category)
    audit.add('account_99001','2026-06-13T11:00:00Z','identity-history','PRESENT',
        {'subject_reference':'user_99001','email':'subject@example.test'})
    audit.snapshots.append({'evidence_id':'fixture','system_id':'account_service','collection':'customer_profiles',
        'observed_at':CAPTURE,'captured_at':CAPTURE,'records':[], 'source_pointer':'/snapshots/0/records',
        'complete':complete,'scope':{'kind':'collection','system_id':'account_service','collection':'customer_profiles'}})
    audit.proof_tools=ProofTools(audit)
    return audit


class ProofTests(unittest.TestCase):
    def test_parser_preserves_empty_collection_and_source_pointer(self):
        audit=engine();audit.record_sources=[];audit.snapshots=[];audit.warnings=[]
        payload={'snapshots':[{'captured_at':CAPTURE,'data_store':'account_service',
            'collection':'customer_profiles','records':[]}]}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'dataset').mkdir()
            (root/'dataset/snapshot.json').write_text(json.dumps(payload))
            with patch('main.ROOT',root):
                audit.extract({'file_id':'fixture','file_path':'snapshot.json','captured_at':CAPTURE})
        self.assertEqual(audit.warnings,[])
        self.assertEqual(len(audit.snapshots),1)
        self.assertEqual(audit.snapshots[0]['records'],[])
        self.assertEqual(audit.snapshots[0]['source_pointer'],'/snapshots/0/records')
        self.assertIsNone(audit.snapshots[0]['complete'])

    def test_null_fields_prove_redaction_without_literal_redacted(self):
        audit=fixture()
        self.assertNotIn('redacted',json.dumps(audit.record_sources[0]['record']).lower())
        proof=audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')
        self.assertEqual(proof['result'],'PROVEN')
        self.assertEqual(proof['state'],'REDACTED')
        self.assertTrue(proof['observation']['stable_reference_preserved'])

    def test_exposed_identifier_is_a_violation(self):
        audit=fixture();audit.record_sources[0]['record']['email']='subject@example.test'
        proof=audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')
        self.assertEqual(proof['result'],'VIOLATED')
        self.assertEqual(proof['observation']['exposed_fields'],['email'])

    def test_missing_identifier_projection_is_unknown(self):
        audit=fixture();del audit.record_sources[0]['record']['email_hash']
        self.assertEqual(audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')['result'],'UNKNOWN')

    def test_complete_scoped_snapshot_proves_linked_profile_absent(self):
        audit=fixture()
        proof=audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        self.assertEqual(proof['result'],'PROVEN')
        self.assertEqual(proof['resource_id'],'account_99001')
        self.assertEqual(proof['observation']['matched_count'],0)
        self.assertIn(proof['proof_id'],audit.proof_tools.receipts)

    def test_zero_rows_without_completeness_is_unknown(self):
        audit=fixture(False)
        proof=audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        self.assertEqual(proof['result'],'UNKNOWN')
        self.assertEqual(proof['observation']['row_count'],0)
        self.assertFalse(any(fact['state']=='ABSENT' for fact in audit.facts))

    def test_partial_and_paginated_snapshots_do_not_prove_absence(self):
        for flag in ['partial','truncated','has_more']:
            audit=fixture();audit.snapshots[0][flag]=True
            self.assertEqual(audit.proof_tools.check_profile_absence(REQUEST,'fixture')['result'],'UNKNOWN')

    def test_hidden_filters_and_count_mismatch_cannot_prove_absence(self):
        for extra in [{'filters':{'region':'eu-west'}},{'limit':10},{'total_count':1}]:
            audit=fixture();audit.snapshots[0].update(extra)
            self.assertEqual(audit.proof_tools.check_profile_absence(REQUEST,'fixture')['result'],'UNKNOWN')
        audit=fixture();audit.snapshots[0]['scope']['region']='eu-west'
        self.assertEqual(audit.proof_tools.check_profile_absence(REQUEST,'fixture')['result'],'UNKNOWN')

    def test_wrong_subject_scope_is_unknown(self):
        audit=fixture();audit.snapshots[0]['scope']={'kind':'subject','subject_reference':'user_88888'}
        self.assertEqual(audit.proof_tools.check_profile_absence(REQUEST,'fixture')['result'],'UNKNOWN')

    def test_future_capture_and_observation_are_rejected(self):
        audit=fixture();audit.snapshots[0]['captured_at']='2026-06-16T00:00:00Z'
        self.assertEqual(audit.proof_tools.check_profile_absence(REQUEST,'fixture')['result'],'UNKNOWN')
        audit=fixture();audit.record_sources[0]['observed_at']='2026-06-16T00:00:00Z'
        self.assertEqual(audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')['result'],'UNKNOWN')

    def test_unknown_resource_identity_is_not_invented(self):
        audit=fixture();audit.facts=[fact for fact in audit.facts if fact['cat']!='USER_PROFILE']
        proof=audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        self.assertEqual(proof['result'],'UNKNOWN')
        self.assertIsNone(proof['resource_id'])
        self.assertTrue(any('ungrounded' in reason for reason in proof['reasons']))

    def test_catalog_identity_link_survives_without_a_profile_row(self):
        audit=fixture();audit.facts=[fact for fact in audit.facts if fact['cat']!='USER_PROFILE']
        audit.links=[(0,{'user_99001'},{'account_77001'})]
        proof=audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        self.assertEqual(proof['result'],'PROVEN')
        self.assertEqual(proof['resource_id'],'account_77001')

    def test_caller_cannot_supply_an_unlinked_resource(self):
        audit=fixture()
        proof=audit.proof_tools.check_profile_absence(REQUEST,'fixture',resource_id='account_12345')
        self.assertEqual(proof['result'],'UNKNOWN')
        self.assertFalse(any(fact['rid']=='account_12345' for fact in audit.facts))

    def test_wrong_subject_cannot_override_known_resource(self):
        audit=fixture();audit.record_sources[0]['record']['subject_reference']='user_88888'
        self.assertEqual(audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')['result'],'UNKNOWN')

    def test_phone_is_not_a_permitted_stable_subject_reference(self):
        audit=fixture();audit.identifiers=lambda request:{'subject@example.test','user_99001','+15551112222'}
        audit.record_sources[0]['record']['subject_reference']='+15551112222'
        self.assertEqual(audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')['result'],'UNKNOWN')

    def test_presence_can_be_proven_in_partial_capture(self):
        audit=fixture(False);audit.snapshots[0]['records']=[{'resource_id':'account_99001','user_id':'user_99001'}]
        proof=audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        self.assertEqual(proof['result'],'VIOLATED')
        count=len(audit.facts)
        audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        self.assertEqual(len(audit.facts),count)

    def test_checked_receipts_are_idempotent(self):
        audit=fixture()
        first=audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')
        count=len(audit.facts)
        second=audit.proof_tools.check_record(REQUEST,'fixture','tombstone_99001')
        self.assertEqual(first['proof_id'],second['proof_id'])
        self.assertEqual(len(audit.facts),count)

    def test_unknown_receipt_cannot_be_reused_as_absence_proof(self):
        audit=fixture(False)
        unknown=audit.proof_tools.check_profile_absence(REQUEST,'fixture')
        audit.add('account_99001',CAPTURE,'fixture','ABSENT',
            {'subject_reference':'user_99001','checked_proof_id':unknown['proof_id']})
        self.assertFalse(audit.proof_tools.check_coverage(REQUEST)['can_complete'])

    def test_two_good_checks_do_not_hide_missing_profile_proof(self):
        audit=fixture(False)
        ledger=audit.proof_tools.check_coverage(REQUEST)
        self.assertEqual([row['result'] for row in ledger['obligations']].count('PROVEN'),2)
        self.assertEqual(ledger['obligations'][0]['result'],'UNKNOWN')
        answer=audit.audit(REQUEST)
        self.assertEqual(answer['deletion_status'],'INCOMPLETE')
        self.assertNotIn('VERIFY_RECORD_ABSENT',answer['steps_json'])

    def test_all_three_checked_obligations_produce_complete_answer(self):
        audit=fixture()
        answer=audit.audit(REQUEST)
        self.assertEqual(answer['deletion_status'],'COMPLETE')
        operations=[step['operation'] for step in json.loads(answer['steps_json'])]
        self.assertEqual(operations,['VERIFY_RECORD_ABSENT','VERIFY_RECORD_PRESENT','VERIFY_RECORD_REDACTED'])
        self.assertTrue(audit.proof_tools.check_coverage(REQUEST)['can_complete'])

    def test_output_validator_rejects_omitted_required_verification(self):
        from main import validate
        audit=fixture();answer=audit.audit(REQUEST)
        manifest=[{'file_id':'fixture','captured_at':CAPTURE}]
        validate([answer],[REQUEST],manifest,audit.proof_tools.ledgers)
        steps=[step for step in json.loads(answer['steps_json']) if step['operation']!='VERIFY_RECORD_ABSENT']
        for number,step in enumerate(steps,1):step['step_no']=number
        with self.assertRaises(AssertionError):
            validate([{**answer,'steps_json':json.dumps(steps)}],[REQUEST],manifest,audit.proof_tools.ledgers)

    def test_coverage_gate_preserves_unverified_historical_replica(self):
        audit=fixture()
        audit.add('account_99001','2026-06-13T11:00:00Z','older-replica','PRESENT',
            {'subject_reference':'user_99001'},copy='regional-replica')
        ledger=audit.proof_tools.check_coverage(REQUEST)
        self.assertFalse(ledger['can_complete'])
        self.assertTrue(any(row['check']=='replica_treatment' and row['result']=='UNKNOWN' for row in ledger['obligations']))

    def test_playbook_lists_only_registered_tools(self):
        import re
        text=(Path(__file__).resolve().parents[2]/'AUDIT_TOMBSTONE.md').read_text()
        tools=set(re.findall(r'"tool":"([a-z_]+)"',text))
        self.assertTrue(tools <= {'search','read','submit_fact','check_record','check_profile_absence','check_coverage','finish'})

    def test_agent_dispatches_checked_tools_and_loads_playbook(self):
        from investigator import investigate
        from types import SimpleNamespace
        audit=fixture()
        actions=[{'tool':'check_record','arguments':{'evidence_id':'fixture','resource_id':'tombstone_99001'}},
            {'tool':'check_profile_absence','arguments':{'evidence_id':'fixture'}},
            {'tool':'check_coverage','arguments':{}},{'tool':'finish','arguments':{'reason':'All required checks proven'}}]
        with patch('investigator.json_call',side_effect=actions) as model:
            trace=investigate(audit,SimpleNamespace(sources={}),REQUEST,rounds=4)
        self.assertIn('# AUDIT_TOMBSTONE',model.call_args_list[0].args[0])
        self.assertEqual(trace['actions'][0]['result']['result'],'PROVEN')
        self.assertEqual(trace['actions'][1]['result']['result'],'PROVEN')
        self.assertTrue(trace['coverage']['can_complete'])
        self.assertEqual(trace['stop_reason'],'wrapper_closed')
        self.assertEqual(trace['actions'][-1]['origin'],'wrapper')


if __name__=='__main__':unittest.main()
