"""Offline two-axis synthetic smoke check; never calls a model or native policy."""
import argparse
import copy
import json
import random
import re
import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BLIND = runpy.run_path(str(ROOT.parent / "blind.py"), run_name="art_blind")
SCORER = BLIND["SCORER"]
require, load = SCORER["require"], SCORER["load"]
GRADE_LABELS = ("suitable", "unsuitable", "insufficient")


def grade_score(references, predictions):
    require(isinstance(predictions, dict) and set(predictions) == set(references),
            "grade prediction coverage mismatch")
    require(all(label in GRADE_LABELS for label in predictions.values()),
            "invalid grade prediction label")
    matrix = {label: dict.fromkeys(GRADE_LABELS, 0) for label in GRADE_LABELS}
    for ident, reference in references.items():
        matrix[reference["label"]][predictions[ident]] += 1
    return {"kind": "synthetic fixture only; pending teacher review",
            "case_count": len(references),
            "confusion_reference_rows_prediction_columns": matrix,
            "exact_matches": sum(matrix[label][label] for label in GRADE_LABELS)}


def rejected(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("invalid input was accepted")


def check():
    cases, _ = load(ROOT / "cases.json")
    grades, _ = load(ROOT / "grade_references.json")
    fixture, _ = load(ROOT / "fixed_predictions.json")
    ids = SCORER["validate_cases"](cases)
    references = grades["references"]
    require(set(references) == ids, "grade reference coverage mismatch")
    require(grades["status"] == "synthetic references pending teacher review; not product rules",
            "reference status must remain explicit")
    for case in cases:
        require(set(case) == {"id", "input", "category", "gold", "basis"},
                "unexpected case fields")
        require(re.fullmatch(r"s[0-9]{2}", case["id"]), "use neutral sequential source IDs")
        require(not re.search(r"\bs[0-9]{2}\b|allow|deny|pending|suitable|unsuitable|insufficient|gold|basis|参考标签|标注理由",
                              case["input"], re.IGNORECASE), "possible input answer/identifier leak")
        reference = references[case["id"]]
        require(set(reference) == {"grade", "label", "basis"}, "unexpected grade fields")
        require(reference["label"] in GRADE_LABELS and bool(reference["basis"]),
                "invalid grade reference")
        require(reference["grade"] in (None, "2", "7", "11"), "unexpected grade")
    original, _ = load(ROOT.parent / "cases.json")
    require(not ({case["input"] for case in cases} & {case["input"] for case in original}),
            "holdout duplicates an original input")
    SCORER["validate"](cases, fixture["purpose"])
    grade_score(references, fixture["grade"])
    require(set(fixture["purpose"]["predictions"].values()) == {"pending"}
            and set(fixture["grade"].values()) == {"insufficient"},
            "smoke predictions must remain constant and independent of references")

    def experiment():
        # Seeded opaque IDs are for a reproducibility smoke test, not secrecy.
        rows, mapping = BLIND["export"](cases, random.Random(20261227))
        BLIND["verify"](cases, rows, mapping)
        purpose_blind = {"predictions": {
            ident: fixture["purpose"]["predictions"][source] for ident, source in mapping.items()}}
        grade_blind = {ident: fixture["grade"][source] for ident, source in mapping.items()}
        purpose = BLIND["rejoin"](cases, rows, mapping, purpose_blind)
        grade = {mapping[ident]: label for ident, label in grade_blind.items()}
        report = {"kind": "synthetic fixed predictions; NOT actual model results",
                  "purpose": SCORER["score"](cases, purpose),
                  "grade": grade_score(references, grade),
                  "measurement": BLIND["measure"](cases, rows)}
        return rows, mapping, purpose_blind, grade_blind, report

    first = experiment()
    require(first == experiment(), "repeat experiment differs")
    require(first[4]["purpose"]["exact_matches"] == 3, "unexpected purpose fixture score")
    require(first[4]["grade"]["exact_matches"] == 3, "unexpected grade fixture score")
    rows, mapping = first[:2]
    polluted = copy.deepcopy(rows)
    polluted[0]["gold"] = "allow"
    rejected(lambda: BLIND["verify"](cases, polluted, mapping))
    polluted = copy.deepcopy(rows)
    polluted[0]["input"] += " " + cases[0]["basis"]
    rejected(lambda: BLIND["verify"](cases, polluted, mapping))
    polluted = copy.deepcopy(rows)
    polluted[0]["id"] = "educational_allow_s01"
    rejected(lambda: BLIND["verify"](cases, polluted, mapping))
    rejected(lambda: grade_score(references, {}))
    bad_grade = dict(fixture["grade"], s01="allow")
    rejected(lambda: grade_score(references, bad_grade))
    return first


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="preserve smoke artifacts in a NEW directory")
    args = parser.parse_args()
    rows, mapping, purpose, grade, report = check()
    if args.output:
        args.output.mkdir(mode=0o700)
        for name, value in (("input.json", rows), ("mapping.json", mapping),
                            ("synthetic_purpose_predictions.json", purpose),
                            ("synthetic_grade_predictions.json", grade), ("report.json", report)):
            with (args.output / name).open("xb") as output:
                output.write(BLIND["encode"](value))
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
