#!/usr/bin/env python3
"""Render the product harness observations (service API + GUI snapshot)."""
import argparse
import html
import json
import os
from pathlib import Path

EXPECTED = {
    "smoke": "service opens, state saves",
    "notes-pull": "fake bookmarks/reviews become two cached annotations",
    "notes-idempotent": "pulling twice keeps stable keys",
    "notes-mutation": "updated review content is observed on next pull",
    "notes-tombstone": "local tombstone survives next pull",
    "download": "fake WeRead shards build an annotated EPUB",
    "convert-write": "minimal EPUB converts to AZW3 and reaches Kindle shelf",
    "upload": "BLOCKED by design: no injectable upload/QR base URL",
}


def esc(v):
    return html.escape("" if v is None else str(v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    d = Path(args.dir)
    rows = []
    for path in sorted(d.glob("*.json")):
        name = path.stem
        if name in ("results", "snapshot"):
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            results = doc.get("results", [])
        except (OSError, ValueError):
            results = []
        status = "ERROR"
        if results:
            if all(r.get("status") == "PASS" for r in results):
                status = "PASS"
            elif any(r.get("status") == "BLOCKED" for r in results):
                status = "BLOCKED"
            else:
                status = "FAIL"
        actual = "; ".join("%s:%s %s" % (r.get("name"), r.get("status"), r.get("actual", "")) for r in results)[:800]
        rows.append({"name": name, "status": status, "actual": actual, "json": path.name, "log": name + ".log"})
    fail = any(r["status"] in ("FAIL", "ERROR") for r in rows)
    verdict = "FAIL" if fail else "PASS"
    payload = {"suite": "product-e2e-api", "verdict": verdict, "cases": rows}
    (d / "results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "verdict").write_text(verdict + "\n", encoding="utf-8")

    md = ["# InkBridge product e2e API report", "", "- Verdict: **%s**" % verdict, "",
          "| Test ID | Scenario | Expected | Result | Actual | Evidence |", "|---|---|---|---|---|---|"]
    for r in rows:
        md.append("| API-%s | %s | %s | %s | %s | `%s` |" % (
            r["name"], r["name"], EXPECTED.get(r["name"], ""), r["status"], r["actual"], r["json"]))
    md += ["", "The service harness is a compile-time `e2e` build with a fake WeRead server.",
           "GUI snapshot evidence is read-only and contains no titles, authors, notes, tokens or paths.",
           "`upload` is BLOCKED by design; test-build observations are never release evidence.", ""]
    (d / "report.md").write_text("\n".join(md), encoding="utf-8")

    h = ["<!doctype html><html><head><meta charset='utf-8'><title>InkBridge product API</title>",
         "<style>body{font-family:system-ui;max-width:1200px;margin:2rem auto}table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:.4rem;vertical-align:top}.PASS{color:#087f23}.BLOCKED{color:#8a6d00}.FAIL,.ERROR{color:#b00020}</style></head><body>",
         "<h1>InkBridge product e2e API report</h1><p><strong>Verdict: %s</strong></p>" % esc(verdict),
         "<table><tr><th>Test ID</th><th>Scenario</th><th>Expected</th><th>Result</th><th>Actual</th><th>Evidence</th></tr>"]
    for r in rows:
        h.append("<tr><td>API-%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td><td>%s</td><td><code>%s</code></td></tr>" % (
            esc(r["name"]), esc(r["name"]), esc(EXPECTED.get(r["name"], "")), esc(r["status"]), esc(r["status"]), esc(r["actual"]), esc(r["json"])))
    h.append("</table>")
    if (d / "snapshot.json").exists():
        h.append("<h2>GUI snapshot</h2><pre>%s</pre>" % esc((d / "snapshot.json").read_text(encoding="utf-8")))
    h.append("</body></html>")
    (d / "index.html").write_text("\n".join(h), encoding="utf-8")
    (d / "report.html").write_text("\n".join(h), encoding="utf-8")
    (d / "README.txt").write_text("InkBridge product e2e API report\nVerdict: %s\nOpen index.html.\n" % verdict, encoding="utf-8")
    print(verdict)
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
