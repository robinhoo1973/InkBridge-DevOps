# InkBridge TC-001..TC-020 测试计划报告

- 生成时间：2026-12-11T08:40:55Z
- CI run: [48745918952](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48745918952)
- 判定由 `tests/e2e/decision.py` 执行；PASS 必须有实际输出/证据断言。BLOCKED 不计 PASS。

| 平台 | Verdict | PASS | BLOCKED | FAIL/ERROR | 报告 |
|---|---|---:|---:|---:|---|
| linux | **PASS (with BLOCKED cases)** | 11 | 9 | 0 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS (with BLOCKED cases)** | 2 | 18 | 0 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS (with BLOCKED cases)** | 2 | 18 | 0 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## 已执行通过（PASS）

| 平台 | Case | 实际结果 |
|---|---|---|
| linux | TC-001 安装脚本执行验证 | installed /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/home/.local/share/InkBridge/inkbridge |
| linux | TC-002 GUI 应用注册验证 | desktop entry: /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/home/.local/share/applications/inkbridge.desktop |
| linux | TC-003 未登录状态与二维码显示 | QR decoded after login click (widget:login_chip) |
| linux | TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at /home/runner/work/_temp/kindle-mnt with fixture |
| linux | TC-007 Kindle USB 分区详情 | Kindle panel opened for /home/runner/work/_temp/kindle-mnt |
| linux | TC-008 Kindle 云端登录页面跳转 | cloud entry opened a URL via the shim (widget:cloud_chip; coordinate-fallback:cloud-login) |
| linux | TC-009 标题栏双击最大化与恢复 | maximize/restore toggled snapshot.maximized via window_maximize |
| linux | TC-010 窗口控制按钮 | minimize/maximize/restore/close controls reacted via snapshot widgets |
| linux | TC-011 书籍封面 Hover 阴影 | hover changed: first_card hovered=true then false via snapshot |
| linux | TC-012 书籍详情页面打开与交互 | detail opened; tab=overview fingerprint=027de4294ac83002 |
| linux | TC-013 详情页面边界位置 | edge detail opened; sheet bounds={'found': True, 'visible': True, 'x': 672, 'y': 44, 'width': 500, 'height': 708} |
| windows | TC-001 安装脚本执行验证 | installed D:\a\InkBridge-DevOps\InkBridge-DevOps\plan\20261211T083434\home\localappdata\Programs\InkBridge\inkbridge.exe |
| windows | TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at E:\ with fixture |
| macos | TC-001 安装脚本执行验证 | installed /Users/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083442/home/.local/share/InkBridge/inkbridge |
| macos | TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at /Users/runner/work/_temp/kindle-mnt with fixture |

## 剩余 BLOCKED 前置条件

- Linux 9 例：TC-004、TC-005、TC-014～TC-020。全部依赖真实微信读书测试账号；报告已写明 `WEREAD_CREDENTIALS_B64 is not configured`。
- Windows/macOS 18 例：除 TC-004～TC-020 的账号依赖外，plan lane 未在 hosted Windows/macOS 构建 e2e GUI observer，窗口/详情/同步类无法获得 snapshot 断言。
- 配置账号后重跑命令：

```bash
gh secret set WEREAD_CREDENTIALS_B64 --repo robinhoo1973/InkBridge-DevOps
gh variable set WEREAD_TEST_BOOK_ID --repo robinhoo1973/InkBridge-DevOps --body <测试书 ASIN/BookID>
gh workflow run e2e-test-plan.yml --repo robinhoo1973/InkBridge-DevOps
```

Product e2e API 报告：[../../product-api/latest/index.md](../../product-api/latest/index.md)

