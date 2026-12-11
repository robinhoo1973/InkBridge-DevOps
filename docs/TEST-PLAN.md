# InkBridge 三平台测试计划

版本：2026-12-11  
范围：Windows / macOS / Linux 的安装、GUI、Kindle、微信读书、下载、笔记同步。  
增量审查：最近两轮 simplify/code-review 的测试补充见 [TEST-GAP-ANALYSIS.md](TEST-GAP-ANALYSIS.md)。

## 1. 结论先行

- **能自动跑且已有证据**：安装、启动、Kindle 模拟盘、分区详情基础检查、重启。
- **能自动跑但需补 GUI 驱动**：窗口按钮、Hover、详情页、Kindle 详情、云端登录入口。
- **必须有真实微信读书账号**：登录/重置、书架、下载生命周期、笔记与划线同步。
- **不能伪造通过**：任何 `SKIP` / `BLOCKED` 都不写成 PASS；模拟 API 只能证明契约与本地状态，不能证明真实云端同步。
- **平台差异**：Linux 一行安装会写 `.desktop`；Windows 一行安装不建开始菜单快捷方式；macOS 一行安装不建 `.app`。TC-002 必须按平台能力判定，不能一律 PASS。

## 2. 执行环境

| 平台 | Runner | 安装方式 | 图形环境 |
|---|---|---|---|
| Linux | 当前 QEMU Debian 13 XFCE；后续可迁 `ubuntu-latest` + Xvfb | README 一行脚本 | XFCE / Xvfb |
| Windows | GitHub `windows-latest` | README 一行 PowerShell | 交互 console session |
| macOS | GitHub `macos-latest` | README 一行 shell | Aqua；软件 OpenGL |

测试资产：

- `WEREAD_CREDENTIALS_B64`：专用测试账号的微信读书凭据，仅 `online=true` 使用。
- Kindle FAT32 模拟盘：卷标 `Kindle`，含 `documents/`、ASIN 别名、`.sdr`、`My Clippings.txt`。
- 测试书：固定 `book_id`、固定章节、至少 2 条划线和 1 条笔记。
- 云端登录入口测试不保存 Amazon 密码、验证码或 Cookie。

## 3. 自动化分级

| 级别 | 含义 | 是否可判 PASS |
|---|---|---|
| `AUTO` | 当前 CI 服务/文件断言 | 是 |
| `GUI-AUTO` | 平台 GUI 自动化 + 截图/图像差异 | 是，需稳定选择器 |
| `ACCOUNT` | 需要有效微信读书测试账号 | 凭据缺失时 BLOCKED |
| `CLOUD-ENTRY` | 只验证登录入口/URL，不做真实认证 | 只对入口判 PASS |
| `CLOUD-LIVE` | 真实 Amazon 云端投送 | 当前 N/A |
| `MOCK` | 模拟 API/契约测试 | 不能替代真实云端 PASS |

## 4. 用例矩阵

