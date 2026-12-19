# MY-RADAR-001B · 无障碍修复：备份 textarea 可访问名称

- 轮次审计（Round 38 本地最新 main 页 DOM 无障碍审计）：
  - 主页面：313 个可见按钮均有可访问名称；2 个字段均有 label/aria-label；无重复 ID；无横向溢出。
  - 设置面板：354 个按钮均有可访问名称，267 个可见 input/select/textarea 中 **1 个缺失可访问名称**：`textarea#mr-prefs-json`（偏好备份文本，只有 placeholder）。
- 修复：在 `my_radar_assets.py` 的 SCRIPT 中为备份 textarea 增加 `aria-label="偏好备份文本（导出/导入）"`；placeholder/rows/autocomplete/spellcheck/maxlength 等不变。
- 验证：
  - 修复后同一审计脚本 **3/3 通过**：主页面与设置面板 dups=[]、noname=[]、bad=[]，均无横向溢出；tabs role=tab + aria-selected 正常。
  - `tests/test_my_radar.py` **53 passed**（新增 `test_prefs_backup_textarea_accessible_name`）。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
