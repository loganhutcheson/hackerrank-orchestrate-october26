"""Independent acceptance tests for the local agent's scratch parser."""
import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
scratch = Path((ROOT / "scratch_path.txt").read_text().strip())
spec = importlib.util.spec_from_file_location("pilot_parser", scratch / "parser.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

history = [
    {"old_value": "old@example.test", "new_value": "current@example.test", "event_time": "2026-01-02T00:00:00Z"},
    {"old_value": "stranger@example.test", "new_value": "other@example.test", "event_time": "2026-01-01T00:00:00Z"},
]
records = [
    {"email": "OLD@example.test", "recorded_at": "2026-01-01T00:00:00Z", "id": 1},
    {"email": "current@example.test", "recorded_at": "2026-01-03T00:00:00Z", "id": 2},
    {"email": "current@example.test", "recorded_at": "2026-01-03T00:00:01Z", "id": 3},
    {"email": "stranger@example.test", "recorded_at": "2026-01-01T00:00:00Z", "id": 4},
    {"email": "current@example.test", "recorded_at": "2026-01-02T19:00:00-05:00", "id": 5},
]
checks = []


def check(name, rows, changes, cutoff, expected):
    before = copy.deepcopy((rows, changes))
    try:
        actual = module.select_records(rows, "current@example.test", changes, cutoff)
        passed = actual == expected and (rows, changes) == before
        checks.append({"name": name, "passed": passed, "actual": actual})
    except Exception as exc:
        checks.append({"name": name, "passed": False, "error": str(exc)})


check("historical identity, unrelated identity, inclusive cutoff, timezone, order, no mutation",
      records, history, "2026-01-03T00:00:00Z", [records[i] for i in [0, 1, 4]])
check("undo future identity change", [
    {"email": "old@example.test", "recorded_at": "2026-01-01T01:00:00Z"},
    {"email": "current@example.test", "recorded_at": "2026-01-01T01:00:00Z"},
], history, "2026-01-01T12:00:00Z", [
    {"email": "old@example.test", "recorded_at": "2026-01-01T01:00:00Z"}])
check("empty records", [], history, "2026-01-03T00:00:00Z", [])
check("no history", records, [], "2026-01-03T00:00:00Z", [records[i] for i in [1, 4]])
chain = history + [{"old_value": "earliest@example.test", "new_value": "old@example.test",
                    "event_time": "2025-12-01T00:00:00Z"}]
early = [{"email": "earliest@example.test", "recorded_at": "2025-12-01T00:00:00Z"}]
check("unordered multihop history", early, chain, "2026-01-03T00:00:00Z", early)
result = {"passed": all(c["passed"] for c in checks), "checks": checks}
(ROOT / "coding_results.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
raise SystemExit(0 if result["passed"] else 1)