| ID | 用例 | 自动化 | 当前状态 | 判定与前置 |
|---|---|---|---|---|
| TC-001 | 安装脚本执行 | AUTO | 已接入三平台 | 一行命令退出 0；必需文件存在；可执行 |
| TC-002 | GUI 应用注册 | AUTO/GUI-AUTO | 分平台处理 | Linux 查 `.desktop` + Exec；Windows/macOS 一行安装无 GUI 注册，标 N/A 或改测 pkg/安装器 |
| TC-003 | 未登录 + 二维码 | GUI-AUTO | 待补 | 点击账号入口；截图区域；二维码可被解码；不得显示已登录 |
| TC-004 | Cookie/Token 注入 | ACCOUNT | BLOCKED | 无 `WEREAD_CREDENTIALS_B64` 时不得 PASS；有凭据后验 UI + API |
| TC-005 | 微信登录重置 | ACCOUNT | BLOCKED | 登录后登出；二维码重现；再次注入可登录 |
| TC-006 | Kindle USB 挂载/检测 | AUTO | 已接入 | 卷标、挂载点、fixture、应用进程 |
| TC-007 | Kindle 分区详情 | GUI-AUTO | 待补 | 点击 Kindle 图标；路径/容量与系统一致 |
| TC-008 | Kindle 云端登录入口 | CLOUD-ENTRY | 待补 | 按钮触发浏览器/内嵌窗口；URL 域名匹配；不做真实认证 |
| TC-009 | 标题栏双击最大化/恢复 | GUI-AUTO | 待补 | 平台窗口几何 API；两次双击尺寸误差 |
| TC-010 | 窗口按钮 | GUI-AUTO | 待补 | 最小化/最大化/恢复/关闭；关闭后重启 |
| TC-011 | 封面 Hover | GUI-AUTO | 待补 | 截图差异；任意时刻最多一个 Hover |
| TC-012 | 书籍详情页 | GUI-AUTO | 待补 | 点击封面；详情打开；Tab 切换；无异常 |
| TC-013 | 详情页右边缘 | GUI-AUTO | 待补 | 最右卡片；详情不出右边界；按钮可达 |
| TC-014 | 下载完整生命周期 | ACCOUNT | BLOCKED | 专用测试书；下载/取消/重下/完成/删除/残留检查 |
| TC-015 | 笔记初始同步 | ACCOUNT | BLOCKED | 固定测试书；数量/内容/章节/位置；不重复 |
| TC-016 | 新增笔记同步 | ACCOUNT | BLOCKED | 新增后同步；重复同步幂等 |
| TC-017 | 修改笔记同步 | ACCOUNT | BLOCKED | 更新同一条 cloud review；不新增重复 |
| TC-018 | 删除笔记同步 | ACCOUNT | BLOCKED | tombstone/云端删除；后续同步不复活 |
| TC-019 | 划线增删改同步 | ACCOUNT | BLOCKED | 与笔记关联；位置/章节一致；不重复 |
| TC-020 | 同步稳定性 | ACCOUNT | BLOCKED | 连续同步、断网、强杀、重启、大量数据、无变化幂等 |

## 5. 分阶段执行

### Phase 1：安装与部署

1. 执行 README 一行命令，使用隔离 `HOME` / `LOCALAPPDATA`。
2. 记录安装器退出码与完整日志；`curl | bash` 必须启用 `pipefail`。
3. 校验安装目录、可执行文件、`build-info.json`。
4. Linux 校验 `~/.local/share/applications/inkbridge.desktop` 的 `Exec` 指向安装后的二进制；用 `gtk-launch` 或等价入口启动。
5. Windows/macOS 一行安装不创建桌面/开始菜单注册项，TC-002 记为 `N/A (portable one-liner)`；GUI 注册另测 `.pkg`/安装器，不混入本用例。

### Phase 2：登录与认证

1. 清空测试 `HOME` 的微信登录态。
2. 启动 `-local-only` 仍可显示主窗口；点击账号入口打开登录 QR。
3. 截图登录区域，裁剪 QR，使用 `zbarimg`/`pyzbar` 解码；解码失败即 FAIL。
4. 注入 `WEREAD_CREDENTIALS_B64` 后重启；断言账号 chip、书架数量和登录态；能调用只读 API 时以 API 结果交叉验证。
5. 登出/重置；断言本地凭据失效、QR 重现；再次注入成功。

### Phase 3：Kindle

1. 创建 FAT32 镜像，卷标 `Kindle`，写入 fixture。
2. 平台挂载：Linux loop、Windows VHDX、macOS DMG。
3. 断言挂载路径、`documents/`、ASIN 别名、`.sdr`、Clippings。
4. 启动应用；确认 Kindle chip/状态更新。
5. 打开 Kindle 详情；比对挂载路径、总容量、可用空间与系统值。
6. 失败时分别记录：模拟设备、分区、应用探测、GUI 状态四层。

### Phase 4：云端登录入口

1. 点击 Kindle 云端入口。
2. 断言触发外部浏览器或内嵌认证窗口。
3. 只校验目标 URL 的域名/路径与页面加载；**不完成真实 Amazon 登录**。
4. 报告写 `CLOUD-ENTRY PASS`，不得写成 `CLOUD-LIVE PASS`。

