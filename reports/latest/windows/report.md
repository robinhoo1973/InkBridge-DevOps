# InkBridge E2E report: windows

- Verdict: **PASS**
- Counts: PASS=7, FAIL=0, ERROR=0, BLOCKED=0, SKIPPED=2
- Provenance: `test-build`
- Product ref: `main`
- Release tag: `v0.1.0-r10`
- Suite: `windows-smoke`
- Finished: 2026-12-11T07:01:15Z

## Phases

| Phase | Status | Detail |
|---|---|---|
| test | START |  |
| desktop | START |  |
| suite | PASS | all cases completed |

## Cases

| Case | Verdict | Suite status | Level | Detail |
|---|---|---|---|---|
| desktop | PASS | PASS | gui | desktop interactive |
| install | PASS | PASS | service | installed 0.1.0 |
| registration | SKIPPED | SKIP | service | N/A: one-liner portable install has no Start Menu registration |
| launch | PASS | PASS | gui | window visible |
| kindle | PASS | PASS | service | Kindle mounted at E:\ |
| fixture | PASS | PASS | service | clippings=93 sdr=True krds=34 |
| write | PASS | PASS | service | write-probe verified |
| restart | PASS | PASS | service | restart state preserved |
| session | SKIPPED | SKIP | live | online=false |

## Assertions

### desktop (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| screenshot | screenshot | PASS | screenshots/desktop-PASS.png | screenshot elements ok |
### install (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| install-windows-install.log | file | PASS | logs/windows-install.log | evidence elements ok in windows-install.log |
| screenshot | screenshot | PASS | screenshots/install-PASS.png | screenshot elements ok |
### launch (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| launch-windows-app.log | file | PASS | logs/windows-app.log | evidence elements ok in windows-app.log |
| screenshot | screenshot | PASS | screenshots/launch-PASS.png | screenshot elements ok |
| windows-err.log | file | PASS | logs/windows-app.err.log | evidence elements ok in windows-app.err.log |
### kindle (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| screenshot | screenshot | PASS | screenshots/kindle-PASS.png | screenshot elements ok |
### fixture (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| screenshot | screenshot | PASS | screenshots/fixture-PASS.png | screenshot elements ok |
### write (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| screenshot | screenshot | PASS | screenshots/write-PASS.png | screenshot elements ok |
### restart (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| restart-windows-app.log | file | PASS | logs/windows-app.log | evidence elements ok in windows-app.log |
| screenshot | screenshot | PASS | screenshots/restart-PASS.png | screenshot elements ok |
| windows-err.log | file | PASS | logs/windows-app.err.log | evidence elements ok in windows-app.err.log |

## Screenshots

### desktop-PASS.png

![desktop-PASS.png](screenshots/desktop-PASS.png)

### fixture-PASS.png

![fixture-PASS.png](screenshots/fixture-PASS.png)

### install-PASS.png

![install-PASS.png](screenshots/install-PASS.png)

### kindle-PASS.png

![kindle-PASS.png](screenshots/kindle-PASS.png)

### launch-PASS.png

![launch-PASS.png](screenshots/launch-PASS.png)

### registration-SKIP.png

![registration-SKIP.png](screenshots/registration-SKIP.png)

### restart-PASS.png

![restart-PASS.png](screenshots/restart-PASS.png)

### session-SKIP.png

![session-SKIP.png](screenshots/session-SKIP.png)

### write-PASS.png

![write-PASS.png](screenshots/write-PASS.png)


## Failure details

No failures recorded.
