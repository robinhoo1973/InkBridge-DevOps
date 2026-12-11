#!/usr/bin/env python3
"""Cross-engine conformance: the plan and full-flow adjudicators must agree.

Both engines receive the same hostile input in their own native shape. A
missing/malformed observation is ERROR; a present but wrong element is FAIL.
"""
import os
import sys
import tempfile
import types
import unittest

from decision import adjudicate, FAIL, ERROR, PASS
from test_decision import write_png

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts", "e2e"))
from element_decision import evaluate_case  # noqa: E402


def decision_result(actual, evidence):
    return types.SimpleNamespace(status=PASS, actual=actual, reason="", evidence=evidence, fix="")


def decision(assertions, actual="observed output", evidence=None):
    case = {"id": "X", "assertions": assertions}
    status, _, _ = adjudicate(case, decision_result(actual, evidence or []))
    return status


def full_flow(assertions, actual="observed output", paths=None):
    case = {"id": "X", "assertions": assertions}
    resolved = paths or []
    _, status, _ = evaluate_case(case, actual, lambda _assertion: resolved)
    return status


class EngineConformanceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.text = os.path.join(self.dir, "case.log")
        with open(self.text, "w", encoding="utf-8") as f:
            f.write("annotations=2 cached=2\n")
        self.empty = os.path.join(self.dir, "empty.log")
        open(self.empty, "w", encoding="utf-8").close()
        self.blank = os.path.join(self.dir, "blank.png")
        write_png(self.blank, value=0)
        self.nonblank = os.path.join(self.dir, "shot.png")
        write_png(self.nonblank, gradient=True)

    def both(self, decision_assertions, element_assertions, actual="observed output",
             evidence=None, paths=None):
        return (decision(decision_assertions, actual, evidence),
                full_flow(element_assertions, actual, paths))

    def test_clean_text_agrees(self):
        d = [{"id": "a", "source": "actual", "present": ["observed"]}]
        e = [{"id": "a", "source": "actual", "present": ["observed"]}]
        self.assertEqual(self.both(d, e), (PASS, PASS))

    def test_forbidden_text_agrees(self):
        d = [{"id": "a", "source": "actual", "present": ["observed"], "absent": ["panic"]}]
        e = [{"id": "a", "source": "actual", "present": ["observed"], "absent": ["panic"]}]
        self.assertEqual(self.both(d, e, actual="observed\npanic"), (FAIL, FAIL))

    def test_empty_actual_agrees(self):
        d = [{"id": "a", "source": "actual", "present": ["observed"]}]
        e = [{"id": "a", "source": "actual", "present": ["observed"]}]
        self.assertEqual(self.both(d, e, actual=""), (ERROR, ERROR))

    def test_malformed_regex_agrees(self):
        d = [{"id": "a", "source": "actual", "present": ["("]}]
        e = [{"id": "a", "source": "actual", "present": ["("]}]
        self.assertEqual(self.both(d, e), (ERROR, ERROR))

    def test_empty_patterns_rejected(self):
        d = [{"id": "a", "source": "actual"}]
        e = [{"id": "a", "source": "actual"}]
        self.assertEqual(self.both(d, e), (ERROR, ERROR))

    def test_stdout_source_agrees(self):
        d = [{"id": "a", "source": "stdout", "present": ["observed"]}]
        e = [{"id": "a", "source": "stdout", "present": ["observed"]}]
        self.assertEqual(self.both(d, e), (PASS, PASS))

    def test_optional_assertion_is_skipped(self):
        d = [{"id": "a", "source": "actual", "present": ["missing"], "required": False},
             {"id": "b", "source": "actual", "present": ["observed"]}]
        e = [{"id": "a", "source": "actual", "present": ["missing"], "required": False},
             {"id": "b", "source": "actual", "present": ["observed"]}]
        self.assertEqual(self.both(d, e), (PASS, PASS))

    def test_forbidden_element_in_second_file_fails(self):
        dirty = os.path.join(self.dir, "dirty.log")
        with open(dirty, "w", encoding="utf-8") as f:
            f.write("annotations=2 panic\n")
        d = [{"id": "a", "source": "evidence", "detector": "file_contains",
              "names": ["case.log", "dirty.log"], "present": ["annotations"], "absent": ["panic"]}]
        e = [{"id": "a", "source": "file", "detector": "file_contains",
              "present": ["annotations"], "absent": ["panic"]}]
        self.assertEqual(
            self.both(d, e, evidence=[self.text, dirty], paths=[self.text, dirty]),
            (FAIL, FAIL))

    def test_unknown_source_agrees(self):
        d = [{"id": "a", "source": "telepathy"}]
        e = [{"id": "a", "source": "telepathy"}]
        self.assertEqual(self.both(d, e), (ERROR, ERROR))

    def test_unknown_detector_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "mystery"}]
        e = [{"id": "a", "source": "file", "detector": "mystery"}]
        self.assertEqual(self.both(d, e, evidence=[self.text], paths=[self.text]), (ERROR, ERROR))

    def test_missing_named_file_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "file_nonempty", "names": ["missing.log"]}]
        e = [{"id": "a", "source": "file", "detector": "file_nonempty"}]
        self.assertEqual(self.both(d, e, evidence=[self.text], paths=[]), (ERROR, ERROR))

    def test_empty_evidence_file_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "file_nonempty", "names": ["empty.log"]}]
        e = [{"id": "a", "source": "file", "detector": "file_nonempty"}]
        self.assertEqual(self.both(d, e, evidence=[self.empty], paths=[self.empty]), (ERROR, ERROR))

    def test_file_contents_agree(self):
        d = [{"id": "a", "source": "evidence", "detector": "file_contains",
              "names": ["case.log"], "present": ["annotations=2"], "absent": ["error"]}]
        e = [{"id": "a", "source": "file", "detector": "file_contains",
              "present": ["annotations=2"], "absent": ["error"]}]
        self.assertEqual(self.both(d, e, evidence=[self.text], paths=[self.text]), (PASS, PASS))

    def test_file_forbidden_element_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "file_contains",
              "names": ["case.log"], "present": ["annotations"], "absent": ["cached"]}]
        e = [{"id": "a", "source": "file", "detector": "file_contains",
              "present": ["annotations"], "absent": ["cached"]}]
        self.assertEqual(self.both(d, e, evidence=[self.text], paths=[self.text]), (FAIL, FAIL))

    def test_missing_screenshot_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "screenshot"}]
        e = [{"id": "a", "source": "screenshot", "detector": "screenshot_nonblank"}]
        self.assertEqual(self.both(d, e, evidence=[], paths=[]), (ERROR, ERROR))

    def test_blank_screenshot_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "screenshot"}]
        e = [{"id": "a", "source": "screenshot", "detector": "screenshot_nonblank"}]
        self.assertEqual(self.both(d, e, evidence=[self.blank], paths=[self.blank]), (FAIL, FAIL))

    def test_nonblank_screenshot_agrees(self):
        d = [{"id": "a", "source": "evidence", "detector": "screenshot"}]
        e = [{"id": "a", "source": "screenshot", "detector": "screenshot_nonblank"}]
        self.assertEqual(self.both(d, e, evidence=[self.nonblank], paths=[self.nonblank]), (PASS, PASS))


if __name__ == "__main__":
    unittest.main()
