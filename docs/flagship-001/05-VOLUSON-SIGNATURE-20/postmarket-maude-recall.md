# Voluson Signature 20 · 上市后 MAUDE 与召回状态（2026-12-19）

## 1. MAUDE
- 精确查询 device.brand_name:"Voluson Signature 20" 对 Death/Injury/Malfunction 均返回 404 NOT_FOUND（0 条匹配）。
- 这只代表 openFDA 精确品牌查询结果，不能证明不存在任何不良事件报告；可能使用其他品牌/型号写法（如 Voluson、Signature 20 或主机配置）或尚未上报。
- 后续需用 Signature 20 UDI、Voluson 宽口径及提交者信息交叉检索。

## 2. 召回
- 精确 product_description:"Voluson Signature" 无匹配。
- Voluson 家族召回（product_description:Voluson）包括：
  - Z-0113-2008、Z-0541-2010、Z-1833-2013、Z-2404-2008、Z-1172-06：E6/E8/E10/730 等旧型号或软件问题，均已 Terminated；
  - Z-0865-2024：GE Voluson IC9-RS 腔内探头（型号 J48691PJ）双影伪像，Open, Classified。
- 这些召回均不是 Signature 20 主机；不得移植为 Signature 20 风险；但 IC9-RS 探头如用于 Signature 20 配置，需在探头层面核实兼容性与受影响范围。

## 3. 后续
- 用 UDI/型号与 GE 官方安全通告核查 Signature 20 及配套探头（如 IC9-RS）范围；
- 扩大家庭品牌和地区数据库检索；
- 明确阴性结果≠无风险。