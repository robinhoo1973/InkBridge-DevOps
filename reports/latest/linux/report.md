# InkBridge E2E report: linux

- Verdict: **PASS**
- Product ref: `main`
- Suite: `linux-smoke.sh`
- Finished: 2026-12-11T01:25:58Z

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
| tests | PASS | 6 cases |
| cleanup | START |  |
| cleanup | PASS | QEMU stopped; overlay removed |
| report | START |  |

## Cases

| Case | Status | Detail |
|---|---|---|
| install | PASS | one-liner 0.1.0-r8 |
| registration | PASS |  |
| launch | PASS |  |
| kindle | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

## Screenshots

### linux-install-PASS-20261211T012506Z.png

![linux-install-PASS-20261211T012506Z.png](screenshots/linux-install-PASS-20261211T012506Z.png)

### linux-kindle-PASS-20261211T012512Z.png

![linux-kindle-PASS-20261211T012512Z.png](screenshots/linux-kindle-PASS-20261211T012512Z.png)

### linux-launch-PASS-20261211T012507Z.png

![linux-launch-PASS-20261211T012507Z.png](screenshots/linux-launch-PASS-20261211T012507Z.png)

### linux-registration-PASS-20261211T012506Z.png

![linux-registration-PASS-20261211T012506Z.png](screenshots/linux-registration-PASS-20261211T012506Z.png)

### linux-restart-PASS-20261211T012513Z.png

![linux-restart-PASS-20261211T012513Z.png](screenshots/linux-restart-PASS-20261211T012513Z.png)

### linux-session-SKIP-20261211T012513Z.png

![linux-session-SKIP-20261211T012513Z.png](screenshots/linux-session-SKIP-20261211T012513Z.png)


## Failure details

No failures recorded.
