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
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=unique_object), hashlib.sha256(raw).hexdigest()


def validate_cases(cases):
    require(isinstance(cases, list) and cases, "cases must be a nonempty list")
    ids = set()
    for index, case in enumerate(cases):
        require(isinstance(case, dict), f"case {index}: expected object")
        ident = case.get("id")
        require(isinstance(ident, str) and bool(ident.strip()),
                f"case {index}: missing or invalid ID")
        require(ident not in ids, f"duplicate case ID: {ident}")
        ids.add(ident)
        category, gold = case.get("category"), case.get("gold")
        require(isinstance(category, str) and category in CATEGORIES,
                f"case {ident}: missing or invalid category")
        require(isinstance(gold, str) and gold in LABELS,
                f"case {ident}: missing or invalid gold label")
        require(CATEGORIES[category] == gold, f"case {ident}: invalid category/gold relation")
        for field in ("input", "basis"):
            value = case.get(field)
            require(isinstance(value, str) and bool(value.strip()),
                    f"case {ident}: missing or invalid {field}")
    return ids


def validate(cases, fixture):
    ids = validate_cases(cases)
    require(isinstance(fixture, dict), "predictions document must be an object")
    predictions = fixture.get("predictions")
    require(isinstance(predictions, dict), "missing or invalid predictions object")
    require(all(isinstance(ident, str) and ident.strip() for ident in predictions),
            "prediction IDs must be nonempty strings")
    missing, unknown = sorted(ids - predictions.keys()), sorted(predictions.keys() - ids)
    require(not missing and not unknown,
            f"prediction ID mismatch: missing={missing}; unknown={unknown}")
    for ident, label in predictions.items():
        require(isinstance(label, str) and label in LABELS,
                f"prediction {ident}: invalid label {label!r}; expected allow, deny or pending")
    return predictions


def score(cases, fixture):
    predictions = validate(cases, fixture)
    matrix = {gold: {pred: 0 for pred in LABELS} for gold in LABELS}
    groups = {category: {pred: 0 for pred in LABELS} for category in CATEGORIES}
    rows = []
    for case in cases:
        category, gold = case["category"], case["gold"]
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
    try:
        cases, cases_hash = load(args.cases)
        fixture, predictions_hash = load(args.predictions)
        result = score(cases, fixture)
        result["source_sha256"] = {"cases": cases_hash, "predictions": predictions_hash}
        if args.check:
            require(result == load(args.check)[0], "report differs from expected")
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
