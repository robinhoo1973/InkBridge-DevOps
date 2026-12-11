"""Adjudication rules for the E2E test plan.

Handlers propose a result; this module owns the final decision. A handler may
not turn missing evidence, a missing dependency or a missing fixture into PASS.
"""
import os

PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
BLOCKED = "BLOCKED"
SKIPPED = "SKIPPED"

# Cases whose evidence must include a real screen capture. Others may PASS with
# state/file/API evidence only.
SCREENSHOT_REQUIRED = {"TC-003", "TC-007", "TC-009", "TC-010", "TC-011", "TC-012", "TC-013"}
GUI_PHASES = {2, 5, 6, 7}


def _exists(path):
    try:
        return os.path.exists(path)
    except (TypeError, OSError):
        return False


def _screenshot_ok(evidence):
    for item in evidence:
        p = str(item)
        if p.lower().endswith((".png", ".jpg", ".jpeg")) and _exists(p):
            try:
                if os.path.getsize(p) > 1024:
                    return True
            except OSError:
                pass
    return False


def adjudicate(case, proposed, actual, reason="", evidence=None, fix=""):
    """Return the final status and the reason that forced any downgrade.

    Rules:
    - PASS requires non-empty actual result and at least one existing evidence
      item; GUI cases require a non-trivial screenshot.
    - BLOCKED/FAIL/ERROR require a reason.
    - A handler cannot return PASS when its own required artifact is absent.
    - Unknown status is ERROR, never PASS.
    """
    evidence = list(evidence or [])
    if proposed not in (PASS, FAIL, ERROR, BLOCKED, SKIPPED):
        return ERROR, actual, "invalid status %r" % proposed, fix
    if proposed == PASS:
        if not actual.strip():
            return ERROR, actual, "PASS without an actual result", fix
        if not any(_exists(x) for x in evidence):
            return ERROR, actual, "PASS without existing evidence", fix
        if (case["id"] in SCREENSHOT_REQUIRED or case["phase"] in GUI_PHASES) and not _screenshot_ok(evidence):
            return ERROR, actual, "PASS without a valid screenshot", fix
        return PASS, actual, reason, fix
    if proposed in (FAIL, ERROR, BLOCKED) and not reason.strip():
        return ERROR, actual, "status %s without a reason" % proposed, fix
    return proposed, actual, reason, fix
