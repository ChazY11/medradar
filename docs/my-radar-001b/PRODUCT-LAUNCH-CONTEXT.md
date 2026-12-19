# MY-RADAR-001B · 收紧 PRODUCT_RE：中文「发布/推出」需产品上下文

- 背景（Round 31 影子标签审计）：PRODUCT_RE 原为 `发布|推出|launch|introduc|unveil|new product|新产品`，裸「发布」导致非产品公告被加 `new_product_launch` 标签：
  - 春立醫療中期股息（2026-12-18 摘要「春立医疗发布经修订的中期股息公告」）
  - MHRA Field Safety Notices 汇总（摘要「MHRA发布一周现场安全通告汇总」）
  - 这些条目 primary 未变（financial_report / product_recall），但 `new_product_launch` 假标签会污染事件类型筛选与相关度。
- 修复：PRODUCT_RE 改为：
  - 保留英文 `launch|introduc|unveil|new product|新产品`；
  - 中文「发布」「推出」后 24 个字符内（不跨句/逗号）必须出现产品名词：产品/设备/器械/系统/平台/软件/型号/方案/功能/疗法/导管/支架/起搏器/传感器/监护仪/超声/内镜/呼吸机/影像/试剂/耗材/药物/疫苗/芯片/算法/新品。
  - 例：『迈瑞发布新型血氧传感器』命中（传感器）；『迈瑞发布新一代监护仪』命中（监护仪）；『公司发布年度业绩预告』『发布中期股息公告』『发布现场安全通告』不命中。
- 验证：
  - `tests/test_my_radar.py` **49 passed**：新增 `test_product_launch_requires_product_context_for_chinese_fabu_tuichu`（股息公告无 new_product_launch 标签；MHRA 通告无该标签；中英文真实新品仍 new_product_launch）。
  - 7 天影子对比重跑：primary 类型差异保持 **96/326**（收紧不改主类型）；326 条日期样本中带 `new_product_launch` 标签仅剩 1 条（2026-12-17 GE 召回摘要英文「when launched from third-party applications」的轻微误配，保留英文 launch 规则不强行收紧）。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
