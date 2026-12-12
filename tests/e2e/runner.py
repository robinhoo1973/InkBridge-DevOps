#!/usr/bin/env python3
"""Case-oriented E2E runner for the InkBridge test plan.

Each case writes its own result, evidence and diagnostics. Cases can be
selected individually; dependencies are executed first. Cases that require a
real WeRead account, Amazon login, or GUI selectors the product does not expose
are returned as BLOCKED, never PASS.

Examples:
  python3 tests/e2e/runner.py --list
  python3 tests/e2e/runner.py --case TC-001
  python3 tests/e2e/runner.py --phase 1 --report-dir reports/test-plan/local
  python3 tests/e2e/runner.py --all --kindle-root /media/runner/Kindle
"""
import argparse
import base64
import datetime
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

from decision import adjudicate

ROOT = Path(__file__).resolve().parents[2]
PLAN = Path(__file__).with_name("plan.json")
IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_ERROR = "ERROR"
STATUS_BLOCKED = "BLOCKED"
STATUS_SKIP = "SKIPPED"


def _terminate(signum, _frame):
    """Turn SIGTERM/SIGINT into SystemExit so the finally block can render."""
    raise SystemExit(128 + signum)


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_plan():
    with open(PLAN, encoding="utf-8") as f:
        return json.load(f)["cases"]


class Env:
    def __init__(self, args, run_dir):
        self.args = args
        self.run_dir = run_dir
        self.platform = platform.system()
        self.home = Path(args.home or (run_dir / "home"))
        self.home.mkdir(parents=True, exist_ok=True)
        self.app_bin = None
        self.app_process = None
        self.kindle_root = args.kindle_root or os.environ.get("KINDLE_ROOT")
        self.install_log = run_dir / "install.log"
        self.diagnostics = run_dir / "environment.txt"
        self.screenshot_path = None
        self.write_diagnostics()

    def write_diagnostics(self):
        lines = [
            "time=%s" % now(),
            "platform=%s" % self.platform,
            "release=%s" % platform.release(),
            "machine=%s" % platform.machine(),
            "python=%s" % sys.version.replace("\n", " "),
            "cwd=%s" % os.getcwd(),
            "home=%s" % self.home,
            "kindle_root=%s" % (self.kindle_root or ""),
            "WEREAD_CREDENTIALS_B64=%s" % ("set" if os.environ.get("WEREAD_CREDENTIALS_B64") else "unset"),
        ]
        for cmd in ("git", "go", "curl"):
            path = shutil.which(cmd)
            lines.append("%s=%s" % (cmd, path or "missing"))
        if IS_LINUX:
            for cmd in ("Xvfb", "xdotool", "import", "convert", "lsblk", "losetup"):
                lines.append("%s=%s" % (cmd, shutil.which(cmd) or "missing"))
        self.diagnostics.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run(self, argv, timeout=180, env=None, cwd=None):
        e = os.environ.copy()
        e.update(env or {})
        try:
            p = subprocess.run(
                argv,
                cwd=str(cwd or ROOT),
                env=e,
                text=True,
                errors="replace",
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout,
            )
            return p.returncode, p.stdout
        except subprocess.TimeoutExpired as exc:
            return 124, (exc.stdout or "") + "\nTIMEOUT after %ss" % timeout
        except OSError as exc:
            return 127, str(exc)

    def install(self):
        tag = os.environ.get("INKBRIDGE_TAG", "").strip()
        rc, out = 1, ""
        for attempt in range(1, 4):
            if IS_WIN:
                local = self.home / "localappdata"
                local.mkdir(parents=True, exist_ok=True)
                script = (
                    "$env:LOCALAPPDATA='%s'; "
                    "$env:INKBRIDGE_TAG='%s'; "
                    "Invoke-Expression \"irm https://robinhoo1973.github.io/InkBridge/install.ps1 | iex\""
                    % (str(local).replace("'", "''"), tag.replace("'", "''"))
                )
                rc, out = self.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], timeout=300)
                self.app_bin = local / "Programs" / "InkBridge" / "inkbridge.exe"
            else:
                cmd = "curl -fsSL https://robinhoo1973.github.io/InkBridge/install.sh | bash"
                rc, out = self.run(
                    ["bash", "-o", "pipefail", "-c", cmd],
                    timeout=300,
                    env={"HOME": str(self.home), "INKBRIDGE_TAG": tag},
                )
                self.app_bin = self.home / ".local" / "share" / "InkBridge" / "inkbridge"
            if rc == 0 and self.app_bin and self.app_bin.exists():
                break
            time.sleep(attempt * 5)
        self.install_log.write_text(out, encoding="utf-8", errors="replace")
        return rc, out

    def screenshot(self, name):
        path = self.run_dir / ("%s.png" % name)
        if IS_WIN:
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "Add-Type -AssemblyName System.Drawing; "
                "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                "$i=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
                "$g=[System.Drawing.Graphics]::FromImage($i); "
                "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size); "
                "$i.Save('%s',[System.Drawing.Imaging.ImageFormat]::Png)" % str(path).replace("'", "''")
            )
            rc, _ = self.run(["powershell", "-NoProfile", "-Command", ps], timeout=60)
        elif IS_MAC:
            rc, _ = self.run(["screencapture", "-x", str(path)], timeout=30)
        else:
            rc, _ = self.run(["import", "-window", "root", str(path)], timeout=30)
        if rc == 0 and path.exists():
            self.screenshot_path = path
            return path
        return None


