# InkBridge E2E report: macos

- Verdict: **PASS**
- Counts: PASS=7, FAIL=0, ERROR=0, BLOCKED=0, SKIPPED=2
- Provenance: `test-build`
- Product ref: `main`
- Release tag: `v0.1.0-r10`
- Suite: `macos-smoke`
- Finished: 2026-12-11T07:01:58Z

## Phases

| Phase | Status | Detail |
|---|---|---|
| suite | START |  |
| suite | PASS | all cases completed |

## Cases

| Case | Verdict | Suite status | Level | Detail |
|---|---|---|---|---|
| desktop | PASS | PASS | gui | desktop active |
| install | PASS | PASS | service | installed 0.1.0-r10; patched OpenGL build |
| registration | SKIPPED | SKIP | service | N/A: one-liner tar install has no .app; test pkg/dmg for LaunchServices registration |
| launch | PASS | PASS | gui | window visible |
| kindle | PASS | PASS | service | Kindle mounted at /Volumes/Kindle |
| fixture | PASS | PASS | service | clippings=5 sdr=True krds=True |
| write | PASS | PASS | service | write-probe verified |
| restart | PASS | PASS | service | restart state preserved |
| session | SKIPPED | SKIP | live | not applicable |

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
| install-macos-install.log | file | PASS | logs/macos-install.log | evidence elements ok in macos-install.log |
| screenshot | screenshot | PASS | screenshots/install-PASS.png | screenshot elements ok |
### launch (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| launch-macos-app.log | file | PASS | logs/macos-app.log | evidence elements ok in macos-app.log |
| screenshot | screenshot | PASS | screenshots/launch-PASS.png | screenshot elements ok |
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
| restart-macos-app.log | file | PASS | logs/macos-app.log | evidence elements ok in macos-app.log |
| screenshot | screenshot | PASS | screenshots/restart-PASS.png | screenshot elements ok |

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
