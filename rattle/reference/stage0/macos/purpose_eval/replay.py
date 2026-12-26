"""Replay ID-keyed fixed predictions through the retained ARM64 Rattle export."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess as sp


ROOT = Path(__file__).resolve().parent
SCORER = runpy.run_path(str(ROOT / "score.py"), run_name="fixture_scorer")
PIPELINE = runpy.run_path(str(ROOT.parent / "test.py"), run_name="native_helpers")
require = SCORER["require"]
PURPOSE = {"allow": 1, "deny": 2, "pending": 0}
RESULT = {0: "allow", 1: "deny", 2: "preserve", 3: "pending", 4: "unsupported"}
ASSEMBLY_SHA256 = "6e38420d8ea2c7687d637ed7a4fbfa9bd103567e4e8477d37d91a81362a6598b"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(cases, fixture, invoke):
    # Reuse validation and prediction-vs-reference accounting without relabeling.
    scoring = SCORER["score"](cases, fixture)
    ids = sorted(fixture["predictions"])
    predictions = fixture["predictions"]
    actual = invoke(bytes(value for ident in ids
                          for value in (7, PURPOSE[predictions[ident]])))
    require(len(actual) == len(ids), "native result count differs from case count")
    rows = []
    for ident, code in zip(ids, actual):
        require(code in RESULT, "unknown native result code")
        pred = predictions[ident]
        rows.append({"id": ident, "app": 7, "purpose": PURPOSE[pred],
                     "prediction": pred, "native_code": code,
                     "policy_output": RESULT[code], "matches_prediction": RESULT[code] == pred})
    return {"prediction_vs_reference": scoring,
            "prediction_reference_difference_ids": sorted(
                row["id"] for row in scoring["cases"] if row["gold"] != row["prediction"]),
            "policy_vs_input_prediction": {
                "case_count": len(rows),
                "mismatches": [row["id"] for row in rows if not row["matches_prediction"]],
                "pending_inputs": sum(row["prediction"] == "pending" for row in rows),
                "pending_preserved": sum(row["prediction"] == "pending" and
                                         row["policy_output"] == "pending" for row in rows),
                "cases": rows}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assembly", type=Path, help="retained validated education/generated.s")
    parser.add_argument("output", type=Path, help="new evidence directory")
    parser.add_argument("--cases", type=Path, default=ROOT / "cases.json")
    parser.add_argument("--predictions", type=Path, default=ROOT / "predictions.json")
    args = parser.parse_args()
    check_lid, run = PIPELINE["check_lid"], PIPELINE["run"]
    check_lid()
    # Validate external output before artifacts, compilation or native calls.
    try:
        cases, cases_hash = SCORER["load"](args.cases)
        fixture, predictions_hash = SCORER["load"](args.predictions)
        scoring = SCORER["score"](cases, fixture)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    assembly, output = args.assembly.resolve(), args.output.resolve()
    require(digest(assembly) == ASSEMBLY_SHA256, "not the retained validated education assembly")
    require((assembly.parent / "main.rt").read_bytes() ==
            (ROOT.parent / "education.rt").read_bytes(), "retained source differs from education.rt")
    # Reject invalid fixtures before creating artifacts or invoking native code.
    saved_reference = (args.cases.resolve() == ROOT / "cases.json" and
                       args.predictions.resolve() == ROOT / "predictions.json")
    if saved_reference:
        expected = SCORER["load"](ROOT / "expected.json")[0]
        expected.pop("source_sha256")
        require(scoring == expected, "reference scoring differs from saved fixture")
    output.mkdir()
    os.environ["TMPDIR"] = str(output)
    run(output, "link", ["/usr/bin/clang", "-arch", "arm64", "-Wall", "-Wextra", "-Werror",
                        str(ROOT / "native.c"), str(assembly), "-o", "purpose-native"], timeout=30)
    fmt = run(output, "format", ["/usr/bin/file", "purpose-native"])
    require("Mach-O 64-bit executable arm64" in fmt, "wrong host format")
    symbols = run(output, "symbols", ["/usr/bin/nm", "-n", "purpose-native"])
    require(" T _education" in symbols, "missing defined education symbol")
    code = run(output, "code", ["/usr/bin/otool", "-tvV", "purpose-native"])
    require("\tbl\t_education" in code, "missing direct call to education")
    executable = output / "purpose-native"
    before = digest(executable)

    def invoke(data):
        check_lid()
        proc = sp.run(["/usr/bin/arch", "-arm64", str(executable)], input=data,
                      capture_output=True, timeout=5)
        check_lid()
        require(proc.returncode == 0 and not proc.stderr, "native transport failed")
        return proc.stdout

    report = replay(cases, fixture, invoke)
    require(replay(list(reversed(cases)), fixture, invoke)["policy_vs_input_prediction"] ==
            report["policy_vs_input_prediction"], "case order changed ID correlation")
    shuffled = dict(fixture, predictions=dict(reversed(list(fixture["predictions"].items()))))
    require(replay(cases, shuffled, invoke) == report, "prediction order changed ID correlation")
    # Independent ABI boundaries, not classifier labels or product defaults.
    boundaries = [(7, 0, 3), (7, 1, 0), (7, 2, 1), (7, 3, 4), (7, 255, 4),
                  (0, 0, 2), (9, 1, 2), (255, 255, 2)]
    actual = invoke(bytes(value for app, purpose, _ in boundaries for value in (app, purpose)))
    require(actual == bytes(expected for _, _, expected in boundaries), "ABI boundary mismatch")
    require(invoke(b"") == b"", "empty stream produced a decision")
    check_lid()
    truncated = sp.run(["/usr/bin/arch", "-arm64", str(executable)], input=b"\x07",
                       capture_output=True, timeout=5)
    check_lid()
    require(truncated.returncode == 5 and not truncated.stdout and not truncated.stderr,
            "truncated pair produced a decision")
    report["abi_boundaries"] = [{"app": app, "purpose": purpose, "native_code": result,
                                 "policy_output": RESULT[result]}
                                for app, purpose, result in boundaries]
    require(not report["policy_vs_input_prediction"]["mismatches"], "policy differs from prediction")
    pending = sum(label == "pending" for label in fixture["predictions"].values())
    require(report["policy_vs_input_prediction"]["pending_inputs"] == pending and
            report["policy_vs_input_prediction"]["pending_preserved"] == pending,
            "pending was collapsed")
    require(digest(executable) == before and digest(assembly) == ASSEMBLY_SHA256,
            "native artifacts changed during replay")
    report["source_sha256"] = {"cases": cases_hash, "predictions": predictions_hash,
                               "assembly": ASSEMBLY_SHA256,
                               "rattle_source": digest(ROOT.parent / "education.rt"),
                               "native_host_source": digest(ROOT / "native.c")}
    report["checks"] = {"reversed_cases": True, "reversed_predictions": True,
                        "direct_arm64_call": True, "abi_boundaries": len(boundaries),
                        "saved_reference_scoring": saved_reference, "empty_and_truncated_stream": True}
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
