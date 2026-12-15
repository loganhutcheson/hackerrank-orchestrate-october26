# Ghost Data Still Exists — Local Deletion-Audit Agent

Deterministic audit pipeline paired with local multimodal interpretation and a bounded investigation agent for [HackerRank Orchestrate](https://github.com/loganhutcheson/hackerrank-orchestrate) (October 2026). Reads participant files under `dataset/` and writes remediation proposals to `output.csv` at the repository root—it never executes deletions.

## Quickstart (macOS / Apple Silicon)

Tested on Python 3.15, PyMuPDF 1.28.2, Tesseract, Ollama 0.40.10, and `muse-glimmer:30b-mlx` (M4 Max, 48 GB). Requires Python 3.10+ and ~19 GB for model weights (weights, caches, and dataset are supplied separately; no hosted API keys required).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
brew install tesseract ollama
```

Start the loopback-only Ollama server in one terminal:

```sh
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 \
  OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_CONTEXT_LENGTH=16384 ollama serve
```

Pull the model and run the pipeline from the repository root:

```sh
ollama pull muse-glimmer:30b-mlx
.venv/bin/python code/main.py
```

The first run interprets 15 business artifacts and batches ambiguous request texts; subsequent runs reuse content-addressed model and extraction caches. Set `AUDIT_MODEL` to swap in another local multimodal model supporting JSON prompts and images. *(Linux/Windows platforms are not validated for MLX weights.)*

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

- Only `code/evaluation/main.py` reads public sample answers; prediction code never accesses them.
- `code.zip` bundles source, prompts, requirements, this README, and evaluation/usage/coverage reports (mirrored under `evaluation/` and `code/evaluation/`), excluding datasets, caches, environments, and credentials. `output.csv` and `log.txt` are separate submission artifacts.

## Pipeline and proof contract

1. **Extract & interpret:** Python extracts JSON records, primary/replica SQL snapshots, event traces, PDFs, and OCR. The local model interprets business artifacts row by row; a source check rejects unsupported resource IDs.
2. **Identity & cutoff filtering:** Matches current/historical email, phone, hash, and stable references filtered by the audit cutoff. Pre-request evidence aids discovery but never proves a copy survived deletion.
3. **Policy & remediation:** Applies deletion policy to generate ordered findings, remediation steps, and verification checks. A clean primary read does not clear replicas, workflow success logs do not prove deletion, and tombstones preserve stable references without direct identifiers.
4. **Bounded investigation agent:** Triggered on missing coverage or hits in unparsed structured evidence (read-only; cannot run shell commands or mutate data):
   - **Tombstone audits (`AUDIT_TOMBSTONE.md`):** Calls `check_record`, `check_profile_absence`, and `check_coverage`, returning `PROVEN`, `VIOLATED`, or `UNKNOWN` receipts. Empty arrays retain source/scope metadata and never prove absence alone.
   - **Missing account links (`skills/link-account/SKILL.md`):** Searches paginated activity/history CSVs and proposes exact JSON pointer/join chains validated by `check_account_link` (ownership only; separate observation still required for absence).
   - **Budgets & flags:** Defaults to 12 cases and 8 rounds/case (`--agent-max-cases`, `--agent-rounds`; tombstone runs reserve 2 rounds for Python's coverage/finish gate). `--cache-only` forbids new model calls; source-extraction errors abort unless `--allow-extraction-errors` is set.
5. **Strict completion gate:** Every applicable obligation must be `PROVEN` before marking `COMPLETE`. Internal `UNKNOWN` states map conservatively to `INCOMPLETE` (distinguished from observed violations in reports) rather than inventing findings.

## Evaluation reports

| Report | Contents |
| --- | --- |
| `code/evaluation/evaluation_report.md` | Status, step, field, complete-row, and sequence metrics; custom cases and failure analysis |
| `code/evaluation/usage_report.md` | Final-run new calls, attributed cached prep, token counts, and cost |
| `code/evaluation/coverage_report.md` | Unresolved cases, extraction warnings, and investigation counts |
| `code/evaluation/agent_variance_report.md` | Local-model schema-variance demonstration |
| `code/evaluation/tombstone_replay.md` | Worked-case tool calls, proof receipts, and scope/identity gaps |
| `code/evaluation/link_skill_report.md` | Account-link trials, before/after results, and rejected/conflicting paths |

## Limitations

- Full-dataset answers are hidden; sample accuracy is the available correctness measure.
- The agent cannot reconstruct missing identity links or prove unobserved states; conditional retention and cross-system evidence gaps remain conservative.
- Caches store model outputs keyed by source content, model, and prompt (not golden labels) and are excluded from packaged archives. All paths resolve relative to this repository root.
