"""Deterministic adjudication for the E2E test plan.

Handlers collect observations and evidence; this module is the only place that
decides PASS/FAIL/ERROR/BLOCKED/SKIPPED. It never trusts a handler-provided
status and never calls an agent or an LLM.

Missing or malformed evidence is ERROR (environment/infrastructure), while a
present but wrong element is FAIL (product defect).  This mirrors
scripts/e2e/element_decision.py; the two engines are checked against a shared
hostile-input corpus in test_engine_conformance.py.
"""
import os
import re
import struct
import zlib

PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
BLOCKED = "BLOCKED"
SKIPPED = "SKIPPED"

_RANK = {PASS: 0, FAIL: 1, BLOCKED: 2, ERROR: 3}
SCREENSHOT_SUFFIXES = (".png", ".jpg", ".jpeg")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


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


def _png_nonblank(path, min_width=320, min_height=200, min_unique=16):
    """Return (valid_png, nonblank). A constant/blank image is not evidence."""
    try:
        with open(path, "rb") as f:
            if f.read(8) != PNG_SIGNATURE:
                return False, False
            width = height = 0
            idat = []
            while True:
                head = f.read(8)
                if len(head) != 8:
                    break
                length, kind = struct.unpack(">I4s", head)
                data = f.read(length)
                if len(data) != length:
                    break
                f.read(4)  # CRC
                if kind == b"IHDR":
                    if length < 8:
                        return False, False
                    width, height = struct.unpack(">II", data[:8])
                elif kind == b"IDAT":
                    idat.append(data)
                elif kind == b"IEND":
                    break
    except OSError:
        return False, False
    if not idat or width < min_width or height < min_height:
        return False, False
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error:
        return False, False
    return True, len(set(raw)) >= min_unique


def _check_screenshot(evidence, min_bytes=128):
    """Return (status, detail) for screenshot evidence."""
    saw_valid = False
    saw_blank = False
    for path in _files(evidence):
        if not path.lower().endswith(SCREENSHOT_SUFFIXES):
            continue
        try:
            if os.path.getsize(path) < min_bytes:
                continue
        except OSError:
            continue
        if path.lower().endswith(".png"):
            valid, nonblank = _png_nonblank(path)
            if not valid:
                continue
            saw_valid = True
            if nonblank:
                return PASS, "screenshot elements ok"
            saw_blank = True
            continue
        # JPEG blankness needs a decoder. Without one the file cannot be
        # verified, so fail closed instead of accepting size alone.
        try:
            from PIL import Image
        except ImportError:
            return ERROR, "JPEG screenshot cannot be verified without Pillow"
        try:
            with Image.open(path) as image:
                if image.size[0] < 32 or image.size[1] < 32:
                    continue
                gray = image.convert("L")
                low, high = gray.getextrema()
        except OSError:
            continue
        saw_valid = True
        if high - low < 8:
            saw_blank = True
            continue
        return PASS, "screenshot evidence present"
    if saw_blank:
        return FAIL, "screenshot is blank"
    if saw_valid:
        return PASS, "screenshot evidence present"
    return ERROR, "screenshot missing, unreadable, or too small"


def _named_files(evidence, names):
    wanted = {str(n) for n in names or []}
    return [p for p in _files(evidence) if os.path.basename(p) in wanted or p in wanted]


