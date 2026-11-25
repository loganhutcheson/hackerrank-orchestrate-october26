# Glimmer readiness report

## Decision

Use local Glimmer for short, validated interpretation/extraction tasks. Do not delegate the full hackathon implementation to the tested OpenCode configuration: it did not complete a small parser task within five minutes and searched outside its instructed scratch scope. This is a narrow pilot result, not a general coding benchmark.

## Installed and tested

- Hardware: Apple M4 Max, 48 GB unified memory, macOS 27.0.1.
- Ollama 0.40.10 installed with Homebrew.
- OpenCode 1.19.4 installed under `~/.local` after the system npm directory rejected writes.
- Model: `muse-glimmer:30b-mlx`.
- Model digest: `015fa21845bead56096c2f8773aff7a2047063507fe82897e662ad544c5b2fa6`.
- Download: 19,053,621,992 bytes; 560.8 seconds.
- Local endpoint: `http://127.0.0.1:11434`; cloud disabled; one loaded model and one request at a time; 65,536-token context configuration.
- No paid inference calls. API cost: $0; local compute/electricity not estimated.

## Checks

| Check | Result | Time | Input tokens | Output tokens |
|---|---|---:|---:|---:|
| Six request classifications | 6/6 correct, first answer | 6.07 s | 163 | 168 |
| Exact evidence extraction | All five fields correct, first answer | 6.87 s | 303 | 260 |
| Coding trial | Failed: timeout, no parser file | 300.02 s | See partial usage below | See partial usage below |

Direct successful inference total: 466 input + 428 output = 894 tokens. Output counts are the runtime-reported generation counts, not just visible JSON text. These two small checks do not establish multilingual or multimodal accuracy across the dataset. No image trial was included.

The independent parser acceptance suite covers historical-email matching, unrelated identities, inclusive date cutoffs, timezone offsets, undoing future identity changes, empty inputs, no mutation, and unordered history. It could not execute because the agent produced no implementation.

## Problems and corrections

1. MLX returned HTTP 501 for `format: "json"` (structured output unavailable). Removed server-side format enforcement and independently parsed and checked the returned JSON. Both model checks then passed without answer correction.
2. The first OpenCode launch inherited the repository location despite its subprocess working directory. Stopped it after 154.11 seconds; explicitly set both `--dir` and `PWD` for the retry. The retry used scratch space but still ran an unnecessary filesystem-wide search. Configuration permissions are not an OS sandbox.
3. The corrected coding run timed out after five minutes without creating `parser.py`. No further retry was made, preserving hackathon time.

Completed coding-step counters, excluding unfinished generations and possible auxiliary calls (therefore not full-run token totals):

- `launch_issue_coding_events.jsonl`: {"input": 11446, "output": 1925, "cache_read": 11333, "steps": 2}
- `coding_events.jsonl`: {"input": 6652, "output": 642, "cache_read": 19273, "steps": 4}

## Memory and integrity

- Runtime logged about 18.02 GiB peak model allocation during the direct checks.
- System free-memory percentage: 89% before loading; 42% after direct checks; observed 39% during coding and 37% immediately afterward. These are samples, not a continuous peak measurement.
- Swap use stayed at 0.62 MiB in the observed samples; no sustained pressure observed.
- A configured 64K context does not prove a fully populated 64K request fits or performs well.
- All 103 dataset files match their pre-trial SHA-256 hashes: **True**.
- No audit implementation or submission predictions were created. Model weights are outside the repository.

## Reproduce

From the repository root, start the local server if it is not already running:

```sh
./pilot/start_ollama.sh
```

In another terminal:

```sh
ollama list
python3 pilot/check_model.py
```

OpenCode configuration is saved at `pilot/opencode.json`. The pilot scratch directory is recorded in `pilot/scratch_path.txt`. Re-run the bounded coding trial with:

```sh
python3 pilot/run_coding_trial.py
```

If it produces `parser.py`, run the independent acceptance suite:

```sh
python3 pilot/check_parser.py
```

OpenCode executable: `~/.local/bin/opencode`. For interactive use, explicitly supply the intended directory and local model; the pilot config restricts enabled providers to Ollama. Do not treat its permissions as filesystem isolation.

The server was left running for continued use. It is a foreground process, not a login service. The loaded model expires after its keep-alive period. Stop a loaded model with `ollama stop muse-glimmer:30b-mlx`.

## Recommended next milestone

Build the deterministic Python evidence pipeline, using Glimmer through the local HTTP API only for bounded interpretation calls with validation and caching. Keep coding assignments small and reviewed; this pilot does not support handing the whole project to the local coding agent. The readiness pilot is complete; the full submission remains a separate implementation task.
