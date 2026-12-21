# iLet Dosing Decision Software — 医疗器械技术档案

> 质量状态：partial · Founder 2026-12-22 批量批准；自动质检 draft_partial；证据等级 C；非独立临床复核

## 摘要
iLet Dosing Decision Software 是 Beta Bionics 的互操作自动血糖控制器（iAGC，21 CFR 862.1356，Class II，产品代码 QJI），本次为针对已上市 predicate（K232224）的器械修改型 Traditional 510(k)（K262763）。修改内容包括兼容新的用户界面，并新增单个餐次重置功能，可将某一餐次（早餐、午餐或晚餐）的学习结果重置为基于体重的默认值。软件与兼容的 iCGM 和 ACE 泵配合使用，自主决定并指令基础胰岛素、校正剂量和餐时剂量的增减、维持或暂停。

## 预期用途
与兼容的集成持续葡萄糖监测仪（iCGM）和 alternate controller enabled（ACE）泵配合使用；当 iCGM 输入暂时不可用时，可使用自我血糖监测（SMBG）仪手动输入血糖值以在有限时间内继续胰岛素给药。软件自主决定并指令所有基础胰岛素剂量的增加、减少、维持或暂停，基于 iCGM 输入自主决定并指令校正剂量，并基于餐食宣告自主决定并指令餐时剂量。用于 6 岁及以上 1 型糖尿病患者的血糖管理，单患者使用，需处方。

## 技术说明
软件包含自适应控制算法，可自主并持续适应个体不断变化的胰岛素需求，实现终身自适应学习；仅需以用户体重（body mass）进行初始化，不要求用户进行碳水化合物计数或使用碳水-胰岛素比值，但需要用户宣告餐食。

## 关键参数
- 适用年龄下限：6 years of age（适应证中规定的适用人群年龄下限）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K262763 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k262763.pdf)（C）
- [openFDA 510(k) K262763 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K262763%22&limit=1)（C）
- [openFDA UDI 查询 iLet Dosing Decision Software](https://api.fda.gov/device/udi.json?search=iLet+Dosing+Decision+Software)（C）
- [openFDA 召回查询层（K262763）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K262763%22&limit=5)（C）
- [openFDA MAUDE查询层（K262763）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K262763%22&limit=3)（C）

## 未知与边界
- 未提供软件版本号、算法细节或具体剂量计算参数。
- 未提供兼容 iCGM 与 ACE 泵的具体型号清单。
- 未提供任何数值化的性能测试指标（如精度、误差范围、测试样本量）。
- 未提供人因验证的具体受试者数量或任务结果数据。
- 未提供单个餐次重置功能的具体操作流程或验证数据。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
