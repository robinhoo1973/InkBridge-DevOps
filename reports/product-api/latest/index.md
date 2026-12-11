# InkBridge product e2e API 报告

- 生成时间：2026-12-11T07:40:22Z
- CI run: [48737156718](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48737156718)
- 服务 harness 与 GUI snapshot 均为编译期 `e2e` 构建，不出现在 release。
- `upload` 无可用注入 seam，按 N/A/SKIPPED 记录，绝不 PASS。

| 平台 | Verdict | PASS | SKIPPED | FAIL/ERROR | GUI snapshot | 报告 |
|---|---|---:|---:|---:|---|---|
| linux | **PASS** | 8 | 1 | 0 | PASS | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS** | 7 | 2 | 0 | SKIPPED | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS** | 7 | 2 | 0 | SKIPPED | [index.html](macos/index.html) · [report.md](macos/report.md) |

说明：Windows/macOS 的 GUI observer 在 hosted runner 上设为关闭（E2E_GUI=false），因此 `gui-snapshot` 为 SKIPPED；Linux 使用 Xvfb 运行真实 GUI 并验证 snapshot。

