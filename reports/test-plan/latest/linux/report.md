# InkBridge Test Plan Report

- Platform: `Linux`
- Evidence class: `test-build` (never release evidence unless `release`)
- Provenance: release=11, test-build=9
- Run: `20261211T083644`
- Started: 2026-12-11T08:37:05Z
- Verdict: **PASS (with BLOCKED cases)**
- Counts: PASS=11 FAIL=0 ERROR=0 BLOCKED=9 SKIPPED=0

## Test Summary

The runner executes the dependency closure of the selected cases. BLOCKED means the environment or product hook required by that case was absent; it is never counted as PASS.

| Test ID | Test Name | Phase | Level | Priority | Result | Assertions | Duration ms |
|---|---|---:|---|---|---|---:|---:|
| TC-001 | 安装脚本执行验证 | 1 | service | P0 | PASS | 2/2 | 1255 |
| TC-002 | GUI 应用注册验证 | 1 | service | P0 | PASS | 2/2 | 58 |
| TC-003 | 未登录状态与二维码显示 | 2 | gui | P0 | PASS | 3/3 | 4814 |
| TC-004 | Cookie/Token 注入与登录成功 | 2 | live | P0 | BLOCKED | 0/0 | 59 |
| TC-005 | 微信登录重置 | 2 | live | P0 | BLOCKED | 0/0 | 59 |
| TC-006 | 模拟 Kindle USB 挂载与检测 | 3 | service | P0 | PASS | 2/2 | 58 |
| TC-007 | Kindle USB 分区详情 | 3 | gui | P0 | PASS | 3/3 | 1403 |
| TC-008 | Kindle 云端登录页面跳转 | 4 | gui | P1 | PASS | 3/3 | 2506 |
| TC-009 | 标题栏双击最大化与恢复 | 5 | gui | P1 | PASS | 3/3 | 2034 |
| TC-010 | 窗口控制按钮 | 5 | gui | P1 | PASS | 3/3 | 3882 |
| TC-011 | 书籍封面 Hover 阴影 | 6 | gui | P2 | PASS | 3/3 | 1723 |
| TC-012 | 书籍详情页面打开与交互 | 7 | gui | P1 | PASS | 3/3 | 1320 |
| TC-013 | 详情页面边界位置 | 7 | gui | P1 | PASS | 3/3 | 1508 |
| TC-014 | 书籍下载完整生命周期 | 8 | live | P0 | BLOCKED | 0/0 | 59 |
| TC-015 | 已有笔记与划线的初始同步 | 9 | live | P0 | BLOCKED | 0/0 | 59 |
| TC-016 | 新增笔记同步 | 9 | live | P0 | BLOCKED | 0/0 | 59 |
| TC-017 | 笔记修改同步 | 9 | live | P0 | BLOCKED | 0/0 | 58 |
| TC-018 | 笔记删除同步 | 9 | live | P0 | BLOCKED | 0/0 | 59 |
| TC-019 | 划线新增、修改与删除同步 | 9 | live | P0 | BLOCKED | 0/0 | 60 |
| TC-020 | 同步稳定性与异常恢复 | 9 | live | P0 | BLOCKED | 0/0 | 60 |

## Detailed Test Results

### TC-001 — 安装脚本执行验证

| Field | Value |
|---|---|
| Test ID | TC-001 |
| Test Name | 安装脚本执行验证 |
| Execution Time | 2026-12-11T08:36:45Z |
| Result | PASS |
| Provenance | release |
| Source Binary |  |
| Expected Result | 安装器退出 0；必需文件存在且可执行；无未处理异常 |
| Actual Result | installed /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/home/.local/share/InkBridge/inkbridge |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/install.log<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-001.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-001.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present |

### TC-002 — GUI 应用注册验证

| Field | Value |
|---|---|
| Test ID | TC-002 |
| Test Name | GUI 应用注册验证 |
| Execution Time | 2026-12-11T08:36:45Z |
| Result | PASS |
| Provenance | release |
| Source Binary |  |
| Expected Result | 平台支持时注册项存在且 Exec 指向安装后的可执行文件；portable 安装器无注册项时明确 BLOCKED/N/A |
| Actual Result | desktop entry: /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/home/.local/share/applications/inkbridge.desktop |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/home/.local/share/applications/inkbridge.desktop<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-002.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present |

