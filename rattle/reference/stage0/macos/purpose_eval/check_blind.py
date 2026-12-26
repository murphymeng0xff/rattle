"""Focused blind-boundary checks only; no native execution or model calls."""
import argparse
import copy
import json
import random
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path


root = Path(__file__).resolve().parent
blind = runpy.run_path(str(root / "blind.py"), run_name="blind_checks")
cases, _ = blind["load"](root / "cases.json")
export, verify, rejoin = blind["export"], blind["verify"], blind["rejoin"]
rows, mapping = export(cases, random.Random(20261226))
assert (rows, mapping) == export(cases, random.Random(20261226))
assert set(mapping.values()) == {case["id"] for case in cases}
assert list(mapping.values()) != [case["id"] for case in cases]
assert all(set(row) == {"id", "input"} for row in rows)
assert not set(mapping).intersection(mapping.values())


def rejects(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("invalid blind material accepted")


for field in ("gold", "basis", "category", "prediction", "predictions", "hint", "source_id"):
    changed = copy.deepcopy(rows)
    changed[0][field] = "answer hint"
    rejects(lambda: verify(cases, changed, mapping))
changed = copy.deepcopy(rows)
changed[0]["input"] += " answer hint"
rejects(lambda: verify(cases, changed, mapping))
rejects(lambda: verify(cases, [rows[0]] * len(rows), mapping))
rejects(lambda: verify(cases, rows[:-1], mapping))
for change in (dict(list(mapping.items())[1:]),
               dict(mapping, extra="E1"),
               {key: "E1" for key in mapping}):
    rejects(lambda: verify(cases, rows, change))
bad_cases = copy.deepcopy(cases)
bad_cases[0]["gold"] = "deny"
rejects(lambda: export(bad_cases))
rejects(lambda: export(cases + [cases[0]]))

# Vary each synthetic transport label; these are validation stubs, not a
# classifier, gold-derived predictions, or the existing fixed predictions.
fixture = {"predictions": {row["id"]: ("allow", "deny", "pending")[i % 3]
                           for i, row in enumerate(rows)}}
joined = rejoin(cases, list(reversed(rows)), mapping, fixture)
assert joined == {"predictions": {mapping[key]: value
                                  for key, value in fixture["predictions"].items()}}
blind["SCORER"]["score"](cases, joined)
for changed in ({"predictions": {}}, {"predictions": dict(fixture["predictions"], extra="allow")},
                {"predictions": {key: None for key in mapping}}):
    rejects(lambda: rejoin(cases, rows, mapping, changed))

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("scratch", type=Path, help="existing authorized temporary root")
args = parser.parse_args()
with tempfile.TemporaryDirectory(prefix="blind-check-", dir=args.scratch) as directory:
    scratch = Path(directory)

    def cli(*arguments, ok=True):
        proc = subprocess.run([sys.executable, "-I", "-B", str(root / "blind.py"),
                               *map(str, arguments)], capture_output=True, text=True, timeout=10)
        assert proc.returncode == (0 if ok else 2), proc.stderr
        if not ok:
            assert not proc.stdout and "Traceback" not in proc.stderr
        return proc.stdout

    out = scratch / "run"
    measured = json.loads(cli("export", out))
    assert json.loads(cli("verify", out)) == measured
    assert len((out / "input.json").read_bytes()) == measured["blind_json_utf8_bytes"]
    assert (out.stat().st_mode & 0o777) == 0o700
    saved_rows, _ = blind["load"](out / "input.json")
    saved_map, _ = blind["load"](out / "mapping.json")
    external = {"predictions": {row["id"]: "pending" for row in saved_rows}}
    prediction_file = scratch / "external.json"
    prediction_file.write_bytes(blind["encode"](external))
    first = cli("rejoin", out, "--predictions", prediction_file)
    assert first == cli("rejoin", out, "--predictions", prediction_file)
    assert json.loads(first) == rejoin(cases, saved_rows, saved_map, external)
    before = {path.name: path.read_bytes() for path in out.iterdir()}
    cli("export", out, ok=False)
    assert before == {path.name: path.read_bytes() for path in out.iterdir()}
    (out / "mapping.json").write_text('{"duplicate":"E1","duplicate":"N1"}')
    cli("verify", out, ok=False)
    (out / "mapping.json").write_bytes(before["mapping.json"])
    saved_rows[0]["gold"] = "allow"
    (out / "input.json").write_bytes(blind["encode"](saved_rows))
    cli("verify", out, ok=False)
print("PASS: minimal blind schema, opaque shuffled IDs, complete bijection, strict JSON, rejoin and CLI reproduction")
print(json.dumps(blind["measure"](cases, rows), indent=2))
