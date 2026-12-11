# InkBridge 跨平台测试补充计划

- 版本：2026-12-11
- 输入：`docs/TEST-PLAN.md`、`docs/TEST-MATRIX.md`、`tests/e2e/plan.json`、`tests/e2e/decision.py`、`tests/e2e/runner.py`、`tests/e2e/gui_cases.py`
- 结合：最近两轮 `/simplify` 与 `/code-review max --fix` 的改动和发现
- 目标：补齐测试点、重写判定逻辑、明确产品侧测试钩子与跨平台脚本拆分，作为生成 `plan.v2.json` 与各平台脚本的直接依据
- 判定约束：从采集到裁决全程由无 agent、无 LLM 的脚本代码完成；handler 只记录观测值，`decision.py` 是唯一状态裁决器

## 1. 审查结论

现有计划已经覆盖安装、启动、Kindle 挂载、二维码、窗口、下载和笔记同步的主干，但仍有四类系统性问题：

1. **笔记同步用例存在“假通过”风险**：`TC-015..TC-020` 都调用同一个 `_sync_gui`，只比较 SQLite 的 `annotations/tombstones` 数量变化，没有执行新增、修改、删除、冲突、幂等等操作，也没有直接核对云端 `bookmarks/reviews`。数量变化不等于内容一致。
2. **产品回归点没有进入计划**：最近修复的本地删除范围、云端冲突处理、批注覆盖、tombstone 合并 action、HiDPI 封面、按键重复、遮罩层、X11 缩放、首次取消登录、tooltip 残留，均没有独立用例。
3. **判定器判定太宽**：`adjudicate()` 只要求 `actual` 非空、任意一个 evidence 路径存在；`case_dir` 本身总会被追加，因此“PASS 无真实证据”仍可能通过。没有 assertion 级校验，也没有 `live/mock` 证据级别。
4. **跨平台 GUI 仍依赖坐标**：现有 GUI handler 大量使用 `click_rel(0.776, 0.033)` 等坐标和全屏差分；在 Windows DPI、macOS Retina、Linux 主题变化下不可复现。需要产品稳定测试钩子 + 平台适配器，坐标只能作为最后回退并标注 `coordinate-fallback`。

结论：保留现有 20 个用例的骨架，新增 30 个用例（TC-021..TC-050），并修订既有 TC-002/003/004/007/009–020；判定器从“结果字符串”升级为“断言树 + 证据树”。

### 1.1 最近两轮审查 → 测试点映射

| 最近改动/发现 | 新增或修订用例 |
|---|---|
| Clipping 书目归一化、`StableKey` 单一来源 | TC-031、TC-032、TC-033 |
| `-local-only`、`INKBRIDGE_NO_AUTO_LOGIN`、显式登录退出 local-only | TC-034、TC-035、TC-036、TC-037 |
| 测试隔离真实微信读书凭据 | TC-038 |
| tombstone `cloud_action`、账户合并保留动作 | TC-021、TC-028 |
| 本地删除范围、云端修改冲突、批注覆盖、批量/部分失败 | TC-021..TC-030 |
| HiDPI 封面、按键重复、遮罩层、X11 锚定、首次取消、tooltip | TC-040..TC-045 |
| 导入边界、证据脱敏、假 PASS 风险 | TC-039、TC-046、§5 |

## 2. 现有文档与实现的问题

| 级别 | 位置 | 问题 | 影响 |
|---|---|---|---|
| P0 | `tests/e2e/gui_cases.py:_sync_gui` | TC-015..020 只观察计数变化，未执行 add/edit/delete | 真实同步失败、重复、内容错误都可能 PASS |
| P0 | `tests/e2e/decision.py:adjudicate` | `case_dir` 必存在，满足“任意 evidence 存在” | 无实际产物的 PASS 不会降级 |
| P0 | `TEST-PLAN.md §6.3` | 只写断言目标，没有 assertion 结构 | handler 无法被机器校验 |
| P0 | `TC-014` | 永远 BLOCKED，没有状态机 | 下载主流程没有真实证据 |
| P1 | `TC-002` | Windows/macOS 返回 BLOCKED，而计划写 N/A | 统计口径不一致 |
| P1 | `TC-017` | 没有“修改同一条 note”的 fixture | 无法验证 reviewId 不变 |
| P1 | `TC-018` | 没有区分“仅本地删除”与“本地+云端删除” | 新功能未覆盖 |
| P1 | `TC-019` | 没有修改划线的 fixture | 只测新增/删除，未测修改 |
| P1 | `TC-004` | 用 `state.json` 书目数量代替 API 交叉验证 | 缓存陈旧也能 PASS |
| P1 | `TC-009/010/012/013` | 坐标点击 + 全屏差分 | DPI/主题/窗口管理器变化即假失败或假通过 |
| P1 | `TC-003` | 二维码解码后没有验证“未登录”负向状态 | 可被旧截图/旧二维码误导 |
| P2 | `TEST-MATRIX.md` | 没有覆盖最近 UI 修复 | 回归无门禁 |
| P2 | `runner.py` | 没有 retry/flake 字段 | 无法区分稳定失败与偶发失败 |
| P2 | `runner.py` | 没有证据脱敏与新鲜度校验 | 可能上传 token 或复用旧截图 |
| P2 | `plan.json` | case 没有 `assertions/evidence/platforms/fixtures` | 无法自动生成跨平台脚本 |

