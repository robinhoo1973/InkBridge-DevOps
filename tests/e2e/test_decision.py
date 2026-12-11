#!/usr/bin/env python3
import os
import struct
import tempfile
import types
import unittest
import zlib

from decision import adjudicate, PASS, FAIL, ERROR, BLOCKED, SKIPPED


def write_png(path, width=640, height=400, value=0, gradient=False):
    """Write a valid PNG. A constant value makes the image blank."""
    if gradient:
        raw = b"".join(b"\x00" + bytes((x + y) % 256 for x in range(width)) for y in range(height))
    else:
        raw = b"".join(b"\x00" + bytes([value]) * width for _ in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False)
        self.tmp.write(b"installed inkbridge\n")
        self.tmp.close()
        self.case = {
            "id": "TC-001", "phase": 1, "name": "install", "expected": "ok",
            "assertions": [
                {"id": "actual", "source": "actual", "present": ["installed .*inkbridge"], "absent": ["panic", "traceback"]},
                {"id": "evidence", "source": "evidence", "detector": "file_nonempty"},
            ],
        }
        self.gui = {
            "id": "TC-003", "phase": 2, "name": "qr", "expected": "qr",
            "assertions": [
                {"id": "actual", "source": "actual", "present": ["QR decoded"], "absent": ["panic"]},
                {"id": "shot", "source": "evidence", "detector": "screenshot"},
            ],
        }

    def tearDown(self):
        os.unlink(self.tmp.name)

    def result(self, status, actual="", reason="", evidence=None):
        return types.SimpleNamespace(status=status, actual=actual, reason=reason,
                                     evidence=evidence or [self.tmp.name], fix="")

    def test_pass_with_elements(self):
        status, reason, checks = adjudicate(self.case, self.result(PASS, "installed /x/inkbridge"))
        self.assertEqual(status, PASS)
        self.assertEqual(reason, "")
        self.assertTrue(all(c["ok"] for c in checks))

    def test_pass_without_actual_element_is_fail(self):
        status, reason, _ = adjudicate(self.case, self.result(PASS, "nothing useful"))
        self.assertEqual(status, FAIL)
        self.assertIn("missing expected output element", reason)

    def test_pass_with_forbidden_element_is_fail(self):
        status, reason, _ = adjudicate(self.case, self.result(PASS, "installed /x/inkbridge\npanic: boom"))
        self.assertEqual(status, FAIL)
        self.assertIn("forbidden", reason)

    def test_pass_without_assertions_is_error(self):
        case = {"id": "X", "assertions": []}
        status, reason, _ = adjudicate(case, self.result(PASS, "ok"))
        self.assertEqual(status, ERROR)
        self.assertIn("declared assertions", reason)

    def test_gui_missing_screenshot_is_error(self):
        status, reason, _ = adjudicate(self.gui, self.result(PASS, "QR decoded", evidence=[self.tmp.name]))
        self.assertEqual(status, ERROR)
        self.assertIn("screenshot", reason)

    def test_gui_blank_screenshot_is_fail(self):
        path = os.path.join(tempfile.mkdtemp(), "blank.png")
        write_png(path, value=0)
        case = {"id": "X", "assertions": [{"id": "shot", "source": "evidence", "detector": "screenshot"}]}
        status, reason, _ = adjudicate(case, self.result(PASS, "QR decoded", evidence=[path]))
        self.assertEqual(status, FAIL)
        self.assertIn("blank", reason)

    def test_named_missing_evidence_is_error(self):
        case = {"id": "X", "assertions": [{
            "id": "file", "source": "evidence", "detector": "file_nonempty", "names": ["case.log"],
        }]}
        status, reason, _ = adjudicate(case, self.result(PASS, "ok"))
        self.assertEqual(status, ERROR)
        self.assertIn("declared evidence", reason)

    def test_undeclared_other_file_does_not_satisfy_named_evidence(self):
        case = {"id": "X", "assertions": [{
            "id": "file", "source": "evidence", "detector": "file_nonempty", "names": ["case.log"],
        }]}
        status, _, _ = adjudicate(case, self.result(PASS, "ok", evidence=[self.tmp.name]))
        self.assertEqual(status, ERROR)

    def test_malformed_regex_is_error(self):
        case = {"id": "X", "assertions": [{"id": "actual", "source": "actual", "present": ["("]}]}
        status, reason, _ = adjudicate(case, self.result(PASS, "installed"))
        self.assertEqual(status, ERROR)
        self.assertIn("assertion evaluation failed", reason)

    def test_unknown_detector_is_error(self):
        case = {"id": "X", "assertions": [{"id": "file", "source": "evidence", "detector": "mystery"}]}
        status, reason, _ = adjudicate(case, self.result(PASS, "ok"))
        self.assertEqual(status, ERROR)
        self.assertIn("unknown detector", reason)

    def test_unknown_source_is_error(self):
        case = {"id": "X", "assertions": [{"id": "x", "source": "telepathy"}]}
        status, reason, _ = adjudicate(case, self.result(PASS, "ok"))
        self.assertEqual(status, ERROR)
        self.assertIn("unknown assertion source", reason)

    def test_worst_status_wins_after_first_failure(self):
        case = {"id": "X", "assertions": [
            {"id": "actual", "source": "actual", "present": ["missing"]},
            {"id": "file", "source": "evidence", "detector": "mystery"},
        ]}
        status, _, checks = adjudicate(case, self.result(PASS, "installed"))
        self.assertEqual(status, ERROR)
        self.assertEqual(len(checks), 2)
        self.assertEqual([c["status"] for c in checks], [FAIL, ERROR])

    def test_empty_actual_is_error(self):
        status, reason, _ = adjudicate(self.case, self.result(PASS, ""))
        self.assertEqual(status, ERROR)
        self.assertIn("actual", reason)

    def test_skipped_without_reason_is_error(self):
        status, reason, _ = adjudicate(self.case, self.result(SKIPPED, "not run"))
        self.assertEqual(status, ERROR)
        self.assertIn("reason", reason)

    def test_blocked_without_reason_is_error(self):
        status, reason, _ = adjudicate(self.case, self.result(BLOCKED, "not run"))
        self.assertEqual(status, ERROR)
        self.assertIn("reason", reason)

    def test_invalid_status_is_error(self):
        status, _, _ = adjudicate(self.case, self.result("MAYBE", "x"))
        self.assertEqual(status, ERROR)


if __name__ == "__main__":
    unittest.main()
