# MY-RADAR-001B · 不感兴趣事件真正隐藏 + 设置内恢复管理

## 修复的真实 bug
- 卡片「不感兴趣」把事件 id 写入 `prefs.ignored_event_ids`，按钮文案与 toast 也提示「我的情报中不再显示」；
- 但 `isIgnored(item)` 只检查 `priority_rules` 的 ignore，而 `matchesBase()` 的 my/discovery 模式只调用 `isIgnored(item)`，**从未检查 `ignored_event_ids`**；因此事件仅显示“已标记不感兴趣”，并未真正从「我的情报」「雷达发现」中隐藏。
- 修复：`isIgnored(item)` 开头增加 `if((prefs.ignored_event_ids||[]).indexOf(item.id)>=0)return true;`；显式单个事件忽略优先于优先级规则。全部情报模式仍展示全部，卡片按钮可取消。
## 恢复管理
- 设置面板「什么消息对你重要」区新增 `#mr-sec-ignored`：当 `panel.draft.ignored_event_ids` 非空时显示「已标记不感兴趣」「已隐藏 N 条；可随时恢复。」与按钮「恢复全部不感兴趣」（`data-ignored-restore`）。
- 点击按钮：draft.ignored_event_ids=[] 并重渲染（按钮块消失）；点击保存设置后写回 prefs，我的情报恢复显示。取消保存则不生效。
- 不改 schema；已有 toast 撤销（4.5s）继续保留，新增持久恢复入口。
## 验证
- Chrome CDP ignored 专项 **5/5 通过**：
  - 预置 ignored_event_ids=[首条] 并切「我的情报」→ rows=49（确认真正隐藏）；
  - 打开设置 → `#mr-sec-ignored` 显示「已隐藏 1 条」「恢复全部不感兴趣」；
  - 点击恢复 → 草稿块移除；
  - 保存设置 → prefs.ignored_event_ids=[]、我的情报 rows=50、mode=my、无溢出；
  - 刷新页面 → ignored=[]、rows=50（持久化）。
- 每日情报 Chrome 回归 **29/29 通过**。
- `tests/test_my_radar.py`：新增 `test_ignored_restore_controls`（含 ignored_event_ids 过滤 token 与恢复按钮 token）。
- 生产部署待 ROLE03。
