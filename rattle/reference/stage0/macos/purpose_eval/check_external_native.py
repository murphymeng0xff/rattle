"""Focused external-CLI and same-binary checks using a freshly generated export."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assembly", type=Path)
    parser.add_argument("output", type=Path, help="new directory under an authorized scratch root")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    adapter = runpy.run_path(str(root / "replay.py"), run_name="external_native_checks")
    check_lid = adapter["PIPELINE"]["check_lid"]
    check_lid()
    output = args.output.resolve()
    output.mkdir(mode=0o700)
    os.environ["TMPDIR"] = str(output)

    def cli(script, positional=(), predictions=None, expected=0):
        command = [sys.executable, "-I", "-B", str(root / script), *map(str, positional)]
        if predictions is not None:
            command += ["--predictions", str(predictions)]
        proc = subprocess.run(command, capture_output=True, text=True, timeout=60)
        (output / f"{script}-{len(list(output.glob('*.stderr')))}.stderr").write_text(proc.stderr)
        assert proc.returncode == expected, proc.stderr
        return proc

    cli("score.py", ["--check", root / "expected.json"])
    cli("check.py")
    cases = adapter["SCORER"]["load"](root / "cases.json")[0]
    fixture = adapter["SCORER"]["load"](root / "predictions.json")[0]
    changed = {"predictions": {case["id"]: "pending" for case in cases}}
    changed["predictions"].update(E1="allow", N1="deny")
    predictions = output / "synthetic-predictions.json"
    predictions.write_text(json.dumps(changed, indent=2) + "\n")
    scoring = json.loads(cli("score.py", predictions=predictions).stdout)
    reports = []
    for name in ("external1", "external2"):
        cli("replay.py", [args.assembly.resolve(), output / name], predictions)
        reports.append(json.loads((output / name / "report.json").read_text()))
    assert (output / "external1/report.json").read_bytes() == (output / "external2/report.json").read_bytes()
    assert reports[0]["prediction_vs_reference"] == {
        key: value for key, value in scoring.items() if key != "source_sha256"}
    assert reports[0]["checks"]["saved_reference_scoring"] is False
    executable = output / "external1/purpose-native"
    before = hashlib.sha256(executable.read_bytes()).hexdigest()
    payloads = []

    def invoke(data):
        check_lid()
        proc = subprocess.run(["/usr/bin/arch", "-arm64", str(executable)], input=data,
                              capture_output=True, timeout=5)
        check_lid()
        assert proc.returncode == 0 and not proc.stderr
        payloads.append(proc.stdout)
        return proc.stdout

    original = adapter["replay"](cases, fixture, invoke)
    replacement = adapter["replay"](cases, changed, invoke)
    assert payloads[0] != payloads[1]
    changed_ids = sorted(ident for ident in fixture["predictions"]
                         if fixture["predictions"][ident] != changed["predictions"][ident])
    original_rows = {row["id"]: row for row in original["policy_vs_input_prediction"]["cases"]}
    observed_ids = sorted(row["id"] for row in replacement["policy_vs_input_prediction"]["cases"]
                          if row["native_code"] != original_rows[row["id"]]["native_code"])
    assert observed_ids == changed_ids
    for report, count in ((original, 6), (replacement, 14)):
        policy = report["policy_vs_input_prediction"]
        assert not policy["mismatches"]
        assert policy["pending_inputs"] == policy["pending_preserved"] == count
    assert hashlib.sha256(executable.read_bytes()).hexdigest() == before
    # CLI rejection precedes even assembly access, directory creation and linking.
    bad_inputs = ('{"predictions":{"E1":"allow","E1":"deny"}}',
                  '{"predictions":{}}', '{',
                  json.dumps({"predictions": dict(changed["predictions"], E1=None)}))
    for index, raw in enumerate(bad_inputs):
        bad = output / f"bad-{index}.json"
        bad.write_text(raw)
        rejected_output = output / f"rejected-{index}"
        for script, positional in (("score.py", []),
                                   ("replay.py", [output / "absent.s", rejected_output])):
            proc = cli(script, positional, bad, expected=2)
            assert not proc.stdout and "Traceback" not in proc.stderr
            assert not rejected_output.exists()
    summary = {"same_binary_sha256": before, "changed_ids": changed_ids,
               "pending_preserved": [6, 14], "policy_mismatches": [0, 0],
               "external_reports_identical": True, "invalid_cli_checks": 8,
               "report_sha256": hashlib.sha256((output / "external1/report.json").read_bytes()).hexdigest()}
    (output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    check_lid()
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
