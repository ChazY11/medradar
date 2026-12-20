# MY-RADAR-001B · 搜索与筛选区域语义增强（landmarks / aria 关联）

- 背景：`mr-searchbar`、`#mr-quick`、`#mr-active` 只是普通 div；搜索框与排序未与结果列表/统计建立 aria 关联，读屏器难以快速定位筛选区域与结果关系。
- 改进：
  - `<div class="mr-searchbar" role="search" aria-label="搜索与排序">`（search landmark）；
  - `#mr-q` 增加 `aria-controls="daily-list"`、`aria-describedby="mr-stats"`（关联结果列表与结果统计）；
  - `#mr-sort` 增加 `aria-controls="daily-list"`；
  - `#mr-quick` 增加 `role="group"`（既有 aria-label=快捷筛选 生效）；
  - `#mr-active` 增加 `role="region" aria-label="当前临时筛选"`；
  - 不改任何筛选、排序、快捷键逻辑。
- 验证：
  - `tests/test_my_radar.py` **93 passed**（新增 `test_search_and_quick_landmark_semantics`）。
  - Chrome CDP 语义专项 **2/2 通过**：
    - 读取 DOM 属性：searchRole=search、searchLabel=搜索与排序、q aria-controls=daily-list、q aria-describedby=mr-stats、sort aria-controls=daily-list、quick role=group/aria-label=快捷筛选、active role=region/aria-label=当前临时筛选、`#mr-stats` 与 `#daily-list` 存在；
    - 焦点在 `#mr-open` 时按 `/` 仍聚焦 `#mr-q`（快捷键未受影响）。
  - 回归：每日 29/29 通过。
  - 生产部署待 ROLE03。
