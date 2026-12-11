# InkBridge TC-001..TC-020 测试计划报告

- 生成时间：2026-12-11T09:56:59Z
- CI run: [48757686769](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48757686769)
- 判定由 `tests/e2e/decision.py` 执行；PASS 必须有实际输出/证据断言。BLOCKED 不计 PASS。
- Linux live 账号截图可能包含个人书架，公共仓库副本已移除截图；原始证据见 Actions artifact。

| 平台 | Verdict | PASS | BLOCKED | FAIL/ERROR | 报告 |
|---|---|---:|---:|---:|---|
| linux | **PASS (with BLOCKED cases)** | 13 | 7 | 0 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS (with BLOCKED cases)** | 2 | 18 | 0 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS (with BLOCKED cases)** | 2 | 18 | 0 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## 已执行通过（PASS）

| 平台 | Case | 实际结果 |
|---|---|---|
| linux | TC-001 安装脚本执行验证 | installed /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T095200/home/.local/share/InkBridge/inkbridge |
| linux | TC-002 GUI 应用注册验证 | desktop entry: /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T095200/home/.local/share/applications/inkbridge.desktop |
| linux | TC-003 未登录状态与二维码显示 | QR decoded after login click (widget:login_chip) |
| linux | TC-004 Cookie/Token 注入与登录成功 | credentials loaded; catalog books=36 |
| linux | TC-005 微信登录重置 | logout cleared credentials and reopened login (widget:account_logout,confirm_yes) |
| linux | TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at /home/runner/work/_temp/kindle-mnt with fixture |
| linux | TC-007 Kindle USB 分区详情 | Kindle panel opened for /home/runner/work/_temp/kindle-mnt |
| linux | TC-008 Kindle 云端登录页面跳转 | cloud entry opened a URL via the shim (widget:cloud_chip; coordinate-fallback:cloud-login) |
| linux | TC-009 标题栏双击最大化与恢复 | maximize/restore toggled snapshot.maximized via window_maximize |
| linux | TC-010 窗口控制按钮 | minimize/maximize/restore/close controls reacted via snapshot widgets |
| linux | TC-011 书籍封面 Hover 阴影 | hover changed: first_card hovered=true then false via snapshot |
| linux | TC-012 书籍详情页面打开与交互 | detail opened; tab=overview fingerprint=027de4294ac83002 (clicked card identity) |
| linux | TC-013 详情页面边界位置 | edge detail opened; sheet bounds={'found': True, 'visible': True, 'x': 672, 'y': 44, 'width': 500, 'height': 708} |
| windows | TC-001 安装脚本执行验证 | installed D:\a\InkBridge-DevOps\InkBridge-DevOps\plan\20261211T094958\home\localappdata\Programs\InkBridge\inkbridge.exe |
| windows | TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at E:\ with fixture |
| macos | TC-001 安装脚本执行验证 | installed /Users/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T095027/home/.local/share/InkBridge/inkbridge |
| macos | TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at /Users/runner/work/_temp/kindle-mnt with fixture |

## 剩余 BLOCKED

- Linux 7 例：TC-014～TC-020。需要专用、可逆的测试账号/书目 fixture 与笔记变更钩子；当前只有个人账号，不能对个人书架执行下载/删除/笔记增删改。
- Windows/macOS 各 18 例：hosted plan lane 未构建 e2e GUI observer，且账号类用例同样需要专用 fixture。
- 已执行：安装、注册、QR 登录页、凭据登录、登出、Kindle 挂载/详情、云端入口、窗口控制、hover、详情开合。

Product e2e API 报告：[../../product-api/latest/index.md](../../product-api/latest/index.md)

