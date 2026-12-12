#!/usr/bin/env python3
"""Render the case-oriented test-plan report."""
import argparse
import base64
import html
import json
import os
from pathlib import Path

FIELDS = ["Test ID", "Test Name", "Execution Time", "Result", "Provenance", "Source Binary", "Expected Result", "Actual Result", "Failure Reason", "Evidence", "Suggested Fix"]


def esc(value):
    return html.escape("" if value is None else str(value))


def image_data(path):
    try:
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""


def evidence_html(items):
    out = []
    for item in items or []:
        if str(item).lower().endswith(".png") and os.path.exists(item):
            src = image_data(item)
            if src:
                out.append("<br><img src='%s' alt='%s'>" % (src, esc(os.path.basename(item))))
                continue
        out.append("<br><code>%s</code>" % esc(item))
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    d = Path(args.dir)
    data = json.loads((d / "results.json").read_text(encoding="utf-8"))
    results = data["results"]
    counts = {s: sum(1 for r in results if r["result"] == s) for s in ("PASS", "FAIL", "ERROR", "BLOCKED", "SKIPPED")}
    if not results:
        verdict = "ERROR"
    elif counts["ERROR"]:
        verdict = "ERROR"
    elif counts["FAIL"]:
        verdict = "FAIL"
    elif counts["BLOCKED"] and counts["PASS"]:
        verdict = "PASS (with BLOCKED cases)"
    elif counts["BLOCKED"]:
        verdict = "BLOCKED"
    elif not counts["PASS"]:
        verdict = "ERROR"
    else:
        verdict = "PASS"

    provenance_counts = {}
    for r in results:
        key = r.get("provenance") or "unknown"
        provenance_counts[key] = provenance_counts.get(key, 0) + 1
    evidence_class = "release" if set(provenance_counts) == {"release"} else "test-build"
    if os.environ.get("INKBRIDGE_E2E_PROVENANCE") == "test-build":
        # The plan lane is source-built even when a cross-build failed and the
        # blocked cases have no per-case source binary.
        evidence_class = "test-build"
    data["verdict"] = verdict
    data["counts"] = counts
    data["evidence_class"] = evidence_class
    data["provenance_counts"] = provenance_counts
    (d / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# InkBridge Test Plan Report", "",
             "- Platform: `%s`" % data.get("platform", "unknown"),
             "- Evidence class: `%s` (never release evidence unless `release`)" % evidence_class,
             "- Provenance: " + ", ".join("%s=%d" % (k, v) for k, v in sorted(provenance_counts.items())),
             "- Run: `%s`" % data.get("run_id", ""),
             "- Started: %s" % data.get("started", ""),
             "- Verdict: **%s**" % verdict,
             "- Counts: PASS=%d FAIL=%d ERROR=%d BLOCKED=%d SKIPPED=%d" % (counts["PASS"], counts["FAIL"], counts["ERROR"], counts["BLOCKED"], counts["SKIPPED"]),
             "", "## Test Summary", "",
             "The runner executes the dependency closure of the selected cases. BLOCKED means the environment or product hook required by that case was absent; it is never counted as PASS.", ""]
    lines += ["| Test ID | Test Name | Phase | Level | Priority | Result | Assertions | Duration ms |", "|---|---|---:|---|---|---|---:|---:|"]
    for r in results:
        checks = r.get("assertions", [])
        passed = sum(1 for c in checks if c.get("ok"))
        lines.append("| %s | %s | %s | %s | %s | %s | %d/%d | %s |" % (r["test_id"], r["test_name"], r["phase"], r.get("level", "service"), r["priority"], r["result"], passed, len(checks), r["duration_ms"]))
    lines += ["", "## Detailed Test Results", ""]
    for r in results:
        lines += ["### %s — %s" % (r["test_id"], r["test_name"]), ""]
        lines += ["| Field | Value |", "|---|---|"]
        for field, key in zip(FIELDS, ["test_id", "test_name", "execution_time", "result", "provenance", "source_binary", "expected", "actual", "failure_reason", "evidence", "suggested_fix"]):
            value = r.get(key, "")
            if key == "evidence":
                value = "<br>".join(esc(e) for e in value or [])
                lines.append("| %s | %s |" % (field, value))
            else:
                lines.append("| %s | %s |" % (field, esc(value).replace("\n", "<br>")))
        checks = r.get("assertions", [])
        lines.append("| Assertions | %s |" % ("<br>".join("%s %s: %s" % ("PASS" if c.get("ok") else "FAIL", c.get("id", ""), esc(c.get("detail", ""))) for c in checks) or "none"))
        lines.append("")
    failures = [r for r in results if r["result"] in ("FAIL", "ERROR")]
    blocked = [r for r in results if r["result"] == "BLOCKED"]
    lines += ["## Failure Analysis", ""]
    if not failures:
        lines.append("No FAIL/ERROR cases.")
    for r in failures:
        lines += ["- **%s** %s: %s" % (r["test_id"], r["test_name"], r["failure_reason"] or r["actual"]), "  Suggested fix: %s" % (r["suggested_fix"] or "Investigate the captured evidence.")]
    lines += ["", "## Environment Issues", ""]
    env_issues = [r for r in blocked if "account" in (r["failure_reason"] + r["actual"]).lower() or "credential" in (r["failure_reason"] + r["actual"]).lower() or "mount" in (r["failure_reason"] + r["actual"]).lower() or "hook" in (r["failure_reason"] + r["actual"]).lower()]
    if not env_issues:
        lines.append("No environment-specific blockers recorded.")
    for r in env_issues:
        lines.append("- **%s**: %s" % (r["test_id"], r["failure_reason"] or r["actual"]))
    lines += ["", "## Application Defects", ""]
    defects = [r for r in failures if r["result"] == "FAIL"]
    if not defects:
        lines.append("No application defect was proven by a FAIL case.")
    for r in defects:
        lines.append("- **%s**: %s" % (r["test_id"], r["actual"]))
    lines += ["", "## Retest Recommendations", ""]
    if failures or blocked:
        lines.append("- Fix or provide prerequisites for the listed cases, then rerun the same IDs with `python3 tests/e2e/runner.py --case <ID>`.")
        lines.append("- Keep account-dependent cases BLOCKED until a dedicated WeRead account and reversible cloud fixtures exist.")
    else:
        lines.append("- Rerun `--all` for regression.")

    md = "\n".join(lines) + "\n"
    (d / "report.md").write_text(md, encoding="utf-8")

    # HTML is self-contained: evidence images are data URIs.
    h = ["<!doctype html><html><head><meta charset='utf-8'><title>InkBridge Test Plan</title>",
         "<style>body{font-family:system-ui,sans-serif;max-width:1400px;margin:2rem auto;padding:0 1rem;line-height:1.45}table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem;vertical-align:top}code{background:#f3f3f3;padding:0 .2rem}img{max-width:100%;border:1px solid #ccc;margin:.5rem 0}.PASS{color:#087f23}.FAIL,.ERROR{color:#b00020}.BLOCKED{color:#8a6d00}.SKIPPED{color:#555}</style></head><body>"]
    h.append("<h1>InkBridge Test Plan Report</h1>")
    h.append("<p>Platform: <code>%s</code><br>Run: <code>%s</code><br>Started: %s<br><strong>Verdict: %s</strong></p>" % (esc(data.get("platform")), esc(data.get("run_id")), esc(data.get("started")), esc(verdict)))
    h.append("<h2>Test Summary</h2><p>PASS=%d FAIL=%d ERROR=%d BLOCKED=%d SKIPPED=%d</p>" % (counts["PASS"], counts["FAIL"], counts["ERROR"], counts["BLOCKED"], counts["SKIPPED"]))
    h.append("<table><tr><th>Test ID</th><th>Test Name</th><th>Phase</th><th>Level</th><th>Priority</th><th>Result</th><th>Assertions</th><th>Duration ms</th></tr>")
    for r in results:
        checks = r.get("assertions", [])
        passed = sum(1 for c in checks if c.get("ok"))
        h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td><td>%d/%d</td><td>%s</td></tr>" % (esc(r["test_id"]), esc(r["test_name"]), esc(r["phase"]), esc(r.get("level","service")), esc(r["priority"]), esc(r["result"]), esc(r["result"]), passed, len(checks), esc(r["duration_ms"])))
    h.append("</table><h2>Detailed Test Results</h2>")
    for r in results:
        h.append("<h3>%s — %s</h3><table>" % (esc(r["test_id"]), esc(r["test_name"])))
        for field, key in zip(FIELDS, ["test_id", "test_name", "execution_time", "result", "provenance", "source_binary", "expected", "actual", "failure_reason", "evidence", "suggested_fix"]):
            if key == "evidence":
                value = evidence_html(r.get("evidence"))
            else:
                value = esc(r.get(key, "")).replace("\n", "<br>")
            h.append("<tr><th>%s</th><td>%s</td></tr>" % (field, value))
        checks = r.get("assertions", [])
        h.append("<tr><th>Assertions</th><td>%s</td></tr></table>" % ("<br>".join("<span class='%s'>%s</span> %s: %s" % (esc("PASS" if c.get("ok") else "FAIL"), esc("PASS" if c.get("ok") else "FAIL"), esc(c.get("id","")), esc(c.get("detail",""))) for c in checks) or "none"))
    h.append("<h2>Failure Analysis</h2>")
    h.append("<ul>" + ("" if failures else "<li>No FAIL/ERROR cases.</li>") + "".join("<li><strong>%s</strong>: %s<br>Fix: %s</li>" % (esc(r["test_id"]), esc(r["failure_reason"] or r["actual"]), esc(r["suggested_fix"])) for r in failures) + "</ul>")
    h.append("<h2>Environment Issues</h2><ul>" + ("" if env_issues else "<li>No environment-specific blockers recorded.</li>") + "".join("<li><strong>%s</strong>: %s</li>" % (esc(r["test_id"]), esc(r["failure_reason"] or r["actual"])) for r in env_issues) + "</ul>")
    h.append("<h2>Application Defects</h2><ul>" + ("" if not defects else "".join("<li><strong>%s</strong>: %s</li>" % (esc(r["test_id"]), esc(r["actual"])) for r in defects)) + "</ul>")
    h.append("<h2>Retest Recommendations</h2><p>Rerun the same case IDs after fixing the listed prerequisites. Account-dependent cases stay BLOCKED until a dedicated account and reversible fixtures are available.</p></body></html>")
    (d / "index.html").write_text("\n".join(h), encoding="utf-8")
    (d / "report.html").write_text("\n".join(h), encoding="utf-8")
    (d / "verdict").write_text(verdict + "\n", encoding="utf-8")
    (d / "README.txt").write_text(
        "InkBridge Test Plan Report\nPlatform: %s\nEvidence class: %s\nVerdict: %s\nOpen index.html in a browser.\n"
        % (data.get("platform"), evidence_class, verdict), encoding="utf-8")
    print(str(d))
    return 0 if (results and counts["PASS"] and counts["FAIL"] == 0
                 and counts["ERROR"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
