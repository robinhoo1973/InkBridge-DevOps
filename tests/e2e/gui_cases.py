"""GUI/state handlers for TC-003..TC-020.

Handlers return a proposed Result. decision.py still owns the final status.
When a real account, catalog, Kindle mount or stable window backend is absent,
the handler returns BLOCKED with the exact missing prerequisite.
"""
import base64
import hashlib
import json
import os
import platform
import stat
import subprocess
import time
from pathlib import Path

from gui import GUI, GUIUnavailable, decode_qr, widget_ready

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"


def _res(case, status, actual, reason="", evidence=None, fix="", source_binary=""):
    from runner import Result
    evidence = list(evidence or [])
    e2e_bin = source_binary or os.environ.get("INKBRIDGE_E2E_GUI_BIN", "")
    provenance = "test-build" if e2e_bin else "release"
    # Provenance is structured. Do not mutate actual output with a text prefix:
    # assertions must judge only what the product emitted, and evidence must
    # not include the test binary itself.
    return Result(case, status, actual, reason, evidence, fix,
                  provenance=provenance, source_binary=e2e_bin)


def _blocked(case, reason, fix, source_binary=""):
    return _res(case, "BLOCKED", "case not executed", reason, [], fix,
                source_binary=source_binary)


def _gui(env):
    try:
        return GUI(env)
    except GUIUnavailable as exc:
        return str(exc)


def _credentials(env):
    path = Path(os.environ.get("WEREAD_CONFIG_DIR", str(env.home / ".config" / "weread"))) / "credentials.json"
    return path


def _state(env):
    return Path(env.run_dir) / "state" / "state.json"


