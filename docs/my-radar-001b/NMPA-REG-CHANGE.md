# MY-RADAR-001B · NMPA 注册变更/延续分类对齐（001A）

- 问题：001B `APPROVAL_RE` 把所有含“注册证”的标题都加入 `regulatory_clearance_other` 且优先级高于 `regulatory_change_other`，导致“注册证变更/延续注册/注销注册”被误标为新的注册批准（001A #1563 已修复，001B 尚未）。
- 修复：新增 `REG_CHANGE_RE`（变更注册/延续注册/注册证变更/注册变更/延续注册证/注销注册/撤销注册，并扩展到常见词序“注册证注销/注册证撤销/注销…注册证/撤销…注册证”）。命中时加入 `regulatory_change_other`，并抑制 `regulatory_clearance_other`；普通“取得医疗器械注册证/获得注册证”仍分类为 `regulatory_clearance_other`。
- 影响：仅事件分类标签与主类型，不改前端筛选口径、偏好 schema 或计数逻辑。
- 说明：PR #1587 仅包含相同测试/文档、缺少 `my_radar.py` 实现，本 PR 补齐完整实现（可由作者关闭 #1587 或在 rebase 后合并）。
- 验证：`tests/test_my_radar.py` **25 passed**（含取得注册证→clearance、注册证变更/延续/变更备案/注销→change_other 且不含 clearance 标签的 6 条回归）。
- 生产部署待 ROLE03。
