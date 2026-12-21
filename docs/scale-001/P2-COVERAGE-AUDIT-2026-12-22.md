# P2 覆盖审计报告（2026-12-22）

## 结果
- 200清单中 P2 目标总数：**170**（按target-products-200.json research_priority=P2统计）
- P2 研究文件：P2-BATCH-01..17 + P2-BENEVISION-N17 单卡
- 唯一 product_id 覆盖：**170/170**（补齐前 165/170；缺 SCALE-001-068/116/117/118/132）
- 重复/额外 product_id：无（A9 与 Aplio i800 在 P2 批次中仅作交叉引用，主研究卡为 P1-A9 / P1-APLIO）

## 补齐项（P2-BATCH-17）
- SCALE-001-068 Mindray A9：已有 P1-A9 卡（精确 UDI 06936415912284），P2 行交叉引用
- SCALE-001-116 Natus BiliStick：UDI 404，C 级缺口
- SCALE-001-117 Natus NeoBLUE：26条多配置UDI，代表 007283 (05713315011283)、006895 (05713315011351)、neoBLUE (00382830011594)、blanket Mattress Small 等，C 级
- SCALE-001-118 Dräger Photo-Therapy 4000：查询3297噪声无精确匹配，C 级缺口
- SCALE-001-132 Canon Aplio i800：已有 P1-APLIO 卡/盲测，P2 行交叉引用

## 质量说明
- P2 批次卡多数为 C 级身份层（UDI/多配置/配件排除/缺口），不代表完成官方规格或IFU。
- 所有多配置/配件陷阱已记录（电池、传感器、安装支架、再制造记录、MR 属性差异等）。
- A9 与 Aplio i800 的优先级在目标清单标为 P2 但已有 P1 主卡；以 P1 主卡为准，避免两卡数据漂移。