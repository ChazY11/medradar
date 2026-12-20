# MY-RADAR-001B · 剩余区域 landmark（我的雷达/设置引导/平台安全提醒/雷达发现提示）

- 背景：搜索、快捷筛选、临时筛选、摘要已是 landmark（#1779/#1786），但根容器、首次设置横幅、安全提醒、雷达发现提示仍是普通 div，读屏器无法按 region 快速跳转。
- 改进：
  - `#my-radar-root` 初始化：若没有 role/aria-label 则设置 `role="region"`、`aria-label="我的雷达"`（不覆盖页面已有属性）；
  - `#mr-banner` → `<div ... role="region" aria-label="我的雷达设置引导">`；
  - `#mr-safety` → `<div ... role="region" aria-label="平台安全提醒" hidden>`；
  - `#mr-discovery-bar` → `<div ... role="region" aria-label="雷达发现提示" hidden>`；
  - 不改任何行为/文案/焦点逻辑。
- 验证：
  - `tests/test_my_radar.py` **98 passed**（新增 `test_region_landmarks_for_banner_safety_discovery`）。
  - Chrome CDP 区域语义专项 **2/2 通过**：
    - 读取属性：root region/我的雷达；banner region/我的雷达设置引导；safety region/平台安全提醒；discovery bar region/雷达发现提示；无水平溢出；
    - 页面 6 个 `[role=region]` 标签为 我的雷达、我的雷达设置引导、平台安全提醒、当前临时筛选、已保存关注摘要、雷达发现提示，互不重复。
  - 回归：每日 29/29 通过。
  - 生产部署待 ROLE03。
