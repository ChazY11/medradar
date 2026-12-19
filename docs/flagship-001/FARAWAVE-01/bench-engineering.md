# FARAWAVE 31 mm · Bench/工程验证与动物研究（SSED P230030B 提取，2026-12-19）

> 来源：FDA SSED `P230030B.pdf`（PDF 已下载，文本 112,342 chars）。**注意**：该 PDF 页脚反复显示“PMA P240030”，与 openFDA 的 P230030 不一致；本档保留该源文冲突，引用时标注。

## 1. 非临床测试范围
SSED 说明 FARAPULSE PFA System 的验证与确认包括：器械、系统与软件验证/确认；器械电气安全；患者接触材料生物相容性；灭菌；包装；动物研究。测试结果确认器械满足产品规格。

## 2. FARAWAVE 导管测试（Table 1，全部 PASS）
| 测试 | 验收要求 | 结果 |
|---|---|---|
| 目视检查 | 通过目视标准 | PASS |
| 尺寸分析 | 满足尺寸规格 | PASS |
| 使用条件测试 | 可通过 **13.1 Fr** sheath；满足部署标准；模拟使用后无扭结或 torsional damage；满足要求 | PASS |
| 电气测试 | 电极与连接器连续；满足电气要求 | PASS |
| 屈曲测试 | 施加压缩载荷时导管在规格内屈曲 | PASS |
| 压降测试 | 管腔闭塞加压后压降≤规格 | PASS |
| 拉伸测试 | 满足 ISO 10555-1:2013 拉伸强度 | PASS |
| 腐蚀测试 | 指定区域无腐蚀迹象（ISO 10555-1:2013） | PASS |

注：验收标准写的是“fits in a 13.1 Fr sheath”，而商业宣传/规格中常以12F表述；两者关系需进一步核对（可能是不同内径/配置口径），不可直接改写为“12F测试”。

## 3. FARASTAR 连接电缆（Table 2，全部 PASS）
- 目视检查：能连接 FARAWAVE 导管与 FARASTAR Generator（one-way key fit）。
- 尺寸分析：满足规格。
- 电气测试：连接器针脚连续；通过 hipot 测试。
- 使用条件测试：能够连接导管。

## 4. FARASTAR Generator 与附件（Table 3）
- Electrical safety：IEC 60601-1:2005、AMD1:2012、AMD2:2020（Edition 3.2）— Passed。
- EMC：IEC 60601-1-2:2014+A1:2020（Edition 4.1）— Passed。
- System Verification：满足产品要求的设计输入 — Passed。
- System Validation：满足用户要求的设计输入 — Passed。

## 5. 生物相容性（ISO 10993-1；血液接触<24h，全部 PASS）
- 细胞毒性（ISO Elution Method）
- ISO 豚鼠最大化致敏（ISO 10993-10）
- ISO 皮内反应（ISO 10993-10）
- ISO 小鼠急性全身毒性（ISO 10993-11）
- USP 兔热原（材料介导，ISO 10993-11）
- ASTM 溶血（ISO 10993-4）
- 补体激活 SC5b-9（ISO 10993-4）
- PTT（对照品，ISO）
- 肝素化血血小板与白细胞计数（对照品，ISO）
- 羊抗凝血栓形成评价（ISO 10993-4）
- 羊血栓形成评价（ISO 10993-4）

## 6. 动物研究（Table 6）
- **12 项研究、49 头猪**；所有方案验收标准均满足，所有入组动物存活至计划终末。
- 代表性研究：
  1. GLP 30天慢性猪模型：31 mm 与 35 mm FARAWAVE 在 nominal 与 upper bound 条件下评估系统性能、30天安全与有效性；全部达标。
  2. 非GLP 30天猪验证：最大输出、临床相关流程；全部达标。
  3. 慢性猪 IVC 消融伴直接食管接触：21天生存，验证不损伤食管；全部达标。
  4. 急性猪模型下游组织评估：电生理、肉眼、亚肉眼、组织病理；全部达标。
  5. 消融前脉冲验证（Pre-Ablation Pulse）：敏感性/特异性；全部达标。
  6. 最终商业整合系统全部用户需求的临床前验证；全部达标。
  7. 更新 FARASTAR PFA Generator、7天/30天猪安全有效性、猪心室波形探索、带 FARASTAR Recording System Module 的验证等；结果均达标（波形探索为 objectives completed）。

## 7. 包装/生物负载/灭菌
- 包装验证：模拟运输与灭菌后包装完整性、无菌屏障；通过。
- 生物负载：<10,000 CFU/device（Boston Scientific 内部程序）；受控环境车间生产。
- 灭菌：FARAWAVE 导管、FARASTAR 连接电缆、FARADRIVE Sheath 使用环氧乙烷（EO）；ISO 11135:2014 验证；SAL ≥10^-6，EO残留合格。

## 8. 边界与解释
- SSED 为 FDA 审评摘要（可能对提交资料总结），不是原始测试报告/完整 statistical analysis；具体测试条件、样本量、数值未在 SSED 中全部给出；
- “所有测试 PASS”不能推导为临床零风险；
- PDF 页脚 PMA 编号异常（P240030 vs P230030）需在后续核对 FDA 原始下载链接与 approval letter；
- 13.1 Fr 测试验收与 12F 商业标称的差异需确认，不应直接混用。