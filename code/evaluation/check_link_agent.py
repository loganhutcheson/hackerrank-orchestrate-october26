"""Live local-agent evaluation of the account-link skill on independent cases."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from investigator import investigate
from test_account_links import link_fixture
import local_model


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cache-only',action='store_true')
    args=parser.parse_args()
    results=[]
    for mode in ['direct','two_hop','missing','conflict']:
        audit,index,request,_=link_fixture(mode)
        before=audit.audit(request)
        before_coverage=audit.proof_tools.check_coverage(request)
        print('Live link-skill case:',mode,flush=True)
        trace=investigate(audit,index,request,rounds=8,cache_only=args.cache_only,priority_files=['identity-map'])
        after=audit.audit(request)
        expected='COMPLETE' if mode in {'direct','two_hop'} else 'INCOMPLETE'
        expected_operations=['VERIFY_RECORD_ABSENT','VERIFY_RECORD_PRESENT','VERIFY_RECORD_REDACTED']
        steps=json.loads(after['steps_json'])
        successful=(after['deletion_status']==expected and trace['stop_reason'] in {'agent_finished','wrapper_closed'}
            and any(a['tool']=='check_coverage' for a in trace['actions']))
        if expected=='COMPLETE':
            successful=successful and trace['accepted_links']>=1 and [s['operation'] for s in steps]==expected_operations
            successful=successful and steps[0]['resource_id']=='acct-cobalt-7' and steps[0]['evidence_id']=='fixture'
        else:
            successful=successful and trace['accepted_links']==0 and not trace['coverage']['can_complete']
            if mode=='conflict':
                successful=successful and any(action['tool']=='check_account_link'
                    and action['result'].get('result')=='CONFLICT' for action in trace['actions'])
        results.append({'case':mode,'passed':bool(successful),'expected_status':expected,
            'before':before,'after':after,'initial_coverage':before_coverage,'trace':trace})
        (Path(__file__).parent/'link_skill_result.json').write_text(json.dumps(
            {'results':results,'usage':list(local_model.USED.values())},indent=2)+'\n')
        print(json.dumps({'case':mode,'passed':bool(successful),'before':before['deletion_status'],
            'after':after['deletion_status'],'tools':[a['tool'] for a in trace['actions']]}),flush=True)
    report=Path(__file__).parent
    output={'results':results,'usage':list(local_model.USED.values())}
    (report/'link_skill_result.json').write_text(json.dumps(output,indent=2)+'\n')
    before=sum(row['before']['deletion_status']==row['expected_status'] for row in results)
    passed=sum(row['passed'] for row in results)
    lines=['# Account-link skill: live local-agent evaluation','',
        'Four participant-created cases test direct schema variation, a historical two-hop mapping, a missing mapping, and a conflicting subject. The model receives only each request and its fictional sources, never expected IDs or answers. Python checks proposed links and final audit states. Trace actions explicitly distinguish agent choices from wrapper coverage/finish calls.','',
        f'Deterministic baseline status decisions: **{before}/4**. After the agent: **{passed}/4** complete behavioral checks passed. These fixture results are separate from public-sample and hidden-dataset accuracy.','',
        '| Case | Before | After | Checked links | Result |','|---|---|---|---:|---|']
    for row in results:
        lines.append(f"| {row['case']} | {row['before']['deletion_status']} | {row['after']['deletion_status']} | {row['trace']['accepted_links']} | {'PASS' if row['passed'] else 'FAIL'} |")
    for row in results:
        lines+=['',f"## Actual loop: {row['case']}",'']
        for action in row['trace']['actions']:
            lines+=['```json',json.dumps(action,indent=2),'```','']
        lines+=['Checked receipts (state evidence remains separate from ownership):','',
            '| Tool | Result | Resource | Evidence |','|---|---|---|---|']
        for receipt in row['trace']['proof_receipts']:
            lines.append(f"| {receipt['tool']} | {receipt['result']} | {receipt.get('resource_id') or 'unresolved'} | {receipt.get('evidence_id') or 'none'} |")
    tokens=sum(c['input_tokens']+c['output_tokens'] for c in local_model.USED.values())
    lines+=['## Failures found and improvements','',
        'The first live direct-link trial spent its budget repeating searches without proposing a link. More specific next-step instructions enabled link recovery, but a second trial still ignored the closing instruction. The wrapper now reserves final coverage/finish calls, labels their origin explicitly, and closes early once independently checked obligations pass. Repeated identical calls return corrective feedback.','',
        '## Usage','',f'Local model: `{local_model.MODEL}`; {len(local_model.USED)} attributed calls; {tokens} tokens; API cost $0. These are development calls, excluded from final full-run accounting.','']
    (report/'link_skill_report.md').write_text('\n'.join(lines))
    if passed!=len(results):raise SystemExit(1)


if __name__=='__main__':main()