### Phase 5–6：GUI 窗口与 Hover

优先给产品加稳定测试钩子（widget ID、状态属性、测试 API）。没有钩子时：

- Windows：UI Automation / `GetWindowRect` / `SetForegroundWindow`。
- macOS：Accessibility API；无权限时用窗口几何 + 截图差异。
- Linux：`xdotool` / `wmctrl` / 截图差异。

Hover 用固定尺寸窗口、固定主题、固定书籍集；比较封面区域截图；任意时刻只允许一个封面处于 Hover。

### Phase 7：详情与下载

- TC-012/013：优先用 UI Automation 读取详情面板；无钩子时用点击 + 截图差异，并记录坐标脆弱性。
- TC-014：必须使用专用测试书和有效登录态；断言状态机：
  `idle → downloading → cancelled → downloading → completed → deleted`。
- 检查取消后的临时文件、重复任务、删除后的缓存/状态、云端记录未被误删。

## 6. 笔记与划线专项设计

### 6.1 当前数据结构（已检查源码）

- `notes.Record`：`Kind/Text/Note/Location/LocationEnd/Added/ChapterTitle/ChapterHref/Matched/Key`。
- `model.Annotation`：本地/云端 annotation，含 `Key/Range/ChapterTitle/Text/Note/IsMine/Visibility`。
- SQLite：`annotation_sets`、`annotations`、`note_tombstones`、`book_info`。
- 云端读取：`weread.Session.Bookmarks(bookID)` 与 `Reviews(bookID)`。
- 上传：`omni.Upload` 按 `range` 匹配云端划线，新增 bookmark；已有 review 用 `editReview` 更新，重复 review 折叠；本地 ledger 记录 `uploaded_at`。
- 删除：`note_tombstones` 保存 key、规范化文本与 `cloud_action`，防止后续同步复活。
- 进度：`KindleProgressPlan` 读 `.sdr` + AZW3 + EPUB index + 云端章节，写回微信读书。

### 6.2 测试数据模型

固定一本测试书：

- `book_id`、`title`、`author`、章节列表固定。
- 预置 2 条划线（不同章节/位置）。
- 预置 1 条笔记（绑定其中一条划线）。
- 记录云端 reviewId / bookmarkId 预期。
- 每次测试前快照云端数据，测试后恢复；不能用生产账号。

### 6.3 用例断言

| ID | 操作 | 断言 |
|---|---|---|
| TC-015 | 从 Kindle fixture 同步已有笔记 | 条数一致；Text/Note/Chapter/Range 一致；无重复 |
| TC-016 | 新增一条笔记后同步两次 | 第一次新增；第二次不新增；review 数不增 |
| TC-017 | 修改笔记内容后同步 | 同一 reviewId 更新；无重复；关联划线不变 |
| TC-018 | 删除笔记后同步并再次同步 | 删除传播；tombstone 生效；不复活 |
| TC-019 | 新增/修改/删除划线 | 划线内容、章节、range 一致；笔记关联保持；无重复 |
| TC-020 | 连续/断网/强杀/重启/大量数据 | 数据完整；幂等；无重复；可恢复；状态一致 |

### 6.4 异常与恢复

- 断网：在同步请求中断网/返回 5xx；应用须报错，不得写成功 ledger。
- 强杀：同步中 `SIGKILL`；重启后重新同步，不产生重复或半条记录。
- 重复：同一 fixture 连续同步 3 次，云端 review/bookmark 数量不变。
- 空变更：源数据无变化，再次同步不产生写请求（或写请求可证明幂等）。
- 大量数据：50+ 条笔记/划线，分页读取完整，无截断。

### 6.5 证据边界

- `MOCK` 只证明解析、去重、tombstone、状态机；不能证明微信读书真实接口。
- 没有有效账号/测试书时，TC-015–TC-020 统一 `BLOCKED (reason)`。
- 报告必须写明 `live` / `mock` 证据类型与账号前置条件。

## 7. 报告与判定规则