## 3. 新增测试点

新增用例沿用 `TC-0xx` 编号；`L0` 为纯单元/静态，`L1` 为无 GUI 服务集成，`L2` 为 GUI，`L3` 为真实云端。

### 3.1 同步核心

| ID | 用例 | 级别 | 平台 | 前置 | 必须断言 | 证据 |
|---|---|---|---|---|---|---|
| TC-021 | 本地删除范围选择 | L1/L2 | 全平台 | 专用书、1 条本地可删笔记 | 选“仅本地”后云端 bookmark/review 仍存在；选“本地+云端”后两者都消失；tombstone `cloud_action` 分别为 `local/delete` | SQLite tombstone、云端 API JSON、GUI 确认框截图 |
| TC-022 | 云端修改冲突 → 保留云端 | L1 | 全平台 | tombstone 已存在，云端 review 内容被改 | 同步不自动删除；出现 conflict；选择保留后 tombstone 清除、本地恢复云端内容 | conflict JSON、云端 review、本地 cache |
| TC-023 | 云端修改冲突 → 仍删除云端 | L1 | 全平台 | 同上 | 选择删除后 review + bookmark 均消失；本地 cache/导出不再包含 | 云端 API、本地 cache、tombstone |
| TC-024 | 批注修改覆盖旧 review | L1 | 全平台 | 已有 highlight+review | 修改后同步：reviewId 不变、review 数仍为 1、内容更新；bookmark 不重复 | 云端 before/after reviewId、count |
| TC-025 | 连续同步幂等 | L1 | 全平台 | 无变化的测试书 | 连续 3 次同步不新增 bookmark/review；第二次起无写请求或写请求可证明幂等 | 云端快照、请求计数、ledger |
| TC-026 | 新增删除混合 | L1 | 全平台 | 全书零点基线 | 同一轮新增 B、删除 A；最终云端/本地都只剩 B；A 不复活 | 云端快照、本地 cache、导出 Markdown |
| TC-027 | 下载/ForceUpdate 与冲突一致性 | L1 | 全平台 | 本地 tombstone + 云端已修改 | 下载/强制更新不得把冲突笔记静默过滤掉；两种路径得到同一冲突集合 | 两条路径的 cache、conflict JSON |
| TC-028 | tombstone 账户合并保留动作 | L0 | 全平台 | `local` 与 `vid` 两个账户域 | 合并后 `cloud_action` 仍为 `local`；不会误删云端 | SQLite 行、单元测试 |
| TC-029 | 部分删除失败重试 | L1 | 全平台 | fake API 让 review 删除成功、bookmark 删除失败 | 第二次同步只补删 bookmark；不重复删 review；最终一致 | fake server 请求日志、最终快照 |
| TC-030 | 大量笔记/分页 | L1 | 全平台 | 50+ 条笔记、200+ 条划线 | 分页完整、无截断、无重复；同步在 deadline 内完成 | 云端总数、本地数、耗时 |

### 3.2 身份与匹配

| ID | 用例 | 级别 | 平台 | 必须断言 | 证据 |
|---|---|---|---|---|---|
| TC-031 | Clipping StableKey 唯一来源 | L0 | 全平台 | `fromClipping(c).StableKey()` 与 ledger/notes 使用同一值；golden hash 不变 | Go 单元测试 |
| TC-032 | 书目归一化匹配 | L0 | 全平台 | 全角/半角、大小写、空白、前缀、作者匹配、0.92 相似度边界；一次扫描结果与逐组匹配一致 | 表驱动测试 + benchmark |
| TC-033 | 重复 Clippings 去重 | L1 | 全平台 | 同一 highlight/note 在多组 clippings 中只上传一次；ledger 不重复 | fake API 请求数、ledger |

