"""Local-only Glimmer checks; run from repository root after downloading model."""
import csv
import json
from pathlib import Path
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
MODEL = "muse-glimmer:30b-mlx"


def chat(prompt):
    payload = {"model": MODEL, "stream": False, "think": "low",
               "messages": [{"role": "user", "content": prompt}],
               "options": {"num_ctx": 65536, "num_predict": 4096, "temperature": 0},
               "keep_alive": "30m"}
    start = time.monotonic()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as response:
        result = json.load(response)
    content = result["message"]["content"]
    try:
        parsed = json.loads(content)
    except ValueError:
        parsed = None
    return {"seconds": round(time.monotonic() - start, 2),
            "input_tokens": result.get("prompt_eval_count"),
            "output_tokens": result.get("eval_count"),
            "answer": parsed, "raw_answer": content,
            "done_reason": result.get("done_reason")}


def run_check(name, prompt, expected):
    attempts = []
    for attempt in range(2):
        result = chat(prompt if not attempt else prompt +
                      "\nYour previous answer failed validation. Re-read the input carefully and return only the requested JSON.")
        result["passed"] = result["answer"] == expected
        attempts.append(result)
        print(name, json.dumps(result), flush=True)
        if result["passed"]:
            break
    return {"passed": attempts[-1]["passed"], "attempts": attempts}


def main():
    requests = [
        "Delete my account and all personal data you are allowed to erase.",
        "Por favor, eliminen mi cuenta y mis datos personales.",
        "Send me an export of my account data. Keep my account open.",
        "Correct the spelling of my name to Taylor Example.",
        "Unsubscribe me from promotional emails only.",
        "Do not delete my account or personal data. I only want to know the policy.",
    ]
    prompt = ('For each request decide whether it authorizes account/personal-data deletion. '
              'Return exactly {"authorized":[boolean,...]} in input order.\n' + json.dumps(requests))
    results = {"model": MODEL, "interpretation": run_check(
        "interpretation", prompt, {"authorized": [True, True, False, False, False, False]})}
    with (ROOT / "dataset/evidence_files.csv").open() as f:
        manifest = list(csv.DictReader(f))
    item = next(r for r in manifest if r["file_path"].endswith("connector_configurations_20260812.json"))
    document = json.loads((ROOT / "dataset" / item["file_path"]).read_text())
    record = document["records"][0]
    expected = {"identity": record["subject_reference"], "resource_id": record["resource_id"],
                "system_id": record["system"], "timestamp": record["recorded_at"],
                "evidence_id": item["file_id"]}
    prompt = ('Extract the FIRST record from this participant evidence excerpt. Return exactly the keys '
              'identity, resource_id, system_id, timestamp, evidence_id. Use the supplied file_id as '
              'evidence_id and recorded_at as timestamp.\n' + json.dumps({"file_id": item["file_id"],
              "records": document["records"][:3]}))
    results["extraction"] = run_check("extraction", prompt, expected)
    results["memory_pressure"] = subprocess.check_output(["memory_pressure"], text=True)
    results["swap"] = subprocess.check_output(["sysctl", "vm.swapusage"], text=True)
    with urllib.request.urlopen("http://127.0.0.1:11434/api/ps") as f:
        results["loaded_models"] = json.load(f)
    (ROOT / "pilot/model_results.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
