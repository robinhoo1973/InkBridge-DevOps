"""Deterministic element checks for full-flow E2E evidence.

The suite may report PASS, but this module never accepts it without declared
assertions.  It only inspects output text, files/logs, and screenshot pixels.
No agent, LLM, or human judgement is involved.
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
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _text_has(pattern, text):
    # A malformed pattern must fail the assertion closed, so let re.error
    # propagate to evaluate_case, which records ERROR for the whole assertion.
    return re.search(pattern, text or "", re.IGNORECASE | re.MULTILINE) is not None


def _check_text(assertion, actual):
    """Check required/forbidden elements in an output string."""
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


def _check_file(assertion, paths):
    """Check elements in at least one existing evidence file."""
    detector = assertion.get("detector", "file_contains")
    if detector not in ("file_contains", "file_nonempty"):
        return ERROR, "unknown file detector %r" % detector
    if not paths:
        return ERROR, "evidence file missing for /%s/" % assertion.get("id", "assertion")
    texts = []
    last = "required evidence elements absent"
    for path in paths:
        if not os.path.isfile(path):
            continue
        if detector == "file_nonempty":
            try:
                if os.path.getsize(path) > 0:
                    return PASS, "evidence file present"
            except OSError:
                continue
            last = "evidence file is empty"
            continue
        text, read_error = _read_text(path)
        if read_error:
            last = "evidence file unreadable: %s" % read_error
            continue
        texts.append((path, text))
    if detector == "file_nonempty":
        return ERROR, last
    if not texts:
        return ERROR, "evidence file unreadable or missing"
    patterns = assertion.get("present", [])
    if not patterns and not assertion.get("absent", []):
        return ERROR, "file_contains declares no patterns"
    # A forbidden element anywhere in the evidence fails the case.
    for path, text in texts:
        for pattern in assertion.get("absent", []):
            if _text_has(pattern, text):
                return FAIL, "forbidden file element /%s/ present in %s" % (
                    pattern, os.path.basename(path))
    for path, text in texts:
        if all(_text_has(pattern, text) for pattern in patterns):
            return PASS, "evidence elements ok in %s" % os.path.basename(path)
    missing = [p for p in patterns if not any(_text_has(p, t) for _, t in texts)]
    if missing:
        return FAIL, "missing expected file element /%s/ in evidence" % missing[0]
    return FAIL, last


def _png_nonblank(path, min_width=320, min_height=200, min_unique=16):
    """Return (valid_png, nonblank). Empty/constant images are blank."""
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


def _check_screenshot(assertion, paths, since=None):
    """Validate screenshot presence, freshness, and non-blank content."""
    if not paths:
        return ERROR, "screenshot evidence missing"
    detector = assertion.get("detector") or "screenshot"
    if detector not in ("screenshot", "screenshot_nonblank"):
        return ERROR, "unknown screenshot detector %r" % detector
    fresh = assertion.get("fresh")
    if fresh is True and since is None:
        return ERROR, "freshness required but the case timestamp is missing or invalid"
    check_fresh = fresh is not False
    saw_valid = False
    saw_blank = False
    for path in paths:
        try:
            if os.path.getsize(path) < 128:
                continue
            if check_fresh and since is not None and os.path.getmtime(path) + 5 < since:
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
            # A constant image is not evidence regardless of detector name.
            saw_blank = True
        else:
            # Non-PNG evidence cannot be checked for blankness. The strict
            # detector must fail closed instead of accepting unknown pixels.
            if detector == "screenshot_nonblank":
                continue
            saw_valid = True
            return PASS, "screenshot evidence present"
    if saw_blank:
        return FAIL, "screenshot is blank"
    if saw_valid:
        return PASS, "screenshot evidence present"
    return ERROR, "screenshot missing, unreadable, stale, or too small"


def evaluate_case(case, actual, resolve, since=None):
    """Return (checks, status, reason) for one suite case.

    resolve(assertion) returns absolute evidence paths for file/log/screenshot
    assertions.  Any missing or unreadable evidence is ERROR; an element that
    is absent/forbidden is FAIL.
    """
    assertions = case.get("assertions") or []
    if not assertions:
        return [], ERROR, "PASS without declared assertions"
    checks = []
    worst = PASS
    reason = ""
    for assertion in assertions:
        if not isinstance(assertion, dict):
            status, detail = ERROR, "assertion is not an object"
            checks.append({
                "id": "assertion", "source": "", "detector": "", "ok": False,
                "status": status, "detail": detail, "evidence": [],
            })
            worst = ERROR
            reason = detail
            continue
        if assertion.get("required", True) is False:
            continue
        source = assertion.get("source", "actual")
        paths = []
        try:
            for key in ("present", "absent"):
                if not isinstance(assertion.get(key, []), list):
                    raise ValueError("%s must be a list of regular expressions" % key)
            if source in ("actual", "stdout"):
                status, detail = _check_text(assertion, actual)
            elif source not in ("file", "log", "evidence", "screenshot"):
                status, detail = ERROR, "unknown assertion source %r" % source
            else:
                paths = resolve(assertion)
                detector = assertion.get("detector", "")
                if source == "screenshot" or detector.startswith("screenshot"):
                    status, detail = _check_screenshot(assertion, paths, since)
                else:
                    status, detail = _check_file(assertion, paths)
        except Exception as exc:  # fail closed on malformed assertions
            paths = []
            status, detail = ERROR, "assertion evaluation failed: %s" % exc
        checks.append({
            "id": assertion.get("id", "assertion"),
            "source": source,
            "detector": assertion.get("detector", ""),
            "ok": status == PASS,
            "status": status,
            "detail": detail,
            "evidence": paths,
        })
        if _RANK[status] > _RANK[worst]:
            worst = status
            reason = detail
    if not checks:
        return [], ERROR, "no required assertions"
    return checks, worst, reason
