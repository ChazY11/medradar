# ROUND 15 · Evita V800 原始证据复核（第一梯队）

> 日期：2026-12-19。来源：openFDA 原始 API 实时查询（event、recall、udi、510k），与已归档研究包/原档案/中英文出版稿逐项比对。

## 1. MAUDE 最新复核

- 查询：`device.brand_name:"Evita V800"`。
- 最新总数：**168 条**（分页取回 168 条；此前研究包快照 167 条）。
- 事件类型：**Malfunction 152 / Injury 15 / Other 1 / Death 0**（`count=event_type.exact` 返回 152/15/1）。
- 型号分布（全量168条）：8422500 = 101，NA = 53，空 = 12，其余少量其他型号；说明品牌层查询包含非Evita V800型号/缺失字段，不能当作 8422500 专属故障率。
- 结论：品牌层报告数≠发生率；本轮将研究包、原档案、中英文出版稿的 167 更新为 168，并记录 Other 1，不删除历史快照差异。

## 2. UDI 与 510(k) 复核

- openFDA UDI 精确品牌查询 `brand_name:"Evita V800"`：1 条精确记录，model 8422500，company Drägerwerk AG & Co. KGaA，UDI Primary GS1 **04048675542148**，public version date **2026-07-20**，is_rx=false。
- K222024：decision 2023-05-16，device name `Evita V800, Evita V600`，applicant `Draegerwerk AG & CO Kgaa`，product code CBK，Traditional，advisory AN。
- 结论：既有 K222024/UDI 主标识与归档一致；UDI public version 日期为 2026-07-20。

## 3. 召回 Z-1691-2021 复核

- 查询 `product_description:"Evita V800"`：1 条，product_res_number **Z-1691-2021**，initiated **2021-04-16**，status **Terminated**，quantity **18 units**。
- 分布：US Nationwide distribution in the states of PA, TX, MD, FL, TX, WA, MS, NY（FDA 文本中 TX 重复，原样保留）。
- 召回原因：Evita V600/V800 与 Babylog VN600/VN800 软件三项独立问题：通气单元重启、FiO2 高/低报警错误、SmartCare/PS 暂停撤机；行动为 2021-04 Urgent Medical Device Correction 信函。
- openFDA 记录未暴露 classification / voluntary_mandated / initial_firm_notification 字段；保留空白，不补猜。
- Terminated 不等于问题未发生；该历史软件召回仍应作为研发/风险沟通边界。

## 4. 未改变的内容边界

- 不改写为“死亡率”或“发生率”结论；MAUDE 是报告级记录。
- 官方产品图仍受 Dräger Cloudflare/403 限制，Evita V800 继续为 `pending_official_image`，不使用自绘/生成图。
- 未改生产站点、未部署；ROLE03 负责发布与最终验收。