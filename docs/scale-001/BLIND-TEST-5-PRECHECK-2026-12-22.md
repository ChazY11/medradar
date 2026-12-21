# 五款陌生产品盲测预检（2026-12-22）

## 状态声明
- 已完成：5款产品的openFDA UDI身份预检与跨品牌风险验证。
- 尚未完成：Newhost工程流水线自动抽取/翻译/单位换算/专利论文关联/页级证据审核；Newhost repo为旧提交a7e453e1，未见scale-001流水线产物。不得把本预检当作完整盲测。

## 预检结果
| 产品 | 精确UDI/型号 | 跨品牌/变体风险 | 状态 |
|---|---|---|---|
| Mindray BeneVision N17 | UDI-DI 06944904095578；BeneVision N17 Patient Monitor | N17 ICU变体 DI 06936415975913需区分 | 身份精确匹配，参数待抽取 |
| Hamilton C6 | HAMILTON-C6，Hamilton Medical AG，model 160021，UDI 07630002808590 | 仅brand查询145条，多为缝合针/其他品牌C6，必须company+model过滤 | 身份精确匹配，参数待抽取 |
| Philips Avalon FM30 | Avalon Fetal Monitor FM30，Philips Medizin Systeme Böblingen，model 862199，UDI 00884838000414 | 不套用Avalon其他型号 | 身份精确匹配，参数待抽取 |
| Mindray A9 | 无精确匹配 | brand_name:A9 5条但Mindray+model A9过滤0条；不能用A8/A7补值 | 待查510(k)/官方页 |
| Canon Aplio i800 | openFDA UDI brand_name:Aplio 404无结果 | 不证明不存在；待查company/model/510(k)/官方页 | 待查510(k)/官方页 |

## 质量规则
- 强制brand+manufacturer+version_or_model_number精确匹配；跨品牌候选隔离并记录排除理由。
- 型号/配置变体（如N17 vs N17 ICU）拆分，禁止合并同系列其他型号参数。
- 自动检索0结果区分404/无匹配/解析失败，回退官方页/510(k)/IFU；PDF提取0参数必须记录失败原因。
