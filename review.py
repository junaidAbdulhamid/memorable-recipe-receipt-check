"""Offline metadata comparison for fictional bookstore recipe receipts."""
import json
import re
import sys
from pathlib import Path

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
MAX_BYTES = 262_144
LEVEL = {"MATCH": 0, "REVIEW": 1, "BLOCK": 2}


def require(condition, path):
    if not condition:
        raise ValueError("invalid " + path)


def obj(value, fields, path):
    require(isinstance(value, dict) and value.keys() == set(fields.split()), path)


def token(value, path):
    require(isinstance(value, str) and TOKEN.fullmatch(value) is not None, path)


def contract(data, path):
    require(isinstance(data, dict) and 0 < len(data) <= 64, path)
    for name, item in data.items():
        token(name, path + " field")
        obj(item, "kind unit", path + " definition")
        require(item["kind"] in ("text", "integer", "boolean"), path + " kind")
        token(item["unit"], path + " unit")


def inspect(data):
    obj(data, "current receipts", "document")
    current = data["current"]
    obj(current, "contract evidence_revision recipe", "current")
    token(current["evidence_revision"], "current evidence revision")
    token(current["recipe"], "current recipe")
    contract(current["contract"], "current contract")
    receipts = data["receipts"]
    require(isinstance(receipts, list) and 0 < len(receipts) <= 100, "receipts")
    seen = set()
    results = []
    for receipt in receipts:
        obj(receipt, "id recipe evidence_revision contract", "receipt")
        token(receipt["id"], "receipt id")
        require(receipt["id"] not in seen, "duplicate receipt id")
        seen.add(receipt["id"])
        token(receipt["recipe"], "receipt recipe")
        evidence = receipt["evidence_revision"]
        if evidence is not None:
            token(evidence, "receipt evidence revision")
        recorded = receipt["contract"]
        contract(recorded, "receipt contract")
        reasons = []

        def issue(level, code, field=None):
            item = dict(level=level, code=code)
            if field is not None:
                item["field"] = field
            reasons.append(item)

        if receipt["recipe"] != current["recipe"]:
            issue("BLOCK", "RECIPE_MISMATCH")
        expected = current["contract"]
        for field in sorted(expected.keys() - recorded.keys()):
            issue("BLOCK", "REQUIRED_FIELD_MISSING", field)
        for field in sorted(recorded.keys() - expected.keys()):
            issue("REVIEW", "RECORDED_FIELD_NOT_EXPECTED", field)
        for field in sorted(recorded.keys() & expected.keys()):
            if recorded[field]["kind"] != expected[field]["kind"]:
                issue("BLOCK", "FIELD_KIND_CHANGED", field)
            if recorded[field]["unit"] != expected[field]["unit"]:
                issue("BLOCK", "FIELD_UNIT_CHANGED", field)
        if evidence is None:
            issue("REVIEW", "EVIDENCE_REVISION_MISSING")
        elif evidence != current["evidence_revision"]:
            issue("REVIEW", "EVIDENCE_REVISION_CHANGED")
        status = max((item["level"] for item in reasons), default="MATCH", key=LEVEL.get)
        results.append(dict(id=receipt["id"], status=status, reasons=reasons))
    return {"summary": {status: sum(row["status"] == status for row in results) for status in LEVEL},
            "receipts": results}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Usage: python3 review.py RECEIPTS.json", file=sys.stderr)
        return 2
    try:
        with Path(argv[0]).open("rb") as handle:
            content = handle.read(MAX_BYTES + 1)
        require(len(content) <= MAX_BYTES, "input size")
        data = json.loads(content.decode("utf-8"), object_pairs_hook=unique_object)
        result = inspect(data)
    except (OSError, ValueError, RecursionError) as exc:
        # Do not echo attacker-controlled filenames, raw JSON, or tracebacks.
        reason = str(exc) if type(exc) is ValueError and str(exc).startswith("invalid ") else "unreadable or malformed input"
        print("Receipt error: " + reason, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(bool(result["summary"]["BLOCK"] or result["summary"]["REVIEW"]))


if __name__ == "__main__":
    raise SystemExit(main())
