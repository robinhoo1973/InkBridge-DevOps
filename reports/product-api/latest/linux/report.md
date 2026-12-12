# InkBridge E2E report: product-api

- Verdict: **PASS**
- Counts: PASS=8, FAIL=0, ERROR=0, BLOCKED=0, SKIPPED=1
- Provenance: `test-build`
- Product ref: `598a2fd93120e562968dfd5a230ed067db7d7405`
- Suite: `product-api`
- Finished: 2026-12-12T07:05:24Z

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
| smoke | PASS | PASS | service | service harness ready at /tmp/inkbridge-e2e-3337473311 |
| upload | SKIPPED | SKIP | service | N/A: upload and QR-login completion have no injectable base URL in the current production seam; use a live account |
| gui-snapshot | PASS | PASS | gui | phase=catalog widgets=28 |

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
### gui-snapshot (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| snapshot | file | PASS | snapshot.json | evidence elements ok in snapshot.json |

## Screenshots

No screenshots were captured.

## Failure details

No failures recorded.
