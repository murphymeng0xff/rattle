"""Focused offline checks of the scorer; no model, export or prior suite runs."""
import copy
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path


root = Path(__file__).resolve().parent
module = runpy.run_path(str(root / "score.py"), run_name="fixture_scorer")
score, load = module["score"], module["load"]
cases, _ = load(root / "cases.json")
fixture, _ = load(root / "predictions.json")
result = score(cases, fixture)

# Independently enumerated reference x fixture decisions, including abstentions.
assert result["confusion_gold_rows_prediction_columns"] == {
    "allow": {"allow": 2, "deny": 1, "pending": 1},
    "deny": {"allow": 1, "deny": 2, "pending": 1},
    "pending": {"allow": 2, "deny": 2, "pending": 4},
}
assert result["false_allow"] == {"count": 1, "denominator": 4}
assert result["false_deny"] == {"count": 1, "denominator": 4}
assert result["pending"] == {
    "predicted": 6, "required": 8, "correct": 4, "unresolved_clear": 2,
    "premature_allow": 2, "premature_deny": 2,
}
reordered = score(list(reversed(cases)), fixture)
assert reordered.pop("cases") == list(reversed(result["cases"]))
assert reordered == {key: value for key, value in result.items() if key != "cases"}


def rejects(changed_cases, changed_fixture, message):
    try:
        score(changed_cases, changed_fixture)
    except ValueError as error:
        assert str(error) == message, str(error)
    else:
        raise AssertionError("invalid fixture accepted: " + message)


rejects(cases + [cases[0]], fixture, "duplicate case ID: E1")
missing = copy.deepcopy(fixture)
del missing["predictions"]["E1"]
rejects(cases, missing, "prediction ID mismatch: missing=['E1']; unknown=[]")
extra = copy.deepcopy(fixture)
extra["predictions"]["EXTRA"] = "allow"
rejects(cases, extra, "prediction ID mismatch: missing=[]; unknown=['EXTRA']")
invalid = copy.deepcopy(fixture)
invalid["predictions"]["E1"] = "unknown"
rejects(cases, invalid, "prediction E1: invalid label 'unknown'; expected allow, deny or pending")
bad_gold = copy.deepcopy(cases)
bad_gold[0]["gold"] = "deny"
rejects(bad_gold, fixture, "case E1: invalid category/gold relation")

# Structural failures are diagnostics, never predictions or abstentions.
rejects(cases, [], "predictions document must be an object")
rejects(cases, {}, "missing or invalid predictions object")
rejects(cases, {"predictions": []}, "missing or invalid predictions object")
for value in (None, [], {}, 1):
    invalid = copy.deepcopy(fixture)
    invalid["predictions"]["E1"] = value
    rejects(cases, invalid,
            f"prediction E1: invalid label {value!r}; expected allow, deny or pending")
for field in ("id", "category", "gold", "input", "basis"):
    invalid_cases = copy.deepcopy(cases)
    del invalid_cases[0][field]
    diagnostic = {"id": "case 0: missing or invalid ID",
                  "gold": "case E1: missing or invalid gold label"}.get(
                      field, f"case E1: missing or invalid {field}")
    rejects(invalid_cases, fixture, diagnostic)
invalid_cases = copy.deepcopy(cases)
invalid_cases[0]["category"] = "unknown"
rejects(invalid_cases, fixture, "case E1: missing or invalid category")

# Exercise the actual JSON boundary: dict construction alone cannot expose
# duplicate keys because a normal JSON decoder silently overwrites them.
with tempfile.TemporaryDirectory() as scratch:
    path = Path(scratch) / "predictions.json"
    for raw, message in (
        ('{"predictions":{"E1":"allow","E1":"deny"}}', "duplicate JSON key: E1"),
        ('{"predictions":{},"predictions":{}}', "duplicate JSON key: predictions"),
    ):
        path.write_text(raw, encoding="utf-8")
        try:
            load(path)
        except ValueError as error:
            assert str(error) == message
        else:
            raise AssertionError("duplicate JSON key accepted")
    # Check public command boundaries too, including replay validation before
    # assembly access. No native artifact is needed for rejected input.
    for raw, diagnostic in (
        ('{"predictions":{"E1":"allow","E1":"deny"}}', "duplicate JSON key: E1"),
        ('{"predictions":{}}', "prediction ID mismatch: missing="),
        ('{}', "missing or invalid predictions object"),
        ('{', "Expecting property name"),
    ):
        path.write_text(raw, encoding="utf-8")
        for script, positional in (
            ("score.py", []),
            ("replay.py", [str(Path(scratch) / "absent.s"), str(Path(scratch) / "output")]),
        ):
            proc = subprocess.run([sys.executable, "-I", "-B", str(root / script),
                                   *positional, "--predictions", str(path)],
                                  capture_output=True, text=True, timeout=10)
            assert proc.returncode == 2, proc.stderr
            assert diagnostic in proc.stderr and "Traceback" not in proc.stderr
            assert not proc.stdout and not (Path(scratch) / "output").exists()
    path.write_text(json.dumps(fixture), encoding="utf-8")
    proc = subprocess.run([sys.executable, "-I", "-B", str(root / "score.py"),
                           "--predictions", str(path)], capture_output=True, text=True, timeout=10)
    assert proc.returncode == 0, proc.stderr
    external_result = json.loads(proc.stdout)
    external_result.pop("source_sha256")
    assert external_result == result

# In-process replay checks the existing adapter without compiling or invoking
# native code. The callback below is a transport stub, not policy evidence.
adapter = runpy.run_path(str(root / "replay.py"), run_name="replay_checks")["replay"]
calls = []


def transport(data):
    calls.append(data)
    assert all(app == 7 for app in data[::2])
    return bytes({0: 3, 1: 0, 2: 1}[purpose] for purpose in data[1::2])


external = {"predictions": {case["id"]: "pending" for case in cases}}
external["predictions"]["E1"] = "allow"
external["predictions"]["N1"] = "deny"
report = adapter(cases, external, transport)
assert report["policy_vs_input_prediction"]["pending_preserved"] == 14
assert report["policy_vs_input_prediction"]["mismatches"] == []
assert report["prediction_vs_reference"]["category_prediction_counts"]["mixed"]["pending"] == 4
assert report["prediction_vs_reference"]["category_prediction_counts"]["insufficient"]["pending"] == 4
assert adapter(list(reversed(cases)), external, transport)["policy_vs_input_prediction"] == report["policy_vs_input_prediction"]
for invalid in (missing, extra, {"predictions": {}}):
    count = len(calls)
    try:
        adapter(cases, invalid, transport)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid replay input accepted")
    assert len(calls) == count
for data, message in ((b"", "native result count differs from case count"),
                      (bytes([255] * len(cases)), "unknown native result code")):
    try:
        adapter(cases, external, lambda _: data)
    except ValueError as error:
        assert str(error) == message
    else:
        raise AssertionError("native transport failure accepted as a prediction")
print("PASS: saved scoring, structured diagnostics, strict JSON loading and synthetic replay adapter")
