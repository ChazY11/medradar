# 首批20款新增目标 UDI 身份预检（2026-12-22）

## 已找到精确UDI
- **Philips IntelliVue MX750**：UDI-DI 00884838083332；catalog 866471；MR Unsafe；与MX850（866470）分开。
- **Dräger Evita V600**：Drägerwerk AG & Co. KGaA，model 8422300，UDI-DI 04048675548744；MR Unsafe；28条结果中唯一精确记录，排除VIVIT/Versatech。
- **Dräger Perseus A500**：Drägerwerk AG & Co. KGaA，model MK06000，UDI-DI 04048675253600；MR Unsafe；26条结果中唯一精确记录，排除Orthokey Perseus。
- **Masimo Radical-7**：精确匹配到多个型号：model 9183（UDI 00843997005357）与 model 9500（UDI 00843997008358）；需按目标配置选择，不混入Radius-7。
- **Medtronic PulseSelect PSCC100**：UDI-DI 00763000617554；MRI标签未包含MRI Safety信息；仅此导管型号，发生器/配件分开。

## 未确认/不可套用
- **GE Corometrics 250cx**：查询返回 1 条 COROMETRICS 250CX SERIES，但 model 为 **259CX**（UDI 00840682116367），不是250cx；不得套用。
- **GE Voluson E10**：query返回274条噪声（Unimed/LOGIQ/Widex/Voluson升级记录等），未确认精确E10记录；需company+model精确查询。
- **BD Alaris 8015**：组合字段查询 openFDA UDI 返回404无匹配；不证明产品不存在，转官方页/510(k)。
- **Philips HeartStart Intrepid**：query返回191条噪声（FRx/HeartStart附件/Alcon等），未确认精确Intrepid记录。
- **Ethicon ENSEAL X1**：query返回994条跨品牌噪声（牙科/骨科/其他X1），未确认精确记录。

## 质量结论（供流水线强制门禁）
1. 严禁只用brand_name字符串：必须 company + version_or_model_number/catalog + identifiers 精确匹配；跨品牌/相似型号候选隔离并记录排除理由。
2. 相关噪声规模：ENSEAL X1 994条、HeartStart Intrepid 191条、Voluson E10 274条、Evita V600 28条、Perseus A500 26条；直接取第一条会把错误品牌/型号写进产品档案。
3. 型号近似陷阱（250cx vs 259CX）必须人工/规则拦截，不能因为系列名相近而合并。
4. 无结果（404）不等于产品不存在；回退官方页/510(k)/IFU，保留unverified，不填造UDI。