- 状态：`PASS`、`FAIL`、`SKIP`、`BLOCKED`。
- `SKIP`/`BLOCKED` 永远不计入 PASS；`CLOUD-ENTRY` 只对入口判定。
- 每个 case 必须有：断言、截图、日志、证据类型、前置条件。
- 报告 artifact 必须含自包含 `index.html`、`README.txt`、`report.html`、`results.json`。
- 任何安装失败、GUI 无窗口、Kindle 未挂载、登录态无效都不得判 PASS。

## 8. 判定标准：多角色正反方论证

### 8.1 参与角色

| 角色 | 关注点 | 典型反对意见 |
|---|---|---|
| QA | 断言是否真的覆盖预期 | 截图有窗口不等于功能正确 |
| SRE | 环境是否稳定、可复现 | 固定延时和 hosted VM 差异会制造假绿 |
| 安全 | 凭据与证据是否泄露 | 日志/截图可能带入 token |
| 产品 | 用户实际安装的包是否被测 | 只测本地源码构建会漏掉发布包缺陷 |
| 怀疑者 | 是否存在“看起来通过” | 没有证据、依赖失败、BLOCKED 被写成 PASS |
| 自动化 | 单 case 可执行、可清理 | 用例互相污染、无法定位失败 |

### 8.2 争议与裁决

1. **截图能否单独判 PASS？**
   - 正：用户要求截图证据，截图最直观。
   - 反：截图只能证明“有画面”，不能证明书 ID、状态机、云端写入。
   - 裁决：截图是 GUI 用例的**必要证据**，不是充分条件；PASS 必须同时有状态/文件/API 断言。`decision.py` 对 GUI 用例强制截图，其他断言由 handler 校验。

2. **BLOCKED、SKIP、FAIL 怎么分？**
   - BLOCKED：前置条件缺失（账号、云端 fixture、GUI hook、挂载），用例没有真正执行断言。
   - SKIPPED：明确 N/A（如 portable 安装没有 GUI 注册项，或云端投送本轮不做）。
   - FAIL：断言执行了且结果为假。
   - 三者都不得计为 PASS；BLOCKED/SKIPPED 必须带原因。

3. **测发布包还是测源码构建？**
   - 正：用户安装的是 release，一行安装必须测 release。
   - 反：`product_ref` 是源码，release 可能落后。
   - 裁决：TC-001 严格测官方一行安装；源码构建只作为编译门禁。macOS hosted VM 无加速 OpenGL 时，安装后替换为同源码软件渲染构建，报告必须写 `patched OpenGL build`，不能暗示 release 二进制已启动。

4. **固定等待还是状态轮询？**
   - 反：固定 `sleep` 在慢 VM 上必炸，在快 VM 上浪费时间。
   - 裁决：所有等待使用“状态检测 + deadline + 退避”；固定延时只允许出现在重试退避，不能作为唯一判据。

5. **Mock 能否证明笔记同步？**
   - 正：mock 可测解析、去重、tombstone、状态机。
   - 反：不能证明真实微信读书 API、分页、权限、网络异常。
   - 裁决：mock 只能出 `MOCK PASS`；TC-015..TC-020 的 live 结论必须用专用账号和可回滚云端 fixture，否则 BLOCKED。

6. **依赖失败怎么记？**
   - 下游不能记 FAIL（未执行），也不能记 PASS；统一记 BLOCKED，原因写 `dependency TC-xxx did not PASS`。

7. **偶发失败怎么算？**
   - 允许最多 2 次重试，每次保留证据；只有连续稳定通过才 PASS；发生过重试要在 actual/evidence 记录 `flake`。禁止用重试掩盖确定性功能缺陷。

8. **证据有效性**
   - 文件必须存在；截图必须 >1 KiB 且可读；日志必须非空；报告必须能定位到 case。
   - PASS 且无有效证据 → 自动降级 ERROR。
   - 证据中的 token/cookie 先脱敏再上传。

9. **独立性与清理**
   - 每个 case 独立写 `result.json`；依赖闭包由 runner 展开。
   - 测试数据使用隔离 HOME/临时 Kindle fixture；结束后清理；外部账号数据必须可回滚。

