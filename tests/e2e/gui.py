"""Small cross-platform GUI adapter used by the GUI test cases.

The product is a Fyne canvas: there are no native child controls. The adapter
therefore uses window geometry plus mouse coordinates, with screenshots for
every assertion. If pyautogui/pygetwindow are unavailable it fails closed;
callers return BLOCKED rather than inventing a PASS.
"""
import os
import platform
import subprocess
import time
from pathlib import Path

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"


class GUIUnavailable(RuntimeError):
    pass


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

    def start(self, local_only=True, env_extra=None, title="Kindle"):
        if self.proc and self.proc.poll() is None:
            return self.window
        argv = [str(self.env.app_bin)]
        argv += ["-local-only"] if local_only else []
        argv += ["-state-dir", str(self.env.run_dir / "state")]
        e = os.environ.copy()
        e.update(env_extra or {})
        self.log = Path(self.env.run_dir) / "gui-app.log"
        self._logfh = open(self.log, "ab")
        self.proc = subprocess.Popen(argv, env=e, stdout=self._logfh, stderr=subprocess.STDOUT)
        return self.wait_window(title)

    def _x11_window(self, title):
        import subprocess
        try:
            ids = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--name", title], text=True).split()
        except Exception:
            return None
        for wid in ids:
            try:
                out = subprocess.check_output(["xdotool", "getwindowgeometry", "--shell", wid], text=True)
                vals = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
                w = type("X11Window", (), {})()
                w.id = wid
                w.title = title
                w.visible = True
                w.left = int(vals.get("X", 0))
                w.top = int(vals.get("Y", 0))
                w.width = int(vals.get("WIDTH", 0))
                w.height = int(vals.get("HEIGHT", 0))
                w.activate = lambda wid=wid: subprocess.call(["xdotool", "windowactivate", wid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return w
            except Exception:
                continue
        return None

    def wait_window(self, title="Kindle", timeout=60):
        deadline = time.time() + timeout
        while time.time() < deadline:
            wins = []
            if self.pygetwindow is not None:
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

    def double_click_title(self):
        return self.click_rel(0.5, 0.02, clicks=2)

    def screenshot(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.pyautogui.screenshot(str(path))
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
        return None
    try:
        with open(path, "rb") as f:
            from PIL import Image
            img = Image.open(f)
            rows = decode(img)
    except Exception:
        return None
    return rows[0].data.decode("utf-8", "replace") if rows else None