### TC-003 — 未登录状态与二维码显示

| Field | Value |
|---|---|
| Test ID | TC-003 |
| Test Name | 未登录状态与二维码显示 |
| Execution Time | 2026-12-11T08:36:50Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 登录界面可见；二维码有效可解码；不得显示已登录 |
| Actual Result | QR decoded after login click (widget:login_chip) |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-003-qr.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/home/.config/weread/credentials.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-003.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-004 — Cookie/Token 注入与登录成功

| Field | Value |
|---|---|
| Test ID | TC-004 |
| Test Name | Cookie/Token 注入与登录成功 |
| Execution Time | 2026-12-11T08:36:50Z |
| Result | BLOCKED |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 凭据写入指定位置；登录状态切换；UI 与 Token 数量正确；可调用接口时交叉验证 |
| Actual Result | case not executed |
| Failure Reason | WEREAD_CREDENTIALS_B64 is not configured |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-004.png |
| Suggested Fix | Configure a dedicated WeRead test account secret. |
| Assertions | none |

### TC-005 — 微信登录重置

| Field | Value |
|---|---|
| Test ID | TC-005 |
| Test Name | 微信登录重置 |
| Execution Time | 2026-12-11T08:36:50Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 重置清除登录态；二维码重现；再次注入可登录 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-004 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-005.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-006 — 模拟 Kindle USB 挂载与检测

| Field | Value |
|---|---|
| Test ID | TC-006 |
| Test Name | 模拟 Kindle USB 挂载与检测 |
| Execution Time | 2026-12-11T08:36:50Z |
| Result | PASS |
| Provenance | release |
| Source Binary |  |
| Expected Result | Kindle 卷存在且挂载；路径可访问；应用识别并更新 GUI 状态 |
| Actual Result | Kindle mounted at /home/runner/work/_temp/kindle-mnt with fixture |
| Failure Reason |  |
| Evidence | /home/runner/work/_temp/kindle-mnt/documents/My Clippings.txt<br>/home/runner/work/_temp/kindle-mnt/documents/测试书_B012345678.azw3<br>/home/runner/work/_temp/kindle-mnt/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-006.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present |

### TC-007 — Kindle USB 分区详情

| Field | Value |
|---|---|
| Test ID | TC-007 |
| Test Name | Kindle USB 分区详情 |
| Execution Time | 2026-12-11T08:36:52Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 详情打开；路径/容量/可用空间与系统一致；无异常 |
| Actual Result | Kindle panel opened for /home/runner/work/_temp/kindle-mnt |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/e2e-snapshot-9cc452f75825.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-007-e2e-detail.png<br>/home/runner/work/_temp/kindle-mnt<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-007.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-008 — Kindle 云端登录页面跳转

| Field | Value |
|---|---|
| Test ID | TC-008 |
| Test Name | Kindle 云端登录页面跳转 |
| Execution Time | 2026-12-11T08:36:54Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 入口响应；触发浏览器/内嵌窗口；URL 域名/路径匹配；页面加载无错误 |
| Actual Result | cloud entry opened a URL via the shim (widget:cloud_chip; coordinate-fallback:cloud-login) |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/browser-args.log<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-008-cloud-entry.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-008.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-009 — 标题栏双击最大化与恢复

| Field | Value |
|---|---|
| Test ID | TC-009 |
| Test Name | 标题栏双击最大化与恢复 |
| Execution Time | 2026-12-11T08:36:56Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 第一次双击最大化；第二次恢复；尺寸误差在允许范围 |
| Actual Result | maximize/restore toggled snapshot.maximized via window_maximize |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/e2e-snapshot-f3b8357482f6.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-009-window.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-009.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-010 — 窗口控制按钮

| Field | Value |
|---|---|
| Test ID | TC-010 |
| Test Name | 窗口控制按钮 |
| Execution Time | 2026-12-11T08:37:00Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 最小化/最大化/恢复/关闭均正确；关闭后可重启 |
| Actual Result | minimize/maximize/restore/close controls reacted via snapshot widgets |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/e2e-snapshot-a5273ffb8810.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-010-buttons.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-010.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-011 — 书籍封面 Hover 阴影

