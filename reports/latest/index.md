# InkBridge E2E 三平台 smoke 报告

- 生成时间：2026-12-11T06:30:53Z
- 三平台均使用 README 官方一行命令安装；报告由 evidence/assertion 判定。

| 平台 | Verdict | 报告 |
|---|---|---|
| linux | **PASS** | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS** | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS** | [index.html](macos/index.html) · [report.md](macos/report.md) |

## linux

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| install | PASS | installed 0.1.0-r10 |
| registration | PASS | desktop entry Exec=/tmp/ib-online-home/.local/share/InkBridge/inkbridge |
| launch | PASS | window visible |
| kindle | PASS | Kindle mounted at /media/runner/Kindle |
| restart | PASS | restart state preserved |
| session | SKIP | not applicable |

![linux linux-kindle-PASS-20261211T062739Z.png](linux/screenshots/linux-kindle-PASS-20261211T062739Z.png)

## windows

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| desktop | PASS | desktop interactive |
| install | PASS | installed 0.1.0 |
| registration | SKIP | N/A: one-liner portable install has no Start Menu registration |
| launch | PASS | window visible |
| kindle | PASS | Kindle mounted at E:\ |
| fixture | PASS | clippings=93 sdr=True krds=34 |
| write | PASS | write-probe verified |
| restart | PASS | restart state preserved |
| session | SKIP | online=false |

![windows kindle-PASS.png](windows/screenshots/kindle-PASS.png)

## macos

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| desktop | PASS | desktop active |
| install | PASS | installed 0.1.0-r10; patched OpenGL build |
| registration | SKIP | N/A: one-liner tar install has no .app; test pkg/dmg for LaunchServices registration |
| launch | PASS | window visible |
| kindle | PASS | Kindle mounted at /Volumes/Kindle |
| fixture | PASS | clippings=5 sdr=True krds=True |
| write | PASS | write-probe verified |
| restart | PASS | restart state preserved |
| session | SKIP | not applicable |

![macos kindle-PASS.png](macos/screenshots/kindle-PASS.png)
