"""Retained synthetic double-review smoke test; no teachers or models contacted."""
import argparse
import copy
import json
import runpy
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REVIEW = runpy.run_path(str(ROOT / "review.py"), run_name="review_checks")
encode, load = REVIEW["encode"], REVIEW["load"]


def rejects(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("invalid review input was accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blind_directory", type=Path)
    parser.add_argument("output", type=Path, help="new directory under an authorized temporary parent")
    args = parser.parse_args()
    before = {name: (ROOT / name).read_bytes()
              for name in ("cases.json", "grade_references.json", "fixed_predictions.json")}
    args.output.mkdir(mode=0o700)

    def cli(*arguments, ok=True):
        process = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "review.py"),
                                  *map(str, arguments)], capture_output=True, text=True, timeout=10)
        assert process.returncode == (0 if ok else 2), process.stderr
        if not ok:
            assert not process.stdout and "Traceback" not in process.stderr
            return None
        return json.loads(process.stdout)

    packet_dir = args.output / "packet"
    summary = cli("export", args.blind_directory, packet_dir)
    assert summary["item_count"] == 12
    packet_path = packet_dir / "questionnaire.json"
    packet, _ = load(packet_path)
    original_rows, _ = load(args.blind_directory / "input.json")
    assert packet == {"guidance": REVIEW["GUIDANCE"], "items": original_rows}
    assert {path.name for path in packet_dir.iterdir()} == {"questionnaire.json", "blank_answers.json"}
    assert packet_dir.stat().st_mode & 0o777 == 0o700
    cli("validate", packet_path, packet_dir / "blank_answers.json", ok=False)
    packet_before = {path.name: path.read_bytes() for path in packet_dir.iterdir()}
    cli("export", args.blind_directory, packet_dir, ok=False)
    assert packet_before == {path.name: path.read_bytes() for path in packet_dir.iterdir()}

    # Deliberately synthetic labels cycle independently of scenario text and
    # source annotations. Differences are introduced by position, never gold.
    purposes = tuple(REVIEW["GUIDANCE"]["purpose"])
    grades = tuple(REVIEW["GUIDANCE"]["grade"])
    left = {"answers": [{"id": row["id"], "purpose": purposes[index % len(purposes)],
                         "grade": grades[index % len(grades)]}
                        for index, row in enumerate(packet["items"])]}
    right = copy.deepcopy(left)
    for index in (0, 1):
        right["answers"][index]["purpose"] = purposes[(index + 1) % len(purposes)]
    for index in (1, 2, 3):
        right["answers"][index]["grade"] = grades[(index + 1) % len(grades)]
    right["answers"].reverse()  # Matching must use IDs, not row order.
    for name, document in (("synthetic_left.json", left), ("synthetic_right.json", right)):
        (args.output / name).write_bytes(encode(document))
        assert cli("validate", packet_path, args.output / name) == {"validated_count": 12}
    comparison = ("compare", packet_path, args.output / "synthetic_left.json",
                  args.output / "synthetic_right.json")
    report = cli(*comparison)
    assert report == cli(*comparison) == REVIEW["compare"](packet, left, right)
    for axis, positions, agreements in (("purpose", (0, 1), 10), ("grade", (1, 2, 3), 9)):
        result = report[axis]
        assert result["denominator"] == 12 and result["agreement_count"] == agreements
        assert result["disagreement_count"] == len(positions)
        assert [row["id"] for row in result["disagreements"]] == [
            packet["items"][index]["id"] for index in positions]
    identical = REVIEW["compare"](packet, left, left)
    assert all(identical[axis]["agreement_count"] == 12 for axis in ("purpose", "grade"))

    invalid = []
    missing = copy.deepcopy(left)
    missing["answers"].pop()
    invalid.append(missing)
    duplicate = copy.deepcopy(left)
    duplicate["answers"][-1] = duplicate["answers"][0]
    invalid.append(duplicate)
    for field, value in (("id", "item_" + "0" * 32), ("purpose", "allow"),
                         ("grade", "educational"), ("grade", None), ("purpose", []),
                         ("basis", "hidden annotation")):
        changed = copy.deepcopy(left)
        changed["answers"][0][field] = value
        invalid.append(changed)
    for document in invalid:
        rejects(lambda: REVIEW["validate_answers"](packet, document))
        (args.output / "invalid.json").write_bytes(encode(document))
        cli("validate", packet_path, args.output / "invalid.json", ok=False)
    polluted = copy.deepcopy(packet)
    polluted["items"][0]["gold"] = "allow"
    rejects(lambda: REVIEW["validate_packet"](polluted))
    polluted = copy.deepcopy(packet)
    polluted["items"][0]["id"] = "educational_s01"
    rejects(lambda: REVIEW["validate_packet"](polluted))
    polluted = copy.deepcopy(packet)
    polluted["items"][-1] = polluted["items"][0]
    rejects(lambda: REVIEW["validate_packet"](polluted))
    duplicate_json = args.output / "duplicate_keys.json"
    duplicate_json.write_text('{"answers": [], "answers": []}', encoding="utf-8")
    cli("validate", packet_path, duplicate_json, ok=False)
    assert before == {name: (ROOT / name).read_bytes() for name in before}
    (args.output / "synthetic_disagreement_report.json").write_bytes(encode(report))
    print("PASS: blinded packet, complete unique IDs, both label sets, independent denominators, repeatable disagreement report, unchanged references")
    print(encode(report).decode("utf-8"), end="")


if __name__ == "__main__":
    main()