### 3.3 启动、会话与安全

| ID | 用例 | 级别 | 平台 | 必须断言 | 证据 |
|---|---|---|---|---|---|
| TC-034 | `-local-only` 启动 | L1/L2 | 全平台 | 不加载已存 session、不发 WeRead 登录请求；窗口正常、本地书目可见 | 请求计数、窗口截图、state |
| TC-035 | 显式登录退出 local-only | L1 | 全平台 | `ReloadSession` 后 `LocalOnly()==false`，session 可用；不因 startup-only 被永久阻断 | Go 单元 + fake 登录 |
| TC-036 | `INKBRIDGE_NO_AUTO_LOGIN` 优先级 | L0/L1 | 全平台 | 环境变量作为 flag 默认值；`-local-only=false` 可覆盖；不得在 flag.Parse 后强制覆盖 | 参数解析单元测试 |
| TC-037 | 重新登录失败保留旧会话 | L1 | 全平台 | 旧 session 仍可用时，刷新失败不得清空旧 session（或明确设计为需重扫）；GUI 提示与状态一致 | fake 401/timeout、session 状态 |
| TC-038 | 测试凭据隔离 | L0 | 全平台 | `go test ./...` 不读取/轮换真实 `~/.config/weread`；`WEREAD_CONFIG_DIR/HOME/USERPROFILE` 指向临时目录 | 测试运行、文件 mtime/hash |
| TC-039 | 证据脱敏 | L0/L2 | 全平台 | 截图/日志/JSON 不含 token、cookie、账号、设备序列号；命中即 ERROR | `redact` 扫描报告 |

### 3.4 UI 回归

| ID | 用例 | 级别 | 平台 | 必须断言 | 证据 |
|---|---|---|---|---|---|
| TC-040 | HiDPI 封面 | L0/L2 | Windows/macOS/Linux | `canvasScale()` 取真实 `Canvas().Scale()`；150%/200% 下缓存 key 随 DPI 变化；封面尺寸/清晰度符合预期 | 单元（mock scale）+ 截图 |
| TC-041 | 按键重复只触发一次 | L2 | 全平台 | 长按 Enter/Space 只打开一个弹窗；`KeyDown` 只首次触发，`TypedKey` 不重复 | 窗口/对话框计数、截图 |
| TC-042 | 遮罩层阻止引导启动 | L2 | 全平台 | 队列/账号/云端/USB 对话框打开时，托盘“使用引导”不启动；关闭后无残留 pulse | overlay 状态、截图 |
| TC-043 | X11 最小尺寸锚定 | L2 | Linux | 拖左/上边缘超过 480x360 后窗口不再滑动；右/下边缘坐标保持 | 窗口几何 before/after |
| TC-044 | 首次取消登录 | L2 | 全平台 | 首次启动取消二维码后立即渲染空状态或本地书目，不出现空白 | 截图 + 书目数量 |
| TC-045 | 角标 tooltip 清理 | L2 | 全平台 | 角标隐藏/任务完成时对应 tooltip 收起；不残留到鼠标移动 | 截图差异 + tooltip 状态 |
| TC-046 | 导入边界 | L0 | 全平台 | `gui` 不得直接 import weread/kindle/epub/state；新增依赖不会静默绕过 | `go list`/AST 检查 |

### 3.5 安装与平台

| ID | 用例 | 级别 | 平台 | 必须断言 | 证据 |
|---|---|---|---|---|---|
| TC-047 | 发布包与源码构建分离 | L0/L1 | 全平台 | TC-001 测官方 release；L1 测源码构建；报告分别标注 `release`/`source` | install log、版本、构建号 |
| TC-048 | 平台安装能力 | L1 | 全平台 | Linux `.desktop` Exec 正确；Windows setup 创建卸载项；macOS pkg 安装 `.app`；portable 一行安装明确 `SKIPPED (portable)` | 安装器日志、注册项 |
| TC-049 | 只读/满盘/Unicode | L1 | 全平台 | 只读 Kindle、磁盘满、中文/特殊字符书名均给出明确错误；无半截文件 | 文件系统状态、日志 |
| TC-050 | 网络故障注入 | L1 | 全平台 | 超时/5xx/401/断网时状态机进入可重试错误；不得写成功 ledger | fake proxy/API 日志 |