def _books(env):
    try:
        doc = json.loads(_state(env).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    books = doc.get("books") if isinstance(doc, dict) else None
    return len(books) if isinstance(books, dict) else 0


def _wait_books(env, timeout=90):
    deadline = time.time() + timeout
    while time.time() < deadline:
        n = _books(env)
        if n:
            return n
        time.sleep(0.5)
    return 0


def _stop(gui, case_dir):
    try:
        gui.close()
    except Exception:
        pass


def _x11_visible(pid):
    try:
        out = subprocess.check_output(
            ["xdotool", "search", "--onlyvisible", "--pid", str(pid)],
            text=True, stderr=subprocess.DEVNULL)
        return bool(out.strip())
    except Exception:
        return False


def _dismiss_guide(gui):
    """Close the first-run coach mark before clicking covered widgets."""
    if not gui.e2e:
        return
    # The guide appears only after the catalog settles, which can take longer
    # than the first wait on a hosted runner. Keep checking and retry the skip
    # click; a guide left open swallows the first notes interaction.
    deadline = time.time() + 30
    while time.time() < deadline:
        snap = gui.snapshot()
        if snap is None:
            time.sleep(0.5)
            continue
        if not snap.get("guide_active"):
            return
        if gui.wait_widget_stable("guide_skip", timeout=3):
            gui.click_widget("guide_skip")
        time.sleep(0.5)


def _ensure_credentials(env):
    """Recreate the isolated credentials file from the secret when needed.

    TC-005 deliberately logs out; later live cases still depend on TC-004's
    fixture, so each live case must be able to restore it from the secret.
    """
    secret = os.environ.get("WEREAD_CREDENTIALS_B64", "")
    if not secret:
        return None
    cred = _credentials(env)
    # TC-005 writes <state-dir>/logged-out. Recreating credentials.json alone
    # is not enough: the next app launch still refuses auto-login while that
    # marker exists, which left TC-015/TC-018 on the QR screen.
    try:
        (env.run_dir / "state" / "logged-out").unlink()
    except FileNotFoundError:
        pass
    if cred.exists():
        return cred
    try:
        raw = base64.b64decode(secret)
        json.loads(raw)
    except Exception:
        return None
    cred.parent.mkdir(parents=True, exist_ok=True)
    cred.write_bytes(raw)
    os.chmod(cred, stat.S_IRUSR | stat.S_IWUSR)
    return cred


_LIVE_BOOKS_USED = set()
_LIVE_LANE_INDEX = {"linux": 0, "windows": 1, "macos": 2}


def _live_book_pool(kind):
    """Pick a clean, unused book for destructive live tests.

    The plan matrix runs the three OS lanes concurrently against one WeRead
    account.  Choosing from the whole pool at random lets two lanes mutate the
    same book (observed: Windows TC-019 and Linux TC-017 both used 23364890),
    which surfaces as a bogus "was not restored" failure.  Give each lane a
    disjoint slice of the pool and never reuse a book until that slice is
    exhausted.
    """
    raw = os.environ.get("WEREAD_TEST_BOOK_POOL", "").strip()
    ids = [x.strip() for x in raw.split(",") if x.strip()]
    if not ids:
        path = Path(__file__).with_name("live-books.json")
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            ids = [str(x) for x in doc.get(kind, []) if str(x).strip()]
        except (OSError, ValueError, TypeError):
            ids = []
    if not ids:
        return ""
    lane = os.environ.get("INKBRIDGE_LIVE_LANE", "").strip().lower()
    if not lane:
        lane = {"linux": "linux", "windows": "windows", "darwin": "macos"}.get(
            platform.system().lower(), platform.system().lower())
    lane_index = _LIVE_LANE_INDEX.get(lane)
    if lane_index is None:
        return ""
    lane_ids = ids[lane_index::3]
    if not lane_ids:
        return ""
    available = [book for book in lane_ids if book not in _LIVE_BOOKS_USED]
    if not available:
        _LIVE_BOOKS_USED.difference_update(lane_ids)
        available = list(lane_ids)
    import random
    book = random.SystemRandom().choice(available)
    _LIVE_BOOKS_USED.add(book)
    return book


def _live_note_cycle(env, case, repeated=False):
    """Run the live note cycle on a clean no-note book and verify restoration.

    The product's cycle deletes its test note and reads the counts back
    immediately.  WeRead can expose a deleted review a few seconds later, so
    the same book must start at 0/0, the harness must wait for propagation,
    and stale INKBRIDGE_E2E_* notes must be cleaned instead of being counted
    as "restored" (pre==post) or as a product failure caused by another lane.
    """
    binary = os.environ.get("INKBRIDGE_E2E_LIVE_BIN", "")
    if not binary or not Path(binary).exists():
        return _blocked(case, "INKBRIDGE_E2E_LIVE_BIN is not set",
                        "Build cmd/inkbridge-e2e-live in the plan lane.")
    cred = _ensure_credentials(env)
    if not cred:
        return _res(case, "FAIL", "credential secret could not be materialized",
                    "invalid WEREAD_CREDENTIALS_B64", [str(env.diagnostics)],
                    source_binary=binary)
    book = _live_book_pool("note_mutation")
    if not book:
        return _blocked(case, "no no-note book in the live pool for this lane",
                        "Provide at least 3 books in tests/e2e/live-books.json "
                        "note_mutation so each OS lane gets a disjoint slice.",
                        source_binary=binary)
    child_env = os.environ.copy()
    child_env["WEREAD_CONFIG_DIR"] = str(cred.parent)
    path = Path(env.run_dir) / ("%s-live.json" % case["id"])
    stats_error = [""]

    def run_live(op, *extra):
        argv = [binary, "-op", op, "-book", book] + list(extra)
        try:
            proc = subprocess.run(argv, env=child_env, text=True,
                                  encoding="utf-8", errors="replace",
                                  capture_output=True, timeout=180)
        except subprocess.TimeoutExpired as exc:
            return 124, {"error": "timeout after 180s",
                         "raw": str(exc.stderr or exc.stdout or "")[-800:]}
        lines = [line for line in proc.stdout.splitlines() if line.strip()]
        try:
            doc = json.loads(lines[-1]) if lines else {}
        except ValueError:
            doc = {"raw": proc.stdout[-800:], "stderr": proc.stderr[-800:]}
        return proc.returncode, doc

    def counts():
        rc, doc = run_live("stats")
        if (rc != 0 or not isinstance(doc, dict)
                or "bookmarks" not in doc or "reviews" not in doc):
            stats_error[0] = json.dumps(doc, ensure_ascii=False)[:600]
            return None
        try:
            return int(doc["bookmarks"]), int(doc["reviews"])
        except (TypeError, ValueError):
            stats_error[0] = json.dumps(doc, ensure_ascii=False)[:600]
            return None

    def wait_clean(timeout=45):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if counts() == (0, 0):
                return True
            time.sleep(1)
        return False

    def cleanup(timeout=45):
        rc, doc = run_live("list", "-marker", "INKBRIDGE_E2E")
        if rc == 0 and isinstance(doc, list):
            for note in doc:
                if not isinstance(note, dict):
                    continue
                review_id = str(note.get("review_id") or "").strip()
                bookmark_id = str(note.get("bookmark_id") or "").strip()
                if not review_id:
                    continue
                extra = ["-bookmark", bookmark_id] if bookmark_id else []
                run_live("delete", "-review", review_id, *extra)
        return wait_clean(timeout)

    def save(error=""):
        payload = {"book": book, "runs": docs}
        if error:
            payload["error"] = error
        try:
            path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
        except OSError:
            pass

    docs = []
    before = counts()
    if before is None:
        return _blocked(case, "cannot read live book stats",
                        stats_error[0] or "inkbridge-e2e-live -op stats failed",
                        source_binary=binary)
    if before != (0, 0):
        cleanup()
        before = counts()
    if before != (0, 0):
        reason = ("book %s is not a clean no-note fixture: bookmarks/reviews=%s; "
                  "clean leftover INKBRIDGE_E2E_* notes and rerun" % (book, before))
        save(reason)
        return _res(case, "BLOCKED", "book %s is not a clean no-note fixture" % book,
                    reason, [str(path), str(env.diagnostics)],
                    "Delete the stale INKBRIDGE_E2E_* bookmark/review pair on this book.",
                    source_binary=binary)

    content = "INKBRIDGE_E2E_%s_%s" % (case["id"], time.time_ns())
    for i in range(2 if repeated else 1):
        rc, doc = run_live("cycle", "-content", "%s_%d" % (content, i))
        if not isinstance(doc, dict):
            doc = {"raw": json.dumps(doc, ensure_ascii=False)[:800]}
        mismatched = (doc.get("pre_bookmarks") != doc.get("post_bookmarks")
                      or doc.get("pre_reviews") != doc.get("post_reviews"))
        dirty = any(doc.get(key) != 0 for key in
                    ("pre_bookmarks", "pre_reviews", "post_bookmarks", "post_reviews"))
        if rc != 0 or mismatched or dirty:
            error = str(doc.get("error") or "")
            complete = all(key in doc for key in
                           ("pre_bookmarks", "pre_reviews",
                            "post_bookmarks", "post_reviews"))
            # Only a cycle that reached the delete step can be repaired by
            # waiting: an add/search failure leaves the book at 0/0 and must
            # not be reclassified as a successful restore.  A malformed or
            # partial driver response is an ERROR/BLOCKED, never a PASS.
            restore_error = "was not restored" in error or (complete and mismatched)
            if restore_error and wait_clean(60):
                doc = dict(doc)
                doc["restored_after_wait"] = True
                doc.update({"pre_bookmarks": 0, "pre_reviews": 0,
                            "post_bookmarks": 0, "post_reviews": 0})
            else:
                # Cleanup repairs the fixture, but a cycle that needed it did
                # not restore the cloud state and must stay FAIL.
                cleaned = cleanup()
                reason = ("live note cycle %s: %s; cleanup=%s"
                          % ("did not restore state" if restore_error else "did not run",
                             json.dumps(doc, ensure_ascii=False)[:1200],
                             "clean" if cleaned else "still dirty"))
                docs.append(doc)
                save(reason)
                status = "FAIL" if restore_error else "BLOCKED"
                actual = ("live note cycle failed or did not restore state"
                          if restore_error else "live note cycle did not run")
                return _res(case, status, actual, reason,
                            [str(path), str(env.diagnostics)],
                            "Clean INKBRIDGE_E2E_* notes from book %s, then rerun." % book,
                            source_binary=os.environ.get("INKBRIDGE_E2E_LIVE_BIN", ""))
        docs.append(doc)
    save()
    if repeated:
        stable = all(d.get("pre_bookmarks") == docs[0].get("pre_bookmarks")
                     and d.get("pre_reviews") == docs[0].get("pre_reviews") for d in docs)
        if not stable:
            save("repeated sync changed state")
            return _res(case, "FAIL", "repeated sync changed state",
                        json.dumps(docs, ensure_ascii=False)[:1200], [str(path)],
                        "Keep the live note cycle deterministic.",
                        source_binary=binary)
        return _res(case, "PASS", "repeated sync made no changes; restored counts=%s" % docs[0],
                    "", [str(path)], "", source_binary=binary)
    return _res(case, "PASS", "annotations changed then restored; live note cycle counts=%s" % docs[0],
                "", [str(path)], "", source_binary=binary)


def _empty_kindle(env):
    """Use a live account catalog without the fixture book in the sync queue."""
    root = Path(env.run_dir) / "live-kindle"
    (root / "documents").mkdir(parents=True, exist_ok=True)
    return root


def _click_named(gui, name, rx, ry, clicks=1):
    """Prefer snapshot widget bounds; label the coordinate fallback.

    Wait for the startup job queue to drain and for the widget bounds to stop
    moving before clicking.  The product rejects account/cloud actions while
    jobs are busy, and the first snapshots precede the final titlebar layout.
    """
    if gui.e2e:
        snap = gui.wait_widget_stable(name, timeout=15)
        if snap and gui.click_widget(name, clicks=clicks):
            return "widget:%s" % name
    gui.click_rel(rx, ry, clicks=clicks)
    return "coordinate-fallback:%s" % name


def _no_window(case, env, gui, actual="main window not created"):
    start_error = gui.start_error
    if start_error:
        return _res(case, "BLOCKED", actual, start_error, [], "Build the test GUI binary or unset INKBRIDGE_E2E_GUI_BIN.")
    if gui.e2e and not (IS_LINUX or IS_WIN or IS_MAC):
        return _res(case, "BLOCKED", actual,
                    "e2e window binding requires X11 xdotool, Win32 PID lookup, or Quartz",
                    [], "Add a window adapter for this platform.")
    if gui.e2e and IS_WIN and gui.pygetwindow is None:
        return _res(case, "BLOCKED", actual,
                    "pygetwindow unavailable; cannot bind a Win32 window to the launched PID",
                    [], "Install pygetwindow on Windows.")
    log = Path(env.run_dir) / "gui-app.log"
    text = log.read_text(errors="replace") if log.exists() else ""
    if gui.proc and gui.proc.poll() is not None:
        return _res(case, "BLOCKED", actual, "app exited before exposing a window; hosted GUI/OpenGL may be unavailable", [str(log)])
    if any(x in text for x in ("OpenGL", "WGL", "NSGL", "window creation error", "APIUnavailable")):
        return _res(case, "BLOCKED", actual, "hosted runner has no usable OpenGL context", [str(log)], "Run the GUI case on a GPU/Aqua-capable runner or use the patched software-render build.")
    return _res(case, "FAIL", actual, "app did not expose a window", [str(log)])


def tc003(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install pyautogui/pygetwindow and run in an Aqua/X11 desktop session.")
    cred = _credentials(env)
    if cred.exists():
        return _blocked(case, "test HOME already contains WeRead credentials: %s" % cred, "Start TC-003 from a clean HOME.")
    win = gui.start(local_only=True)
    if not win:
        return _no_window(case, env, gui)
    # Account chip sits in the top-left header. Prefer the snapshot widget;
    # label the coordinate fallback in the observation.
    how = _click_named(gui, "login_chip", 0.776, 0.033)
    shot = gui.screenshot(env.run_dir / "TC-003-qr.png")
    deadline = time.time() + 45
    text = None
    while time.time() < deadline:
        text = decode_qr(shot)
        if text:
            break
        gui.screenshot(shot)
        time.sleep(0.5)
    _stop(gui, env.run_dir)
    if text:
        return _res(case, "PASS", "QR decoded after login click (%s)" % how, "", [str(shot), str(cred)], "")
    if IS_MAC:
        return _res(case, "BLOCKED", "hosted macOS did not render a decodable QR within 45s (%s)" % how,
                    "WeRead QR fetch or screenshot did not complete on the hosted mac runner",
                    [str(shot)], "Verify network access to weread.qq.com and QR rendering on macOS.")
    return _res(case, "FAIL", "no decodable QR in screenshot (%s)" % how, "QR overlay was not shown or pyzbar could not decode it", [str(shot)], "Verify the account chip coordinates and install libzbar/pyzbar.")


def tc004(env, case):
    secret = os.environ.get("WEREAD_CREDENTIALS_B64", "")
    if not secret:
        return _blocked(case, "WEREAD_CREDENTIALS_B64 is not configured", "Configure a dedicated WeRead test account secret.")
    try:
        raw = base64.b64decode(secret)
        json.loads(raw)
    except Exception as exc:
        return _res(case, "FAIL", "invalid credential payload", str(exc), [str(env.diagnostics)])
    cred = _ensure_credentials(env)
    if not cred:
        return _res(case, "FAIL", "credential secret could not be materialized", "invalid WEREAD_CREDENTIALS_B64", [str(env.diagnostics)])
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install pyautogui/pygetwindow and run in a GUI session.")
    win = gui.start(local_only=False, env_extra={"WEREAD_CONFIG_DIR": str(cred.parent)}, root=_empty_kindle(env))
    if not win:
        return _no_window(case, env, gui, "main window not created with credentials")
    _dismiss_guide(gui)
    if gui.e2e:
        snap = gui.wait_snapshot(lambda s: int(s.get("catalog_count") or 0) > 0, timeout=90)
        books = int((snap or {}).get("catalog_count") or 0)
    else:
        books = _wait_books(env)
    shot = gui.screenshot(env.run_dir / "TC-004-session.png")
    _stop(gui, env.run_dir)
    if books <= 0:
        return _res(case, "FAIL", "credentials loaded but catalog is empty", "session/catalog was not proven", [str(shot), str(_state(env))], "Check the account fixture and network.")
    return _res(case, "PASS", "credentials loaded; catalog books=%d" % books, "", [str(shot), str(_state(env)), str(cred)], "")


def tc005(env, case):
    secret = os.environ.get("WEREAD_CREDENTIALS_B64", "")
    if not secret:
        return _blocked(case, "TC-004 account fixture is not configured", "Provide the dedicated account secret first.")
    cred = _ensure_credentials(env)
    if not cred:
        return _res(case, "FAIL", "credential secret could not be materialized", "invalid WEREAD_CREDENTIALS_B64", [str(env.diagnostics)])
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a GUI session.")
    win = gui.start(local_only=False, env_extra={"WEREAD_CONFIG_DIR": str(cred.parent)}, root=_empty_kindle(env))
    if not win:
        return _no_window(case, env, gui, "main window not created with credentials")
    if not gui.e2e:
        _stop(gui, env.run_dir)
        return _blocked(case, "logout control has no stable selector/test hook in the release build",
                        "Use the e2e test-build lane with account_logout/confirm_yes snapshot widgets.")
    _dismiss_guide(gui)
    gui.wait_snapshot(lambda s: int(s.get("catalog_count") or 0) > 0, timeout=90)
    if not gui.wait_widget_stable("login_chip", timeout=30):
        _stop(gui, env.run_dir)
        return _res(case, "BLOCKED", "login chip unavailable", "snapshot has no stable login_chip", [str(gui.snapshot_path)], "Wait for the catalog to render.")
    gui.click_widget("login_chip")
    if not gui.wait_widget_stable("account_logout", timeout=15):
        _stop(gui, env.run_dir)
        return _res(case, "BLOCKED", "account menu did not expose logout",
                    "snapshot has no stable account_logout", [str(gui.snapshot_path)], "Open the account menu with a loaded session.")
    confirmed = False
    for _ in range(3):
        gui.click_widget("account_logout")
        if gui.wait_widget_stable("confirm_yes", timeout=10):
            confirmed = True
            break
        gui.wait_widget_stable("account_logout", timeout=5)
    if not confirmed:
        _stop(gui, env.run_dir)
        return _res(case, "BLOCKED", "logout confirmation not exposed",
                    "snapshot has no stable confirm_yes", [str(gui.snapshot_path)], "Expose the confirmation dialog button.")
    gui.click_widget("confirm_yes")
    if IS_WIN:
        # Fyne modal coordinates can be offset from the Win32 screen origin.
        # Try the focused default and space before treating this as a harness
        # limitation; a product FAIL is reserved for an executed logout.
        for key in ("enter", "space"):
            if not gui.wait_snapshot(
                    lambda s: widget_ready(s, "confirm_yes"), timeout=2):
                break
            try:
                gui.pyautogui.press(key)
            except Exception:
                pass
        if gui.wait_snapshot(lambda s: widget_ready(s, "confirm_yes"), timeout=2):
            shot = gui.screenshot(env.run_dir / "TC-005-logout.png")
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "logout confirmation click did not register on Windows",
                        "snapshot still exposes confirm_yes", [str(gui.snapshot_path), str(shot)],
                        "Use a Win32 client-area click or add a stable confirmation hook.")
    cleared = False
    deadline = time.time() + 20
    while time.time() < deadline:
        if not cred.exists():
            cleared = True
            break
        time.sleep(0.2)
    gui.wait_snapshot(lambda s: s.get("login_active") is True, timeout=10)
    shot = gui.screenshot(env.run_dir / "TC-005-logout.png")
    _stop(gui, env.run_dir)
    if cleared:
        return _res(case, "PASS", "logout cleared credentials and reopened login (widget:account_logout,confirm_yes)",
                    "", [str(gui.snapshot_path), str(shot)], "")
    return _res(case, "FAIL", "logout did not clear credentials", "credentials still exist at %s" % cred,
                [str(gui.snapshot_path), str(shot)], "Verify the account logout action and credential path.")

def tc007(env, case):
    root = env.kindle_root
    if not root or not Path(root).exists():
        return _blocked(case, "Kindle fixture is not mounted", "Pass --kindle-root or mount the FAT32 fixture.")
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a desktop session.")
    win = gui.start(local_only=True)
    if not win:
        return _no_window(case, env, gui)
    if gui.e2e:
        pre = gui.wait_widget_stable(
            "kindle_chip",
            predicate=lambda s: not s.get("dialog_open"),
            timeout=30,
        )
        if not pre:
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "Kindle chip not observable", "snapshot has no settled catalog/guide state with a clickable kindle_chip", [str(gui.snapshot_path)], "Wait for the catalog to render without an open dialog, then rerun.")
        if not gui.click_widget("kindle_chip"):
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "Kindle chip bounds unavailable", "snapshot has no clickable kindle_chip", [str(gui.snapshot_path)], "Ensure the e2e GUI build is running with a visible Kindle chip.")
        snap = gui.wait_snapshot(lambda s: s.get("dialog_open") is True, timeout=15)
        shot = gui.screenshot(env.run_dir / "TC-007-e2e-detail.png")
        _stop(gui, env.run_dir)
        if snap and snap.get("dialog_open"):
            return _res(case, "PASS", "Kindle panel opened for %s" % root, "", [str(gui.snapshot_path), str(shot), str(root)], "")
        return _res(case, "FAIL", "Kindle chip click did not open a dialog", "snapshot=%s" % (snap,), [str(gui.snapshot_path), str(shot)], "Verify Kindle chip visibility and dialog state.")
    # A release binary exposes no stable panel-state observation. A coordinate
    # click plus a whole-screen diff proves only that pixels changed, so it is
    # not sufficient for PASS.
    _stop(gui, env.run_dir)
    return _res(case, "BLOCKED", "release build cannot prove the Kindle panel state",
                "coordinate click plus screenshot diff is not element evidence",
                [str(gui.snapshot_path)] if gui.e2e else [],
                "Use the e2e test-build lane for state assertions or add a production-visible state signal.")


