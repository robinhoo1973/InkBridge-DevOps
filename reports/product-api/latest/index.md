# InkBridge product e2e API 报告

- 生成时间：2026-12-12T06:59:49Z
- CI run: [48941821410](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48941821410)
- 服务 harness 与 GUI snapshot 均为编译期 `e2e` 构建，不出现在 release。
- `upload` 按 N/A/SKIPPED 记录，绝不 PASS。

| 平台 | Verdict | PASS | SKIPPED | FAIL/ERROR | GUI snapshot | 报告 |
|---|---|---:|---:|---:|---|---|
| linux | **PASS** | 8 | 1 | 0 | PASS | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS** | 7 | 2 | 0 | SKIPPED | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS** | 7 | 2 | 0 | SKIPPED | [index.html](macos/index.html) · [report.md](macos/report.md) |

Windows/macOS 的 GUI observer 在 hosted runner 上关闭（`E2E_GUI=false`），因此 `gui-snapshot` 为 SKIPPED；Linux 使用 Xvfb + xfwm4 运行真实 GUI。

`upload` 三平台均为 N/A：当前生产接缝没有可注入的 base URL，云端投送不在自动测试范围；该项始终不计 PASS。
