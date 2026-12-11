"""Deterministic adjudication for the E2E test plan.

Handlers collect observations and evidence; this module is the only place that
decides PASS/FAIL/ERROR/BLOCKED/SKIPPED. It never trusts a handler-provided
status and never calls an agent or an LLM.
"""
import os
import re

PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
BLOCKED = "BLOCKED"
SKIPPED = "SKIPPED"

SCREENSHOT_SUFFIXES = (".png", ".jpg", ".jpeg")


def _exists(path):
    try:
        return os.path.exists(path)
    except (TypeError, OSError):
        return False


def _files(evidence):
    out = []
    for item in evidence or []:
        p = str(item)
        if _exists(p) and os.path.isfile(p):
            out.append(p)
    return out


def _screenshot_ok(evidence, min_bytes=1024):
    for path in _files(evidence):
        if not path.lower().endswith(SCREENSHOT_SUFFIXES):
            continue
        try:
            if os.path.getsize(path) < min_bytes:
                continue
            # Optional decode check; P1/JPEG remains valid without PIL.
            try:
                from PIL import Image
                with Image.open(path) as image:
                    image.verify()
                    if image.size[0] < 32 or image.size[1] < 32:
                        continue
            except ImportError:
                pass
            return True
        except OSError:
            continue
    return False


def _named_files(evidence, names):
    wanted = {str(n) for n in names or []}
    return [p for p in _files(evidence) if os.path.basename(p) in wanted or p in wanted]


def _text_has(pattern, text):
    try:
        return re.search(pattern, text or "", re.IGNORECASE | re.MULTILINE) is not None
    except re.error:
        return False


def _check_actual(assertion, actual):
    for pattern in assertion.get("present", []):
        if not _text_has(pattern, actual):
            return False, "missing expected output element /%s/" % pattern
    for pattern in assertion.get("absent", []):
        if _text_has(pattern, actual):
            return False, "forbidden output element /%s/ present" % pattern
    return True, "output elements ok"


def _check_evidence(assertion, evidence):
    detector = assertion.get("detector", "file_nonempty")
    if detector == "screenshot":
        ok = _screenshot_ok(evidence)
        return ok, "screenshot %s" % ("present" if ok else "missing or too small")
    if detector == "file_nonempty":
        paths = _named_files(evidence, assertion.get("names", []))
        if not paths:
            paths = _files(evidence)
        ok = any(os.path.getsize(p) > 0 for p in paths)
        return ok, "evidence file %s" % ("present" if ok else "missing/empty")
    if detector == "file_contains":
        patterns = assertion.get("present", [])
        absent = assertion.get("absent", [])
        paths = _named_files(evidence, assertion.get("names", [])) or _files(evidence)
        for path in paths:
            try:
                text = open(path, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if all(_text_has(p, text) for p in patterns) and not any(_text_has(p, text) for p in absent):
                return True, "evidence %s matched" % os.path.basename(path)
        return False, "required evidence elements absent"
    return False, "unknown detector %r" % detector


def evaluate_assertions(case, result):
    """Return assertion checks and the first failure, if any."""
    checks = []
    for assertion in case.get("assertions", []):
        source = assertion.get("source", "actual")
        if source == "actual":
            ok, detail = _check_actual(assertion, getattr(result, "actual", ""))
        elif source == "evidence":
            ok, detail = _check_evidence(assertion, getattr(result, "evidence", []))
        else:
            ok, detail = False, "unknown assertion source %r" % source
        checks.append({"id": assertion.get("id", "assertion"), "source": source, "ok": ok, "detail": detail})
        if not ok:
            return checks, checks[-1]["detail"]
    return checks, ""


def adjudicate(case, result):
    """Return (status, reason, assertion_checks).

    result is a runner.Result-like object with status/actual/reason/evidence/fix.
    A handler's PASS is never accepted without declared, passing assertions.
    """
    proposed = getattr(result, "status", "")
    reason = (getattr(result, "reason", "") or "").strip()
    if proposed not in (PASS, FAIL, ERROR, BLOCKED, SKIPPED):
        return ERROR, "invalid status %r" % proposed, []
    if proposed != PASS:
        if proposed in (FAIL, ERROR, BLOCKED) and not reason:
            return ERROR, "status %s without a reason" % proposed, []
        return proposed, reason, []
    assertions = case.get("assertions", [])
    if not assertions:
        return ERROR, "PASS without declared assertions", []
    checks, failure = evaluate_assertions(case, result)
    if failure:
        return FAIL, failure, checks
    if not str(getattr(result, "actual", "")).strip():
        return ERROR, "PASS without an actual result", checks
    return PASS, "", checks
