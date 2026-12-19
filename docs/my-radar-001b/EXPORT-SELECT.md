# MY-RADAR-001B · 导出设置自动聚焦并全选备份文本

- 背景：设置面板「导出设置」此前只把 JSON 写入 textarea 并提示用户自行复制；手机/桌面上还需手动点选文本域、全选，容易漏选或误复制。
- 改进：生成备份文本后自动 `ta.focus(); ta.select();`（try/catch 兜底），toast 更新为「已生成备份文本并选中，请复制保存；不要公开分享」；备份格式/内容不变，不访问剪贴板权限，不自动上传。
- 验证：
  - `tests/test_my_radar.py` **62 passed**（新增 `test_prefs_export_selects_textarea`）。
  - Chrome CDP 导出专项通过：点击导出后 textarea 聚焦（activeElement===textarea）、value 长度 575、选区 selectionStart=0 / selectionEnd=575、JSON 可解析且含 schema_version、toast 文案正确、无溢出。
  - 导出导入回归 **4/4**、每日主流程 **29/29** 通过。
  - 生产部署待 ROLE03。