def _read_text(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as exc:
        return "", str(exc)
    if data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data[:200]:
        try:
            return data.decode("utf-16"), ""
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace"), ""


def _text_has(pattern, text):
    # A malformed pattern must fail the assertion closed, so let re.error
    # propagate to evaluate_assertions, which records ERROR.
    return re.search(pattern, text or "", re.IGNORECASE | re.MULTILINE) is not None


def _check_actual(assertion, actual):
    text = actual or ""
    if not text.strip():
        return ERROR, "actual output is empty"
    patterns = assertion.get("present", [])
    absent = assertion.get("absent", [])
    if not patterns and not absent:
        return ERROR, "assertion declares no output patterns"
    for pattern in patterns:
        if not _text_has(pattern, text):
            return FAIL, "missing expected output element /%s/" % pattern
    for pattern in absent:
        if _text_has(pattern, text):
            return FAIL, "forbidden output element /%s/ present" % pattern
    return PASS, "output elements ok"


def _evidence_paths(assertion, evidence):
    """Resolve declared names strictly; an undeclared list uses all evidence."""
    names = assertion.get("names") or []
    paths = _named_files(evidence, names)
    if names and not paths:
        return [], "declared evidence file missing: %s" % ", ".join(str(n) for n in names)
    if not paths:
        paths = _files(evidence)
    if not paths:
        return [], "no evidence file present"
    return paths, ""


def _check_evidence(assertion, evidence):
    detector = assertion.get("detector", "file_nonempty")
    if detector == "screenshot":
        return _check_screenshot(evidence)
    if detector not in ("file_nonempty", "file_contains"):
        return ERROR, "unknown detector %r" % detector
    paths, missing = _evidence_paths(assertion, evidence)
    if missing:
        return ERROR, missing
    if detector == "file_nonempty":
        saw_file = False
        for path in paths:
            try:
                saw_file = True
                if os.path.getsize(path) > 0:
                    return PASS, "evidence file present"
            except OSError:
                continue
        if saw_file:
            return ERROR, "evidence file is empty"
        return ERROR, "evidence file unreadable"
    patterns = assertion.get("present", [])
    absent = assertion.get("absent", [])
    if not patterns and not absent:
        return ERROR, "file_contains declares no patterns"
    texts = []
    for path in paths:
        text, read_error = _read_text(path)
        if read_error:
            continue
        texts.append((path, text))
    if not texts:
        return ERROR, "evidence file unreadable or missing"
    # A forbidden element anywhere in the declared evidence fails the case;
    # checking only the first matching file would hide contamination.
    for path, text in texts:
        for pattern in absent:
            if _text_has(pattern, text):
                return FAIL, "forbidden file element /%s/ present in %s" % (
                    pattern, os.path.basename(path))
    for path, text in texts:
        if all(_text_has(p, text) for p in patterns):
            return PASS, "evidence %s matched" % os.path.basename(path)
    missing = [p for p in patterns if not any(_text_has(p, t) for _, t in texts)]
    if missing:
        return FAIL, "missing expected file element /%s/" % missing[0]
    return FAIL, "required evidence elements absent"


def evaluate_assertions(case, result):
    """Return (checks, worst_status, reason) for every declared assertion."""
    checks = []
    worst = PASS
    reason = ""
    assertions = case.get("assertions", [])
    if not isinstance(assertions, list):
        return [], ERROR, "assertions must be a list"
    for assertion in assertions:
        if not isinstance(assertion, dict):
            status, detail = ERROR, "assertion is not an object"
            source = ""
        else:
            if assertion.get("required", True) is False:
                continue
            source = assertion.get("source", "actual")
            try:
                for key in ("present", "absent"):
                    if not isinstance(assertion.get(key, []), list):
                        raise ValueError("%s must be a list of regular expressions" % key)
                if source in ("actual", "stdout"):
                    status, detail = _check_actual(assertion, getattr(result, "actual", ""))
                elif source == "evidence":
                    status, detail = _check_evidence(assertion, getattr(result, "evidence", []))
                else:
                    status, detail = ERROR, "unknown assertion source %r" % source
            except Exception as exc:  # fail closed on malformed assertions
                status, detail = ERROR, "assertion evaluation failed: %s" % exc
        checks.append({
            "id": assertion.get("id", "assertion") if isinstance(assertion, dict) else "assertion",
            "source": source,
            "ok": status == PASS,
            "status": status,
            "detail": detail,
        })
        if _RANK[status] > _RANK[worst]:
            worst = status
            reason = detail
    if not checks:
        return [], ERROR, "no required assertions"
    return checks, worst, reason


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
        if proposed in (FAIL, ERROR, BLOCKED, SKIPPED) and not reason:
            return ERROR, "status %s without a reason" % proposed, []
        return proposed, reason, []
    assertions = case.get("assertions", [])
    if not assertions:
        return ERROR, "PASS without declared assertions", []
    if not str(getattr(result, "actual", "")).strip():
        return ERROR, "PASS without an actual result", []
    checks, worst, failure = evaluate_assertions(case, result)
    if worst != PASS:
        return worst, failure, checks
    return PASS, "", checks
