#!/usr/bin/env python3
import os
import tempfile
import types
import unittest

from decision import adjudicate, PASS, FAIL, ERROR, BLOCKED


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

    def test_gui_pass_requires_screenshot(self):
        status, reason, _ = adjudicate(self.gui, self.result(PASS, "QR decoded", evidence=[self.tmp.name]))
        self.assertEqual(status, FAIL)
        self.assertIn("screenshot", reason)

    def test_blocked_without_reason_is_error(self):
        status, reason, _ = adjudicate(self.case, self.result(BLOCKED, "not run"))
        self.assertEqual(status, ERROR)
        self.assertIn("reason", reason)

    def test_invalid_status_is_error(self):
        status, _, _ = adjudicate(self.case, self.result("MAYBE", "x"))
        self.assertEqual(status, ERROR)


if __name__ == "__main__":
    unittest.main()
