# InkBridge E2E report: product-api

- Verdict: **PASS**
- Counts: PASS=7, FAIL=0, ERROR=0, BLOCKED=0, SKIPPED=2
- Provenance: `test-build`
- Product ref: `598a2fd93120e562968dfd5a230ed067db7d7405`
- Suite: `product-api`
- Finished: 2026-12-12T07:03:17Z

## Phases

| Phase | Status | Detail |
|---|---|---|
| tests | START |  |
| tests | PASS | product-api scenarios |

## Cases

| Case | Verdict | Suite status | Level | Detail |
|---|---|---|---|---|
| convert-write | PASS | PASS | service | azw3 written to Kindle shelf |
| download | PASS | PASS | service | annotated EPUB built |
| notes-idempotent | PASS | PASS | service | keys stable: w:e2e-book:1:1-3,w:e2e-book:1:4-6 |
| notes-mutation | PASS | PASS | service | mutation observed |
| notes-pull | PASS | PASS | service | annotations=2 cached=2 |
| notes-tombstone | PASS | PASS | service | tombstone held |
| smoke | PASS | PASS | service | service harness ready at C:\Users\RUNNER~1\AppData\Local\Temp\inkbridge-e2e-1299814766 |
| upload | SKIPPED | SKIP | service | N/A: upload and QR-login completion have no injectable base URL in the current production seam; use a live account |
| gui-snapshot | SKIPPED | SKIP | gui | GUI observer disabled |

## Assertions

### convert-write (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |
### download (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |
### notes-idempotent (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |
### notes-mutation (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |
### notes-pull (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |
### notes-tombstone (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |
### smoke (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| service-log | file | PASS | logs/service.log | evidence elements ok in service.log |

## Screenshots

No screenshots were captured.

## Failure details

No failures recorded.