## 4. 对既有用例的修订

| 用例 | 修订 |
|---|---|
| TC-002 | Windows/macOS portable 一行安装改为 `SKIPPED (portable one-liner)`，不再 BLOCKED；另增 pkg/setup 用例 |
| TC-003 | 增加负向断言：无 session、无“已登录”chip；二维码截图必须是本次运行新文件；解码失败即 FAIL |
| TC-004 | 必须直接调用只读 API 交叉验证；`state.json` 书目数只作辅助，不作唯一证据 |
| TC-007 | 优先读应用测试状态；路径/容量/可用空间与 OS API 双向比对；截图仅辅助 |
| TC-009/010 | 用平台窗口 API（X11 EWMH、Win32 GetWindowRect、macOS AX）代替坐标；保留坐标回退标记 |
| TC-012/013 | 断言 book ID、详情 tab、面板 bounds；不能只靠全屏 diff |
| TC-014 | 拆为 TC-014a 下载状态机、TC-014b 删除/残留；必须断言 `idle→downloading→cancelled→downloading→completed→deleted` |
| TC-015 | 断言云端/本地逐条内容的 `Text/Note/Chapter/Range/RemoteID`；不能只看数量 |
| TC-016 | 用新增 fixture + 重复同步两次；第二次必须无新增 review/bookmark |
| TC-017 | 修改同一条 review 内容；断言 reviewId 不变、数量不变、无重复 |
| TC-018 | 拆为“仅本地删除”“本地+云端删除”两个子断言；tombstone `cloud_action` 必须正确 |
| TC-019 | 增加 highlight 修改（range/text）与关联 note 保持；删除后不复活 |
| TC-020 | 增加 fake API 故障、SIGKILL、重启、3 次幂等、50+ 条分页；每次保留证据并标注 flake |

## 5. 判定机制 v2

### 5.0 纯脚本判定约束

判定链路中不得出现 agent、LLM、人工目检或自然语言裁量：

- handler/adapter 只采集 `actual`、证据路径和环境观测；不得返回或建议 `PASS/FAIL`。
- 预期值、必需断言、比较算子、截图阈值全部来自 `plan.v2.json` 和 fixture manifest。
- 截图只做确定性检查：文件可解码、尺寸/非空、mtime 新鲜、指定区域像素差/pHash 阈值、QR 用 `zbarimg`/`pyzbar` 解码；不得让模型“看图判断”。
- 文本/JSON/API/文件断言用代码比较 `eq/contains/set_eq/count/regex/sha256/within`；不得用自然语言解释结果。
- `BLOCKED` 的前置条件由代码检查（文件、环境变量、挂载点、API 健康、测试状态字段）。
- 最终状态只由 `decision.py` 计算；handler 返回的 `status` 字段视为非法并直接 `ERROR`。
- 重试只由 runner 的确定性策略控制，不能让 agent 决定“是否再试一次”。
- 报告由脚本聚合，不调用外部模型补写结论。

### 5.0.1 判定单位：元素存在/缺失

判定不是“文件存在”“数字变了”“截图有变化”，而是逐条检查输出字符、截图内容、日志信息中**预期元素是否存在、禁止元素是否缺失**。

每条断言必须声明：

- `source`：`stdout`、`stderr`、`file`、`json`、`cloud_api`、`screenshot`、`log`、`sqlite`。
- `present[]`：必须找到的元素列表。
- `absent[]`：必须不存在的元素列表。
- `detector`：确定性提取方式，不得由 agent/LLM 解释。

| 证据类型 | 允许的确定性 detector | 示例 |
|---|---|---|
| stdout/stderr | `text_exact`、`regex`、`line_prefix`、`exit_code` | `E2E_STEP TC-024 PASS`、`panic:` 不得出现 |
| JSON/文件 | `json_path`、`json_value`、`file_glob`、`sha256`、`line_count` | `review_id == review-1`、`.part` 不存在 |
| SQLite/云端 API | `sql_row`、`cloud_field`、`set_eq`、`count` | `bookmarks` 集合等于预期、`reviews=0` |
| 日志 | `log_regex_present`、`log_regex_absent`、`error_level` | `同步完成` 存在、`token=`/`cookie=` 不存在 |
| 截图 | `qr_decode`、`template_match`、`region_color`、`region_hash`、`pHash`、`ocr_exact` | 二维码可解码、确认框模板命中、空白区域颜色不符合“空白页” |
| 窗口/控件状态 | `state_field`、`window_bounds`、`widget_testid` | `detail_tab == "mine"`、`book_id == 3300090733` |

