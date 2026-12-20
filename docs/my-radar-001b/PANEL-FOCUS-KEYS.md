# MY-RADAR-001B · 设置面板焦点恢复 keys 补齐 + 发现栏关闭/恢复焦点

- 背景：`_capturePanelFocus` 的 dataset key 白名单遗漏了多类面板控件：`data-product-id`（dataset.productId）、`data-family-id`（familyId）、`data-event-filter`（eventFilter）、`data-disc-toggle/disc-restore/ignored-restore`（对应 dataset）；点击这些控件触发 renderPanel 后无法精确恢复焦点，落入 `{fallback:true}` → 聚焦面板首个控件（往往跳回顶部/错误控件）。
  另：发现栏按钮「关闭雷达发现」（data-mr-disc-close）与「恢复被减少的推荐」（data-mr-disc-restore）点击后 renderAll 重建/隐藏发现栏，原按钮消失且焦点未转移（落 body）。
- 改进：
  - `_capturePanelFocus` keys 列表追加：`productId`、`familyId`、`eventFilter`、`discToggle`、`discRestore`、`ignoredRestore`；恢复逻辑自动按 `data-product-id` / `data-family-id` / `data-event-filter` 等精确聚焦，控件消失时走既有同 section/secId 回退；
  - 发现栏关闭/恢复 handler 在 renderAll 后将焦点移到当前选中 `#mr-tabs` tab；
  - 不改任何筛选/渲染数据逻辑。
- 验证：
  - `tests/test_my_radar.py` **86 passed**（新增 `test_panel_focus_keys_cover_product_family_events_disc`）。
  - Chrome CDP 面板焦点专项 **4/4 通过**：
    - 设置面板产品复选框（farawave）：focus+click 取消勾选 → activeElement 仍为该 `input[data-product-id=farawave]`、checked=false、非 body、无溢出；
    - 产品族复选框（neuro_neurostim）：focus+click → activeElement 仍为该 `input[data-family-id=neuro_neurostim]`、checked=false、非 body；
    - 临时事件筛选（new_product_launch）：focus+click → activeElement 仍为该 `input[data-event-filter=new_product_launch]`、checked=false、非 body；
    - 发现栏关闭：focus `data-mr-disc-close` 点击 → mode=all、发现栏隐藏、activeElement=选中 tab、非 body。
  - 回归：每日 29/29、focus 3/3 通过。
  - 生产部署待 ROLE03。
