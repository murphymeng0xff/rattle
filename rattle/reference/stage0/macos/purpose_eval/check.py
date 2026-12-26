"""Focused offline checks of the scorer; no model, export or prior suite runs."""
import copy
import runpy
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


rejects(cases + [cases[0]], fixture, "duplicate case ID")
missing = copy.deepcopy(fixture)
del missing["predictions"]["E1"]
rejects(cases, missing, "missing or extra prediction IDs")
extra = copy.deepcopy(fixture)
extra["predictions"]["EXTRA"] = "allow"
rejects(cases, extra, "missing or extra prediction IDs")
invalid = copy.deepcopy(fixture)
invalid["predictions"]["E1"] = "unknown"
rejects(cases, invalid, "invalid prediction label")
bad_gold = copy.deepcopy(cases)
bad_gold[0]["gold"] = "deny"
rejects(bad_gold, fixture, "invalid category/gold relation")
print("PASS: known matrix, separate error/pending accounting, ordering and 5 invalid-input checks")
