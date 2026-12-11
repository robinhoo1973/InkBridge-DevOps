# Case-oriented E2E runner

The runner implements the test-plan IDs in [`plan.json`](plan.json). It is
separate from the smoke suites so a case can be run alone, with its dependency
closure, and with its own result/evidence.

## Commands

```bash
# List all cases and dependencies
python3 tests/e2e/runner.py --list

# Run one case (dependencies are executed first)
python3 tests/e2e/runner.py --case TC-001 --report-dir /tmp/inkbridge-plan

# Run a phase
python3 tests/e2e/runner.py --phase 1 --report-dir /tmp/inkbridge-plan

# Full regression
python3 tests/e2e/runner.py --all --kindle-root /media/runner/Kindle \
  --report-dir /tmp/inkbridge-plan

# Render a self-contained HTML report
python3 tests/e2e/report.py --dir /tmp/inkbridge-plan/<run-id>
```

## Status semantics

- `PASS` — all assertions executed and passed.
- `FAIL` — an assertion failed.
- `ERROR` — the handler raised.
- `BLOCKED` — required account, cloud fixture, mount, or product GUI hook is
  absent. BLOCKED is never converted to PASS.
- `SKIPPED` — intentionally out of scope.

The runner creates an isolated `HOME`/`LOCALAPPDATA`, installs with the exact
README one-liner, and deletes the isolated home unless `--keep` is passed. It
writes `results.json`, one `result.json` per case, and diagnostics.

`decision.py` owns PASS/FAIL. A handler only records output/evidence; each case
must declare `assertions` in `plan.json` with expected `present` elements and
forbidden `absent` elements. `check_results.py` verifies the final JSON before
the workflow gate.

```bash
python3 tests/e2e/check_results.py --dir plan
```

Cases TC-003..TC-005, TC-007..TC-020 require product GUI hooks, a dedicated
WeRead account, or reversible cloud fixtures. They are registered and reported
as BLOCKED until those prerequisites exist; see
[`docs/TEST-PLAN.md`](../../docs/TEST-PLAN.md).

## Product test-build lanes

The product repository provides two non-shipped lanes behind `-tags e2e`; see
`InkBridge/docs/TEST-API.md`.

```bash
export INKBRIDGE_E2E_GUI_BIN=/tmp/inkbridge-e2e-gui
```

- `INKBRIDGE_E2E_GUI_BIN` makes `gui.py` start the GUI test build with
  `-e2e-state`, read its read-only snapshot, and click stable widget bounds by
  name (`first_card`, `kindle_chip`, `detail_panel`, ...). It never calls an
  action RPC. Every GUI result produced in this mode carries structured
  `provenance: "test-build"` and `source_binary` fields; the test binary is
  not added to evidence. Results without a matching snapshot `pid` are
  ignored, and the window must have an exact `[e2e]` title suffix plus the
  launched process identity (PID on Linux/Windows).
- The service harness (`inkbridge-e2e`) runs the fake-WeRead scenarios
  (`smoke`, `notes-pull`, `notes-idempotent`, `notes-mutation`,
  `notes-tombstone`, `download`, `convert-write`); it is exercised by
  `scripts/e2e/run-product-api.sh`, not by `runner.py`. Upload and QR-login
  completion remain BLOCKED/live-only.

Set `WEREAD_TEST_BOOK_ID` to the fixture book ID to make TC-012 assert the
snapshot's hashed `selected_book_fingerprint`; the raw book ID never enters the
snapshot.

`RUNNER` cases still use `decision.py` for PASS/FAIL. Snapshot fields are
observations, not verdicts. Test-build results are labeled as test-build and
must not be used as release evidence; the exact production artifact still
needs the full-flow smoke plus one non-destructive UI interaction.
