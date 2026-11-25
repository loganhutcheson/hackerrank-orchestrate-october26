"""Write final-run accounting and reviewable investigation diagnostics."""
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import local_model


def write_run_reports(root, requests, predictions, auditor, sample=False):
    target = root / 'code' / 'evaluation'
    target.mkdir(parents=True, exist_ok=True)
    used = list(local_model.USED.values())
    fresh = list(local_model.NEW)
    run = {'completed_at': datetime.now(timezone.utc).isoformat(), 'requests': len(requests),
           'model_calls': fresh, 'model_preparation_used': used, 'facts': len(auditor.facts),
           'warnings': auditor.warnings, 'unresolved_cases': auditor.unresolved,
           'agent_investigations':getattr(auditor,'agent_traces',[]),
           'proof_coverage':list(auditor.proof_tools.ledgers.values()) if hasattr(auditor,'proof_tools') else [],
           'checked_receipts':len(auditor.proof_tools.receipts) if hasattr(auditor,'proof_tools') else 0,
           'run_limits':getattr(auditor,'run_limits',{}),
           'status_counts': dict(Counter(row['deletion_status'] for row in predictions)),
           'empty_authorized_plans': sum(row['steps_json'] == '[]' and row['deletion_status'] != 'NOT_APPLICABLE' for row in predictions)}
    (target / ('sample_run.json' if sample else 'full_run.json')).write_text(json.dumps(run, indent=2) + '\n')
    if sample:
        return
    lines = ['# Final full-dataset run usage', '',
        f"Final run: {run['completed_at']}; {len(requests)} requests; {len(auditor.facts)} extracted facts; {len(auditor.warnings)} extraction warnings.", '',
        f"Investigation limits for this invocation: {json.dumps(run['run_limits'])}.", '',
        'All inference used a local Ollama endpoint. API cost is $0; local electricity and hardware costs are not estimated.', '',
        '| Stage | Provider / model | Calls | Input tokens | Output tokens | Total tokens | API cost |',
        '|---|---|---:|---:|---:|---:|---:|']
    def table(stage, calls):
        groups = defaultdict(list)
        for call in calls:
            groups[(call['provider'], call['model'])].append(call)
        if not groups:
            lines.append(f'| {stage} | local Ollama / {local_model.MODEL} | 0 | 0 | 0 | 0 | $0.00 |')
        for (provider, model), entries in sorted(groups.items()):
            inputs = sum(c['input_tokens'] for c in entries); outputs = sum(c['output_tokens'] for c in entries)
            lines.append(f'| {stage} | {provider} / {model} | {len(entries)} | {inputs} | {outputs} | {inputs + outputs} | $0.00 |')
    table('New calls during final invocation', fresh)
    table('All preparation used (including cached results)', used)
    total_input = sum(c['input_tokens'] for c in used)
    total_output = sum(c['output_tokens'] for c in used)
    new_total = sum(c['input_tokens'] + c['output_tokens'] for c in fresh)
    lines += [f'| Overall attributed preparation | All models | {len(used)} | {total_input} | {total_output} | {total_input + total_output} | $0.00 |', '',
        f'New tokens per request in the final invocation: {new_total / len(requests):.4f}. Including preparation used: {(total_input + total_output) / len(requests):.4f} tokens per request. Total and average per-request API cost: $0.00.', '',
        'Preparation counts are unique cached model calls whose results were consumed by this invocation; the two stages overlap and must not be added. A cache-free run executes those calls itself. Token counts are runtime-reported prompt_eval_count/eval_count; generation counts can include reasoning. Prompts are in source code. The ledger includes document extraction as well as request interpretation. Development, unrelated pilot calls, sample-only calls, and coding-assistant usage are excluded.', '',
        'Clear English authorizations and explicit refusals use deterministic rules over the full request. Ambiguous and multilingual requests use the model. Document interpretations are cached by content, model and prompt; caches and model weights are excluded from the archive.', '']
    (target / 'usage_report.md').write_text('\n'.join(lines))
    review = ['# Investigation coverage', '',
        f"All {len(requests)} requests have a structurally validated output row. {run['empty_authorized_plans']} authorized requests have an empty plan. {len(auditor.unresolved)} cases have unresolved evidence issues.", '',
        '| Status | Count |', '|---|---:|']
    review += [f'| {status} | {count} |' for status, count in sorted(run['status_counts'].items())]
    review += ['', '## Unresolved evidence', '']
    if not auditor.unresolved:
        review.append('No case was left without subject-linked state evidence. This measures coverage, not hidden-answer accuracy.')
    for case in auditor.unresolved:
        review.append(f"- {case['case_id']}: " + '; '.join(issue['reason'] for issue in case['issues']))
    review += ['', '## Extraction warnings', '']
    review += auditor.warnings or ['None.']
    traces=getattr(auditor,'agent_traces',[])
    review += ['', '## Bounded investigation agent', '',f'{len(traces)} case investigations were requested; {sum(trace.get("accepted_facts",0) for trace in traces)} source-grounded observations and {sum(trace.get("accepted_links",0) for trace in traces)} checked account links were accepted. The loop activates for missing coverage or unparsed structured sources containing a subject identifier. Each case is capped by the configured tool-round budget.']
    review += ['', '## Tombstone proof coverage', '',
        '| Case | Check | Result | Reasons |', '|---|---|---|---|']
    for ledger in run['proof_coverage']:
        for item in ledger['obligations']:
            review.append(f"| {ledger['case_id']} | {item['check']} / {item['category']} | {item['result']} | {'; '.join(item['reasons']) or 'Source-backed check'} |")
    (target / 'coverage_report.md').write_text('\n'.join(review) + '\n')