### 8.3 代码判定表

| 条件 | 结果 |
|---|---|
| 所有必选断言真 + 有效证据 + 无异常 | PASS |
| 任一断言假 | FAIL |
| handler 抛异常 / 证据缺失 / PASS 无实际结果 | ERROR |
| 前置缺失（账号、fixture、hook） | BLOCKED |
| 明确不在本轮范围 | SKIPPED |
| 依赖未 PASS | 下游 BLOCKED |
| 未知状态 / 非法状态 | ERROR，绝不 PASS |

实现：`tests/e2e/decision.py` 的 `adjudicate()` 是唯一最终判定入口；handler 只能提出建议状态。

## 9. 用例脚本映射

| 用例 | 脚本实现 | 当前证据 |
|---|---|---|
| TC-003 | `tests/e2e/gui_cases.py:tc003` 点击账号入口、截图、pyzbar 解码 | Linux PASS；Windows/macOS BLOCKED（hosted OpenGL） |
| TC-004 | `tc004` 注入 credentials、启动、状态库目录计数 | 需 `WEREAD_CREDENTIALS_B64` |
| TC-005 | `tc005` 账号面板重置前置检查 | 需账号 + logout UI hook |
| TC-006 | `runner.py:case_tc006` 卷标/挂载/fixture | 需 `--kindle-root` |
| TC-007 | `gui_cases.py:tc007` Kindle chip + 截图差异 | 需 Kindle + GUI |
| TC-008 | `tc008` fake `INKBRIDGE_BROWSER` 捕获 `--app=` URL | Linux PASS；入口 URL 断言 |
| TC-009/010 | `tc009`/`tc010` 窗口几何、双击、按钮 | 需 EWMH 窗口管理器；当前 Linux WM 下 BLOCKED |
| TC-011/012/013 | `tc011`–`tc013` 封面坐标、截图差异 | 需账号 + 固定书目 |
| TC-014 | `tc014` 下载 fixture 前置校验 | 需账号、测试书、文件状态 |
| TC-015–020 | `tc015`–`tc020` 同步按钮 + SQLite annotation/tombstone 计数 | 需 `WEREAD_TEST_BOOK_ID` 与可回滚云端 fixture |

所有 handler 只提出状态；最终由 `decision.py:adjudicate()` 复核，缺证据/缺前置/依赖失败自动降级为 ERROR 或 BLOCKED。

## 9. 自动化入口

- 用例注册表：`tests/e2e/plan.json`
- 执行器：`tests/e2e/runner.py`
- 自包含报告：`tests/e2e/report.py`
- GitHub workflow：`.github/workflows/e2e-test-plan.yml`

```bash
python3 tests/e2e/runner.py --list
python3 tests/e2e/runner.py --case TC-001
python3 tests/e2e/runner.py --phase 1 --render
python3 tests/e2e/runner.py --all --kindle-root /Volumes/Kindle --render
```

没有账号、GUI hook 或 Kindle fixture 的用例输出 `BLOCKED`，不会转成 PASS。

## 10. 实施顺序

1. 补齐 TC-001/002 的平台分支与证据。
2. 给产品加稳定 GUI 测试钩子；再实现 TC-003、TC-007、TC-009–TC-013。
3. 配置 `WEREAD_CREDENTIALS_B64` 与专用测试书；实现 TC-004/005、TC-014。
4. 建同步 fixture 与 `live`/`mock` 双轨；实现 TC-015–TC-020。
5. TC-008 只做入口；Amazon 真实投送保持 `N/A`。
6. Linux 从 QEMU 迁 `ubuntu-latest + Xvfb` 后，三平台统一 CI。

## 11. 退出标准

- 所有 `AUTO` 用例 PASS。
- `ACCOUNT` 用例在凭据存在时 PASS，不存在时明确 BLOCKED。
- `CLOUD-ENTRY` 只判入口；`CLOUD-LIVE` 不作为本轮通过条件。
- 报告、截图、日志齐全且自包含；无虚假 PASS。
