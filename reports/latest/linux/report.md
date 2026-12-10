# InkBridge E2E report: linux

- Verdict: **PASS**
- Product ref: `main`
- Suite: `linux-smoke.sh`
- Finished: 2026-12-10T11:56:11Z

## Phases

| Phase | Status | Detail |
|---|---|---|
| preflight | START |  |
| preflight | PASS | KVM=yes free=870GB |
| cache | START |  |
| cache | PASS | golden qcow2 cached |
| boot | START |  |
| boot | PASS | guest reachable |
| kindle | START |  |
| kindle | PASS | virtual Kindle attached |
| tests | START |  |
| build | PASS |  |
| bundle | PASS | product and suite copied |
| tests | PASS | 5 cases |
| cleanup | START |  |
| cleanup | PASS | QEMU stopped; overlay removed |
| report | START |  |

## Cases

| Case | Status | Detail |
|---|---|---|
| install | PASS |  |
| launch | PASS |  |
| kindle | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

## Screenshots

### linux-install-PASS-20261210T115507Z.png

![linux-install-PASS-20261210T115507Z.png](screenshots/linux-install-PASS-20261210T115507Z.png)

### linux-kindle-PASS-20261210T115513Z.png

![linux-kindle-PASS-20261210T115513Z.png](screenshots/linux-kindle-PASS-20261210T115513Z.png)

### linux-launch-PASS-20261210T115508Z.png

![linux-launch-PASS-20261210T115508Z.png](screenshots/linux-launch-PASS-20261210T115508Z.png)

### linux-restart-PASS-20261210T115514Z.png

![linux-restart-PASS-20261210T115514Z.png](screenshots/linux-restart-PASS-20261210T115514Z.png)

### linux-session-SKIP-20261210T115514Z.png

![linux-session-SKIP-20261210T115514Z.png](screenshots/linux-session-SKIP-20261210T115514Z.png)


## Failure details

No failures recorded.
