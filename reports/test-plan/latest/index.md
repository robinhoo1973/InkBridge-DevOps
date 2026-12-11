# InkBridge TC-001..TC-020 测试计划报告

- 生成时间：2026-12-11T07:40:22Z
- CI run: [48737156718](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48737156718)
- 判定由 `tests/e2e/decision.py` 执行；PASS 必须有实际输出/证据断言。BLOCKED 不计 PASS。

| 平台 | Verdict | PASS | BLOCKED | FAIL/ERROR | 报告 |
|---|---|---:|---:|---:|---|
| linux | **PASS (with BLOCKED cases)** | 4 | 16 | 0 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS (with BLOCKED cases)** | 1 | 19 | 0 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS (with BLOCKED cases)** | 1 | 19 | 0 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## 已执行通过（PASS）

| 平台 | Case | 实际结果 |
|---|---|---|
| linux | TC-001 安装脚本执行验证 | installed /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T073549/home/.local/share/InkBridge/inkbridge |
| linux | TC-002 GUI 应用注册验证 | desktop entry: /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T073549/home/.local/share/applications/i |
| linux | TC-003 未登录状态与二维码显示 | QR decoded after login click (widget:login_chip) |
| linux | TC-008 Kindle 云端登录页面跳转 | cloud entry opened a URL via the shim (widget:cloud_chip; coordinate-fallback:cloud-login) |
| windows | TC-001 安装脚本执行验证 | installed D:\a\InkBridge-DevOps\InkBridge-DevOps\plan\20261211T073318\home\localappdata\Programs\InkBridge\inkbridge.exe |
| macos | TC-001 安装脚本执行验证 | installed /Users/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T073323/home/.local/share/InkBridge/inkbridg |

BLOCKED 原因主要是缺少真实微信读书账号/Amazon 登录、未挂载 Kindle fixture、hosted runner 无窗口管理器或 e2e GUI 仅 Linux 构建。

Product e2e API 报告：[../product-api/latest/index.md](../../product-api/latest/index.md)

