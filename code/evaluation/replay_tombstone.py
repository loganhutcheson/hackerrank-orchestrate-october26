"""Replay a public request without reading sample answers or expected IDs."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from main import Auditor, ROOT, rows
from investigator import EvidenceIndex, investigate


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--case-id',default='case_31')
    parser.add_argument('--cache-only',action='store_true')
    args=parser.parse_args()
    request=next(row for row in rows('sample_deletion_requests.csv') if row['case_id']==args.case_id)
    auditor=Auditor(args.cache_only)
    before=auditor.audit(request)
    trace=investigate(auditor,EvidenceIndex(auditor),request,rounds=8,cache_only=args.cache_only)
    auditor.unresolved=[]
    answer=auditor.audit(request)
    coverage=auditor.proof_tools.check_coverage(request)
    result={'request':request,'before':before,'answer':answer,'coverage':coverage,'trace':trace}
    directory=ROOT/'code/evaluation'
    (directory/'tombstone_replay.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Tombstone tool replay', '',
        f"Request: `{args.case_id}`. This replay reads the request and participant evidence only; it never reads sample_output.csv or expected resource IDs.", '',
        f"Result: **{answer['deletion_status']}**. The proof gate can certify completion: **{coverage['can_complete']}**. Stop reason: **{trace['stop_reason']}**.", '',
        '| Obligation | Result | Resource | Reasons |', '|---|---|---|---|']
    for item in coverage['obligations']:
        lines.append(f"| {item['check']} / {item['category']} | {item['result']} | {item.get('resource_id') or 'unresolved'} | {'; '.join(item['reasons']) or 'Source-backed check'} |")
    lines+=['','## Python wrapper receipts (deduplicated)','',
        '| Tool | Evidence | Resource | Result | Source location |','|---|---|---|---|---|']
    seen=set()
    for obligation in coverage['obligations']:
        for proof_id in obligation['proof_ids']:
            if proof_id in seen:continue
            seen.add(proof_id);receipt=auditor.proof_tools.receipts[proof_id]
            lines.append(f"| {receipt['tool']} | {receipt['evidence_id']} | {receipt['resource_id'] or 'unresolved'} | {receipt['result']} | {receipt['source_pointer'] or 'not established'} |")
    lines+=['','## Actual tool calls (agent and wrapper)','']
    for number,action in enumerate(trace['actions'],1):
        lines += [f"### {number}. {action['tool']} ({action.get('origin','agent')})",'','```json',
            json.dumps({'tool':action['tool'],'arguments':action.get('arguments',{})},ensure_ascii=False,indent=2),'```','']
        output=action['result']
        if isinstance(output,dict) and 'result' in output:
            lines.append('Checked result: '+str(output['result']))
        if isinstance(output,dict) and output.get('reasons'):
            lines.append('Reasons: '+'; '.join(output['reasons']))
    lines+=['','## Interpretation','',
        'Null identifier fields are checked directly; they do not require a literal redacted marker. Empty profile collections are preserved and inspected. They are not automatically accepted as absence proof: the tool must establish capture eligibility, scope completeness and the original resource identity. Missing metadata or a missing identity link remains UNKNOWN and prevents COMPLETE. No resource ID is constructed from case numbering or a deletion worker success claim. The account-link skill searches eligible activity rows as well as evidence and checks proposed mapping chains. Python owns the final coverage/finish sequence; its actions are labeled separately from model choices.','']
    (directory/'tombstone_replay.md').write_text('\n'.join(lines))
    print(json.dumps({'case_id':args.case_id,'status':answer['deletion_status'],
        'coverage':coverage,'tools':[action['tool'] for action in trace['actions']]},indent=2),flush=True)


if __name__=='__main__':main()
