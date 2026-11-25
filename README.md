# Ghost Data Still Exists — local deletion-audit agent

A mostly-code audit pipeline with local AI interpretation and a bounded investigation agent. It reads participant-facing files under `dataset/` and writes `output.csv` at the repository root. It proposes remediation; it does not execute deletions.

## Setup

Tested with Python 3.15, PyMuPDF 1.28.2, Tesseract, Ollama 0.40.10, and `muse-glimmer:30b-mlx` on an M4 Max with 48 GB memory. Python 3.10+ is required. The model download is about 19 GB. Weights, caches and dataset are supplied separately and are not bundled.

On macOS:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
brew install tesseract ollama
```

Start the local server in one terminal, unless already running:

```sh
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_CONTEXT_LENGTH=16384 ollama serve
```

In another terminal, from the repository root:

```sh
ollama pull muse-glimmer:30b-mlx
.venv/bin/python code/main.py
```

The first run interprets 15 business artifacts and batches ambiguous request texts. It can take several minutes locally. Later runs reuse content-addressed model and extraction caches. No API credentials or hosted inference are required. `AUDIT_MODEL` can select another model available through the same local API; it must support the JSON prompts and image inputs. On Linux/Windows install Tesseract and Ollama through their platform installers, use a supported local multimodal model, and adjust the virtual-environment Python command. The tested MLX model is intended for Apple Silicon; other platforms have not been validated.

## Evaluate and package

```sh
.venv/bin/python code/main.py --samples
.venv/bin/python code/evaluation/main.py
.venv/bin/python -m unittest discover -s code/evaluation -p 'test_*.py' -v
.venv/bin/python code/evaluation/check_agent.py
.venv/bin/python code/evaluation/check_link_agent.py
.venv/bin/python code/evaluation/replay_tombstone.py --case-id case_31
.venv/bin/python code/package_submission.py
```

The evaluator alone reads public sample answers. Prediction code never reads them. The agent demonstration uses a participant-created fixture with unfamiliar field names and a new ID format; it runs actual local inference. Tests and demonstration definitions are included in source.

`code.zip` contains source, prompts, requirements, this README, and Markdown evaluation/usage/coverage reports. Required reports appear under both `evaluation/` and `code/evaluation/` inside the archive. The final prediction file and root `log.txt` are separate submission artifacts. The packager excludes dataset, caches, environments, credentials and nested archives.

## How the agent works

1. Python extracts JSON records, primary/replica SQL snapshots, correlated event traces, PDFs and OCR. Glimmer interprets business artifacts row by row; a source check rejects unsupported resource IDs.
2. Identity matching combines current and historical email, phone, hash and stable references. Evidence and relationship links are filtered by the audit cutoff. Pre-request evidence supports discovery rather than proving that a copy survived a subsequent deletion request.
3. Python applies the supplied policy and generates findings, ordered remediation and verification. A clean primary read does not clear a known replica. Successful workflow claims do not prove deletion. Tombstones preserve their stable reference while direct identifiers are removed.
4. Missing coverage or a subject hit in unparsed structured evidence activates the investigation agent. It chooses search/read tools, observes the results and submits candidate facts. For tombstones it loads `AUDIT_TOMBSTONE.md` and can call `check_record`, `check_profile_absence` and `check_coverage`. These tools combine inspection and validation, returning PROVEN, VIOLATED or UNKNOWN receipts. Empty arrays retain their source and scope metadata; zero rows alone do not prove absence. The agent cannot run shell commands or modify records.
   When the original account link is missing, it also loads `skills/link-account/SKILL.md`. Search includes timestamp-filtered activity/history CSV rows and paginates matches. The agent proposes a chain of exact JSON record pointers and field joins; `check_account_link` checks those records, time, field roles, shared references and conflicting stable owners. A successful link registers ownership only; a separate state observation must prove absence. Unsupported schemas, missing joins or conflicts remain explicit gaps. Repeated tool calls receive corrective feedback. Python reserves final coverage/finish calls and stops early when checked obligations pass; traces distinguish wrapper actions from agent choices.
5. The final output is checked for request coverage, allowed phases/operations/states, step numbering, ordering and evidence timestamps. Inference and investigation traces support review and token accounting.

Agent defaults are at most 12 reviewed cases and 8 model/tool rounds per case. Adjust with `--agent-max-cases` and `--agent-rounds`; zero cases disables the model fallback, but never disables the deterministic completeness gate. The worked replay and refreshed full/sample runs use eight rounds; tombstone investigations reserve two for Python's coverage/finish actions. `--cache-only` forbids new model calls and fails if required cached interpretations or agent actions are unavailable. Source-extraction errors abort before overwriting predictions; `--allow-extraction-errors` explicitly permits a partial diagnostic run.

The tombstone wrapper checks profile absence, redaction, required retained records, and discovered copies/risks. Every applicable obligation must be PROVEN before COMPLETE is allowed. UNKNOWN is internal uncertainty, conservatively mapped to INCOMPLETE because the submission has no unknown status; reports distinguish this from observed violations, and the program never invents a finding to fill the gap. A structured snapshot must explicitly declare completeness and scope before its missing rows can certify absence; a SQL table export is checked within its named table scope, not as proof about every database.

## Reports and limitations

- `code/evaluation/evaluation_report.md`: status, step, field, complete-row and sequence metrics; custom cases; failure analysis.
- `code/evaluation/usage_report.md`: final-run new calls and attributed cached preparation, tokens and API cost.
- `code/evaluation/coverage_report.md`: unresolved cases, extraction warnings and investigation counts.
- `code/evaluation/agent_variance_report.md`: actual local-model schema-variance demonstration.
- `code/evaluation/tombstone_replay.md`: worked-case tool calls, proof receipts, and remaining scope/identity gaps.
- `code/evaluation/link_skill_report.md`: actual local-model account-link trials, before/after audit results, rejected/conflicting paths and tool arguments.

Full-dataset answers are hidden, so sample accuracy is the available correctness measure. The agent cannot reconstruct missing identity links or prove an unobserved state. Unsupported cases remain conservative and are called out in coverage diagnostics. Conditional retention interpretation and incomplete/cross-system evidence remain limitations. Caches are not golden labels: they store model outputs keyed by source content, model and prompt, and are excluded from the archive. All source paths resolve relative to this repository, not the current working directory.
