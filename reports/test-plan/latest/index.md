# InkBridge Test Plan 三平台执行报告

- 判定由 `tests/e2e/decision.py` 与 `scripts/e2e/validate_report.py` 执行；BLOCKED 不计 PASS。
- 三平台 product service API 已使用 `inkbridge-e2e` 编译期 harness 执行。

| 平台 | Plan PASS | Plan BLOCKED | API 结果 | 报告 |
|---|---:|---:|---|---|
| linux | 4 | 16 | PASS | [plan](linux/index.html) · [API](linux/report.md) |
| windows | 1 | 19 | PASS | [plan](windows/index.html) · [API](windows/report.md) |
| macos | 1 | 19 | PASS | [plan](macos/index.html) · [API](macos/report.md) |

Product API 报告：
- [linux](linux/index.html)
- [windows](windows/index.html)
- [macos](macos/index.html)