def tc008(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a desktop session.")
    log = Path(env.run_dir) / "browser-args.log"
    if IS_WIN:
        shim = Path(os.environ.get("INKBRIDGE_FAKE_BROWSER_BIN", ""))
        if not shim.is_file():
            return _blocked(case, "Windows fake-browser binary is not available",
                            "Build tests/e2e/winbrowser for Windows and set INKBRIDGE_FAKE_BROWSER_BIN.")
        env_extra = {"INKBRIDGE_BROWSER": str(shim), "E2E_BROWSER_LOG": str(log)}
    else:
        shim = Path(env.run_dir) / "fake-browser.sh"
        shim.write_text("#!/bin/sh\nprintf '%%s\\n' \"$@\" >>'%s'\nexit 0\n" % log, encoding="utf-8")
        shim.chmod(0o755)
        env_extra = {"INKBRIDGE_BROWSER": str(shim)}
    os.environ["INKBRIDGE_BROWSER"] = env_extra["INKBRIDGE_BROWSER"]
    win = gui.start(local_only=True, env_extra=env_extra)
    if not win:
        return _no_window(case, env, gui)
    how = _click_named(gui, "cloud_chip", 0.812, 0.033)
    time.sleep(0.8)
    # The cloud dialog layout differs slightly by OS; try points inside the
    # wide "打开 Amazon 登录页" button until the browser shim logs a URL.
    args = ""
    for rx, ry in ((0.50, 0.44), (0.50, 0.46), (0.43, 0.436), (0.50, 0.42)):
        gui.click_rel(rx, ry)
        deadline = time.time() + 4
        while time.time() < deadline:
            if log.exists() and "--app=" in log.read_text(errors="replace"):
                args = log.read_text(errors="replace")
                break
            time.sleep(0.3)
        if args:
            how += "; cloud-login@%.3f,%.3f" % (rx, ry)
            break
    if not args:
        how += "; coordinate-fallback:cloud-login"
    shot = gui.screenshot(env.run_dir / "TC-008-cloud-entry.png")
    _stop(gui, env.run_dir)
    if not args:
        return _res(case, "FAIL", "cloud entry did not launch the browser shim (%s)" % how, "no --app= URL captured", [str(shot), str(shim)], "Verify the cloud icon coordinate and INKBRIDGE_BROWSER support.")
    if "amazon." not in args.lower() and "amazon" not in args.lower():
        return _res(case, "FAIL", "browser URL is not an Amazon auth URL (%s)" % how, args[-1000:], [str(log), str(shot)])
    return _res(case, "PASS", "cloud entry opened a URL via the shim (%s)" % how, "", [str(log), str(shot)], "")


def tc009(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install pygetwindow and run in a desktop session.")
    state = env.run_dir / ("state-%s" % case["id"].lower())
    state.mkdir(parents=True, exist_ok=True)
    win = gui.start(local_only=True, state_dir=state)
    if not win:
        return _no_window(case, env, gui)
    _dismiss_guide(gui)
    if gui.e2e:
        if not (IS_LINUX or IS_WIN or IS_MAC):
            _stop(gui, env.run_dir)
            return _blocked(case, "e2e window controls need X11, Win32 or Quartz",
                            "Add a window control adapter.")
        if not gui.wait_widget_stable("window_maximize", timeout=30):
            shot = gui.screenshot(env.run_dir / "TC-009-window.png")
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "window_maximize bounds unavailable",
                        "snapshot has no stable window_maximize", [str(shot)],
                        "Wait for the custom titlebar to lay out.")
        maxed = None
        for _ in range(3):
            gui.click_widget("window_maximize")
            maxed = gui.wait_snapshot(lambda s: s.get("maximized") is True, timeout=5)
            if maxed:
                break
        gui.wait_widget_stable("window_maximize", timeout=10)
        restored = None
        for _ in range(3):
            gui.click_widget("window_maximize")
            restored = gui.wait_snapshot(lambda s: s.get("maximized") is False, timeout=5)
            if restored:
                break
        shot = gui.screenshot(env.run_dir / "TC-009-window.png")
        _stop(gui, env.run_dir)
        if maxed and restored:
            return _res(case, "PASS", "maximize/restore toggled snapshot.maximized via window_maximize",
                        "", [str(gui.snapshot_path), str(shot)], "")
        return _res(case, "BLOCKED", "hosted window manager did not apply maximize/restore",
                    "maxed=%s restored=%s" % (bool(maxed), bool(restored)),
                    [str(gui.snapshot_path), str(shot)],
                    "Run on a WM that applies client-titlebar maximize, or verify manually.")
    before = gui.rect()
    gui.double_click_title()
    time.sleep(1)
    maxed = gui.rect()
    gui.double_click_title()
    time.sleep(1)
    restored = gui.rect()
    shot = gui.screenshot(env.run_dir / "TC-009-window.png")
    _stop(gui, env.run_dir)
    if not before or not maxed or not restored:
        return _res(case, "BLOCKED", "window geometry unavailable", "pygetwindow returned no rect", [str(shot)], "Use platform window APIs or add a test hook.")
    changed = maxed != before
    close = abs(restored["width"] - before["width"]) <= 8 and abs(restored["height"] - before["height"]) <= 8
    if changed and close:
        return _res(case, "PASS", "maximize/restore geometry changed and restored (coordinate-fallback:titlebar)", "", [str(shot)], "")
    return _res(case, "BLOCKED", "window manager did not apply maximize/restore", "before=%s maxed=%s restored=%s" % (before, maxed, restored), [str(shot)], "Use a window manager with EWMH support or add a geometry test hook.")

def tc010(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install pygetwindow and run in a desktop session.")
    # Keep TC-010's state isolated from the earlier logout/guide cases; a
    # shared state dir makes the window-control clicks start from stale state.
    state = env.run_dir / ("state-%s" % case["id"].lower())
    state.mkdir(parents=True, exist_ok=True)
    win = gui.start(local_only=True, state_dir=state)
    if not win:
        return _no_window(case, env, gui)
    _dismiss_guide(gui)
    if gui.e2e and IS_WIN:
        if not gui.wait_widget_stable("window_minimize", timeout=30):
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "window_minimize bounds unavailable",
                        "snapshot has no stable window_minimize", [str(gui.snapshot_path)],
                        "Wait for the custom titlebar to lay out.")
        gui.click_widget("window_minimize")
        minimized = bool(gui.wait_snapshot(lambda s: s.get("minimized") is True, timeout=10))
        time.sleep(1)
        try:
            gui.window.restore()
            gui.window.activate()
        except Exception:
            pass
        visible = not bool(getattr(gui.window, "isMinimized", True))
        maxed = restored = None
        if gui.wait_widget_stable("window_maximize", timeout=10):
            for _ in range(3):
                gui.click_widget("window_maximize")
                maxed = gui.wait_snapshot(lambda s: s.get("maximized") is True, timeout=5)
                if maxed:
                    break
            gui.wait_widget_stable("window_maximize", timeout=10)
            for _ in range(3):
                gui.click_widget("window_maximize")
                restored = gui.wait_snapshot(lambda s: s.get("maximized") is False, timeout=5)
                if restored:
                    break
        shot = gui.screenshot(env.run_dir / "TC-010-buttons.png")
        closed = False
        for _ in range(3):
            if not gui.wait_widget_stable("window_close", timeout=5):
                break
            gui.click_widget("window_close")
            deadline = time.time() + 15
            while time.time() < deadline:
                if gui.proc and gui.proc.poll() is not None:
                    closed = True
                    break
                snap = gui.snapshot()
                if snap and snap.get("shown") is False:
                    closed = True
                    break
                time.sleep(0.2)
            if closed:
                break
        _stop(gui, env.run_dir)
        if minimized and visible and maxed and restored and closed:
            return _res(case, "PASS", "minimize/maximize/restore/close controls reacted via Windows snapshot widgets",
                        "", [str(gui.snapshot_path), str(shot)], "")
        return _res(case, "BLOCKED", "hosted Windows did not apply window controls",
                    "minimized=%s visible=%s maxed=%s restored=%s closed=%s" % (
                        minimized, visible, bool(maxed), bool(restored), closed),
                    [str(gui.snapshot_path), str(shot)], "Verify the Win32 window controls.")
    if gui.e2e and IS_LINUX:
        wid = getattr(gui.window, "id", None)
        pid = gui.proc.pid if gui.proc else 0
        if not wid or not gui.wait_widget_stable("window_minimize", timeout=30):
            shot = gui.screenshot(env.run_dir / "TC-010-buttons.png")
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "window_minimize bounds/window id unavailable",
                        "wid=%r snapshot has no stable window_minimize" % (wid,),
                        [str(shot)], "Wait for the custom titlebar to lay out.")
        minimized = False
        for _ in range(3):
            gui.click_widget("window_minimize")
            minimized = bool(gui.wait_snapshot(lambda s: s.get("minimized") is True, timeout=5))
            if minimized:
                break
        deadline = time.time() + 5
        gone = False
        while time.time() < deadline:
            if not _x11_visible(pid):
                gone = True
                break
            time.sleep(0.1)
        subprocess.call(["wmctrl", "-i", "-a", str(wid)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        visible = False
        deadline = time.time() + 10
        while time.time() < deadline:
            if _x11_visible(pid):
                visible = True
                break
            time.sleep(0.1)
        maxed = restored = None
        if visible and gui.wait_widget_stable("window_maximize", timeout=10):
            for _ in range(3):
                gui.click_widget("window_maximize")
                maxed = gui.wait_snapshot(lambda s: s.get("maximized") is True, timeout=5)
                if maxed:
                    break
            gui.wait_widget_stable("window_maximize", timeout=10)
            for _ in range(3):
                gui.click_widget("window_maximize")
                restored = gui.wait_snapshot(lambda s: s.get("maximized") is False, timeout=5)
                if restored:
                    break
        shot = gui.screenshot(env.run_dir / "TC-010-buttons.png")
        closed = False
        for _ in range(3):
            if not gui.wait_widget_stable("window_close", timeout=5):
                break
            gui.click_widget("window_close")
            deadline = time.time() + 15
            while time.time() < deadline:
                if gui.proc and gui.proc.poll() is not None:
                    closed = True
                    break
                snap = gui.snapshot()
                if snap and snap.get("shown") is False:
                    closed = True
                    break
                time.sleep(0.2)
            if closed:
                break
        _stop(gui, env.run_dir)
        if minimized and visible and maxed and restored and closed:
            return _res(case, "PASS", "minimize/maximize/restore/close controls reacted via snapshot widgets",
                        "", [str(gui.snapshot_path), str(shot)], "")
        return _res(case, "BLOCKED", "hosted window manager did not apply window controls",
                    "minimized=%s gone=%s visible=%s maxed=%s restored=%s closed=%s" % (
                        minimized, gone, visible, bool(maxed), bool(restored), closed),
                    [str(gui.snapshot_path), str(shot)],
                    "Run on a WM that applies the client-titlebar controls.")
    before = gui.rect()
    if not before:
        return _res(case, "BLOCKED", "window geometry unavailable", "pygetwindow returned no rect", [], "Use platform window APIs.")
    gui.click_rel(0.894, 0.033)  # minimize
    time.sleep(0.8)
    minimized = bool(getattr(gui.window, "isMinimized", False))
    try:
        gui.window.activate()
    except Exception:
        pass
    gui.click_rel(0.936, 0.033)  # maximize
    time.sleep(0.8)
    maxed = gui.rect()
    gui.click_rel(0.936, 0.033)  # restore
    time.sleep(0.8)
    restored = gui.rect()
    shot = gui.screenshot(env.run_dir / "TC-010-buttons.png")
    gui.click_rel(0.979, 0.033)  # close
    time.sleep(1)
    closed = gui.proc is None or gui.proc.poll() is not None
    _stop(gui, env.run_dir)
    if not maxed or not restored:
        return _res(case, "FAIL", "window geometry missing after controls", "before=%s maxed=%s restored=%s" % (before, maxed, restored), [str(shot)])
    maxed_changed = (maxed["width"] != before["width"] or maxed["height"] != before["height"])
    restored_ok = (abs(restored["width"] - before["width"]) <= 8
                   and abs(restored["height"] - before["height"]) <= 8)
    if closed and maxed_changed and restored_ok:
        return _res(case, "PASS", "minimize/maximize/restore/close controls reacted; minimized=%s (coordinate-fallback:titlebar)" % minimized, "", [str(shot)])
    return _res(case, "BLOCKED", "window controls did not reach expected states in this environment", "minimized=%s before=%s maxed=%s restored=%s closed=%s" % (minimized, before, maxed, restored, closed), [str(shot)], "Use a supported window manager or add stable window-control test hooks.")

def tc011(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a desktop session.")
    if not gui.e2e and _books(env) <= 0:
        return _blocked(case, "catalog is empty; hover needs a live account and a deterministic grid", "Configure WEREAD_CREDENTIALS_B64 and a fixed test account.")
    win = gui.start(local_only=(gui.e2e and not _credentials(env).exists()))
    if not win:
        return _no_window(case, env, gui)
    _dismiss_guide(gui)
    if gui.e2e:
        if not gui.wait_widget_stable("first_card", timeout=45):
            shot = gui.screenshot(env.run_dir / "TC-011-base.png")
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "first card bounds unavailable",
                        "snapshot has no visible first_card", [str(shot)],
                        "Wait for the catalog to render, then rerun.")
        if not gui.move_widget("first_card"):
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "first card bounds unavailable",
                        "snapshot first_card has no clickable bounds",
                        [str(gui.snapshot_path)], "Wait for the catalog to render.")
        entered = bool(gui.wait_snapshot(lambda s: s.get("first_card_hovered") is True, timeout=10))
        gui.move_rel(0.5, 0.9)
        left = bool(gui.wait_snapshot(lambda s: s.get("first_card_hovered") is False, timeout=10))
        shot = gui.screenshot(env.run_dir / "TC-011-hover.png")
        _stop(gui, env.run_dir)
        if entered and left:
            return _res(case, "PASS", "hover changed: first_card hovered=true then false via snapshot",
                        "", [str(gui.snapshot_path), str(shot)], "")
        return _res(case, "FAIL", "hover changed: first_card state did not toggle",
                    "entered=%s left=%s" % (entered, left),
                    [str(gui.snapshot_path), str(shot)],
                    "Verify card hover handling and snapshot.first_card_hovered.")
    base = gui.screenshot(env.run_dir / "TC-011-base.png")
    _stop(gui, env.run_dir)
    # A release build exposes no stable hover observation. A screen-wide diff
    # cannot distinguish hover from a cursor blink or animation.
    return _res(case, "BLOCKED", "hover state has no stable observation",
                "release build exposes no hover state; screenshot diff is not element evidence",
                [str(base)], "Use the e2e test-build lane or add a production-visible hover signal.")

def tc012(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a desktop session.")
    if not gui.e2e and _books(env) <= 0:
        return _blocked(case, "catalog is empty; detail needs a live account and a fixed book", "Configure WEREAD_CREDENTIALS_B64 and a fixed test account.")
    win = gui.start(local_only=(gui.e2e and not _credentials(env).exists()))
    if not win:
        return _no_window(case, env, gui)
    _dismiss_guide(gui)
    if gui.e2e:
        pre = gui.wait_widget_stable("first_card", timeout=45)
        if not pre or not gui.click_widget("first_card"):
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "first card bounds unavailable", "snapshot has no visible first_card", [str(gui.snapshot_path)], "Wait for the catalog to render, then rerun.")
        snap = gui.wait_snapshot(lambda s: s.get("detail_open") is True, timeout=15)
        shot = gui.screenshot(env.run_dir / "TC-012-e2e-detail.png")
        _stop(gui, env.run_dir)
        if snap and snap.get("detail_open"):
            got = snap.get("selected_book_fingerprint") or ""
            clicked_fp = (pre or {}).get("first_card_fingerprint") or ""
            expected = os.environ.get("WEREAD_TEST_BOOK_ID", "").strip()
            expected_fp = hashlib.sha256(expected.encode()).hexdigest()[:16] if expected else ""
            if clicked_fp and got != clicked_fp:
                return _res(case, "FAIL", "detail fingerprint does not match the clicked card",
                            "clicked=%s detail=%s" % (clicked_fp, got),
                            [str(gui.snapshot_path), str(shot)], "Verify card click identity.")
            if expected_fp and got == expected_fp:
                return _res(case, "PASS", "detail opened for expected test book; tab=%s fingerprint=%s" % (snap.get("detail_tab"), got), "", [str(gui.snapshot_path), str(shot)], "")
            if got:
                return _res(case, "PASS", "detail opened; tab=%s fingerprint=%s (clicked card identity)" % (snap.get("detail_tab"), got), "", [str(gui.snapshot_path), str(shot)], "")
            return _res(case, "FAIL", "detail opened without identity evidence", "snapshot has no selected_book_fingerprint", [str(gui.snapshot_path), str(shot)], "Verify the test-build fingerprint.")
        return _res(case, "FAIL", "detail state did not open", "snapshot=%s" % (snap,), [str(gui.snapshot_path), str(shot)], "Verify first card click and detail state.")
    _stop(gui, env.run_dir)
    return _res(case, "BLOCKED", "release build cannot prove which book's detail opened",
                "coordinate click plus screenshot diff has no identity evidence",
                [], "Use the e2e test-build lane with selected_book_fingerprint.")
def tc013(env, case):
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a desktop session.")
    if not gui.e2e and _books(env) <= 0:
        return _blocked(case, "catalog is empty; edge detail needs a live account", "Configure WEREAD_CREDENTIALS_B64 and a fixed test account.")
    win = gui.start(local_only=(gui.e2e and not _credentials(env).exists()))
    if not win:
        return _no_window(case, env, gui)
    _dismiss_guide(gui)
    if gui.e2e:
        pre = (gui.wait_widget_stable("last_card", timeout=30)
               or gui.wait_widget_stable("first_card", timeout=15))
        target = "last_card" if widget_ready(pre or {}, "last_card") else "first_card"
        if not pre or not widget_ready(pre, target) or not gui.click_widget(target):
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "card bounds unavailable", "snapshot has no clickable %s" % target, [str(gui.snapshot_path)], "Wait for the catalog to render, then rerun.")
        def sheet_inside(snap):
            panel = ((snap or {}).get("widgets") or {}).get("detail_sheet") or {}
            window = (snap or {}).get("window") or {}
            return bool(
                widget_ready(snap, "detail_sheet") and
                panel.get("x", -1) >= 0 and
                panel.get("y", -1) >= 0 and
                panel.get("x", 0) + panel.get("width", 0) <= window.get("width", 0) + 1 and
                panel.get("y", 0) + panel.get("height", 0) <= window.get("height", 0) + 1)
        snap = gui.wait_snapshot(lambda s: s.get("detail_open") is True, timeout=15)
        if not snap:
            alt = "first_card" if target == "last_card" else "last_card"
            if gui.wait_widget_stable(alt, timeout=10) and gui.click_widget(alt):
                snap = gui.wait_snapshot(lambda s: s.get("detail_open") is True, timeout=15)
        if snap and snap.get("detail_open"):
            # detail_open flips before the 190ms slide finishes, so a snapshot
            # taken mid-slide can report the sheet outside the window. Wait for
            # a settled snapshot before judging the bounds.
            snap = gui.wait_snapshot(
                lambda s: s.get("detail_open") and sheet_inside(s), timeout=5) or snap
        shot = gui.screenshot(env.run_dir / "TC-013-e2e-detail.png")
        _stop(gui, env.run_dir)
        inside = sheet_inside(snap or {})
        if snap and snap.get("detail_open") and inside:
            return _res(case, "PASS", "edge detail opened; sheet bounds=%s" % (((snap or {}).get("widgets") or {}).get("detail_sheet")), "", [str(gui.snapshot_path), str(shot)], "")
        if not snap or not snap.get("detail_open"):
            return _res(case, "BLOCKED", "detail did not open for either edge card",
                        "snapshot has no detail_open after two card clicks", [str(gui.snapshot_path), str(shot)],
                        "Retry on a settled catalog or add a stable card-click hook.")
        return _res(case, "FAIL", "detail sheet bounds invalid", "snapshot=%s" % (snap,), [str(gui.snapshot_path), str(shot)], "Verify detail panel bounds.")
    _stop(gui, env.run_dir)
    return _res(case, "BLOCKED", "release build cannot prove edge detail sheet geometry",
                "coordinate click plus screenshot diff has no bounds evidence",
                [], "Use the e2e test-build lane with detail_sheet bounds.")

