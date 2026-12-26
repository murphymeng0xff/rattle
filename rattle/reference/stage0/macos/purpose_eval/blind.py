"""Offline blind export, verification and prediction rejoin; no classifier calls."""
import argparse
import json
import random
import re
import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SCORER = runpy.run_path(str(ROOT / "score.py"), run_name="blind_scorer")
load, require = SCORER["load"], SCORER["require"]
validate_cases, validate = SCORER["validate_cases"], SCORER["validate"]


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def export(cases, rng=None):
    validate_cases(cases)
    rng = rng if rng is not None else random.SystemRandom()
    shuffled = list(cases)
    rng.shuffle(shuffled)
    rows, mapping = [], {}
    for case in shuffled:
        ident = "item_" + format(rng.getrandbits(128), "032x")
        while ident in mapping:
            ident = "item_" + format(rng.getrandbits(128), "032x")
        rows.append({"id": ident, "input": case["input"]})
        mapping[ident] = case["id"]
    verify(cases, rows, mapping)
    return rows, mapping


def verify(cases, rows, mapping):
    original_ids = validate_cases(cases)
    require(isinstance(rows, list) and len(rows) == len(cases),
            "blind row count mismatch")
    require(isinstance(mapping, dict), "mapping must be an object")
    require(all(isinstance(value, str) for value in mapping.values()),
            "mapping values must be case IDs")
    require(len(mapping) == len(cases) and set(mapping.values()) == original_ids,
            "mapping must cover original IDs exactly once")
    by_id, seen = {case["id"]: case for case in cases}, set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"id", "input"},
                "blind rows must contain only id and input")
        ident = row["id"]
        require(isinstance(ident, str) and re.fullmatch(r"item_[0-9a-f]{32}", ident),
                "invalid opaque ID")
        require(ident not in seen, "duplicate blind ID")
        seen.add(ident)
        require(ident in mapping, "unmapped blind ID")
        require(row["input"] == by_id[mapping[ident]]["input"],
                "blind input differs from mapped original")
    require(seen == set(mapping), "mapping contains unknown blind IDs")


def rejoin(cases, rows, mapping, fixture):
    verify(cases, rows, mapping)
    # Reuse the scorer's exact prediction coverage and label validation on a
    # private view with opaque IDs; no invented predictions are needed.
    by_id = {case["id"]: case for case in cases}
    private_cases = [dict(by_id[mapping[row["id"]]], id=row["id"]) for row in rows]
    predictions = validate(private_cases, fixture)
    result = {"predictions": {mapping[ident]: value for ident, value in predictions.items()}}
    validate(cases, result)
    return result


def measure(cases, rows):
    return {
        "case_count": len(rows),
        "input_utf8_bytes_total": sum(len(row["input"].encode("utf-8")) for row in rows),
        "blind_json_utf8_bytes": len(encode(rows)),
        "source_json_utf8_bytes_canonical": len(encode(cases)),
        "actual_input_tokens": None,
        "actual_output_tokens": None,
        "status": "not measured; no model call or target tokenizer",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("export", "verify", "rejoin"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--cases", type=Path, default=ROOT / "cases.json")
    parser.add_argument("--predictions", type=Path)
    args = parser.parse_args()
    try:
        cases, _ = load(args.cases)
        if args.mode == "export":
            require(args.predictions is None, "export does not accept predictions")
            rows, mapping = export(cases)
            # A fresh directory avoids overwriting an existing experiment.
            args.directory.mkdir(mode=0o700)
            for name, value in (("input.json", rows), ("mapping.json", mapping),
                                ("measurement.json", measure(cases, rows))):
                with (args.directory / name).open("xb") as output:
                    output.write(encode(value))
        else:
            rows, _ = load(args.directory / "input.json")
            mapping, _ = load(args.directory / "mapping.json")
            verify(cases, rows, mapping)
            if args.mode == "rejoin":
                require(args.predictions is not None, "rejoin requires --predictions")
                fixture, _ = load(args.predictions)
                print(encode(rejoin(cases, rows, mapping, fixture)).decode("utf-8"), end="")
                return
            require(args.predictions is None, "use rejoin to validate predictions")
        print(json.dumps(measure(cases, rows), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
