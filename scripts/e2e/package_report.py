#!/usr/bin/env python3
"""Make an E2E artifact self-explanatory.

- index.html: report.html with every screenshot embedded as a data URI, so
  opening a single file works without the screenshots directory.
- README.txt: verdict, case list, and how to open the report.
"""
import argparse
import base64
import os
import re
import sys


def read(path, default=""):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return default


def provenance(dirpath):
    try:
        import json
        with open(os.path.join(dirpath, "results.json"), encoding="utf-8-sig") as f:
            doc = json.load(f)
        return doc.get("provenance", "unknown")
    except (OSError, ValueError, AttributeError):
        return "unknown"


def cases(dirpath):
    """Read only adjudicated verdicts; never present raw suite status as a verdict."""
    try:
        import json
        with open(os.path.join(dirpath, "results.json"), encoding="utf-8-sig") as f:
            doc = json.load(f)
        rows = []
        for case in doc.get("cases") or []:
            rows.append((
                case.get("name", ""),
                case.get("verdict") or "ERROR",
                case.get("reason") or case.get("detail", ""),
            ))
        return rows
    except (OSError, ValueError, AttributeError):
        return []


def embed_html(html, dirpath):
    broken = []
    def repl(match):
        rel = match.group(3)
        if rel.startswith("data:"):
            return match.group(0)
        path = os.path.join(dirpath, rel)
        try:
            with open(path, "rb") as f:
                encoded = base64.b64encode(f.read()).decode("ascii")
        except OSError:
            broken.append(rel)
            return "alt='missing screenshot'"
        return "%s%sdata:image/png;base64,%s%s" % (
            match.group(1), match.group(2), encoded, match.group(2))

    return re.sub(r"""(src=)(['"])([^'"]+\.png)\2""", repl, html), broken


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    d = args.dir
    verdict = read(os.path.join(d, "verdict"), "UNKNOWN").strip() or "UNKNOWN"
    rows = cases(d)
    os_name = "unknown"
    try:
        import json
        with open(os.path.join(d, "results.json"), encoding="utf-8-sig") as f:
            os_name = json.load(f).get("os") or os_name
    except (OSError, ValueError):
        pass

    html = read(os.path.join(d, "report.html"))
    if not html:
        parts = ["<!doctype html><html><head><meta charset='utf-8'><title>InkBridge E2E</title></head><body>"]
        parts.append("<h1>InkBridge E2E: %s</h1>" % os_name)
        parts.append("<p><strong>Verdict: %s</strong></p>" % verdict)
        parts.append("<table border='1'><tr><th>Case</th><th>Status</th><th>Detail</th></tr>")
        for name, status, detail in rows:
            parts.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (name, status, detail))
        parts.append("</table>")
        shot_dir = os.path.join(d, "screenshots")
        if os.path.isdir(shot_dir):
            for name in sorted(os.listdir(shot_dir)):
                if name.endswith(".png"):
                    parts.append("<figure><img src='screenshots/%s'><figcaption>%s</figcaption></figure>" % (name, name))
        parts.append("</body></html>")
        html = "\n".join(parts)
    html, broken = embed_html(html, d)
    if not os.path.exists(os.path.join(d, "report.html")):
        with open(os.path.join(d, "report.html"), "w", encoding="utf-8-sig") as f:
            f.write(html)
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8-sig") as f:
        f.write(html)
    with open(os.path.join(d, "report-standalone.html"), "w", encoding="utf-8-sig") as f:
        f.write(html)

    lines = [
        "InkBridge E2E report",
        "====================",
        "OS: %s" % os_name,
        "Provenance: %s" % provenance(d),
        "Verdict: %s" % verdict,
        "",
        "Open index.html in a browser. All screenshots are embedded;",
        "no sidecar files are required.",
        "",
        "Cases:",
    ]
    for name, status, detail in rows:
        lines.append("  %-12s %-5s %s" % (name, status, detail))
    if not rows:
        lines.append("  (no cases recorded)")
    if broken:
        lines.append("")
        lines.append("WARNING: screenshots missing while packaging: %s" % ", ".join(broken))
    with open(os.path.join(d, "README.txt"), "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines) + "\n")

    print("packaged %s: %s, %d case(s)" % (d, verdict, len(rows)))
    if broken:
        print("ERROR: screenshots missing while packaging: %s" % ", ".join(broken),
              file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