判定规则：

- 所有 `required=true` 的 `present[]` 元素都找到，且所有 `absent[]` 元素都未找到 → 该断言 PASS。
- 任一预期元素缺失 → 断言 FAIL；任一禁止元素出现 → 断言 FAIL。不是 ERROR，也不是 BLOCKED。
- 证据文件缺失、损坏、无法解码、证据过期 → ERROR（无法执行判定），不是 PASS。
- 只允许在断言明确要求时使用 `count`；不能用“文件非空”“目录存在”替代内容元素。
- 截图判定优先用模板/区域/二维码/OCR 等脚本 detector；不得用“看起来正常”作为 PASS 依据。
- 日志判定同时检查必须出现的成功标记和必须缺席的 `panic`、`fatal`、`traceback`、`token=`、`cookie=` 等模式。

### 5.1 结果结构

handler 返回观测记录；`expected/required/present/absent` 由 plan 提供，`actual/evidence` 只作诊断，最终 PASS/FAIL 由 decision 从证据内容重新提取元素判定：

```json
{
  "case": "TC-024",
  "executed": true,
  "level": "live",
  "assertions": [
    {
      "id": "review-id-stable",
      "kind": "cloud",
      "required": true,
      "expected": {"op": "eq", "value": "review-1"},
      "actual": "review-1",
      "evidence": ["cloud-before.json", "cloud-after.json"]
    },
    {
      "id": "review-count",
      "kind": "cloud",
      "required": true,
      "expected": {"op": "eq", "value": 1},
      "actual": 1,
      "evidence": ["cloud-after.json"]
    }
  ],
  "evidence": [
    {"path": "screenshots/TC-024.png", "kind": "screenshot", "fresh": true, "redacted": true},
    {"path": "logs/tc024.json", "kind": "log", "fresh": true, "redacted": true}
  ]
}
```

`kind` 至少包含：`state`、`file`、`cloud`、`api`、`ui`、`log`、`performance`。
`level` 包含：`unit`、`service`、`gui`、`live`。
`expected.op` 支持：`eq`、`ne`、`contains`、`not_contains`、`set_eq`、`count`、`regex`、`sha256`、`within`、`gt`。断言必须至少包含一个 `present[]` 元素；`actual` 不能单独决定 PASS。

### 5.2 判定顺序

`decision.py` 是唯一判定入口，顺序固定：

1. **结构校验**：plan 缺 assertion、观测缺 required 断言、handler 返回 status → `ERROR`。
2. **依赖校验**：依赖 `FAIL/ERROR` → 当前 `BLOCKED`；依赖 `SKIPPED` 且当前仅因依赖而无法执行 → `SKIPPED`；依赖 `BLOCKED` → `BLOCKED`。
3. **前置校验**：账号、fixture、挂载、GUI hook 缺失 → `BLOCKED`，不得先返回 PASS。
4. **证据可用性**：每个 required 断言必须有匹配证据；文件存在、非空、mtime 不早于 case 开始、截图可解码且尺寸合理；否则 `ERROR`（无法判定，不能 PASS）。
5. **元素校验**：按断言声明的 `present[]/absent[]` 与 detector 执行存在/缺失检查；预期元素缺失或禁止元素出现 → `FAIL`；全部命中 → 该断言 PASS。
6. **级别校验**：`level=live` 的 case 不接受 `mock/static` 证据；mock 只能得到 `MOCK_PASS`，不计入 live PASS。
7. **安全校验**：证据/日志/截图命中 token、cookie、账号、序列号模式 → `ERROR`。
8. **重试/flake**：仅 transient 网络/GUI 用例允许最多 2 次重试；重试后必须连续 2 次通过；`flake=true` 必须记录，不得隐藏。
9. 全部 required 通过且证据有效 → `PASS`；否则按上面的更早失败状态返回。

### 5.3 状态与 CI 退出码