| Field | Value |
|---|---|
| Test ID | TC-011 |
| Test Name | 书籍封面 Hover 阴影 |
| Execution Time | 2026-12-11T08:37:02Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | Hover 阴影出现/消失；任意时刻最多一个 Hover |
| Actual Result | hover changed: first_card hovered=true then false via snapshot |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/e2e-snapshot-2dfc99c65245.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-011-hover.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-011.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-012 — 书籍详情页面打开与交互

| Field | Value |
|---|---|
| Test ID | TC-012 |
| Test Name | 书籍详情页面打开与交互 |
| Execution Time | 2026-12-11T08:37:03Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 详情打开；书籍 ID 一致；Tab 正常；异常不崩溃 |
| Actual Result | detail opened; tab=overview fingerprint=027de4294ac83002 |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/e2e-snapshot-21f9b9322fba.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-012-e2e-detail.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-012.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-013 — 详情页面边界位置

| Field | Value |
|---|---|
| Test ID | TC-013 |
| Test Name | 详情页面边界位置 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | PASS |
| Provenance | test-build |
| Source Binary | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/e2e-bin/inkbridge-e2e-gui |
| Expected Result | 详情在窗口可见范围；右侧不足时向左展开；按钮可访问 |
| Actual Result | edge detail opened; sheet bounds={&#x27;found&#x27;: True, &#x27;visible&#x27;: True, &#x27;x&#x27;: 672, &#x27;y&#x27;: 44, &#x27;width&#x27;: 500, &#x27;height&#x27;: 708} |
| Failure Reason |  |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/e2e-snapshot-9be134525163.json<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-013-e2e-detail.png<br>/home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-013.png |
| Suggested Fix |  |
| Assertions | PASS actual-output: output elements ok<br>PASS evidence-file: evidence file present<br>PASS screenshot: screenshot elements ok |

### TC-014 — 书籍下载完整生命周期

| Field | Value |
|---|---|
| Test ID | TC-014 |
| Test Name | 书籍下载完整生命周期 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 下载/取消/重下/完成/删除状态正确；无残留；不误删云端 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-004 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-014.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-015 — 已有笔记与划线的初始同步

| Field | Value |
|---|---|
| Test ID | TC-015 |
| Test Name | 已有笔记与划线的初始同步 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 笔记/划线数量、内容、章节、位置一致；无重复 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-004 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-015.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-016 — 新增笔记同步

| Field | Value |
|---|---|
| Test ID | TC-016 |
| Test Name | 新增笔记同步 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 新增同步成功；重复同步幂等；不产生重复记录 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-015 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-016.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-017 — 笔记修改同步

| Field | Value |
|---|---|
| Test ID | TC-017 |
| Test Name | 笔记修改同步 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 同一 note 标识更新；不新增重复；关联关系保持 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-015 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-017.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-018 — 笔记删除同步

| Field | Value |
|---|---|
| Test ID | TC-018 |
| Test Name | 笔记删除同步 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 删除状态传播；tombstone 生效；后续同步不复活 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-015 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-018.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-019 — 划线新增、修改与删除同步

| Field | Value |
|---|---|
| Test ID | TC-019 |
| Test Name | 划线新增、修改与删除同步 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 内容/章节/位置正确；修改同步；删除传播；无重复 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-015 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-019.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

### TC-020 — 同步稳定性与异常恢复

| Field | Value |
|---|---|
| Test ID | TC-020 |
| Test Name | 同步稳定性与异常恢复 |
| Execution Time | 2026-12-11T08:37:05Z |
| Result | BLOCKED |
| Provenance | release |
| Source Binary |  |
| Expected Result | 连续/断网/强杀/重启/大量数据/无变化均保持完整、幂等、可恢复 |
| Actual Result | case not executed |
| Failure Reason | dependency TC-015 did not PASS |
| Evidence | /home/runner/work/InkBridge-DevOps/InkBridge-DevOps/plan/20261211T083644/TC-020.png |
| Suggested Fix | Fix the dependency first, then rerun this case. |
| Assertions | none |

## Failure Analysis

No FAIL/ERROR cases.

## Environment Issues

- **TC-004**: WEREAD_CREDENTIALS_B64 is not configured

## Application Defects

No application defect was proven by a FAIL case.

## Retest Recommendations

- Fix or provide prerequisites for the listed cases, then rerun the same IDs with `python3 tests/e2e/runner.py --case <ID>`.
- Keep account-dependent cases BLOCKED until a dedicated WeRead account and reversible cloud fixtures exist.
