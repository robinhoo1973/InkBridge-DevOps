#!/usr/bin/env python3
"""Render the E2E report from phases.tsv/cases.tsv."""
import argparse
import html
import json
import os
import glob
import datetime

FAIL_STATUSES = {"FAIL", "ERROR", "TIMEOUT", "CANCELLED"}


def read_tsv(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8", errors="replace") as f:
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--os", required=True)
    ap.add_argument("--product-ref", default="")
    args = ap.parse_args()

    report_dir = args.dir
    phases = read_tsv(os.path.join(report_dir, "phases.tsv"))
    cases = read_tsv(os.path.join(report_dir, "cases.tsv"))
    shots = sorted(glob.glob(os.path.join(report_dir, "screenshots", "*.png")))
    suite = ""
    suite_path = os.path.join(report_dir, "suite.txt")
    if os.path.exists(suite_path):
        suite = open(suite_path, encoding="utf-8").read().strip()

    failed_phases = [p for p in phases if p["status"] in FAIL_STATUSES]
    failed_cases = [c for c in cases if c["status"] in FAIL_STATUSES]
    no_cases = len(cases) == 0
    verdict = "FAIL" if (failed_phases or failed_cases or no_cases) else "PASS"
    reason = ""
    if failed_phases:
        reason = "failed phase: " + ", ".join(p["name"] for p in failed_phases)
    elif failed_cases:
        reason = "failed case: " + ", ".join(c["name"] for c in failed_cases)
    elif no_cases:
        reason = "no test cases were recorded"

    finished = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "os": args.os,
        "product_ref": args.product_ref,
        "suite": suite,
        "finished": finished,
        "verdict": verdict,
        "reason": reason,
        "phases": phases,
        "cases": cases,
        "screenshots": [os.path.relpath(p, report_dir) for p in shots],
        "run_url": os.environ.get("GITHUB_RUN_URL", ""),
        "run_id": os.environ.get("GITHUB_RUN_ID", ""),
    }
    with open(os.path.join(report_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(os.path.join(report_dir, "verdict"), "w", encoding="utf-8") as f:
        f.write(verdict + "\n")
    with open(os.path.join(report_dir, "summary.txt"), "w", encoding="utf-8") as f:
        f.write("%s %s %s\n" % (args.os, verdict, reason))

    md = []
    md.append("# InkBridge E2E report: %s\n" % args.os)
    md.append("- Verdict: **%s**" % verdict)
    if reason:
        md.append("- Reason: %s" % reason)
    md.append("- Product ref: `%s`" % (args.product_ref or "unknown"))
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
        md.append("| Case | Status | Detail |")
        md.append("|---|---|---|")
        for c in cases:
            md.append("| %s | %s | %s |" % (c["name"], c["status"], c["detail"].replace("|", "\\|")))
    else:
        md.append("No cases were recorded.")
    md.append("\n## Screenshots\n")
    if shots:
        for shot in shots:
            rel = os.path.relpath(shot, report_dir)
            md.append("### %s\n\n![%s](%s)\n" % (os.path.basename(shot), os.path.basename(shot), rel))
    else:
        md.append("No screenshots were captured.")
    md.append("\n## Failure details\n")
    failures = failed_phases + failed_cases
    if failures:
        for f in failures:
            md.append("### %s\n\n```\n%s\n```\n" % (f["name"], f["detail"]))
    else:
        md.append("No failures recorded.")
    markdown = "\n".join(md) + "\n"
    with open(os.path.join(report_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(markdown)

    esc = html.escape
    h = []
    h.append("<!doctype html><html><head><meta charset='utf-8'><title>InkBridge E2E %s</title>" % esc(args.os))
    h.append("<style>body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;line-height:1.45}table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left;vertical-align:top}pre{background:#f4f4f4;padding:.75rem;overflow:auto}img{max-width:100%;border:1px solid #ccc}</style></head><body>")
    h.append("<h1>InkBridge E2E report: %s</h1>" % esc(args.os))
    h.append("<p><strong>Verdict: %s</strong><br>%s<br>Product ref: <code>%s</code><br>%s</p>" % (
        esc(verdict), esc(reason), esc(args.product_ref), esc(finished)))
    h.append("<h2>Phases</h2><table><tr><th>Phase</th><th>Status</th><th>Detail</th></tr>")
    for p in phases:
        h.append("<tr><td>%s</td><td>%s</td><td><pre>%s</pre></td></tr>" % (
            esc(p["name"]), esc(p["status"]), esc(p["detail"])))
    h.append("</table><h2>Cases</h2>")
    if cases:
        h.append("<table><tr><th>Case</th><th>Status</th><th>Detail</th></tr>")
        for c in cases:
            h.append("<tr><td>%s</td><td>%s</td><td><pre>%s</pre></td></tr>" % (
                esc(c["name"]), esc(c["status"]), esc(c["detail"])))
        h.append("</table>")
    else:
        h.append("<p>No cases were recorded.</p>")
    h.append("<h2>Screenshots</h2>")
    if shots:
        for shot in shots:
            rel = os.path.relpath(shot, report_dir)
            h.append("<figure><img src='%s'><figcaption>%s</figcaption></figure>" % (
                esc(rel), esc(os.path.basename(shot))))
    else:
        h.append("<p>No screenshots were captured.</p>")
    h.append("<h2>Failure details</h2>")
    if failures:
        for f in failures:
            h.append("<h3>%s</h3><pre>%s</pre>" % (esc(f["name"]), esc(f["detail"])))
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
            f.write("- Product ref: `%s`\n" % (args.product_ref or "unknown"))
            if suite:
                f.write("- Suite: `%s`\n" % suite)
            f.write("- Report: `report/report.md`, `report/report.html`\n")

    print("%s %s %s" % (args.os, verdict, reason))


if __name__ == "__main__":
    main()