| 状态 | 含义 | release gate |
|---|---|---|
| `PASS` | 全部 required 断言 + 有效证据 | 允许 |
| `MOCK_PASS` | mock/静态证据通过，不代表 live | 不计入 live gate |
| `FAIL` | 断言执行且结果为假 | 阻塞 |
| `ERROR` | 异常、缺断言、缺证据、脱敏失败 | 阻塞 |
| `BLOCKED` | 前置缺失，未执行断言 | P0 阻塞；非 P0 可告警 |
| `SKIPPED` | 明确 N/A，带原因 | 不计 PASS |

`runner.py` 退出码：任何 `FAIL/ERROR` 为 1；P0 `BLOCKED` 为 1；非 P0 `BLOCKED` 可配置为 0 但必须在报告顶层标黄。

### 5.4 防止假通过的关键规则

- **禁止只用本地过滤结果证明云端删除**：必须直接查 `Session.Bookmarks/Reviews` 或 fake 云端状态。
- **禁止只比较数量**：必须比较 `RemoteID/Text/Note/Range/Chapter`。
- **禁止复用旧截图**：证据文件 mtime 必须晚于 case 开始；截图必须由本次 case 生成。
- **禁止以 `case_dir` 充当证据**：目录存在不算证据，必须含具体文件且匹配断言。
- **禁止 mock 计 live**：报告必须标 `level=mock/live`；live 用例缺账号统一 `BLOCKED`。
- **禁止重试掩盖确定性失败**：断言失败不重试；只有网络超时、GUI 启动竞态可重试。

## 6. 产品侧代码与测试钩子安排

### 6.1 分层

| 层 | 位置 | 负责 | 是否需要 GUI/账号 |
|---|---|---|---|
| L0 | 产品 `go test ./...` | 纯函数、解析、tombstone、匹配、判定器 | 否 |
| L1 | 产品 `go run ./cmd/inkbridge-e2e` | service 全流程、fake WeRead、文件/状态断言 | 否 |
| L2 | DevOps `tests/e2e/gui_cases.py` + 平台适配器 | 窗口、点击、键盘、截图、可见状态 | GUI，不需真实账号 |
| L3 | L1 的 `--live` 模式 | 真实微信读书、专用书、云端快照/恢复 | 是，专用账号 |

### 6.2 L1 服务级 E2E 入口

建议在产品仓库新增（或由 DevOps 在 checkout 后构建）：

```text
go run ./cmd/inkbridge-e2e \
  --scenario notes-sync \
  --state-dir /tmp/inkbridge-e2e/state \
  --kindle-root /tmp/inkbridge-e2e/Kindle \
  --fake-weread http://127.0.0.1:PORT \
  --json /tmp/inkbridge-e2e/result.json
```

要求：

- `cmd/inkbridge-e2e` 只调用 `internal/service`，不创建 Fyne 窗口；
- 通过 `--fake-weread` 注入 base URL（或用接口注入 `Bookmarks/Reviews/Add/Edit/Delete`），不把测试数据发到真实域名；
- 支持 `--live` 才读取 `WEREAD_CONFIG_DIR`/`WEREAD_CREDENTIALS_B64`；
- 输出 `E2E_STEP <id> <PASS|FAIL|BLOCKED|SKIP> <detail>` 和机器可读 JSON；
- 每个场景自己创建/清理临时 state/Kindle 目录，不触碰真实 `~/.local/share`。

### 6.3 Fake WeRead 契约

Fake server 至少实现：

```text
GET  /web/book/bookmarklist
GET  /web/review/list
POST /book/addBookmark
POST /book/removeBookmark
POST /book/updateBookmark
POST /review/add
POST /review/useredit
POST /review/delete
POST /login
POST /web/login/session/init
```

并支持故障注入：`401`、`-2012`、`5xx`、超时、删除 review 成功但 bookmark 失败、分页截断。Fake 状态保存为 JSON，测试后可直接对比 `bookmarks/reviews`。

### 6.4 GUI 测试钩子

GUI 观察面放在非发布的 `-tags e2e` 构建中，正式二进制不包含测试状态出口：

