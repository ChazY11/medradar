# MY-RADAR-001B · 安全提醒定位：遍历行内所有候选直到 focus 成功

- 生产实测发现（#1753 的遗漏）：安全提醒「在日报中定位」点击后目标行已正确渲染/滚动/高亮，但生产环境目标行内**第一个** `a[href]` 候选（日期/来源链接）调用 `focus()` 后 `document.activeElement` 仍为 body（该 A 不可聚焦）；#1753 只尝试 `row.querySelector(...)` 第一个候选即放弃，导致生产焦点未转移到目标行（本地测试因第一个 A 可聚焦而未暴露）。
- 修复：
  - locate 分支改为 `var _sfs=row.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled])');` 逐一遍历：`focus()` 后检查 `document.activeElement===_sfs[_si]`，成功立即 break；
  - 目标行、滚动、高亮计时、ui.mode='all'/clearTemp/清空搜索等逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **85 passed**（更新 `test_safety_toggle_and_locate_focus` token；新增 `test_safety_locate_tries_all_candidates`）。
  - 本地 Chrome 安全焦点专项（已扩展）：在点击定位前把目标行首个 `a[href]` 设为 `display:none`（模拟生产不可聚焦候选）→ 点击定位后 activeElement 为行内 `BUTTON`（非 body）、目标行可见、mode=all、无溢出（3/3 通过）。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 说明：生产当前 `8f4cd637` 仅含 #1753 旧实现，本修复部署后需线上复验（目标行不隐藏候选直接能聚焦到可用控件）。
  - 生产部署待 ROLE03。
