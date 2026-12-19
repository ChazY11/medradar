# Hugo RAS · 上市后 MAUDE 与召回状态（2026-12-19）

## 1. MAUDE
- 查询 device.brand_name:"Hugo RAS"；total **2,164**：Injury **50** / Malfunction **2,114** / Death **0**（Death 查询无匹配）。
- 抽样前 100 条：Malfunction 96 / Injury 4；型号 MRASC0002 34、MRASC0001 16、MRASI0004 13、MRASI0005 10、MRASA0003 9、MRASI0001 5、MRASC0003 5 等。
- 口径限制：品牌层级，混合系统组件与器械，不是单一配置/型号分母，不能计算故障率；MAUDE 报告数不等于真实故障率。

## 2. 召回
- openFDA recall 对 product_description:Hugo、product_description:Hugo RAS、recalling_firm:Covidien AND product_description:Hugo 查询均无匹配（NOT_FOUND）。
- 这是已执行查询范围的阴性结果，不证明不存在召回；下一步需按组件型号（如 MRASC0001/0002/0003、MRASI*）、Abbott/Covidien/Medtronic 各主体、FDA 510(k) 变更与国际数据库进一步核查。

## 3. 质量/研发启示
- Malfunction 报告占比高（2,114/2,164）符合大型机器人系统包含软硬件/器械多组件的报告特点；需按组件级失效模式分解；
- 后续须按系统组件逐项统计，避免把整机品牌报告数误当成机器人手术并发症率。