class Result:
    def __init__(self, case, status, actual="", reason="", evidence=None, fix="",
                 provenance="release", source_binary=""):
        self.case = case
        self.status = status
        self.actual = actual
        self.reason = reason
        self.evidence = evidence or []
        self.fix = fix
        self.provenance = provenance
        self.source_binary = source_binary
        self.assertions = []
        self.started = now()
        self.duration_ms = 0

    def as_dict(self):
        return {
            "test_id": self.case["id"],
            "test_name": self.case["name"],
            "phase": self.case["phase"],
            "priority": self.case["priority"],
            "automation": self.case["automation"],
            "level": self.case.get("level", "service"),
            "depends": self.case.get("depends", []),
            "execution_time": self.started,
            "duration_ms": self.duration_ms,
            "result": self.status,
            "expected": self.case["expected"],
            "actual": self.actual,
            "failure_reason": self.reason,
            "evidence": self.evidence,
            "assertions": self.assertions,
            "provenance": self.provenance,
            "source_binary": self.source_binary,
            "suggested_fix": self.fix,
        }


def blocked(case, reason, fix="Provide the missing fixture or product test hook, then rerun this case."):
    return Result(case, STATUS_BLOCKED, actual="case not executed", reason=reason, fix=fix)


def case_tc001(env, case):
    rc, out = env.install()
    evidence = [str(env.install_log)]
    if env.screenshot("TC-001"):
        evidence.append(str(env.screenshot_path))
    if rc != 0:
        return Result(case, STATUS_FAIL, actual="installer exit %s" % rc, reason=(out[-2000:] or "installer failed"), evidence=evidence, fix="Check network/API rate limit and installer logs.")
    if not env.app_bin or not env.app_bin.exists():
        return Result(case, STATUS_FAIL, actual="binary missing: %s" % env.app_bin, reason="installer exit 0 but required executable is absent", evidence=evidence)
    if not os.access(env.app_bin, os.X_OK):
        return Result(case, STATUS_FAIL, actual="not executable: %s" % env.app_bin, reason="installed executable lacks execute permission", evidence=evidence)
    return Result(case, STATUS_PASS, actual="installed %s" % env.app_bin, evidence=evidence)


def case_tc002(env, case):
    if IS_LINUX:
        p = env.home / ".local" / "share" / "applications" / "inkbridge.desktop"
        if not p.exists():
            return Result(case, STATUS_FAIL, actual="missing %s" % p, reason="installer did not create a desktop entry", evidence=[str(p)])
        text = p.read_text(encoding="utf-8", errors="replace")
        if "Exec=" not in text or "inkbridge" not in text:
            return Result(case, STATUS_FAIL, actual=text[:500], reason="desktop entry has no valid Exec", evidence=[str(p)])
        return Result(case, STATUS_PASS, actual="desktop entry: %s" % p, evidence=[str(p)])
    # The README one-liner is a portable install on these platforms.
    return Result(
        case,
        STATUS_BLOCKED,
        actual="portable one-liner has no GUI registration",
        reason="Windows/macOS one-liner installs a binary, not a Start Menu/.app registration",
        fix="Test the .pkg/.dmg/installer package separately; keep this case N/A for the one-liner.",
    )


def case_tc006(env, case):
    root = env.kindle_root
    if not root:
        candidates = [Path("/Volumes/Kindle"), Path("/media/%s/Kindle" % os.environ.get("USER", "")), Path("/run/media/%s/Kindle" % os.environ.get("USER", ""))]
        for c in candidates:
            if c.exists():
                root = str(c)
                break
    if not root:
        return Result(case, STATUS_BLOCKED, actual="KINDLE_ROOT unset", reason="Kindle fixture is not mounted in this run", fix="Create/mount the FAT32 Kindle fixture or pass --kindle-root.")
    root = Path(root)
    docs = root / "documents"
    evidence = []
    if not docs.is_dir():
        return Result(case, STATUS_FAIL, actual="missing %s" % docs, reason="Kindle root exists but documents/ is absent", evidence=[str(root)])
    clippings = docs / "My Clippings.txt"
    alias = docs / "测试书_B012345678.azw3"
    sdr = docs / "测试书_B012345678.sdr" / "测试书_B012345678.azw3f"
    for p in (clippings, alias, sdr):
        evidence.append(str(p))
        if not p.exists():
            return Result(case, STATUS_FAIL, actual="missing %s" % p, reason="Kindle fixture is incomplete", evidence=evidence)
    return Result(case, STATUS_PASS, actual="Kindle mounted at %s with fixture" % root, evidence=evidence)


