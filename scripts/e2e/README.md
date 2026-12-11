# Full-flow E2E report contract

The full-flow suites remain responsible for collecting observations and
evidence. They do not own the final verdict.

A product-provided `tests/e2e/full-flow-<os>.sh|ps1` must also provide
`tests/e2e/assertions.json`; `run-full-flow.sh` copies it into the report so
the raw-manifest contract below can be checked. A suite writes:

```text
cases.tsv     timestamp<TAB>name<TAB>PASS|FAIL|SKIP<TAB>detail
phases.tsv    timestamp<TAB>name<TAB>PASS|FAIL<TAB>detail
suite.txt     suite id
screenshots/  <case>-<status>.png (native) or
              <os>-<case>-<status>-<timestamp>.png (QEMU host)
logs/         application and installer logs
```

`detail` must contain the expected success element on PASS (for example
`window visible` or `Kindle mounted at /media/runner/Kindle`). A failure detail
must not contain that success element.

## Assertion manifest

`report.py` reads `assertions.json` from the raw report when present. Otherwise
it uses `full-flow-assertions.json` keyed by `suite.txt`. A case entry is:

```json
{
  "level": "service",
  "assertions": [
    {
      "id": "actual-output",
      "source": "actual",
      "present": ["window visible"],
      "absent": ["panic", "traceback", "Exception"]
    },
    {
      "id": "screenshot",
      "source": "screenshot",
      "path": "screenshots/linux-launch-PASS*.png",
      "detector": "screenshot_nonblank",
      "fresh": true
    },
    {
      "id": "app-log",
      "source": "file",
      "path": "logs/linux-app.log",
      "detector": "file_contains",
      "absent": ["panic", "fatal error", "SIGSEGV"]
    }
  ]
}
```

Supported sources: `actual`/`stdout`, `file`/`log`, `evidence`, and
`screenshot`. File detectors are `file_contains` and `file_nonempty`; screenshot
detectors are `screenshot` and `screenshot_nonblank`. Expected and forbidden
elements are regular expressions evaluated case-insensitively.

## Verdict rules

- All required `present[]` elements found and no `absent[]` element found ->
  assertion PASS.
- Missing expected element or present forbidden element -> FAIL.
- Missing, unreadable, stale, or undecodable evidence -> ERROR; `file_nonempty`
  also treats an empty file as an error. Screenshot PNGs must be nonblank for
  both screenshot detectors. Non-PNG screenshots cannot be checked for
  blankness: `screenshot_nonblank` rejects them, plain `screenshot` accepts
  presence only.
- `file_contains`/actual assertions with no patterns are ERROR (not vacuous
  PASS). A forbidden element in any declared evidence file fails the case.
- `SKIP` requires a reason and becomes `SKIPPED`; it is never counted as PASS.
- A suite `FAIL`/`ERROR` cannot be upgraded by assertions.
- A case PASS without assertions, an unknown case, or an unknown suite is
  ERROR. Every manifest case must also declare at least one required
  file/log/screenshot assertion; an actual-output-only manifest is rejected.
- Reports carry `provenance: release|test-build`; `validate_report.py`
  requires it. `gate.sh` fails a `test-build` report unless
  `--allow-test-build` is passed, so source-built lanes cannot be mistaken
  for release evidence.

No agent, LLM, or visual inspection is used to decide a case.
