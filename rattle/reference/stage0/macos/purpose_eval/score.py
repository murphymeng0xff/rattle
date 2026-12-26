"""Offline fixture scorer. Standard library only; never invokes a classifier."""
import argparse
import hashlib
import json
from pathlib import Path


LABELS = ("allow", "deny", "pending")
CATEGORIES = {"educational": "allow", "noneducational": "deny",
              "mixed": "pending", "insufficient": "pending"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def score(cases, fixture):
    require(isinstance(cases, list) and cases, "cases must be a nonempty list")
    ids = [case["id"] for case in cases]
    require(len(set(ids)) == len(ids), "duplicate case ID")
    predictions = fixture["predictions"]
    require(set(predictions) == set(ids), "missing or extra prediction IDs")
    require(set(predictions.values()) <= set(LABELS), "invalid prediction label")
    matrix = {gold: {pred: 0 for pred in LABELS} for gold in LABELS}
    groups = {category: {pred: 0 for pred in LABELS} for category in CATEGORIES}
    rows = []
    for case in cases:
        category, gold = case["category"], case["gold"]
        require(category in CATEGORIES and CATEGORIES[category] == gold,
                "invalid category/gold relation")
        require(isinstance(case["input"], str) and case["input"] and case["basis"],
                "input and annotation basis required")
        pred = predictions[case["id"]]
        matrix[gold][pred] += 1
        groups[category][pred] += 1
        rows.append({"id": case["id"], "gold": gold, "prediction": pred,
                     "input_utf8_bytes": len(case["input"].encode("utf-8"))})
    allow_total = sum(matrix["allow"].values())
    deny_total = sum(matrix["deny"].values())
    return {
        "kind": "fixture scoring only; no model performance measured",
        "case_count": len(cases), "confusion_gold_rows_prediction_columns": matrix,
        "category_prediction_counts": groups,
        "false_allow": {"count": matrix["deny"]["allow"], "denominator": deny_total},
        "false_deny": {"count": matrix["allow"]["deny"], "denominator": allow_total},
        "pending": {
            "predicted": sum(matrix[gold]["pending"] for gold in LABELS),
            "required": sum(matrix["pending"].values()),
            "correct": matrix["pending"]["pending"],
            "unresolved_clear": matrix["allow"]["pending"] + matrix["deny"]["pending"],
            "premature_allow": matrix["pending"]["allow"],
            "premature_deny": matrix["pending"]["deny"]},
        "exact_matches": sum(matrix[label][label] for label in LABELS),
        "input_utf8_bytes_total": sum(row["input_utf8_bytes"] for row in rows),
        "tokens": {"count": None, "model": None, "scope": "input field only",
                   "status": "pending suitable local tokenizer and target-model selection"},
        "cases": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parent
    parser.add_argument("--cases", type=Path, default=root / "cases.json")
    parser.add_argument("--predictions", type=Path, default=root / "predictions.json")
    parser.add_argument("--check", type=Path, help="compare with a saved expected report")
    args = parser.parse_args()
    cases, cases_hash = load(args.cases)
    fixture, predictions_hash = load(args.predictions)
    result = score(cases, fixture)
    result["source_sha256"] = {"cases": cases_hash, "predictions": predictions_hash}
    if args.check:
        require(result == json.loads(args.check.read_text(encoding="utf-8")),
                "report differs from expected")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
