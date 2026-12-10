# InkBridge-DevOps

InkBridge 的专用 CI 仓库。产品代码不在这里。

## 三个全流程测试

| Workflow | Guest | Runner |
|---|---|---|
| `e2e-linux.yml` | Debian 13 minimal + XFCE | Linux x64 + KVM |
| `e2e-windows.yml` | Windows 11 Evaluation GUI | Linux x64 + KVM |
| `e2e-macos.yml` | macOS (Tart / Apple Virtualization) | Apple Silicon Mac |

每个 workflow 拆成独立 job：

`preflight` → `cache` → `provision` → `boot` → `kindle` → `test` →
`cleanup` → `report` → `gate`

- 每个 job 只做一件事。
- `needs` 串流程；`cleanup`、`report`、`gate` 用 `always()`。
- 同一 workflow 的所有 job 必须在同一 self-hosted host 上运行。
- 持久状态放在 `E2E_STATE_ROOT`，默认 `$HOME/.cache/inkbridge-e2e`。

详细设计、runner 依赖、secret、缓存布局见
[docs/E2E-QEMU.md](docs/E2E-QEMU.md)。

覆盖矩阵与“smoke / 全流程”边界见
[docs/TEST-MATRIX.md](docs/TEST-MATRIX.md)。

## 最新测试报告

三平台合并报告：[reports/latest/index.md](reports/latest/index.md)

- [Linux](reports/latest/linux/report.md)
- [Windows](reports/latest/windows/report.md)
- [macOS](reports/latest/macos/report.md)

## 触发

手动：

```bash
gh workflow run e2e-linux.yml --repo robinhoo1973/InkBridge-DevOps -f product_ref=main
gh workflow run e2e-windows.yml --repo robinhoo1973/InkBridge-DevOps -f product_ref=main
gh workflow run e2e-macos.yml --repo robinhoo1973/InkBridge-DevOps -f product_ref=main
```

自动：InkBridge 发送 `repository_dispatch`，类型 `inkbridge-e2e`。

## Secrets

| Name | Required | Purpose |
|---|---|---|
| `WEREAD_CREDENTIALS_B64` | `online=true` | Base64 的微信读书 `credentials.json` |
| `WINDOWS_ISO_URL` | Windows | Windows 11 Evaluation ISO 直链 |
| `WINDOWS_ISO_SHA256` | 可选 | ISO 校验 |
| `PRODUCT_TOKEN` | 可选 | 产品仓库为 private 时的读权限 |

## 报告

每次运行都上传 `e2e-<os>-report`，包含：

- `report.md`
- `report.html`
- `results.json`
- `verdict` / `summary.txt`
- `logs/`
- `screenshots/`

日志上传前脱敏；凭据不写入 `report/`。
