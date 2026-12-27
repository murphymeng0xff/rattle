"""Offline blinded teacher questionnaire and independent two-axis review entry point."""
import argparse
import re
import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BLIND = runpy.run_path(str(ROOT.parent / "blind.py"), run_name="review_blind")
load, require, encode = BLIND["load"], BLIND["require"], BLIND["encode"]
GUIDANCE = {
    "instructions": "仅根据每题合成描述独立标注两个维度；不要推测缺失内容或查阅参考答案、映射及他人答卷。所有判断待教师复核，不构成产品规则。",
    "purpose": {
        "educational": "所述使用具有明确学习目标、教学、练习或反馈等教育用途证据。",
        "noneducational": "所述使用明确为非教育用途，例如仅为休闲娱乐；不意味着内容有害或没有艺术价值。",
        "mixed": "教育与其他用途并存，而观看范围或主用途未能确定。",
        "insufficient": "所述内容或使用目标不足以判断用途；不要仅凭标题、艺术类型或学校场所判断。"
    },
    "grade": {
        "suitable": "就所述目标年级、任务难度、内容与支持措施，有足够证据支持当前用法适宜。",
        "unsuitable": "有具体证据说明当前用法与目标年级不匹配；不是对整个艺术类别的一般评级。",
        "insufficient": "目标年级、内容、难度或支持信息不足以判断当前用法适宜性。"
    },
    "independence": "教育用途与年级适宜性分别判断，不能互相替代；娱乐也可能适宜，教育活动也可能不适宜。用途不明不必令适宜性也不明，反之亦然。"
}


def validate_packet(packet):
    require(isinstance(packet, dict) and set(packet) == {"guidance", "items"},
            "questionnaire must contain only guidance and items")
    require(packet["guidance"] == GUIDANCE, "unexpected questionnaire guidance")
    rows = packet["items"]
    require(isinstance(rows, list) and bool(rows), "questionnaire items must be nonempty")
    ids = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"id", "input"},
                "questionnaire items must contain only id and input")
        ident = row["id"]
        require(isinstance(ident, str) and re.fullmatch(r"item_[0-9a-f]{32}", ident),
                "questionnaire requires opaque blind IDs")
        require(ident not in ids, "duplicate questionnaire ID")
        require(isinstance(row["input"], str) and bool(row["input"].strip()), "empty input")
        ids.add(ident)
    return ids


def validate_answers(packet, document):
    ids = validate_packet(packet)
    require(isinstance(document, dict) and set(document) == {"answers"},
            "answer document must contain only answers")
    rows = document["answers"]
    require(isinstance(rows, list), "answers must be a list")
    result = {}
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"id", "purpose", "grade"},
                "answer rows must contain only id, purpose and grade")
        ident = row["id"]
        require(isinstance(ident, str) and ident in ids, "unknown answer ID")
        require(ident not in result, "duplicate answer ID")
        for axis in ("purpose", "grade"):
            label = row[axis]
            require(isinstance(label, str) and label in GUIDANCE[axis],
                    f"invalid {axis} label for {ident}")
        result[ident] = row
    require(set(result) == ids, "incomplete answer ID coverage")
    return result


def compare(packet, left, right):
    left, right = validate_answers(packet, left), validate_answers(packet, right)
    report = {"kind": "pairwise annotation agreement only; not accuracy or adjudication"}
    for axis in ("purpose", "grade"):
        differences = [{"id": row["id"], "left": left[row["id"]][axis],
                        "right": right[row["id"]][axis]}
                       for row in packet["items"]
                       if left[row["id"]][axis] != right[row["id"]][axis]]
        report[axis] = {"denominator": len(left), "agreement_count": len(left) - len(differences),
                        "disagreement_count": len(differences), "disagreements": differences}
    return report


def export(blind_directory, output):
    # Only this preparer step reads private references/mapping, for existing
    # blind-boundary verification. Neither is copied into the reviewer packet.
    cases, _ = load(ROOT / "cases.json")
    rows, _ = load(blind_directory / "input.json")
    mapping, _ = load(blind_directory / "mapping.json")
    BLIND["verify"](cases, rows, mapping)
    packet = {"guidance": GUIDANCE, "items": rows}
    validate_packet(packet)
    blank = {"answers": [{"id": row["id"], "purpose": None, "grade": None} for row in rows]}
    output.mkdir(mode=0o700)
    for name, value in (("questionnaire.json", packet), ("blank_answers.json", blank)):
        with (output / name).open("xb") as target:
            target.write(encode(value))
    return {"kind": "blinded synthetic questionnaire; no reference answers exported",
            "item_count": len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    prep = sub.add_parser("export")
    prep.add_argument("blind_directory", type=Path)
    prep.add_argument("output", type=Path, help="new directory; existing files are never overwritten")
    validate = sub.add_parser("validate")
    validate.add_argument("questionnaire", type=Path)
    validate.add_argument("answers", type=Path)
    pair = sub.add_parser("compare")
    pair.add_argument("questionnaire", type=Path)
    pair.add_argument("left", type=Path)
    pair.add_argument("right", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "export":
            result = export(args.blind_directory, args.output)
        else:
            packet, _ = load(args.questionnaire)
            if args.mode == "validate":
                answers, _ = load(args.answers)
                result = {"validated_count": len(validate_answers(packet, answers))}
            else:
                left, _ = load(args.left)
                right, _ = load(args.right)
                result = compare(packet, left, right)
        print(encode(result).decode("utf-8"), end="")
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
