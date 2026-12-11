#!/usr/bin/env python3
"""Fail closed on a report that was not produced by element adjudication."""
import argparse
import json
import os

PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
BLOCKED = "BLOCKED"
SKIPPED = "SKIPPED"
STATUSES = (PASS, FAIL, ERROR, BLOCKED, SKIPPED)
FAIL_PHASES = {"FAIL", "ERROR", "TIMEOUT", "CANCELLED"}


def fail(message):
    raise SystemExit(message)


def require(condition, message):
    if not condition:
        fail(message)


def rel_safe(root, path):
    target = os.path.abspath(os.path.join(root, path))
    try:
        return os.path.commonpath([root, target]) == root
    except ValueError:
        return False


def expected_top(cases, phases):
    if any(c["verdict"] == ERROR for c in cases):
        return ERROR
    if any(c["verdict"] == FAIL for c in cases):
        return FAIL
    if any(p.get("status") in FAIL_PHASES for p in phases):
        return FAIL
    if any(c["verdict"] == BLOCKED for c in cases):
        return BLOCKED
    if not cases or not any(c["verdict"] == PASS for c in cases):
        return ERROR
    return PASS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    root = os.path.abspath(args.dir)
    path = os.path.join(root, "results.json")
    require(os.path.isfile(path), "missing results.json: %s" % path)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as exc:
        fail("invalid results.json: %s" % exc)

    provenance = doc.get("provenance")
    require(provenance in ("release", "test-build"),
            "results.json has missing/invalid provenance %r" % provenance)
    verdict = doc.get("verdict")
    require(verdict in STATUSES, "results.json has invalid verdict %r" % verdict)
    cases = doc.get("cases")
    phases = doc.get("phases") or []
    require(isinstance(cases, list), "results.json cases must be a list")
    require(bool(doc.get("suite")), "results.json has no suite")
    require(bool(cases), "results.json has no cases")

    for case in cases:
        require(isinstance(case, dict), "case entry is not an object")
        name = case.get("name") or "<unnamed>"
        case_verdict = case.get("verdict")
        require(case_verdict in STATUSES, "%s: invalid verdict %r" % (name, case_verdict))
        reason = str(case.get("reason") or "").strip()
        if case_verdict in (FAIL, ERROR, BLOCKED, SKIPPED):
            require(reason, "%s: %s without a reason" % (name, case_verdict))
        if case_verdict == PASS:
            assertions = case.get("assertions")
            require(isinstance(assertions, list) and assertions,
                    "%s: PASS without assertions" % name)
            for assertion in assertions:
                require(isinstance(assertion, dict), "%s: assertion is not an object" % name)
                require(bool(assertion.get("id")), "%s: assertion has no id" % name)
                require(bool(assertion.get("source")), "%s: assertion has no source" % name)
                require(assertion.get("ok") is True,
                        "%s: PASS contains a failed assertion %s" % (name, assertion.get("id")))
                require(bool(str(assertion.get("detail") or "").strip()),
                        "%s: assertion has no detail" % name)
                for evidence in assertion.get("evidence", []):
                    require(rel_safe(root, evidence), "%s: unsafe evidence path %r" % (name, evidence))
                    require(os.path.isfile(os.path.join(root, evidence)),
                            "%s: missing evidence %s" % (name, evidence))
        else:
            assertions = case.get("assertions") or []
            require(isinstance(assertions, list), "%s: assertions must be a list" % name)
            for assertion in assertions:
                require(isinstance(assertion, dict), "%s: assertion is not an object" % name)
                require("ok" in assertion, "%s: assertion has no result" % name)

    for shot in doc.get("screenshots", []):
        require(rel_safe(root, shot), "unsafe screenshot path %r" % shot)
        require(os.path.isfile(os.path.join(root, shot)), "missing screenshot %s" % shot)

    expected = expected_top(cases, phases)
    require(verdict == expected,
            "top-level verdict %s does not match adjudicated cases (%s)" % (verdict, expected))
    verdict_path = os.path.join(root, "verdict")
    if os.path.isfile(verdict_path):
        try:
            with open(verdict_path, encoding="utf-8", errors="replace") as f:
                file_verdict = f.read().strip()
        except OSError as exc:
            fail("invalid verdict file: %s" % exc)
        require(file_verdict == verdict,
                "verdict file %r does not match results.json verdict %s" % (file_verdict, verdict))
    print("report adjudication ok: %s" % verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
