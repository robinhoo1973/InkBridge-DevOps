# InkBridge E2E report: linux

- Verdict: **PASS**
- Counts: PASS=5, FAIL=0, ERROR=0, BLOCKED=0, SKIPPED=1
- Product ref: `main`
- Release tag: `v0.1.0-r10`
- Suite: `linux-smoke`
- Finished: 2026-12-11T06:29:07Z

## Phases

| Phase | Status | Detail |
|---|---|---|
| tests | START |  |
| build | PASS |  |
| bundle | PASS | product and suite copied |
| tests | PASS | 6 cases |
| cleanup | START |  |
| cleanup | PASS | QEMU stopped; overlay removed |
| report | START |  |

## Cases

| Case | Verdict | Suite status | Level | Detail |
|---|---|---|---|---|
| install | PASS | PASS | service | installed 0.1.0-r10 |
| registration | PASS | PASS | service | desktop entry Exec=/tmp/ib-online-home/.local/share/InkBridge/inkbridge |
| launch | PASS | PASS | gui | window visible |
| kindle | PASS | PASS | service | Kindle mounted at /media/runner/Kindle |
| restart | PASS | PASS | service | restart state preserved |
| session | SKIPPED | SKIP | live | not applicable |

## Assertions

### install (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| install-linux-install.log | file | PASS | logs/linux-install.log | evidence elements ok in linux-install.log |
| screenshot | screenshot | PASS | screenshots/linux-install-PASS-20261211T062733Z.png | screenshot elements ok |
### registration (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| screenshot | screenshot | PASS | screenshots/linux-registration-PASS-20261211T062733Z.png | screenshot elements ok |
### launch (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| launch-linux-app.log | file | PASS | logs/linux-app.log | evidence elements ok in linux-app.log |
| screenshot | screenshot | PASS | screenshots/linux-launch-PASS-20261211T062735Z.png | screenshot elements ok |
### kindle (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| screenshot | screenshot | PASS | screenshots/linux-kindle-PASS-20261211T062739Z.png | screenshot elements ok |
### restart (PASS)

| Assertion | Source | Status | Evidence | Detail |
|---|---|---|---|---|
| actual-output | actual | PASS |  | output elements ok |
| restart-linux-app.log | file | PASS | logs/linux-app.log | evidence elements ok in linux-app.log |
| screenshot | screenshot | PASS | screenshots/linux-restart-PASS-20261211T062741Z.png | screenshot elements ok |

## Screenshots

### linux-install-PASS-20261211T062733Z.png

![linux-install-PASS-20261211T062733Z.png](screenshots/linux-install-PASS-20261211T062733Z.png)

### linux-kindle-PASS-20261211T062739Z.png

![linux-kindle-PASS-20261211T062739Z.png](screenshots/linux-kindle-PASS-20261211T062739Z.png)

### linux-launch-PASS-20261211T062735Z.png

![linux-launch-PASS-20261211T062735Z.png](screenshots/linux-launch-PASS-20261211T062735Z.png)

### linux-registration-PASS-20261211T062733Z.png

![linux-registration-PASS-20261211T062733Z.png](screenshots/linux-registration-PASS-20261211T062733Z.png)

### linux-restart-PASS-20261211T062741Z.png

![linux-restart-PASS-20261211T062741Z.png](screenshots/linux-restart-PASS-20261211T062741Z.png)

### linux-session-SKIP-20261211T062741Z.png

![linux-session-SKIP-20261211T062741Z.png](screenshots/linux-session-SKIP-20261211T062741Z.png)


## Failure details

No failures recorded.
