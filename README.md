# InkBridge-DevOps

InkBridge 的专用 CI 仓库。产品代码不在这里。

## 三个全流程测试

| Workflow | Guest | Runner |
|---|---|---|
| `e2e-linux.yml` | Debian 13 minimal + XFCE | Linux x64 + KVM |
| `e2e-windows.yml` | Windows 11 GUI | GitHub `windows-latest` |
| `e2e-macos.yml` | macOS Aqua | GitHub `macos-latest` |

每个 workflow 拆成独立 job。

Linux（QEMU）：

`preflight` → `cache` → `provision` → `boot` → `kindle` → `test` →
`cleanup` → `report` → `gate`

Windows / macOS（GitHub 托管 runner）：

`preflight` → `build` / `kindle`（并行）→ `test` → `report` → `gate`

- 每个 job 只做一件事；`cleanup`、`report`、`gate` 用 `always()`。
- Windows/macOS 的 build 与 Kindle 镜像 job 并行。
- 持久状态放在 `E2E_STATE_ROOT`，默认 `$HOME/.cache/inkbridge-e2e`。

详细设计、runner 依赖、secret、缓存布局见
[docs/E2E-QEMU.md](docs/E2E-QEMU.md)。

可执行测试计划见 [docs/TEST-PLAN.md](docs/TEST-PLAN.md)。

覆盖矩阵与“smoke / 全流程”边界见 [docs/TEST-MATRIX.md](docs/TEST-MATRIX.md)。

## 最新测试报告

三平台合并报告：[reports/latest/index.md](reports/latest/index.md)

每份报告目录都含自包含 `index.html`（截图已内嵌）和 `README.txt`：

- [Linux](reports/latest/linux/index.html)
- [Windows](reports/latest/windows/index.html)
- [macOS](reports/latest/macos/index.html)

TC-001..TC-020 用例执行报告：[reports/test-plan/latest/index.md](reports/test-plan/latest/index.md)

Product e2e API 报告：[reports/product-api/latest/index.md](reports/product-api/latest/index.md)

> 已提交的报告是在结构化 `provenance` 字段之前生成的，只作历史记录，不是 release 证据。下一次 workflow 会用 `provenance: test-build|release` 重新生成；`gate.sh` 默认拒绝 `test-build`，源码构建的 full-flow 报告也按 `test-build` 出具。

运行器：`tests/e2e/runner.py`；计划：`tests/e2e/plan.json`。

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
| `PRODUCT_TOKEN` | 可选 | 产品仓库为 private 时的读权限 |

## 报告

每次运行都上传 `e2e-<os>-report`，包含：

- `index.html` / `report-standalone.html`（自包含，截图内嵌）
- `report.md` / `report.html`
- `README.txt`（结论与用例清单）
- `results.json`
- `verdict` / `summary.txt`
- `logs/`
- `screenshots/`

三个 OS 都先用 README 官方一行命令安装，再启动安装后的 app；macOS hosted VM 无加速 OpenGL，测试会在安装后替换为同一源码的软件渲染构建，并在报告中记录。日志上传前脱敏；凭据不写入 `report/`。
