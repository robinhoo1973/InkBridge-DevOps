# InkBridge E2E report: linux

- Verdict: **PASS**
- Product ref: `main`
- Finished: 2026-12-10T09:36:29Z

## Phases

| Phase | Status | Detail |
|---|---|---|
| preflight | START |  |
| preflight | PASS | KVM=yes free=871GB |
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

### linux-install-PASS-20261210T093541Z.png

![linux-install-PASS-20261210T093541Z.png](screenshots/linux-install-PASS-20261210T093541Z.png)

### linux-kindle-PASS-20261210T093547Z.png

![linux-kindle-PASS-20261210T093547Z.png](screenshots/linux-kindle-PASS-20261210T093547Z.png)

### linux-launch-PASS-20261210T093542Z.png

![linux-launch-PASS-20261210T093542Z.png](screenshots/linux-launch-PASS-20261210T093542Z.png)

### linux-restart-PASS-20261210T093548Z.png

![linux-restart-PASS-20261210T093548Z.png](screenshots/linux-restart-PASS-20261210T093548Z.png)

### linux-session-SKIP-20261210T093548Z.png

![linux-session-SKIP-20261210T093548Z.png](screenshots/linux-session-SKIP-20261210T093548Z.png)


## Failure details

No failures recorded.