def case_blocked(reason, fix):
    def handler(env, case):
        return blocked(case, reason, fix)
    return handler


from gui_cases import EXTRA_HANDLERS

HANDLERS = {
    "TC-001": case_tc001,
    "TC-002": case_tc002,
    "TC-003": case_blocked("GUI login QR automation has no stable product test hook", "Expose a login/QR test hook or add platform Accessibility selectors."),
    "TC-004": case_blocked("WEREAD_CREDENTIALS_B64 and a dedicated test account are not configured", "Configure the secret and a dedicated account; cross-check a read-only WeRead API."),
    "TC-005": case_blocked("TC-004 is blocked; reset flow cannot be proven without a live login", "Provide the account fixture, then test logout/re-login."),
    "TC-006": case_tc006,
    "TC-007": case_blocked("Kindle detail panel has no stable UI selector/API", "Expose a detail-panel test hook; then compare path/capacity with the OS."),
    "TC-008": case_blocked("Cloud login entry requires browser/window automation and a real Amazon page", "Expose the auth URL via a test hook or monitor the spawned browser URL."),
    "TC-009": case_blocked("Title-bar window controls are not exposed by Fyne as stable selectors", "Add a window-geometry test hook or use platform Accessibility APIs."),
    "TC-010": case_blocked("Window control automation is not implemented", "Use UI Automation/Accessibility hooks; verify process/window state after each button."),
    "TC-011": case_blocked("Hover state is canvas-only; no DOM/UI property and no stable image baseline", "Expose hover state or add deterministic screenshot baselines per platform."),
    "TC-012": case_blocked("Detail panel has no stable selector/test hook", "Add detail-panel hooks; verify book ID, tabs and errors."),
    "TC-013": case_blocked("Detail edge-position test depends on TC-012 and canvas geometry", "Add panel geometry test hook; assert bounds within window."),
    "TC-014": case_blocked("Download lifecycle needs a live WeRead account and a dedicated undownloaded test book", "Provide the account/test book, then drive the state machine and inspect residual files."),
    "TC-015": case_blocked("Live notes sync needs a dedicated account, known book and cloud snapshot", "Prepare live fixtures; record review/bookmark IDs and counts."),
    "TC-016": case_blocked("TC-015 is blocked; live add/idempotency cannot be proven with mocks", "Run against the dedicated account with a reversible test note."),
    "TC-017": case_blocked("TC-015 is blocked; live edit identity cannot be proven", "Use the same reviewId fixture and verify no duplicate."),
    "TC-018": case_blocked("TC-015 is blocked; live delete/tombstone propagation cannot be proven", "Delete a dedicated note and resync twice."),
    "TC-019": case_blocked("TC-015 is blocked; live highlight CRUD cannot be proven", "Prepare reversible highlight fixtures."),
    "TC-020": case_blocked("Live stability/network fault tests need account and product fault hooks", "Add proxy/fault injection and a test account; verify idempotency."),
}
HANDLERS.update(EXTRA_HANDLERS)


def select_cases(all_cases, args):
    by_id = {c["id"]: c for c in all_cases}
    picked = []
    if args.all or (not args.case and not args.phase):
        picked = [c["id"] for c in all_cases]
    else:
        for cid in args.case or []:
            if cid not in by_id:
                raise SystemExit("unknown case: %s" % cid)
            picked.append(cid)
        for phase in args.phase or []:
            matches = [c["id"] for c in all_cases if str(c["phase"]) == str(phase)]
            if not matches:
                raise SystemExit("unknown phase: %s" % phase)
            picked += matches
    # Dependency closure, preserving plan order.
    wanted = set()
    def add(cid):
        if cid in wanted:
            return
        for dep in by_id[cid].get("depends", []):
            add(dep)
        wanted.add(cid)
    for cid in picked:
        add(cid)
    return [c for c in all_cases if c["id"] in wanted]


