# MY-RADAR-001B · 指南事件优先于 clinical 泛化覆盖（影子对比修复）

- 问题（2026-12-19 真实样本）：标题 `ADA backs broader use of CGMs in new guidelines` 的 kind=clinical，001B 先打上 guideline_update/paper_publication/other，随后 `clinical_record` 泛化覆盖把 generic primary 改为 other（001A 为 guideline_update）。
- 修复：在 `classify_event` 的 clinical 覆盖前，若命中 `guideline_update` 且不是 trial registry（kind=trial / NCT / ClinicalTrials.gov），将 guideline_update 提到首位；generic clinical 覆盖不再覆盖 guideline_update。
- 试验 registry 文章仍优先 trial started/status/results，不受影响。
- 验证：
  - `tests/test_my_radar.py` **29 passed**（新增 ADA 指南 + trial registry 优先回归）
  - 51 条真实样本影子对比：主类型差异 **18 → 17**；ADA 主类型 guideline_update
  - 不改变筛选口径/偏好 schema/UI；生产部署待 ROLE03。
