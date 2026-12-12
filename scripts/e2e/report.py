#!/usr/bin/env python3
"""Render the full-flow E2E report and adjudicate suite evidence.

Suite PASS is only accepted when every declared element assertion passes.
The suite status can downgrade a case, but it can never upgrade missing or
forbidden evidence to PASS.  No agent or LLM is involved.
"""
import argparse
import datetime
import glob
import html
import json
import os

from element_decision import (
    BLOCKED, ERROR, FAIL, PASS, SKIPPED, evaluate_case,
)

FAIL_STATUSES = {"FAIL", "ERROR", "TIMEOUT", "CANCELLED"}
STATUS_VALUES = (PASS, FAIL, ERROR, BLOCKED, SKIPPED)


def read_tsv(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("\t", 3)
            while len(parts) < 4:
                parts.append("")
            rows.append({
                "time": parts[0],
                "name": parts[1],
                "status": parts[2],
                "detail": parts[3],
            })
    return rows


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f), ""
    except (OSError, ValueError) as exc:
        return None, str(exc)


def suite_id(raw):
    name = os.path.basename((raw or "").strip())
    for suffix in (".sh", ".bash", ".ps1"):
        if name.endswith(suffix):
            name = name[:-len(suffix)]
    return name


def load_manifest(report_dir, suite):
    """Return (case_specs, error). A suite may ship its own assertions.json."""
    candidates = [
        os.path.join(report_dir, "assertions.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "full-flow-assertions.json"),
    ]
    source = ""
    doc = None
    for path in candidates:
        if not os.path.exists(path):
            continue
        doc, error = read_json(path)
        if error:
            return {}, "invalid assertion manifest %s: %s" % (path, error)
        source = path
        break
    if doc is None:
        return {}, "no assertion manifest found"
    if not isinstance(doc, dict):
        return {}, "invalid assertion manifest in %s: not an object" % source
    if "suites" in doc:
        suites = doc.get("suites")
        if not isinstance(suites, dict):
            return {}, "invalid assertion manifest in %s: suites must be an object" % source
        entry = suites.get(suite)
        if not entry:
            return {}, "no assertion manifest for suite %r" % suite
    else:
        entry = doc
    if not isinstance(entry, dict):
        return {}, "invalid assertion manifest in %s" % source
    if "cases" in entry:
        cases = entry.get("cases")
        if not isinstance(cases, dict):
            return {}, "invalid assertion manifest in %s: cases must be an object" % source
        entry = cases
    problem = validate_manifest(entry)
    if problem:
        return {}, "invalid assertion manifest in %s: %s" % (source, problem)
    return entry, ""


def validate_manifest(entry):
    """Reject manifests that could self-certify with output text only."""
    for name, spec in entry.items():
        if not isinstance(spec, dict):
            return "invalid assertion spec for case %r" % name
        if not isinstance(spec.get("level", ""), str):
            return "case %r level must be a string" % name
        assertions = spec.get("assertions")
        if not isinstance(assertions, list) or not assertions:
            return "case %r has no assertions" % name
        required = 0
        evidence = 0
        for assertion in assertions:
            if not isinstance(assertion, dict):
                return "case %r has a non-object assertion" % name
            for key, default in (("id", "assertion"), ("source", "actual"), ("detector", "")):
                if not isinstance(assertion.get(key, default), str):
                    return "case %r assertion %s must be a string" % (name, key)
            required_assertion = assertion.get("required", True) is not False
            if required_assertion:
                required += 1
            source = assertion.get("source", "actual")
            if required_assertion and source not in ("actual", "stdout"):
                evidence += 1
            patterns = []
            for key in ("present", "absent"):
                value = assertion.get(key, [])
                if not isinstance(value, list):
                    return "case %r %s must be a list" % (name, key)
                patterns.extend(value)
            detector = assertion.get("detector", "")
            needs_patterns = detector not in ("file_nonempty", "screenshot", "screenshot_nonblank")
            if not detector and source == "screenshot":
                needs_patterns = False
            if needs_patterns and not any(isinstance(p, str) and p.strip() for p in patterns):
                return "case %r assertion %r has no element patterns" % (
                    name, assertion.get("id", "assertion"))
        if required == 0:
            return "case %r has no required assertions" % name
        if evidence == 0:
            return "case %r has no file/log/screenshot evidence assertion" % name
    return ""


def parse_time(value):
    text = (value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.timestamp()


def make_resolver(report_dir, case_name):
    root = os.path.abspath(report_dir)

    def resolve(assertion):
        pattern = assertion.get("path") or ""
        if not pattern and assertion.get("source") == "screenshot":
            pattern = "screenshots/%s-*.png" % case_name
        if not pattern:
            return []
        target = os.path.abspath(os.path.join(root, pattern))
        try:
            if os.path.commonpath([root, target]) != root:
                return []
        except ValueError:
            return []
        return sorted(path for path in glob.glob(target) if os.path.isfile(path))

    return resolve


def case_record(row, verdict, reason, checks, level=""):
    return {
        "time": row.get("time", ""),
        "name": row.get("name", ""),
        "status": row.get("status", ""),
        "detail": row.get("detail", ""),
        "verdict": verdict,
        "reason": reason,
        "level": level,
        "assertions": checks,
    }


def adjudicate_rows(report_dir, rows, manifest, manifest_error):
    out = []
    for row in rows:
        name = row["name"]
        spec = manifest.get(name) if isinstance(manifest, dict) else None
        if not isinstance(spec, dict):
            spec = None
        level = spec.get("level", "") if spec else ""
        proposed = (row.get("status") or "").strip().upper()
        detail = row.get("detail") or ""

        if proposed in (SKIPPED, "SKIP"):
            reason = detail.strip()
            if spec is None or manifest_error:
                out.append(case_record(row, ERROR, manifest_error or "no assertion spec for skipped case %r" % name, [], level))
                continue
            verdict = SKIPPED if reason else ERROR
            out.append(case_record(row, verdict, reason or "SKIPPED without a reason", [], level))
            continue
        if proposed == BLOCKED:
            reason = detail.strip()
            verdict = BLOCKED if reason else ERROR
            out.append(case_record(row, verdict, reason or "BLOCKED without a reason", [], level))
            continue
        if proposed in (FAIL, ERROR):
            # A suite failure is an observed element. Declared assertions may
            # never overwrite it with PASS.
            out.append(case_record(row, proposed, detail.strip() or "suite reported %s" % proposed, [], level))
            continue
        if proposed != PASS:
            out.append(case_record(row, ERROR, "unrecognized suite status %r" % proposed, [], level))
            continue
        if manifest_error:
            out.append(case_record(row, ERROR, manifest_error, [], level))
            continue
        if spec is None:
            out.append(case_record(row, ERROR, "no assertion spec for case %r" % name, [], level))
            continue

        checks, verdict, reason = evaluate_case(
            spec, detail, make_resolver(report_dir, name), parse_time(row.get("time")))
        for check in checks:
            check["evidence"] = [
                os.path.relpath(path, report_dir).replace("\\", "/") if os.path.isabs(path) else path
                for path in check.get("evidence", [])
            ]
        out.append(case_record(row, verdict, reason, checks, level))
    if not manifest_error and isinstance(manifest, dict):
        observed = {row["name"] for row in rows}
        for name, spec in manifest.items():
            if name in observed:
                continue
            level = spec.get("level", "") if isinstance(spec, dict) else ""
            out.append(case_record(
                {"name": name}, ERROR,
                "declared case %r missing from suite output" % name, [], level))
    return out


def aggregate(failed_phases, cases):
    counts = {value: 0 for value in STATUS_VALUES}
    for case in cases:
        counts[case["verdict"]] = counts.get(case["verdict"], 0) + 1
    if counts[ERROR]:
        names = [c["name"] for c in cases if c["verdict"] == ERROR]
        return ERROR, "case error: " + ", ".join(names), counts
    if failed_phases:
        return FAIL, "failed phase: " + ", ".join(p["name"] for p in failed_phases), counts
    if counts[FAIL]:
        names = [c["name"] for c in cases if c["verdict"] == FAIL]
        return FAIL, "failed case: " + ", ".join(names), counts
    if counts[BLOCKED]:
        names = [c["name"] for c in cases if c["verdict"] == BLOCKED]
        return BLOCKED, "blocked case: " + ", ".join(names), counts
    if not cases:
        return ERROR, "no test cases were recorded", counts
    if not counts[PASS]:
        return ERROR, "no executed PASS cases", counts
    return PASS, "", counts


def assertion_rows(case):
    return case.get("assertions", [])


def find_redaction_marker(report_dir):
    logs = os.path.join(report_dir, "logs")
    if not os.path.isdir(logs):
        return ""
    for name in sorted(os.listdir(logs)):
        path = os.path.join(logs, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                if "E2E_LEAK_DETECTED" in f.read():
                    return os.path.relpath(path, report_dir).replace("\\", "/")
        except OSError:
            continue
    return ""


def read_release_tag(report_dir):
    try:
        with open(os.path.join(report_dir, "release-tag"), encoding="utf-8-sig") as f:
            return f.read().strip()
    except OSError:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--os", required=True)
    ap.add_argument("--product-ref", default="")
    ap.add_argument("--provenance", choices=("release", "test-build"), required=True)
    args = ap.parse_args()

    report_dir = args.dir
    phases = read_tsv(os.path.join(report_dir, "phases.tsv"))
    raw_cases = read_tsv(os.path.join(report_dir, "cases.tsv"))
    shots = sorted(glob.glob(os.path.join(report_dir, "screenshots", "*.png")))
    suite = ""
    suite_path = os.path.join(report_dir, "suite.txt")
    try:
        with open(suite_path, encoding="utf-8", errors="replace") as f:
            suite = suite_id(f.read().strip())
    except OSError:
        suite = ""
    manifest, manifest_error = load_manifest(report_dir, suite)

    cases = adjudicate_rows(report_dir, raw_cases, manifest, manifest_error)
    leak = find_redaction_marker(report_dir)
    if leak:
        cases.append(case_record(
            {"name": "security-leak"}, ERROR,
            "credential-like value detected before redaction in %s" % leak, [], ""))
    if not cases:
        # A missing raw artifact (test job skipped) must still ship a usable,
        # self-explanatory HTML report instead of an empty shell that
        # validate_report.py rejects.
        cases.append(case_record(
            {"name": "report"}, ERROR,
            "no raw suite evidence: the test job produced no cases (suite=%r, %s)"
            % (suite, manifest_error or "no test cases were recorded"), [], ""))
    suite = suite or "unavailable"
    failed_phases = [p for p in phases if p["status"] in FAIL_STATUSES]
    verdict, reason, counts = aggregate(failed_phases, cases)
    failed_cases = [c for c in cases if c["verdict"] not in (PASS, SKIPPED)]

    finished = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "version": 2,
        "os": args.os,
        "provenance": args.provenance,
        "product_ref": args.product_ref,
        "release_tag": os.environ.get("INKBRIDGE_TAG", "") or read_release_tag(report_dir),
        "suite": suite,
        "finished": finished,
        "verdict": verdict,
        "reason": reason,
        "counts": counts,
        "phases": phases,
        "cases": cases,
        "screenshots": [os.path.relpath(p, report_dir).replace("\\", "/") for p in shots],
        "run_url": os.environ.get("GITHUB_RUN_URL", ""),
        "run_id": os.environ.get("GITHUB_RUN_ID", ""),
    }
    with open(os.path.join(report_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(os.path.join(report_dir, "verdict"), "w", encoding="utf-8") as f:
        f.write(verdict + "\n")
    with open(os.path.join(report_dir, "summary.txt"), "w", encoding="utf-8") as f:
        f.write("%s %s %s %s\n" % (args.os, args.provenance, verdict, reason))

    md = []
    md.append("# InkBridge E2E report: %s\n" % args.os)
    md.append("- Verdict: **%s**" % verdict)
    if reason:
        md.append("- Reason: %s" % reason)
    md.append("- Counts: " + ", ".join("%s=%d" % (k, counts.get(k, 0)) for k in STATUS_VALUES))
    md.append("- Provenance: `%s`" % args.provenance)
    md.append("- Product ref: `%s`" % (args.product_ref or "unknown"))
    if payload["release_tag"]:
        md.append("- Release tag: `%s`" % payload["release_tag"])
    if suite:
        md.append("- Suite: `%s`" % suite)
    md.append("- Finished: %s" % finished)
    if payload["run_url"]:
        md.append("- Run: %s" % payload["run_url"])
    md.append("\n## Phases\n")
    md.append("| Phase | Status | Detail |")
    md.append("|---|---|---|")
    for p in phases:
        md.append("| %s | %s | %s |" % (p["name"], p["status"], p["detail"].replace("|", "\\|")))
    md.append("\n## Cases\n")
    if cases:
        md.append("| Case | Verdict | Suite status | Level | Detail |")
        md.append("|---|---|---|---|---|")
        for c in cases:
            md.append("| %s | %s | %s | %s | %s |" % (
                c["name"], c["verdict"], c["status"], c.get("level", ""),
                c["detail"].replace("|", "\\|")))
    else:
        md.append("No cases were recorded.")
    md.append("\n## Assertions\n")
    any_assertions = False
    for c in cases:
        rows = assertion_rows(c)
        if not rows:
            continue
        any_assertions = True
        md.append("### %s (%s)\n" % (c["name"], c["verdict"]))
        md.append("| Assertion | Source | Status | Evidence | Detail |")
        md.append("|---|---|---|---|---|")
        for a in rows:
            evidence = ", ".join(a.get("evidence", []))
            md.append("| %s | %s | %s | %s | %s |" % (
                a["id"], a["source"], a["status"], evidence.replace("|", "\\|"),
                a["detail"].replace("|", "\\|")))
    if not any_assertions:
        md.append("No assertions were evaluated.")
    md.append("\n## Screenshots\n")
    if shots:
        for shot in shots:
            rel = os.path.relpath(shot, report_dir).replace("\\", "/")
            md.append("### %s\n\n![%s](%s)\n" % (os.path.basename(shot), os.path.basename(shot), rel))
    else:
        md.append("No screenshots were captured.")
    md.append("\n## Failure details\n")
    if failed_phases or failed_cases:
        for p in failed_phases:
            md.append("### %s (phase %s)\n\n```\n%s\n```\n" % (p["name"], p["status"], p["detail"]))
        for c in failed_cases:
            md.append("### %s (%s)\n\n```\n%s\n```\n" % (c["name"], c["verdict"], c["reason"]))
            for a in c["assertions"]:
                if not a["ok"]:
                    md.append("- `%s`: %s\n" % (a["id"], a["detail"]))
    else:
        md.append("No failures recorded.")
    markdown = "\n".join(md) + "\n"
    with open(os.path.join(report_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(markdown)

    def esc(value):
        # Manifest fields are validated as strings, but keep rendering
        # fail-open so a stray value cannot suppress report.html.
        return html.escape("" if value is None else str(value))

    h = []
    h.append("<!doctype html><html><head><meta charset='utf-8'><title>InkBridge E2E %s</title>" % esc(args.os))
    h.append("<style>body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;line-height:1.45}table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left;vertical-align:top}pre{background:#f4f4f4;padding:.75rem;overflow:auto}img{max-width:100%;border:1px solid #ccc}</style></head><body>")
    h.append("<h1>InkBridge E2E report: %s</h1>" % esc(args.os))
    h.append("<p><strong>Verdict: %s</strong><br>%s<br>Provenance: <code>%s</code><br>Product ref: <code>%s</code><br>Release tag: <code>%s</code><br>%s</p>" % (
        esc(verdict), esc(reason), esc(args.provenance), esc(args.product_ref),
        esc(payload["release_tag"]), esc(finished)))
    h.append("<h2>Phases</h2><table><tr><th>Phase</th><th>Status</th><th>Detail</th></tr>")
    for p in phases:
        h.append("<tr><td>%s</td><td>%s</td><td><pre>%s</pre></td></tr>" % (
            esc(p["name"]), esc(p["status"]), esc(p["detail"])))
    h.append("</table><h2>Cases</h2>")
    if cases:
        h.append("<table><tr><th>Case</th><th>Verdict</th><th>Suite status</th><th>Level</th><th>Detail</th></tr>")
        for c in cases:
            h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><pre>%s</pre></td></tr>" % (
                esc(c["name"]), esc(c["verdict"]), esc(c["status"]),
                esc(c.get("level", "")), esc(c["detail"])))
        h.append("</table>")
    else:
        h.append("<p>No cases were recorded.</p>")
    h.append("<h2>Assertions</h2>")
    if any_assertions:
        h.append("<table><tr><th>Case</th><th>Assertion</th><th>Source</th><th>Status</th><th>Evidence</th><th>Detail</th></tr>")
        for c in cases:
            for a in assertion_rows(c):
                h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                    esc(c["name"]), esc(a["id"]), esc(a["source"]), esc(a["status"]),
                    esc(", ".join(a.get("evidence", []))), esc(a["detail"])))
        h.append("</table>")
    else:
        h.append("<p>No assertions were evaluated.</p>")
    h.append("<h2>Screenshots</h2>")
    if shots:
        for shot in shots:
            rel = os.path.relpath(shot, report_dir).replace("\\", "/")
            h.append("<figure><img src='%s'><figcaption>%s</figcaption></figure>" % (
                esc(rel), esc(os.path.basename(shot))))
    else:
        h.append("<p>No screenshots were captured.</p>")
    h.append("<h2>Failure details</h2>")
    if failed_phases or failed_cases:
        for p in failed_phases:
            h.append("<h3>%s (phase %s)</h3><pre>%s</pre>" % (
                esc(p["name"]), esc(p["status"]), esc(p["detail"])))
        for c in failed_cases:
            h.append("<h3>%s (%s)</h3><pre>%s</pre>" % (
                esc(c["name"]), esc(c["verdict"]), esc(c["reason"])))
            for a in c["assertions"]:
                if not a["ok"]:
                    h.append("<p><code>%s</code>: %s</p>" % (esc(a["id"]), esc(a["detail"])))
    else:
        h.append("<p>No failures recorded.</p>")
    h.append("</body></html>")
    with open(os.path.join(report_dir, "report.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(h) + "\n")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as f:
            f.write("\n## InkBridge E2E: %s\n\n" % args.os)
            f.write("- Verdict: **%s**\n" % verdict)
            if reason:
                f.write("- Reason: %s\n" % reason)
            f.write("- Counts: " + ", ".join("%s=%d" % (k, counts.get(k, 0)) for k in STATUS_VALUES) + "\n")
            f.write("- Product ref: `%s`\n" % (args.product_ref or "unknown"))
            if payload["release_tag"]:
                f.write("- Release tag: `%s`\n" % payload["release_tag"])
            if suite:
                f.write("- Suite: `%s`\n" % suite)
            f.write("- Report: `report/report.md`, `report/report.html`\n")

    print("%s %s %s" % (args.os, verdict, reason))


if __name__ == "__main__":
    main()
