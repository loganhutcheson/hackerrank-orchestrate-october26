"""Run the local coding agent in scratch space, with a five-minute timeout."""
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
scratch = Path((HERE / "scratch_path.txt").read_text().strip())
env = os.environ.copy()
env["OPENCODE_CONFIG"] = str(scratch / "opencode.json")
env["OLLAMA_NO_CLOUD"] = "1"
env["PWD"] = str(scratch)
start = time.monotonic()
command = [str(Path.home() / ".local/bin/opencode"), "run", "--dir", str(scratch), "--pure", "--format", "json",
           "--model", "ollama/muse-glimmer:30b-mlx", (HERE / "coding_prompt.txt").read_text()]
with (HERE / "coding_events.jsonl").open("w") as out:
    try:
        result = subprocess.run(command, cwd=scratch, env=env, stdout=out,
                                stderr=subprocess.STDOUT, timeout=300)
        status = {"exit_code": result.returncode}
    except subprocess.TimeoutExpired:
        status = {"timed_out": True}
status["seconds"] = round(time.monotonic() - start, 2)
(HERE / "coding_run.json").write_text(json.dumps(status, indent=2) + "\n")
print(json.dumps(status), flush=True)
