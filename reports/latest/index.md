# InkBridge E2E 三平台测试报告

- 生成时间：2026-12-11T01:27:12Z
- 安装命令均为 README 官方一行命令；每份 `index.html` 自包含截图。

| 平台 | 结论 | 用例 | 报告 |
|---|---|---|---|
| linux | **PASS** | 6 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS** | 9 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS** | 9 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## linux

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| install | PASS | one-liner 0.1.0-r8 |
| registration | PASS |  |
| launch | PASS |  |
| kindle | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

![linux linux-kindle-PASS-20261211T012512Z.png](linux/screenshots/linux-kindle-PASS-20261211T012512Z.png)

## windows

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| desktop | PASS |  |
| install | PASS | official install 0.1.0 |
| registration | SKIP | N/A: one-liner portable install has no Start Menu registration |
| launch | PASS |  |
| kindle | PASS | root=E:\ label=KINDLE |
| fixture | PASS | clippings=93 sdr=True krds=34 |
| write | PASS |  |
| restart | PASS |  |
| session | SKIP | online=false |

![windows kindle-PASS.png](windows/screenshots/kindle-PASS.png)

## macos

结论：**PASS**

| Case | Status | Detail |
|---|---|---|
| desktop | PASS |  |
| install | PASS | one-liner 0.1.0-r8; patched OpenGL build |
| registration | SKIP | N/A: one-liner tar install has no .app; test pkg/dmg for LaunchServices registration |
| launch | PASS |  |
| kindle | PASS |  |
| fixture | PASS |  |
| write | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

![macos kindle-PASS.png](macos/screenshots/kindle-PASS.png)
