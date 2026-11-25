# Final full-dataset run usage

Final run: 2026-10-24T22:00:50.460018+00:00; 518 requests; 2995 extracted facts; 0 extraction warnings.

Investigation limits for this invocation: {"agent_max_cases": 12, "agent_rounds": 8}.

All inference used a local Ollama endpoint. API cost is $0; local electricity and hardware costs are not estimated.

| Stage | Provider / model | Calls | Input tokens | Output tokens | Total tokens | API cost |
|---|---|---:|---:|---:|---:|---:|
| New calls during final invocation | local Ollama / muse-glimmer:30b-mlx | 0 | 0 | 0 | 0 | $0.00 |
| All preparation used (including cached results) | local Ollama / muse-glimmer:30b-mlx | 64 | 224670 | 12421 | 237091 | $0.00 |
| Overall attributed preparation | All models | 64 | 224670 | 12421 | 237091 | $0.00 |

New tokens per request in the final invocation: 0.0000. Including preparation used: 457.7046 tokens per request. Total and average per-request API cost: $0.00.

Preparation counts are unique cached model calls whose results were consumed by this invocation; the two stages overlap and must not be added. A cache-free run executes those calls itself. Token counts are runtime-reported prompt_eval_count/eval_count; generation counts can include reasoning. Prompts are in source code. The ledger includes document extraction as well as request interpretation. Development, unrelated pilot calls, sample-only calls, and coding-assistant usage are excluded.

Clear English authorizations and explicit refusals use deterministic rules over the full request. Ambiguous and multilingual requests use the model. Document interpretations are cached by content, model and prompt; caches and model weights are excluded from the archive.