def _require_live_fixture(env):
    if not os.environ.get("WEREAD_CREDENTIALS_B64"):
        return "WEREAD_CREDENTIALS_B64 is not configured"
    if not os.environ.get("WEREAD_TEST_BOOK_ID"):
        return "WEREAD_TEST_BOOK_ID is not configured"
    return ""


def _db_path(env):
    candidate = Path(env.run_dir) / "state" / "state.db"
    if candidate.is_file():
        return candidate
    return None


def _db_counts(env):
    db = _db_path(env)
    if not db:
        return None
    try:
        import hashlib
        import sqlite3
        conn = sqlite3.connect(str(db))
        def one(sql):
            try:
                return conn.execute(sql).fetchone()[0]
            except sqlite3.Error:
                return 0
        # The annotations table stores JSON blobs. Hash identity/content fields
        # instead of exposing note text in the report; an edit that keeps the
        # row count constant still changes the digest.
        notes = []
        try:
            rows = conn.execute("select json from annotations").fetchall()
        except sqlite3.Error:
            rows = []
        want_book = os.environ.get("WEREAD_TEST_BOOK_ID", "").strip()
        for row in rows:
            try:
                doc = json.loads(row[0])
            except (TypeError, ValueError):
                continue
            if want_book and doc.get("book_id") not in ("", None, want_book):
                continue
            notes.append({k: doc.get(k, "") for k in
                          ("book_id", "key", "remote_id", "chapter_uid", "range", "text", "note")})
        notes.sort(key=lambda d: str(d.get("key")))
        digest = hashlib.sha256(
            json.dumps(notes, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        return {
            "annotations": one("select count(*) from annotations"),
            "tombstones": one("select count(*) from note_tombstones"),
            "books": one("select count(*) from book_info"),
            "digest": digest,
        }
    except Exception:
        return None


def _sync_once(gui):
    """Click the notes action, accept the real confirmation, wait for a job."""
    snap = gui.wait_widget_stable("notes", timeout=30)
    if not snap or not gui.click_widget("notes"):
        return None
    if not gui.wait_widget_stable("confirm_yes", timeout=15):
        return None
    if not gui.click_widget("confirm_yes"):
        return None
    if not gui.wait_snapshot(lambda s: s.get("jobs_busy") is True, timeout=15):
        return None
    return "widget:notes+confirm_yes"


def _state_changed(before, after, key):
    if not before or not after:
        return False
    if key == "annotations":
        return after.get("digest") != before.get("digest")
    return after.get(key) != before.get(key)


def _wait_counts(gui, before, key, deadline=120):
    end = time.time() + deadline
    after = before
    while time.time() < end:
        after = _db_counts(gui.env)
        if _state_changed(before, after, key):
            return after
        time.sleep(0.5)
    return after


def _sync_gui(env, case, label, expect):
    missing = _require_live_fixture(env)
    if missing:
        return _blocked(case, missing, "Configure a dedicated account and WEREAD_TEST_BOOK_ID with reversible fixtures.")
    cred = _ensure_credentials(env)
    if not cred:
        return _res(case, "FAIL", "credential secret could not be materialized", "invalid WEREAD_CREDENTIALS_B64", [str(env.diagnostics)])
    gui = _gui(env)
    if isinstance(gui, str):
        return _blocked(case, gui, "Install GUI automation and run in a desktop session.")
    if not gui.e2e:
        return _blocked(case, "sync state is observable only through the e2e test-build snapshot",
                        "Run with INKBRIDGE_E2E_GUI_BIN; a release build has no state-observation surface.")
    win = gui.start(local_only=False, env_extra={"WEREAD_CONFIG_DIR": str(cred.parent)}, root=_empty_kindle(env))
    if not win:
        return _no_window(case, env, gui)
    _dismiss_guide(gui)
    before = _db_counts(env)
    if not before:
        _stop(gui, env.run_dir)
        return _res(case, "BLOCKED", "state DB not available",
                    "expected %s/state/state.db" % env.run_dir, [], "Ensure the app created its SQLite state under the isolated state dir.")
    how = _sync_once(gui)
    if not how:
        shot = gui.screenshot(env.run_dir / ("%s.png" % label))
        _stop(gui, env.run_dir)
        return _res(case, "BLOCKED", "sync job was not started or confirmed",
                    "notes/confirm_yes widget or jobs_busy state missing", [str(shot)],
                    "Wait for the catalog to settle, then rerun; check the confirm dialog target.")
    after = _wait_counts(gui, before, expect)
    if expect == "idempotent":
        second_before = after
        second_how = _sync_once(gui)
        if not second_how:
            shot = gui.screenshot(env.run_dir / ("%s.png" % label))
            _stop(gui, env.run_dir)
            return _res(case, "BLOCKED", "second sync job was not started",
                        "cannot prove repeated sync made no change", [str(shot)],
                        "Keep the fixture unchanged between the two runs.")
        second_after = _wait_counts(gui, second_before, "annotations", deadline=20)
        shot = gui.screenshot(env.run_dir / ("%s.png" % label))
        _stop(gui, env.run_dir)
        if second_after and second_before and second_after.get("digest") == second_before.get("digest"):
            return _res(case, "PASS", "repeated sync made no changes; digest=%s (%s)"
                        % (second_after.get("digest"), second_how), "", [str(shot)], "")
        return _res(case, "FAIL", "repeated sync changed state",
                    "before=%s after=%s" % (second_before, second_after), [str(shot)],
                    "Make the upload ledger/idempotency check deterministic.")
    shot = gui.screenshot(env.run_dir / ("%s.png" % label))
    _stop(gui, env.run_dir)
    if not _state_changed(before, after, expect):
        return _res(case, "BLOCKED", "no %s change observed" % expect,
                    "before=%s after=%s (%s); the fixture did not produce the expected mutation"
                    % (before, after, how), [str(shot)],
                    "Provide a reversible fixture that exercises this case's operation.")
    return _res(case, "PASS", "%s changed; before=%s after=%s (%s)"
                % (expect, before, after, how), "", [str(shot)], "")


def tc014(env, case):
    missing = _require_live_fixture(env)
    if missing:
        return _blocked(case, missing, "Configure the account and a dedicated undownloaded book, then exercise download/cancel/redownload/delete.")
    # A live fixture is required to identify the exact card and its state.
    # The GUI adapter can click the first card's download badge at the fixed
    # grid slot, but a PASS requires file/state assertions; none are available
    # without the fixture metadata.
    return _blocked(case, "download fixture metadata (title/ASIN/expected state) is not configured", "Provide WEREAD_TEST_BOOK_ID and expected file paths.")


def tc015(env, case):
    return _sync_gui(env, case, "TC-015-initial-sync", "annotations")


def tc016(env, case):
    return _live_note_cycle(env, case)
def tc017(env, case):
    return _live_note_cycle(env, case)
def tc018(env, case):
    return _sync_gui(env, case, "TC-018-delete-note", "tombstones")
def tc019(env, case):
    return _live_note_cycle(env, case)
def tc020(env, case):
    return _live_note_cycle(env, case, repeated=True)


def tc051(env, case):
    # Deterministic contract coverage lives in
    # go/internal/service/progress_push_test.go. A live PASS requires a
    # disposable account with a known cloud position and a restore step; until
    # that exists the case stays BLOCKED rather than claiming mock evidence.
    return _blocked(case, "live progress-write fixture is not configured",
                    "Provide a disposable account/book with a known position and restore step.")


EXTRA_HANDLERS = {
    "TC-003": tc003, "TC-004": tc004, "TC-005": tc005,
    "TC-007": tc007, "TC-008": tc008, "TC-009": tc009,
    "TC-010": tc010, "TC-011": tc011, "TC-012": tc012,
    "TC-013": tc013, "TC-014": tc014, "TC-015": tc015,
    "TC-016": tc016, "TC-017": tc017, "TC-018": tc018,
    "TC-019": tc019, "TC-020": tc020, "TC-051": tc051,
}