- `//go:build e2e` 的 `RunE2E` 复用生产 `run` 启动路径，写只读 snapshot：`version`、`pid`、`phase`、`seq`、`shown`、`maximized`、`minimized`、`first_card_hovered`、`busy`、`jobs_busy`、`login_active`、`detail_open`、`detail_tab`、`selected_book_fingerprint`、`guide_active`、`dialog_open`、`window`、按名字的 widget `bounds/visibility`。消费者必须校验 snapshot `pid` 等于自己启动的进程，窗口以精确 `[e2e]` 标题后缀 + PID 绑定；`shown` 只证明 Fyne `OnStarted`（`Show()` 之后）已触发，不证明合成器已映射像素，视觉证据仍看截图与 widget/phase 状态。
- 禁止输出书名、作者、笔记正文、ledger、token/cookie、凭据、账号 VID、文件路径；这些字段即使测试构建也不允许。
- 稳定 widget 名称（`login_chip`、`kindle_chip`、`cloud_chip`、`first_card`、`last_card`、`detail_panel`、`detail_tab_*` 等）由测试构建导出；外部适配器读 bounds 后用真实 OS 输入点击，确认框必须点真实按钮。
- 禁止 action RPC；禁止 `INKBRIDGE_TEST_STATE_FILE` 进入正式二进制。截图只作视觉证据，状态以 snapshot 为准。

### 6.5 平台适配器

统一 Python 接口（`tests/e2e/adapters/base.py`）：

```python
class Adapter:
    def start(self, env): ...
    def click_test_id(self, test_id): ...
    def type_text(self, text): ...
    def key(self, key, repeat=1): ...
    def state(self) -> dict: ...
    def screenshot(self, path): ...
    def bounds(self) -> dict: ...
    def close(self): ...
```

| 平台 | 实现 | 点击 | 状态 | 截图 |
|---|---|---|---|---|
| Linux | `X11Adapter` | `xdotool`/AT-SPI，坐标回退需标记 | 测试状态文件 + `xprop`/EWMH | `import` |
| Windows | `WinAdapter` | UI Automation / pywinauto，坐标回退需标记 | 测试状态文件 + Win32 | PowerShell CopyFromScreen |
| macOS | `MacAdapter` | Accessibility API，坐标回退需标记 | 测试状态文件 + AX | `screencapture` |

所有适配器必须实现同一 `state()` 字段，只返回原始观测；缺失字段的用例直接 `BLOCKED`，不得用截图猜测，也不得由 agent 读图补判。

## 7. 跨平台脚本生成映射

建议新增/改造文件：

```text
tests/e2e/
  plan.v2.json            # assertions/evidence/platforms/fixtures/level/retry
  decision.py             # 断言树判定，唯一裁决入口
  runner.py               # 依赖、重试、证据收集、脱敏
  fixtures/
    notes_sync.py         # 专用书、云端快照/恢复、My Clippings 备份
    kindle.py             # FAT32/VHDX/DMG fixture
  adapters/
    base.py
    linux.py
    windows.py
    macos.py
  cases/
    notes_sync.py         # TC-021..TC-033
    ui_regression.py      # TC-040..TC-046
```

### 7.1 `plan.v2.json` 片段

```json
{
  "id": "TC-024",
  "name": "修改批注覆盖旧 review",
  "level": "service",
  "platforms": ["linux", "windows", "macos"],
  "automation": "LIVE_ACCOUNT",
  "fixtures": ["weread_test_book", "kindle_mount"],
  "depends": ["TC-015"],
  "retry": {"max": 0, "transient": false},
  "assertions": [
    {"id": "review-id-stable", "kind": "cloud", "required": true},
    {"id": "review-count-one", "kind": "cloud", "required": true},
    {"id": "content-updated", "kind": "cloud", "required": true}
  ],
  "expected_evidence": ["cloud_before", "cloud_after", "screenshot"]
}
```

### 7.2 脚本执行顺序

1. `python runner.py --all --level unit` → 三平台 L0。
2. `go test ./...` / `go vet ./...` → 产品编译门禁。
3. `go run ./cmd/inkbridge-e2e --scenario notes-sync --fake-weread ...` → L1，三平台。
4. `runner.py --all --level gui` → L2，Linux Xvfb/QEMU、Windows、macOS。
5. `runner.py --all --level live` → 仅受控环境，专用账号，串行。
6. 报告合并；`decision.py` 按断言和证据确定 PASS/BLOCKED/MOCK_PASS，全程不调用 agent/LLM。

## 8. Fixtures 与清理

### 8.1 专用测试书

