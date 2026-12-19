# MY-RADAR-001B · 最近企业 / sector / 岗位模板 toggle 按钮 aria-pressed

- 背景：设置面板中以下按钮具备 toggle/单选状态（`mr-on` 仅视觉），但未向读屏暴露 pressed 状态：
  1. 最近企业 chips（`data-recent-co`，点击切换该企业是否选中）；
  2. 行业 sector 筛选按钮（`data-sector`，单选，默认全部）；
  3. 岗位模板按钮（`data-template`，设置事件区与首次引导第 2 步，单选）。
- 改进：
  - 最近企业 chips：按 `sel.indexOf(id)>=0` 输出 `aria-pressed=true/false`；
  - sector 按钮：按 `panel.sector===s` 输出 `aria-pressed`；
  - 设置事件模板/引导模板：按 `tpl===t.id` / `panel.draft.role_template===t.id` 输出 `aria-pressed`。
  - 原有视觉类/行为不变（原生 checkbox 本身已有 checked 语义）。
- 验证：
  - `tests/test_my_radar.py` **80 passed**（新增 `test_toggle_chips_have_aria_pressed`）。
  - Chrome CDP toggle 按钮 ARIA 专项 **8/8 通过**：
    - 最近企业 philips 初始 aria-pressed=true → 点击变为 false → 再点击恢复 true；
    - sector 初始「全部」true、其余 false；点击「患者监护」后该按钮 true、全部 false、仅 1 个 true；
    - 岗位模板初始 platform_default true 唯一、rd_engineer false；点击 rd_engineer 后它 true、platform_default false；
    - 引导第 2 步 20 个模板按钮均设置 true/false，仅 platform_default=true。
  - 回归：每日 29/29、无障碍 4/4 通过。
  - 生产部署待 ROLE03。
