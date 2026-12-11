# InkBridge 测试计划报告（含 TC-051）

- 生成时间：2026-12-11T12:16:22Z
- CI run: [48779246234](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48779246234)
- Linux live 截图已从公共仓库移除；原始证据在 Actions artifact。
- 判定由 `tests/e2e/decision.py` 执行；BLOCKED/SKIP 不计 PASS。

| 平台 | Verdict | PASS | BLOCKED | FAIL/ERROR | 报告 |
|---|---|---:|---:|---:|---|
| linux | **PASS (with BLOCKED cases)** | 17 | 4 | 0 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS (with BLOCKED cases)** | 2 | 19 | 0 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS (with BLOCKED cases)** | 2 | 19 | 0 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## Linux 已执行通过（PASS）

| Case | 实际结果 |
|---|---|
| TC-001 安装脚本执行验证 | installed /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T120925/home/.local/share/InkBridge/inkbridge |
| TC-002 GUI 应用注册验证 | desktop entry: /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T120925/home/.local/share/applications/inkbridge.d |
| TC-003 未登录状态与二维码显示 | QR decoded after login click (widget:login_chip) |
| TC-004 Cookie/Token 注入与登录成功 | credentials loaded; catalog books=35 |
| TC-005 微信登录重置 | logout cleared credentials and reopened login (widget:account_logout,confirm_yes) |
| TC-006 模拟 Kindle USB 挂载与检测 | Kindle mounted at /home/runner/work/_temp/kindle-mnt with fixture |
| TC-007 Kindle USB 分区详情 | Kindle panel opened for /home/runner/work/_temp/kindle-mnt |
| TC-008 Kindle 云端登录页面跳转 | cloud entry opened a URL via the shim (widget:cloud_chip; coordinate-fallback:cloud-login) |
| TC-009 标题栏双击最大化与恢复 | maximize/restore toggled snapshot.maximized via window_maximize |
| TC-010 窗口控制按钮 | minimize/maximize/restore/close controls reacted via snapshot widgets |
| TC-011 书籍封面 Hover 阴影 | hover changed: first_card hovered=true then false via snapshot |
| TC-012 书籍详情页面打开与交互 | detail opened; tab=overview fingerprint=027de4294ac83002 (clicked card identity) |
| TC-013 详情页面边界位置 | edge detail opened; sheet bounds={'found': True, 'visible': True, 'x': 672, 'y': 44, 'width': 500, 'height': 708} |
| TC-016 新增笔记同步 | annotations changed then restored; live note cycle counts={'post_bookmarks': 0, 'post_reviews': 0, 'pre_bookmarks': 0, 'pre_review |
| TC-017 笔记修改同步 | annotations changed then restored; live note cycle counts={'post_bookmarks': 0, 'post_reviews': 0, 'pre_bookmarks': 0, 'pre_review |
| TC-019 划线新增、修改与删除同步 | annotations changed then restored; live note cycle counts={'post_bookmarks': 0, 'post_reviews': 0, 'pre_bookmarks': 0, 'pre_review |
| TC-020 同步稳定性与异常恢复 | repeated sync made no changes; restored counts={'post_bookmarks': 0, 'post_reviews': 0, 'pre_bookmarks': 0, 'pre_reviews': 0} |

## 剩余 BLOCKED

- Linux 4 例：TC-014 下载/删除 fixture、TC-015 初始笔记同步、TC-018 本地 tombstone、TC-051 进度写回。
- TC-051 的进度写回 driver 已回滚：微信读书 `/web/book/read` 只允许进度前进，无法把测试值恢复为原值；在安全恢复路径确定前不再执行。
- TC-016/017/019/020 已在随机无笔记书上执行真实 live note cycle，并校验 bookmarks/reviews 前后一致（本次均为 0/0）。
- Windows/macOS 各 19 例：缺 hosted e2e GUI observer；部分用例为平台 N/A。

Product e2e API 报告：[../../product-api/latest/index.md](../../product-api/latest/index.md)