- 书必须由专用测试账号持有，`book_id` 固定，测试前确认云端 0 条笔记/划线。
- 唯一标签：`E2E-<run_id>`，避免与真实笔记冲突。
- 每次开始：备份 `My Clippings.txt`，记录云端 `bookmarks/reviews` 快照。
- 每次结束：删除测试标签的 review/bookmark，恢复 clippings，清空 tombstone，确认云端回到 0。
- 不得使用生产账号；`WEREAD_CREDENTIALS_B64` 只注入隔离 `WEREAD_CONFIG_DIR`。

### 8.2 Kindle fixture

- FAT32 镜像卷标 `Kindle`；`documents/` 含 ASIN 别名、`.sdr`、`My Clippings.txt`。
- 每个 case 使用独立 overlay/clone；结束后删除，验证无残留文件。
- 只读/满盘/Unicode 文件名各准备独立 fixture。

### 8.3 清理断言

每个 case 结束必须验证：

- 临时 HOME/state/Kindle 目录已删除或标记保留；
- 云端测试标签 0 条；
- `My Clippings.txt` hash 恢复；
- 无残留 `.part`/临时文件；
- 报告不含凭据。

## 9. CI 与报告

- L0/L1 在 `ubuntu-latest`、`windows-latest`、`macos-latest` 直接跑，无需真实账号。
- L2 Linux 用 Xvfb+openbox；Windows 用交互 runner；macOS 用 Aqua runner；GUI 失败必须附截图和测试状态 JSON。
- L3 定时/手动，secret 只给受控 workflow；PR 不跑 live。
- 报告必须含：`level`、`platform`、`product_ref`、`release_tag`、`status`、逐断言表、证据路径、flake、脱敏结果。
- 顶层 `gate`：P0 `FAIL/ERROR/BLOCKED` 非零；live 未跑时明确 `BLOCKED`，不显示 PASS。

## 10. 实施顺序与退出标准

### Phase A（1–2 天，先消灭假通过）

1. 改写 `decision.py` + `test_decision.py`，加入 assertion/evidence/level/freshness/redaction。
2. 将 `TC-015..020` 从计数探针改为断言探针；没有 fixture 时保持 BLOCKED。
3. 新增 TC-031/032/034/038 的 L0 测试。
4. 报告中禁止 `case_dir` 单独作为证据。

### Phase B（3–5 天，服务级 E2E）

1. 产品增加 `cmd/inkbridge-e2e` 与 fake WeRead；先覆盖 notes-sync 全场景。
2. 新增 TC-021..030，先在 fake 云端跑通，再对 live 专用账号跑。
3. 加 TC-049/050 故障注入。

### Phase C（GUI 稳定化）

1. 实现非发布 `-tags e2e` GUI snapshot/bounds lane，并加 parity/tag-exclusion 门禁。
2. 实现三平台 Adapter；坐标回退必须写 `coordinate-fallback`。当前 e2e 模式已优先用 snapshot widget 点击登录/Kindle/云入口，其余坐标动作在 actual 中显式标注；未知 DPI 比例直接 BLOCKED。
3. 跑 TC-040..046，保留截图 + snapshot JSON；测试构建结果不得作为发布证据。

### Phase D（live 门禁）

1. 配置专用账号/测试书/`WEREAD_TEST_BOOK_ID`。
2. TC-015..030 live 串行跑，快照/恢复。
3. 只有 `level=live + PASS` 才进入发布门禁。

### 退出标准

- P0 用例（安装、启动、Kindle、下载、notes-sync 核心）全部 PASS 或明确 BLOCKED 并阻断发布。
- 所有 PASS 都有 assertion 级证据；没有“数量变化即 PASS”。
- 无 mock 证据冒充 live；无凭据进入报告。
- 三平台同一 case 使用同一断言 ID，平台差异只体现在 Adapter 和 fixture。
- 失败可定位到 case/断言/证据，不依赖人工读截图。

## 11. 残余风险

- `go test -race` 在 Pi 内核上 `ThreadSanitizer: unsupported VMA range`，需在支持的 runner 上跑；报告要标环境限制。
- macOS hosted runner 无加速 OpenGL；GUI 用例需软件渲染构建并明确标注，不能暗示 release 二进制已启动。
- Amazon Send to Kindle 无公开测试 API，继续保持 `N/A`，不得用 mock 冒充 `CLOUD-LIVE`。
- 真实微信读书接口为非官方；live 用例必须专用账号、可回滚数据、串行执行。
- 坐标回退在主题/DPI/语言变化下仍可能失效；只能作为过渡，不能作为发布门禁的唯一证据。
