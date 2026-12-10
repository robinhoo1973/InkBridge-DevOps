# InkBridge E2E 三平台测试报告

- 生成时间：2026-12-10T11:16:54Z
- 说明：Linux 为 QEMU smoke；Windows/macOS 为 GitHub 原生 runner 的本地全流程 suite。
- 每份详情见对应目录的 `report.md` / `report.html`。

| 平台 | 结论 | PASS | SKIP | FAIL | 报告 |
|---|---|---:|---:|---:|---|
| linux | **PASS** | 4 | 1 | 0 | [linux/report.md](linux/report.md) |
| windows | **PASS** | 7 | 1 | 0 | [windows/report.md](windows/report.md) |
| macos | **PASS** | 7 | 1 | 0 | [macos/report.md](macos/report.md) |

## linux

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| install | PASS |  |
| launch | PASS |  |
| kindle | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

完整报告：[report.md](linux/report.md) · [report.html](linux/report.html)

![linux linux-launch-PASS-20261210T093542Z.png](linux/screenshots/linux-launch-PASS-20261210T093542Z.png)

## windows

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| desktop | PASS |  |
| install | PASS |  |
| launch | PASS |  |
| kindle | PASS | root=E:\ label=KINDLE |
| fixture | PASS | clippings=93 sdr=True krds=34 |
| write | PASS |  |
| restart | PASS |  |
| session | SKIP | online=false |

完整报告：[report.md](windows/report.md) · [report.html](windows/report.html)

![windows launch-PASS.png](windows/screenshots/launch-PASS.png)

## macos

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| desktop | PASS |  |
| install | PASS |  |
| launch | PASS |  |
| kindle | PASS |  |
| fixture | PASS |  |
| write | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

完整报告：[report.md](macos/report.md) · [report.html](macos/report.html)

![macos launch-PASS.png](macos/screenshots/launch-PASS.png)

