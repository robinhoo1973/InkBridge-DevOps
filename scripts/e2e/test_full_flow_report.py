#!/usr/bin/env python3
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))


def posix_path(value):
    """Git Bash on Windows needs forward slashes for scripts and args."""
    return Path(value).as_posix()


def bash_exe():
    """`bash` on Windows PATH is often WSL, not Git Bash."""
    if os.name != "nt":
        return "bash"
    candidates = [
        os.environ.get("BASH_EXE", ""),
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return "bash"


def png_bytes(blank=False, width=320, height=200):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    if blank:
        raw = b"".join(b"\x00" + b"\xff" * (width * 3) for _ in range(height))
    else:
        raw = b"".join(
            b"\x00" + bytes((x * 7 + y * 13) % 256 for x in range(width * 3))
            for y in range(height)
        )
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class FullFlowReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        os.makedirs(os.path.join(self.dir, "logs"))
        os.makedirs(os.path.join(self.dir, "screenshots"))
        self.cases = [
            ("install", "PASS", "installed v0.1.0"),
            ("registration", "PASS", "desktop entry Exec=/x/inkbridge"),
            ("launch", "PASS", "window visible"),
            ("kindle", "PASS", "Kindle mounted at /media/runner/Kindle"),
            ("restart", "PASS", "restart state preserved"),
            ("session", "PASS", "session launch ok"),
        ]
        self.write("logs/linux-app.log", "InkBridge started\n")
        self.write("logs/linux-install.log", "InkBridge installer v0.1.0\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def screenshot(self, name, blank=False, suffix="PASS", prefix=""):
        path = os.path.join(self.dir, "screenshots", "%s%s-%s.png" % (prefix, name, suffix))
        with open(path, "wb") as f:
            f.write(png_bytes(blank=blank))

    def shot_path(self, name, suffix="PASS", prefix=""):
        return os.path.join(self.dir, "screenshots", "%s%s-%s.png" % (prefix, name, suffix))

    def write_report(self, suite="linux-smoke", manifest=None, cases=None):
        cases = cases or self.cases
        with open(os.path.join(self.dir, "suite.txt"), "w", encoding="utf-8") as f:
            f.write(suite + "\n")
        with open(os.path.join(self.dir, "phases.tsv"), "w", encoding="utf-8") as f:
            f.write("2026-12-11T00:00:00Z\ttests\tPASS\t\n")
        with open(os.path.join(self.dir, "cases.tsv"), "w", encoding="utf-8") as f:
            for name, status, detail in cases:
                f.write("2026-12-11T00:00:01Z\t%s\t%s\t%s\n" % (name, status, detail))
        if manifest is not None:
            with open(os.path.join(self.dir, "assertions.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f)
        prefix = "linux-" if suite == "linux-smoke" else ""
        for name, status, _ in cases:
            if status == "PASS":
                self.screenshot(name, prefix=prefix)
        return self.run_report()

    def run_report(self):
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "report.py"),
             "--dir", self.dir, "--os", "linux", "--product-ref", "test",
             "--provenance", "test-build"],
            text=True, capture_output=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(os.path.join(self.dir, "results.json"), encoding="utf-8") as f:
            return json.load(f)

    def run_validate(self):
        return subprocess.run(
            [sys.executable, os.path.join(HERE, "validate_report.py"), "--dir", self.dir],
            text=True, capture_output=True,
        )

    def case(self, doc, name):
        return next(c for c in doc["cases"] if c["name"] == name)

    def test_utf16_log_elements_are_read(self):
        with open(os.path.join(self.dir, "logs", "utf16.log"), "w", encoding="utf-16") as f:
            f.write("InkBridge installer\n")
        manifest = {"cases": {"ok": {"assertions": [
            {"id": "actual", "source": "actual", "present": ["ok"]},
            {"id": "log", "source": "file", "path": "logs/utf16.log",
             "detector": "file_contains", "present": ["InkBridge"]},
        ]}}}
        doc = self.write_report(suite="custom", manifest=manifest,
                                cases=[("ok", "PASS", "ok")])
        self.assertEqual(doc["verdict"], "PASS", doc["reason"])

    def test_windows_suite_paths_and_skip(self):
        self.write("logs/windows-app.log", "InkBridge started\n")
        self.write("logs/windows-app.err.log", "no stderr\n")
        self.write("logs/windows-install.log", "InkBridge installed\n")
        cases = [
            ("desktop", "PASS", "desktop interactive"),
            ("install", "PASS", "installed 0.1.0"),
            ("registration", "SKIP", "N/A: portable install has no Start Menu entry"),
            ("launch", "PASS", "window visible"),
            ("kindle", "PASS", "Kindle mounted at K:\\"),
            ("fixture", "PASS", "clippings=12 sdr=True krds=10"),
            ("write", "PASS", "write-probe verified"),
            ("restart", "PASS", "restart state preserved"),
            ("session", "PASS", "session launch ok"),
        ]
        doc = self.write_report(suite="windows-smoke", cases=cases)
        self.assertEqual(doc["verdict"], "PASS", doc["reason"])
        self.assertEqual(self.case(doc, "registration")["verdict"], "SKIPPED")
        self.assertEqual(doc["counts"]["SKIPPED"], 1)

    def test_manifest_declares_every_suite_case(self):
        with open(os.path.join(HERE, "full-flow-assertions.json"), encoding="utf-8") as f:
            manifest = json.load(f)
        for suite, entry in manifest["suites"].items():
            self.assertTrue(entry["cases"], suite)
            for name, spec in entry["cases"].items():
                self.assertTrue(spec["assertions"], "%s/%s" % (suite, name))
                self.assertTrue(any(a.get("source") == "actual" for a in spec["assertions"]),
                                "%s/%s has no actual assertion" % (suite, name))
                if suite == "product-api":
                    self.assertTrue(any(a.get("source") in ("file", "screenshot") for a in spec["assertions"]),
                                    "%s/%s has no file/snapshot evidence" % (suite, name))
                else:
                    self.assertTrue(any(a.get("source") == "screenshot" for a in spec["assertions"]),
                                    "%s/%s has no screenshot assertion" % (suite, name))
                for assertion in spec["assertions"]:
                    for pattern in assertion.get("present", []) + assertion.get("absent", []):
                        re.compile(pattern)

    def test_pass_requires_elements_and_evidence(self):
        doc = self.write_report()
        self.assertEqual(doc["verdict"], "PASS", doc["reason"])
        install = self.case(doc, "install")
        self.assertEqual(install["verdict"], "PASS")
        self.assertTrue(install["assertions"])
        self.assertTrue(all(a["ok"] for a in install["assertions"]))
        self.assertEqual(self.run_validate().returncode, 0)

    def test_missing_actual_element_fails(self):
        cases = list(self.cases)
        cases[0] = ("install", "PASS", "nothing useful")
        doc = self.write_report(cases=cases)
        self.assertEqual(self.case(doc, "install")["verdict"], "FAIL")
        self.assertEqual(doc["verdict"], "FAIL")
        self.assertIn("missing expected output element", self.case(doc, "install")["reason"])

    def test_missing_screenshot_is_error(self):
        cases = list(self.cases)
        doc = self.write_report(cases=cases)
        # Re-run after deleting one required screenshot.
        os.unlink(self.shot_path("launch", prefix="linux-"))
        doc = self.run_report()
        self.assertEqual(self.case(doc, "launch")["verdict"], "ERROR")
        self.assertEqual(doc["verdict"], "ERROR")
        self.assertEqual(self.run_validate().returncode, 0)

    def test_blank_screenshot_fails(self):
        cases = list(self.cases)
        doc = self.write_report(cases=cases)
        os.unlink(self.shot_path("launch", prefix="linux-"))
        self.screenshot("launch", blank=True, prefix="linux-")
        doc = self.run_report()
        self.assertEqual(self.case(doc, "launch")["verdict"], "FAIL")
        self.assertIn("blank", self.case(doc, "launch")["reason"])

    def test_forbidden_log_element_fails(self):
        self.write("logs/linux-app.log", "InkBridge started\npanic: boom\n")
        doc = self.write_report()
        self.assertEqual(self.case(doc, "launch")["verdict"], "FAIL")
        self.assertEqual(doc["verdict"], "FAIL")

    def test_missing_assertion_spec_is_error(self):
        doc = self.write_report(suite="unknown-smoke")
        self.assertEqual(doc["verdict"], "ERROR")
        self.assertTrue(all(c["verdict"] == "ERROR" for c in doc["cases"]))

    def test_skip_is_not_converted_to_pass(self):
        manifest = {"cases": {
            "ok": {"assertions": [
                {"id": "actual", "source": "actual", "present": ["ok"]},
                {"id": "log", "source": "file", "path": "logs/linux-app.log",
                 "detector": "file_contains", "present": ["InkBridge"]},
            ]},
            "optional": {"assertions": [
                {"id": "actual", "source": "actual", "present": ["ran"]},
                {"id": "log", "source": "file", "path": "logs/linux-app.log",
                 "detector": "file_contains", "present": ["InkBridge"]},
            ]},
        }}
        cases = [("ok", "PASS", "ok"), ("optional", "SKIP", "online=false")]
        self.write("logs/linux-app.log", "InkBridge started\n")
        doc = self.write_report(suite="custom", manifest=manifest, cases=cases)
        self.assertEqual(doc["verdict"], "PASS")
        self.assertEqual(self.case(doc, "optional")["verdict"], "SKIPPED")
        self.assertEqual(doc["counts"]["SKIPPED"], 1)
        self.assertEqual(doc["counts"]["PASS"], 1)

    def test_actual_only_manifest_is_rejected(self):
        manifest = {"cases": {"ok": {"assertions": [
            {"id": "actual", "source": "actual", "present": ["ok"]},
        ]}}}
        doc = self.write_report(suite="custom", manifest=manifest,
                                cases=[("ok", "PASS", "ok")])
        self.assertEqual(doc["verdict"], "ERROR")
        self.assertIn("no file/log/screenshot evidence", self.case(doc, "ok")["reason"])

    def test_redaction_marker_fails_closed(self):
        self.write_report()
        with open(os.path.join(self.dir, "logs", "linux-app.log"), "a", encoding="utf-8") as f:
            f.write("E2E_LEAK_DETECTED\n")
        doc = self.run_report()
        self.assertEqual(doc["verdict"], "ERROR")
        self.assertIn("security-leak", [c["name"] for c in doc["cases"]])

    def test_suite_fail_cannot_be_upgraded(self):
        cases = list(self.cases)
        cases[0] = ("install", "FAIL", "installed v0.1.0")
        doc = self.write_report(cases=cases)
        self.assertEqual(self.case(doc, "install")["verdict"], "FAIL")
        self.assertEqual(doc["verdict"], "FAIL")

    def test_validator_rejects_missing_provenance(self):
        doc = {
            "suite": "linux-smoke",
            "verdict": "PASS",
            "phases": [],
            "cases": [{
                "name": "install",
                "status": "PASS",
                "verdict": "PASS",
                "reason": "",
                "assertions": [{"id": "a", "source": "actual", "ok": True, "detail": "ok"}],
            }],
            "screenshots": [],
        }
        with open(os.path.join(self.dir, "results.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f)
        proc = self.run_validate()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("provenance", proc.stderr)

    def test_validator_rejects_status_only_pass(self):
        doc = {
            "suite": "linux-smoke",
            "provenance": "test-build",
            "verdict": "PASS",
            "phases": [],
            "cases": [{
                "name": "install",
                "status": "PASS",
                "verdict": "PASS",
                "reason": "",
                "assertions": [],
            }],
            "screenshots": [],
        }
        with open(os.path.join(self.dir, "results.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f)
        proc = self.run_validate()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("PASS without assertions", proc.stderr)

    def test_validator_rejects_mismatched_top_verdict(self):
        doc = {
            "suite": "linux-smoke",
            "provenance": "test-build",
            "verdict": "PASS",
            "phases": [],
            "cases": [{
                "name": "install",
                "status": "PASS",
                "verdict": "FAIL",
                "reason": "missing element",
                "assertions": [],
            }],
            "screenshots": [],
        }
        with open(os.path.join(self.dir, "results.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f)
        proc = self.run_validate()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("does not match", proc.stderr)

    def test_package_and_gate_use_adjudicated_verdict(self):
        doc = self.write_report()
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "package_report.py"), "--dir", self.dir],
            text=True, capture_output=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(os.path.join(self.dir, "README.txt"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("Verdict: PASS", readme)
        gate = subprocess.run(
            [bash_exe(), posix_path(os.path.join(HERE, "gate.sh")), posix_path(self.dir)],
            text=True, capture_output=True,
            env=dict(os.environ, PYTHON=posix_path(sys.executable)),
        )
        self.assertNotEqual(gate.returncode, 0)
        self.assertIn("test-build", gate.stderr + gate.stdout)
        gate = subprocess.run(
            [bash_exe(), posix_path(os.path.join(HERE, "gate.sh")),
             "--allow-test-build", posix_path(self.dir)],
            text=True, capture_output=True,
            env=dict(os.environ, PYTHON=posix_path(sys.executable)),
        )
        self.assertEqual(gate.returncode, 0, gate.stderr + gate.stdout)

        cases = list(self.cases)
        cases[0] = ("install", "PASS", "nothing useful")
        doc = self.write_report(cases=cases)
        self.assertEqual(doc["verdict"], "FAIL")
        package = subprocess.run(
            [sys.executable, os.path.join(HERE, "package_report.py"), "--dir", self.dir],
            text=True, capture_output=True,
        )
        self.assertEqual(package.returncode, 0, package.stderr)
        gate = subprocess.run(
            [bash_exe(), posix_path(os.path.join(HERE, "gate.sh")),
             "--allow-test-build", posix_path(self.dir)],
            text=True, capture_output=True,
            env=dict(os.environ, PYTHON=posix_path(sys.executable)),
        )
        self.assertNotEqual(gate.returncode, 0)


if __name__ == "__main__":
    unittest.main()
