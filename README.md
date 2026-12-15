# Ghost Data Still Exists

My [HackerRank Orchestrate](https://github.com/loganhutcheson/hackerrank-orchestrate) entry (October 2026). It reads the files in `dataset/`, finds account data that survived a deletion request, and writes a cleanup plan to `output.csv`. It never deletes anything.

## Run

Needs Python 3.10+, Tesseract, Ollama, and ~19 GB for the local model. No API keys.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
brew install tesseract ollama
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve   # separate terminal
ollama pull muse-glimmer:30b-mlx
.venv/bin/python code/main.py
```

`AUDIT_MODEL` picks a different local model. Results are cached, so reruns are fast.

## Test

```sh
.venv/bin/python code/evaluation/main.py
.venv/bin/python -m unittest discover -s code/evaluation -p 'test_*.py'
```

Reports are in `code/evaluation/`.

## How it works

1. Extract records from JSON, SQL snapshots, logs, PDFs and OCR.
2. Match the user by current and past emails, phones and IDs.
3. Apply the deletion policy and list what to clean up and how to check it.
4. When evidence is missing, a read-only agent searches further and returns `PROVEN`, `VIOLATED` or `UNKNOWN`.
5. A case is `COMPLETE` only when every check is `PROVEN`.
