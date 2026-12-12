# InkBridge 测试计划报告（含 TC-051）

- 生成时间：2026-12-12T08:10:26Z
- CI run: [48944788759](https://github.com/robinhoo1973/InkBridge-DevOps/actions/runs/48944788759)
- Linux live 截图已从公共仓库移除；原始证据在 Actions artifact。
- 判定由 `tests/e2e/decision.py` 执行；BLOCKED/SKIP 不计 PASS。
- 本次三个 plan job 均为 success，无 FAIL/ERROR；报告由各 job 正常渲染并上传。

| 平台 | Verdict | PASS | BLOCKED | FAIL/ERROR | 报告 |
|---|---|---:|---:|---:|---|
| linux | **PASS (with BLOCKED cases)** | 17 | 4 | 0 | [index.html](linux/index.html) · [report.md](linux/report.md) |
| windows | **PASS (with BLOCKED cases)** | 13 | 8 | 0 | [index.html](windows/index.html) · [report.md](windows/report.md) |
| macos | **PASS (with BLOCKED cases)** | 14 | 7 | 0 | [index.html](macos/index.html) · [report.md](macos/report.md) |

## 本次变化

- macOS 从 8 PASS / 13 BLOCKED 提升到 14 PASS / 7 BLOCKED。TC-004 与 TC-003 解耦后，凭据登录、登出以及 TC-016/017/019/020 的真实笔记循环均执行并通过；TC-003 仍因 hosted mac runner 获取/渲染二维码超时而 BLOCKED。
- Windows TC-019/020 恢复通过。上次 `before=0/0 after=1/1` 是删除传播延迟叠加三平台共用随机书目；本次按 OS 分片书目并轮询删除传播，四个 live note 用例前后均为 0/0。
- Linux 保持 17 PASS / 4 BLOCKED。

## 剩余 BLOCKED

- Linux 4 例：TC-014 下载/删除 fixture、TC-015 初始笔记同步、TC-018 本地 tombstone、TC-051 进度写回。
- Windows 8 例：TC-002 portable 安装无注册项、TC-005 `confirm_yes` 未暴露、TC-008 仅 POSIX 有 fake-browser、TC-010 关闭按钮未反应、TC-014/015/018/051 同 Linux。
- macOS 7 例：TC-002 portable 安装无 `.app` 注册、TC-003 二维码获取超时、TC-010 窗口控制快照无变化、TC-014/015/018/051 同 Linux。
- TC-051 的进度写回 driver 保持回滚：微信读书 `/web/book/read` 只允许进度前进，无法安全恢复原值。
- TC-016/017/019/020 在随机无笔记书上执行真实 live note cycle，并校验 bookmarks/reviews 前后一致（本次均为 0/0）。

Product e2e API 报告：[../../product-api/latest/index.md](../../product-api/latest/index.md)
