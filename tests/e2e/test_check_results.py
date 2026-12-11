#!/usr/bin/env python3
import json
import tempfile
import unittest
from pathlib import Path

from check_results import check


class CheckResultsTest(unittest.TestCase):
    def test_pass_requires_all_assertions(self):
        doc = {"results": [{"test_id": "TC-001", "result": "PASS", "assertions": [
            {"id": "actual", "ok": True}, {"id": "evidence", "ok": False}
        ], "failure_reason": ""}]}
        errors = check(doc)
        self.assertTrue(any("failed assertion" in e for e in errors))

    def test_missing_assertions(self):
        doc = {"results": [{"test_id": "TC-001", "result": "PASS", "failure_reason": ""}]}
        self.assertTrue(any("missing assertions" in e for e in check(doc)))

    def test_blocked_needs_reason(self):
        doc = {"results": [{"test_id": "TC-002", "result": "BLOCKED", "assertions": [], "failure_reason": ""}]}
        self.assertTrue(any("without reason" in e for e in check(doc)))

    def test_valid(self):
        doc = {"results": [{"test_id": "TC-001", "result": "PASS", "assertions": [
            {"id": "actual", "ok": True}
        ], "failure_reason": ""}]}
        self.assertEqual(check(doc), [])


if __name__ == "__main__":
    unittest.main()
