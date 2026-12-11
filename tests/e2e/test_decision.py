#!/usr/bin/env python3
import os
import tempfile
import unittest

from decision import adjudicate, PASS, ERROR, BLOCKED


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.case = {"id": "TC-001", "phase": 1, "name": "install", "expected": "ok"}
        self.gui = {"id": "TC-003", "phase": 2, "name": "qr", "expected": "qr"}
        self.tmp = tempfile.NamedTemporaryFile(delete=False)
        self.tmp.write(b"evidence")
        self.tmp.close()

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_pass_with_evidence(self):
        status, _, reason, _ = adjudicate(self.case, PASS, "installed", "", [self.tmp.name])
        self.assertEqual(status, PASS)
        self.assertEqual(reason, "")

    def test_pass_without_evidence_is_error(self):
        status, _, reason, _ = adjudicate(self.case, PASS, "installed", "", [])
        self.assertEqual(status, ERROR)
        self.assertIn("evidence", reason)

    def test_gui_pass_requires_screenshot(self):
        status, _, reason, _ = adjudicate(self.gui, PASS, "qr", "", [self.tmp.name])
        self.assertEqual(status, ERROR)
        self.assertIn("screenshot", reason)

    def test_blocked_without_reason_is_error(self):
        status, _, reason, _ = adjudicate(self.case, BLOCKED, "not run", "", [])
        self.assertEqual(status, ERROR)
        self.assertIn("reason", reason)

    def test_invalid_status_is_error(self):
        status, _, _, _ = adjudicate(self.case, "MAYBE", "x", "", [self.tmp.name])
        self.assertEqual(status, ERROR)


if __name__ == "__main__":
    unittest.main()
