# InkBridge-DevOps

InkBridge 的专用 CI 仓库。产品代码不在这里。

## 三个全流程测试

| Workflow | Guest | Runner |
|---|---|---|
| `e2e-linux.yml` | Ubuntu 24.04 GUI | Linux x64 + KVM |
| `e2e-windows.yml` | Windows 11 Evaluation GUI | Linux x64 + KVM |
| `e2e-macos.yml` | macOS (Tart / Apple Virtualization) | Apple Silicon Mac |

每个 workflow 都按同一程序逻辑推进：

1. 查本地干净的 OS 缓存。
2. 无缓存则下载安装介质，从零安装 OS 和 GUI 测试环境，缓存干净镜像。
3. 有缓存则用 overlay / clone 启动一次性 VM。
4. 创建并挂载虚拟 Kindle 卷。
5. 跑全流程用例；单条失败不中断后续用例。
6. 无论成败都生成报告、上传 artifact、最后按 verdict 判定。

详细设计、runner 依赖、secret、缓存布局见
[docs/E2E-QEMU.md](docs/E2E-QEMU.md)。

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
