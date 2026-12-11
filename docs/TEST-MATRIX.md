# E2E coverage matrix

Detailed, executable test plan: [TEST-PLAN.md](TEST-PLAN.md).
Gap analysis and v2 assertions: [TEST-GAP-ANALYSIS.md](TEST-GAP-ANALYSIS.md).
The current native suites remain smoke-level; `FULL` below is owned by the
product repository E2E suite and must not be reported as PASS until wired.

Status values:

- `SMOKE` — covered by the built-in smoke suite; infrastructure only.
- `FULL` — must be covered by the product repository E2E suite.
- `N/A` — explicitly out of scope; must be reported as skipped, never PASS.

Cloud Send to Kindle is `N/A`: Amazon has no public test API and a local VM
cannot receive a real Amazon cloud delivery.

## OS / VM layer

| Case | Linux | Windows | macOS | Evidence |
|---|---|---|---|---|
| Clean image cache hit/miss | SMOKE | SMOKE | FULL | cache metadata + report |
| Provision from official media | SMOKE | FULL | N/A | provision log |
| Boot disposable overlay/clone | SMOKE | FULL | FULL | boot log |
| GUI desktop reachable (`:0`) | SMOKE | FULL | FULL | screenshot |
| Chinese font rendering | SMOKE | FULL | FULL | screenshot |
| Kindle USB volume detected | SMOKE | FULL | FULL | `lsblk`/`Get-Volume`/`hdiutil` |
| Virtual Kindle fixture tree | SMOKE | FULL | FULL | ASIN alias, `.sdr`, KRIPS |
| Cleanup / overlay removal | SMOKE | FULL | FULL | cleanup phase |

## Product features

| Case | Status | Required assertions |
|---|---|---|
| Installer / upgrade | FULL | installed binary, version, state dir |
| Local-only startup | SMOKE | window, no network login |
| First-run guide | FULL | 13 steps visible/advance |
| Search by title/author | FULL | filtered cards |
| Settings / theme / tray | FULL | setting persisted, tray action |
| WeRead session load | FULL | logged-in chip, shelf loads |
| WeRead session expiry/error | FULL | explicit error, no crash |
| Catalog / badges / counts | FULL | expected book set |
| Download EPUB | FULL | cached EPUB, progress |
| Convert to AZW3 | FULL | AZW3 exists, non-zero, metadata |
| Write to Kindle USB | FULL | `documents/<Title>.azw3` |
| ASIN alias warning | FULL | alias not treated as own file |
| `.sdr` reading position | FULL | KRDS position read |
| `My Clippings.txt` import | FULL | notes parsed and shown |
| Note push to WeRead | FULL | API accepted; dedicated account |
| Reading progress write-back | FULL | confirm dialog + API accepted |
| Delete Kindle copy | FULL | AZW3 + `.sdr` removed |
| Overwrite/update book | FULL | new hash written |
| Restart persistence | SMOKE | state/catalog survives |
| No network / timeout | FULL | explicit error, retry possible |
| Read-only Kindle volume | FULL | clear error, no partial write |
| Disk full | FULL | clear error, no corruption |
| Cancel download/convert | FULL | no stale success state |
| Cloud Send to Kindle | N/A | skipped with reason |

## Execution model

The product repository owns the full-flow suite:

- Preferred: a Go E2E entrypoint under the product module that imports
  `internal/service`, `internal/convert`, `internal/notes` and
  `go-kindle/position`, drives the real service methods, and asserts files,
  state and cloud API calls.
- GUI checks stay as a thin layer: launch, screenshot, guide, search, tray.
- Fixel-coordinate clicking is not an acceptable full-flow mechanism; add
  stable test hooks in the product instead.

The suite prints:

```text
E2E_STEP <name> <PASS|FAIL|SKIP> <detail>
```

It must run every case and exit non-zero on any required failure.

## Report rules

- Smoke-only runs must say `suite=smoke`; they must not be presented as
  full-flow PASS.
- `N/A` is reported as `SKIP` with a reason.
- Each case links to a screenshot and, where relevant, the guest app log.
- Online cases use `WEREAD_CREDENTIALS_B64`; missing fixture is a hard failure
  when `online=true`.
- A full-flow report is fail-closed: `suite.txt` must name a suite in
  [`scripts/e2e/full-flow-assertions.json`](../scripts/e2e/full-flow-assertions.json),
  or the raw report must provide `assertions.json`. Each declared case needs
  `present[]`/`absent[]` elements and matching evidence. Missing evidence is
  `ERROR`; a missing expected or present forbidden element is `FAIL`.
- The suite's `PASS` is an observation, not the verdict. A suite `FAIL`/`ERROR`
  can only downgrade; it is never upgraded. `scripts/e2e/gate.sh` rejects any
  top-level verdict other than `PASS`.
