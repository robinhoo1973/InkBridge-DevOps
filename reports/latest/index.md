# InkBridge E2E 三平台测试报告

- 生成时间：2026-12-10T11:58:03Z
- 每份报告的 `index.html` 都是自包含 HTML，已内嵌全部截图，单独打开即可。
- 安装均使用 README 的一行命令：Linux/macOS `curl ... | bash`，Windows `irm ... | iex`。

| 平台 | Runner | Suite | 结论 | PASS | SKIP | FAIL | 报告 |
|---|---|---|---|---:|---:|---:|---|
| linux | self-hosted QEMU Debian 13 XFCE | `linux-smoke.sh` | **PASS** | 4 | 1 | 0 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | GitHub windows-latest | `windows-smoke` | **PASS** | 7 | 1 | 0 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | GitHub macos-latest | `macos-smoke` | **PASS** | 7 | 1 | 0 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## linux

结论：**PASS**  ·  Suite：`linux-smoke.sh`

| Case | Status | Detail |
|---|---|---|
| install | PASS |  |
| launch | PASS |  |
| kindle | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

- 自包含报告：[index.html](linux/index.html)
- Markdown：[report.md](linux/report.md)
- 目录说明：[README.txt](linux/README.txt)

![linux linux-launch-PASS-20261210T115508Z.png](linux/screenshots/linux-launch-PASS-20261210T115508Z.png)

## windows

结论：**PASS**  ·  Suite：`windows-smoke`

| Case | Status | Detail |
|---|---|---|
| desktop | PASS |  |
| install | PASS | official install 0.1.0 |
| launch | PASS |  |
| kindle | PASS | root=E:\ label=KINDLE |
| fixture | PASS | clippings=93 sdr=True krds=34 |
| write | PASS |  |
| restart | PASS |  |
| session | SKIP | online=false |

- 自包含报告：[index.html](windows/index.html)
- Markdown：[report.md](windows/report.md)
- 目录说明：[README.txt](windows/README.txt)

![windows launch-PASS.png](windows/screenshots/launch-PASS.png)

## macos

结论：**PASS**  ·  Suite：`macos-smoke`

| Case | Status | Detail |
|---|---|---|
| desktop | PASS |  |
| install | PASS | one-liner 0.1.0-r8; patched OpenGL build |
| launch | PASS |  |
| kindle | PASS |  |
| fixture | PASS |  |
| write | PASS |  |
| restart | PASS |  |
| session | SKIP | not applicable |

- 自包含报告：[index.html](macos/index.html)
- Markdown：[report.md](macos/report.md)
- 目录说明：[README.txt](macos/README.txt)

![macos launch-PASS.png](macos/screenshots/launch-PASS.png)