def abort_report(args, reason):
    """Write and render an ERROR report so a failed invocation still ships HTML."""
    run_id = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    # Resolve against the invocation CWD: Env.run forces children to ROOT, so
    # a relative report dir would otherwise split evidence from its directory.
    run_dir = (Path(args.report_dir) / run_id).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    case = {
        "id": "PLAN", "name": "case selection", "phase": 0,
        "priority": "P0", "automation": "runner",
        "expected": "case IDs from plan.json",
    }
    res = Result(case, STATUS_ERROR, actual="", reason=reason,
                 fix="Fix plan.json or the selected case IDs, then rerun.")
    payload = {
        "run_id": run_id,
        "platform": platform.system(),
        "started": now(),
        "results": [res.as_dict()],
    }
    (run_dir / "results.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.render:
        subprocess.run([sys.executable, str(Path(__file__).with_name("report.py")),
                        "--dir", str(run_dir)], check=False)
    print("report_dir=%s" % run_dir)
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--case", action="append", default=[])
    ap.add_argument("--phase", action="append", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--kindle-root")
    ap.add_argument("--home")
    ap.add_argument("--report-dir", default=str(ROOT / "reports" / "test-plan" / "latest"))
    ap.add_argument("--keep", action="store_true", help="keep temporary home and evidence")
    ap.add_argument("--render", action="store_true", help="render the self-contained HTML report")
    args = ap.parse_args()
    # GitHub cancels a timed-out/cancelled job with SIGTERM; a normal exit
    # still runs the report-rendering finally block.
    signal.signal(signal.SIGTERM, _terminate)
    signal.signal(signal.SIGINT, _terminate)

    if args.list:
        try:
            cases = load_plan()
        except (OSError, ValueError, KeyError) as exc:
            print("invalid plan.json: %s" % exc, file=sys.stderr)
            return 1
        for c in cases:
            print("%s  %s  phase=%s %s deps=%s" % (c["id"], c["name"], c["phase"], c["priority"], ",".join(c.get("depends", [])) or "-"))
        return 0

    try:
        cases = load_plan()
        selected = select_cases(cases, args)
    except SystemExit as exc:
        # A bad --case/--phase must still produce the required HTML report;
        # the workflow uploads the report directory unconditionally.
        return abort_report(args, "case selection failed: %s" % exc)
    except (OSError, ValueError, KeyError) as exc:
        return abort_report(args, "invalid plan.json: %s" % exc)

    run_id = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    started = now()
    # Resolve against the invocation CWD: Env.run forces children to ROOT, so
    # a relative report dir would otherwise split evidence from its directory.
    run_dir = (Path(args.report_dir) / run_id).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    results = []
    render_failed = False
    by_id = {c["id"]: c for c in cases}
    result_by_id = {}
    env = None
    try:
        env = Env(args, run_dir)
        for case in selected:
            cid = case["id"]
            failed_dep = next((d for d in case.get("depends", []) if result_by_id.get(d) and result_by_id[d].status != STATUS_PASS), None)
            started = time.time()
            case_dir = run_dir / cid
            case_dir.mkdir(exist_ok=True)
            if failed_dep:
                res = blocked(case, "dependency %s did not PASS" % failed_dep, "Fix the dependency first, then rerun this case.")
            else:
                handler = HANDLERS.get(cid)
                if not handler:
                    res = blocked(case, "no handler for %s" % cid)
                else:
                    try:
                        res = handler(env, case)
                    except Exception as exc:
                        res = Result(case, STATUS_ERROR, actual="exception", reason=str(exc), evidence=[traceback.format_exc()])
            shot = env.screenshot(cid)
            if shot:
                res.evidence.append(str(shot))
            # Environment diagnostics and the installed binary are runner context,
            # not evidence for this case. Keeping them here let file_nonempty pass
            # without any case-specific artifact.
            res.status, res.reason, res.assertions = adjudicate(case, res)
            res.duration_ms = int((time.time() - started) * 1000)
            result_by_id[cid] = res
            results.append(res.as_dict())
            (case_dir / "result.json").write_text(json.dumps(res.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            with open(run_dir / "results.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(res.as_dict(), ensure_ascii=False) + "\n")
            print("%s %-12s %s" % (res.status, cid, res.reason[:120]))
    finally:
        # Always persist and render, even when a case raised: the workflow
        # publishes this directory as the report artifact.
        payload = {
            "run_id": run_id,
            "platform": env.platform if env is not None else platform.system(),
            "started": started,
            "results": results,
        }
        (run_dir / "results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.render:
            subprocess.run([sys.executable, str(Path(__file__).with_name("report.py")), "--dir", str(run_dir)], check=False)
            # A renderer crash must not leave the workflow with a successful job
            # and no HTML artifact: fail closed when no report was written.
            if not (run_dir / "index.html").is_file() and not (run_dir / "report.html").is_file():
                print("report renderer produced no HTML in %s" % run_dir, file=sys.stderr)
                render_failed = True
        # Cleanup only data this runner created.
        if env is not None and not args.keep:
            shutil.rmtree(env.home, ignore_errors=True)
        print("report_dir=%s" % run_dir)
    if (render_failed or not results
            or not any(r["result"] == STATUS_PASS for r in results)
            or any(r["result"] in (STATUS_FAIL, STATUS_ERROR) for r in results)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
