"""Small cross-platform GUI adapter used by the GUI test cases.

The product is a Fyne canvas: there are no native child controls. The adapter
therefore uses window geometry plus mouse coordinates, with screenshots for
every assertion. If pyautogui/pygetwindow are unavailable it fails closed;
callers return BLOCKED rather than inventing a PASS.
"""
import json
import os
import platform
import subprocess
import time
import uuid
from pathlib import Path

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"


class GUIUnavailable(RuntimeError):
    pass


def widget_ready(snapshot, name):
    """A widget is clickable only when visible with laid-out bounds."""
    snapshot = snapshot or {}
    b = (snapshot.get("widgets") or {}).get(name) or {}
    return bool(
        b.get("found")
        and b.get("visible")
        and int(b.get("width") or 0) > 0
        and int(b.get("height") or 0) > 0
    )


class GUI:
    def __init__(self, env):
        try:
            import pyautogui
        except Exception as exc:  # pragma: no cover - depends on runner image
            raise GUIUnavailable("pyautogui unavailable: %s" % exc)
        try:
            import pygetwindow
        except Exception:
            pygetwindow = None
        self.pyautogui = pyautogui
        self.pygetwindow = pygetwindow
        self.env = env
        self.proc = None
        self.window = None
        self.start_error = ""
        self.e2e_bin = os.environ.get("INKBRIDGE_E2E_GUI_BIN", "")
        self.e2e = bool(self.e2e_bin)
        # One snapshot file per GUI instance (case), so later cases cannot
        # overwrite an earlier case's evidence or be mistaken for it.
        self.snapshot_path = Path(env.run_dir) / ("e2e-snapshot-%s.json" % uuid.uuid4().hex[:12])

    def start(self, local_only=True, env_extra=None, title="Kindle", root=None, state_dir=None):
        if self.proc and self.proc.poll() is None:
            return self.window
        if self.e2e and title == "Kindle":
            # RunE2E appends this marker; never bind to a user's installed app.
            title = "e2e"
        binary = self.e2e_bin or self.env.app_bin
        if not binary or not Path(binary).exists():
            self.start_error = "GUI binary not found: %s" % binary
            return None
        argv = [str(binary)]
        argv += ["-local-only"] if local_only else []
        state = Path(state_dir) if state_dir else (self.env.run_dir / "state")
        argv += ["-state-dir", str(state)]
        effective_root = self.env.kindle_root if root is None else root
        if effective_root:
            argv += ["-root", str(effective_root)]
        if self.e2e:
            argv += ["-e2e-state", str(self.snapshot_path)]
        e = os.environ.copy()
        # Keep the app on the test HOME so a developer's real WeRead session
        # cannot leak into TC-003 or any clean-session assertion.
        e["HOME"] = str(self.env.home)
        e.setdefault("WEREAD_CONFIG_DIR", str(self.env.home / ".config" / "weread"))
        e.update(env_extra or {})
        self.log = Path(self.env.run_dir) / "gui-app.log"
        self._logfh = open(self.log, "ab")
        self.proc = subprocess.Popen(argv, env=e, stdout=self._logfh, stderr=subprocess.STDOUT)
        return self.wait_window(title)

    def snapshot(self):
        """Return the latest read-only e2e snapshot, or None.

        The pid field binds the file to this process. A stale snapshot from a
        previous run or another test build must never be accepted.
        """
        if not self.e2e:
            return None
        try:
            with open(self.snapshot_path, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            return None
        if not self.proc or doc.get("pid") != self.proc.pid:
            return None
        return doc

    def wait_snapshot(self, predicate=None, timeout=30):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.proc and self.proc.poll() is not None:
                return None
            snap = self.snapshot()
            if snap and (predicate is None or predicate(snap)):
                return snap
            time.sleep(0.2)
        return None

    def wait_widget_stable(self, name, predicate=None, timeout=30):
        """Wait for a clickable widget whose bounds survived two samples.

        The first snapshots are written before the client-side titlebar and
        catalog complete layout; clicking those bounds can land on an old
        position. Require shown, an idle job queue, and unchanged bounds.
        """
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            if self.proc and self.proc.poll() is not None:
                return None
            snap = self.snapshot()
            if (snap and snap.get("shown") is True
                    and snap.get("jobs_busy") is False
                    and widget_ready(snap, name)
                    and (predicate is None or predicate(snap))):
                b = (snap.get("widgets") or {}).get(name) or {}
                win = snap.get("window") or {}
                key = (b.get("x"), b.get("y"), b.get("width"), b.get("height"),
                       win.get("width"), win.get("height"))
                if key == last:
                    return snap
                last = key
            else:
                last = None
            time.sleep(0.2)
        return None

    def widget_bounds(self, name):
        snap = self.snapshot()
        if not snap or not self.window:
            return None
        b = (snap.get("widgets") or {}).get(name)
        if not widget_ready(snap, name):
            return None
        r = self.rect()
        win = snap.get("window") or {}
        if not r:
            return None
        # The snapshot reports Fyne canvas units; the OS rect may be in
        # physical pixels (HiDPI X11, DPI-aware Windows). Apply the canvas
        # scale only when the rect/canvas ratio confirms that the OS reports
        # physical units; on platforms whose automation APIs are already
        # DPI-virtualized the ratio stays 1 and no scaling is applied.
        scale = float(win.get("scale") or 1)
        cw = int(win.get("width") or 0)
        ch = int(win.get("height") or 0)
        if cw <= 0 or ch <= 0 or scale <= 0:
            return None
        ratio = r["width"] / float(cw)
        if abs(ratio - scale) <= 0.05:
            pass
        elif abs(ratio - 1.0) <= 0.05:
            scale = 1.0
        else:
            # Unknown DPI/client-area translation. A wrong click is worse than
            # a blocked case, so let the caller report BLOCKED.
            return None
        off_x = max(0, (r["width"] - int(cw * scale)) // 2) if cw else 0
        off_y = max(0, r["height"] - int(ch * scale)) if ch else 0
        return {
            "left": r["left"] + off_x + int(int(b["x"]) * scale),
            "top": r["top"] + off_y + int(int(b["y"]) * scale),
            "width": int(int(b["width"]) * scale),
            "height": int(int(b["height"]) * scale),
        }

    def click_widget(self, name, clicks=1):
        b = self.widget_bounds(name)
        if not b:
            return False
        try:
            self.window.activate()
        except Exception:
            pass
        # A click that immediately follows windowactivate can be consumed by
        # the focus change on a loaded hosted runner.
        time.sleep(0.25)
        x = b["left"] + b["width"] // 2
        y = b["top"] + b["height"] // 2
        if IS_LINUX and self.e2e:
            # Use window-relative XTEST coordinates: screen geometry can be
            # offset by the WM frame on hosted runners.
            cmd = None
            wid = getattr(self.window, "id", None)
            snap = self.snapshot()
            wb = ((snap or {}).get("widgets") or {}).get(name) or {}
            if wid and wb.get("found"):
                wx = int(int(wb.get("x") or 0) + int(wb.get("width") or 0) // 2)
                wy = int(int(wb.get("y") or 0) + int(wb.get("height") or 0) // 2)
                cmd = ["xdotool", "mousemove", "--window", str(wid), str(wx), str(wy)]
            else:
                cmd = ["xdotool", "mousemove", "--sync", str(x), str(y)]
            if clicks > 1:
                cmd += ["click", "--repeat", str(clicks), "--delay", "150", "1"]
            else:
                cmd += ["click", "1"]
            try:
                subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except Exception:
                pass
        self.pyautogui.click(x, y, clicks=clicks, interval=0.15)
        return True

    def _x11_window(self, title=None):
        import subprocess
        cmd = ["xdotool", "search", "--onlyvisible"]
        if self.e2e and self.proc:
            cmd += ["--pid", str(self.proc.pid)]
        if title:
            cmd += ["--name", title]
        try:
            ids = subprocess.check_output(cmd, text=True).split()
        except Exception:
            return None
        for wid in ids:
            try:
                if self.e2e:
                    name = subprocess.check_output(
                        ["xdotool", "getwindowname", wid], text=True).strip()
                    if not name.endswith("[e2e]"):
                        continue
                out = subprocess.check_output(["xdotool", "getwindowgeometry", "--shell", wid], text=True)
                vals = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
                w = type("X11Window", (), {})()
                w.id = wid
                w.title = title or "e2e"
                w.visible = True
                w.left = int(vals.get("X", 0))
                w.top = int(vals.get("Y", 0))
                w.width = int(vals.get("WIDTH", 0))
                w.height = int(vals.get("HEIGHT", 0))
                w.activate = lambda wid=wid: self._activate_x11(wid)
                return w
            except Exception:
                continue
        return None

    def _activate_x11(self, wid):
        # Openbox under hosted X11 can ignore a bare windowactivate; EWMH
        # activation via wmctrl followed by a synchronous xdotool activate
        # makes the first synthesized click land on the app.
        for cmd in (["wmctrl", "-i", "-a", str(wid)],
                    ["xdotool", "windowactivate", "--sync", str(wid)]):
            try:
                subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

    def _quartz_window(self):
        if not self.proc:
            return None
        try:
            import Quartz
        except Exception:
            return None
        try:
            wins = Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID)
        except Exception:
            return None
        best = None
        for info in wins or []:
            try:
                if int(info.get("kCGWindowOwnerPID", -1)) != self.proc.pid:
                    continue
                if int(info.get("kCGWindowLayer", 0)) != 0:
                    continue
                b = info.get("kCGWindowBounds") or {}
                w = int(b.get("Width", 0)); h = int(b.get("Height", 0))
                if w <= 0 or h <= 0:
                    continue
                if best is None or w * h > best[0]:
                    best = (w * h, info, b)
            except Exception:
                continue
        if best is None:
            return None
        _, info, b = best
        win = type("QuartzWindow", (), {})()
        win.id = info.get("kCGWindowNumber")
        win.title = "e2e"
        win.visible = True
        win.left = int(b.get("X", 0))
        win.top = int(b.get("Y", 0))
        win.width = int(b.get("Width", 0))
        win.height = int(b.get("Height", 0))
        win.activate = lambda: subprocess.call(
            ["osascript", "-e",
             'tell application "System Events" to set frontmost of first process whose unix id is %d to true' % self.proc.pid],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return win

    def _window_pid(self, window):
        if not IS_WIN:
            return None
        hwnd = getattr(window, "_hWnd", None)
        if not hwnd:
            return None
        try:
            import ctypes
            pid = ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            return int(pid.value)
        except Exception:
            return None

    def _e2e_window(self, title):
        """Find only the window owned by the launched test-build process."""
        if not self.proc or self.proc.poll() is not None:
            return None
        if IS_LINUX:
            return self._x11_window()
        if IS_MAC:
            return self._quartz_window()
        if self.pygetwindow is None:
            return None
        try:
            windows = [w for w in self.pygetwindow.getAllWindows()
                       if (w.title or "").strip().endswith("[e2e]") and w.visible
                       and not getattr(w, "isMinimized", False)]
        except Exception:
            return None
        for w in windows:
            if self._window_pid(w) == self.proc.pid:
                return w
        return None

    def wait_window(self, title="Kindle", timeout=60):
        deadline = time.time() + timeout
        while time.time() < deadline:
            wins = []
            if self.e2e:
                w = self._e2e_window(title)
                if w:
                    wins = [w]
            elif self.pygetwindow is not None:
                try:
                    wins = [w for w in self.pygetwindow.getAllWindows() if title in (w.title or "") and w.visible]
                except Exception:
                    wins = []
            elif IS_LINUX:
                w = self._x11_window(title)
                if w:
                    wins = [w]
            if wins:
                self.window = wins[0]
                try:
                    self.window.activate()
                except Exception:
                    pass
                return self.window
            if self.proc and self.proc.poll() is not None:
                return None
            time.sleep(0.25)
        return None

    def rect(self):
        w = self.window
        if not w:
            return None
        # Maximize/restore moves and resizes the X11 client window; the object
        # returned by wait_window keeps the startup geometry.
        if IS_MAC and self.e2e:
            w2 = self._quartz_window()
            if w2 is not None:
                w = w2
                self.window = w2
        if IS_LINUX and getattr(w, "id", None):
            try:
                out = subprocess.check_output(
                    ["xdotool", "getwindowgeometry", "--shell", str(w.id)],
                    text=True, stderr=subprocess.DEVNULL)
                vals = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
                w.left = int(vals.get("X", w.left))
                w.top = int(vals.get("Y", w.top))
                w.width = int(vals.get("WIDTH", w.width))
                w.height = int(vals.get("HEIGHT", w.height))
            except Exception:
                pass
        if IS_WIN and self.e2e:
            # pygetwindow snapshots geometry when the window is enumerated,
            # before Fyne finishes centering it; refresh the real rect so
            # modal/titlebar clicks land on the widget.
            hwnd = getattr(w, "_hWnd", None)
            if hwnd:
                try:
                    import ctypes
                    import ctypes.wintypes as wt
                    rc = wt.RECT()
                    if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc)):
                        w.left = int(rc.left)
                        w.top = int(rc.top)
                        w.width = int(rc.right - rc.left)
                        w.height = int(rc.bottom - rc.top)
                except Exception:
                    pass
        return {"left": int(w.left), "top": int(w.top), "width": int(w.width), "height": int(w.height)}

    def click_rel(self, rx, ry, clicks=1):
        r = self.rect()
        if not r:
            return False
        x = r["left"] + int(r["width"] * rx)
        y = r["top"] + int(r["height"] * ry)
        self.pyautogui.click(x, y, clicks=clicks, interval=0.15)
        return True

    def move_rel(self, rx, ry):
        r = self.rect()
        if not r:
            return False
        self.pyautogui.moveTo(r["left"] + int(r["width"] * rx), r["top"] + int(r["height"] * ry), duration=0.2)
        return True

    def move_widget(self, name):
        b = self.widget_bounds(name)
        if not b:
            return False
        self.pyautogui.moveTo(
            b["left"] + b["width"] // 2,
            b["top"] + b["height"] // 2,
            duration=0.2,
        )
        return True

    def double_click_title(self):
        return self.click_rel(0.5, 0.02, clicks=2)

    def screenshot(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        try:
            self.pyautogui.screenshot(str(path))
            if Path(path).is_file() and Path(path).stat().st_size > 0:
                return path
        except Exception:
            pass
        if IS_MAC:
            subprocess.call(["screencapture", "-x", str(path)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif IS_LINUX:
            subprocess.call(["import", "-window", "root", str(path)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return path

    def close(self):
        if getattr(self, "_logfh", None):
            try:
                self._logfh.close()
            except Exception:
                pass
            self._logfh = None
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def decode_qr(path):
    try:
        from pyzbar.pyzbar import decode
    except Exception:
        decode = None
    if decode is not None:
        try:
            with open(path, "rb") as f:
                from PIL import Image
                img = Image.open(f)
                rows = decode(img)
            return rows[0].data.decode("utf-8", "replace") if rows else None
        except Exception:
            return None
    try:
        out = subprocess.check_output(
            ["zbarimg", "--quiet", "--raw", str(path)],
            text=True, stderr=subprocess.DEVNULL, timeout=30)
        return out.strip() or None
    except Exception:
        return None
