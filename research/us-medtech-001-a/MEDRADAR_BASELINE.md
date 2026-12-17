# MedRadar 只读基线（2026-12-17）

- 生产首页 HTTP 200，页面版本 `4a6cf2d`。
- `/research` 显示 851 份按对象去重档案：535 份设备研究、316 份事件研究。设备研究各节有证据比例：技术参数 40%、前代与后来者 13%、失效与召回 52%、专利 5%、论文 1%。
- `/device?query=Nellcor` 实测命中 Nellcor 胶带而非血氧传感器，品牌结果必须回到产品码与通用名消歧。
- 现有 `medradar/radar/research.py` 采用 present / absent / unknown，明确不推断 BOM、工艺和算法。
- 接入复用 `fda_document_section`、`spec_counts`、`k510_lineage`、`maude_failure_index`、`paper_device_link`、`bulk_patent_assignee` 与 `intel_event`，不另建平行事件库。
- 本沙箱未获得生产数据库或三台服务器管理凭据，只读生产 HTTP 与公开仓库，不宣称完成服务器端数据库复验。

## 数据缺口与自动化机会

1. 品牌检索增加临床产品族消歧候选。
2. 论文优先做品牌精确标题匹配与人工审核，不能用正文泛匹配凑数。
3. USPTO 申请人/发明人/权利要求索引保留产品映射未知。
4. predicate、软件版本与配件生态分成不同血缘边。
5. 深度报告以 `index.json` 和来源 JSON 映射 subject、claim、evidence、limitations，不复制事件库。
