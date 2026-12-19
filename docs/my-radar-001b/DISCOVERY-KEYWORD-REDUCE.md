# MY-RADAR-001B · 关键词-only 发现「减少此类推荐」不再假报成功

- 背景：discovery reduce 在无已选 domain/tech/001A 命中条目时会回退 `targets=(it.domain_ids||[]).slice(0,1)` 并写入 `discovery_muted_domains`；但关键词发现基集不读取 muted domains，导致关键词-only 用户点击「减少」时 toast 说已减少、条目不变、还无谓积累 muted IDs。
- 修复：
  - `reduce`：若没有匹配到已选 domains / 子技术 / 001A 技术（targets 为空），直接 toast「该条来自关键词匹配，请在设置中调整关键词」并 return，**不再**回退 mute 任意 domain；
  - 发现原因文本（`reason` 的 discovery 分支）过滤 muted domains 与 muted 子技术（001A 在 #1703 已过滤），避免 muted 种子继续作为「与你关注的技术方向匹配」原因展示；
  - 001A 发现 reduce（#1703）及撤销/设置恢复机制保持不变。
- 验证：
  - `tests/test_my_radar.py` **68 passed**（新增 `test_discovery_reduce_keyword_no_false_mute`；同步更新 #1703 单元 token）。
  - Chrome CDP 关键词-only 发现减少专项 **2/2 通过**：
    - 预置仅 `selected_keywords=['medical']`（本页 14 条关键词发现），发现对应用例 14 条、均有减少按钮；
    - 点击第一条减少后：`discovery_muted_domains=[]`（未误写）、toast「该条来自关键词匹配，请在设置中调整关键词」、mode 仍 discovery、发现 tab 可见、条目仍 14 条；
  - 回归：001A 发现 reduce/撤销 5/5、发现 001A 2/2、发现 7/7、每日主流程 29/29 通过。
  - 生产部署待 ROLE03。
