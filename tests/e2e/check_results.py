#!/usr/bin/env python3
"""Fail closed on results that were not produced by element adjudication."""
import argparse
import json
import sys
from pathlib import Path

VALID = {"PASS", "FAIL", "ERROR", "BLOCKED", "SKIPPED"}


def latest_results(root: Path) -> Path:
    runs = sorted(p for p in root.glob("*/results.json") if p.is_file())
    if not runs:
        raise SystemExit("no results.json under %s" % root)
    return runs[-1]


def check(doc: dict) -> list[str]:
    errors = []
    results = doc.get("results")
    if not isinstance(results, list):
        return ["results is not a list"]
    if not results:
        return ["results is empty; no cases were executed"]
    for item in results:
        cid = item.get("test_id", "?")
        status = item.get("result")
        if status not in VALID:
            errors.append("%s: invalid result %r" % (cid, status))
            continue
        provenance = item.get("provenance")
        if provenance not in ("release", "test-build"):
            errors.append("%s: invalid provenance %r" % (cid, provenance))
        if provenance == "test-build" and not str(item.get("source_binary", "")).strip():
            errors.append("%s: test-build without source_binary" % cid)
        checks = item.get("assertions")
        if not isinstance(checks, list):
            errors.append("%s: missing assertions array" % cid)
            continue
        if status == "PASS":
            if not checks:
                errors.append("%s: PASS without assertions" % cid)
            elif not all(c.get("ok") is True for c in checks):
                errors.append("%s: PASS with failed assertion" % cid)
        if status in ("FAIL", "ERROR", "BLOCKED") and not str(item.get("failure_reason", "")).strip():
            errors.append("%s: %s without reason" % (cid, status))
        for check_item in checks:
            if check_item.get("ok") not in (True, False):
                errors.append("%s: assertion %r missing ok" % (cid, check_item.get("id")))
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    path = latest_results(Path(args.dir))
    doc = json.loads(path.read_text(encoding="utf-8"))
    errors = check(doc)
    if errors:
        print("RESULT_CHECK FAIL %s" % path)
        for error in errors:
            print("  - " + error)
        return 1
    print("RESULT_CHECK PASS %s (%d cases)" % (path, len(doc["results"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
