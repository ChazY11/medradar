# FLAGSHIP-002 · 第 11 款盲测报告（P230040 · Cordella CorPASS）

- 输入: `P230040`（仅公开监管编号，未人工预填结论）
- 工具: `tools/flagship_blind_probe.py`；只读 reference_slim.db；不依赖任何旗舰 JSON。
- 运行时间: **5324.45 ms**（单次，含 5.2M UDI 表产品码扫描）
- 自动身份解析: true（method=pma_number_exact+udi_product_code_broad）；申请人=Endotronix, Inc.，产品码=MOM；PMA 记录 37 行；UDI 候选 39 条（宽口径，非型号精确）
- UDI 候选质量: 宽口径 39 条；申请人/名称 token 相关 5 条；疑似跨品牌 34 条（87%；仅筛查规则，非身份确认）
- UDI 品牌分布: {"CardioMEMS™":33,"Merlin.net":1,"myCordella Handheld Patient Reader Alloy":1,"Cordella Data Analysis Platform":1,"Cordella Calibration Equipment":1,"myCordella Handheld Patient Reader":1,"Cordella Sensor Delivery Kit":1}
- 自动文件发现: **1 份**，72 页 / 190684 字符，章节=["device_description","sterilization","biocompatibility"]
- 自动参数提取: **0 条**（heuristic_auto_unreviewed）
- 自动关联: MAUDE **0**（产品码宽口径，不归属具体型号）；试验文本匹配 **0**（宽口径）
- 误匹配/局限: PMA exact query identifies the regulatory submission/system, not a single model/UDI; model/UDI candidates need review.；UDI device matches are broad (product code/brand), not an exact model selection; candidates must be reviewed.；broad UDI candidate quality: 34/39 rows are not matched by applicant/name tokens (token screening only, not identity confirmation)
- 人工干预需求: review broad product-code UDI candidates and select target model/UDI before making device-level claims；cross-brand false-positive risk in broad UDI candidates requires manual filtering；no parameter candidates extracted from stored section text; manual SSED reading/full-text extraction required

## 结论

通用探针在无旗舰 JSON、无人工结论下可自动解析 PMA、发现 72 页 SSED 并记录来源覆盖；但产品码 MOM 的 UDI 宽口径混入大量跨品牌候选（疑似误配 34/39，含 CardioMEMS 等），参数正则提取为 0，MAUDE/试验文本匹配为 0——如实证明通用性有限，发布前必须人工核验与精确型号筛选。

