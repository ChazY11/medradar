# TriClip G4 · UDI 家族与植入物 REF 现状（2026-12-19）

## 1. openFDA UDI 查询结果
### TriClip G4 已确认组件
| 型号 | 描述 | UDI-DI | Product Code |
|---|---|---|---|
| TCDS0301-NT | G4 Delivery System | 05415067047700 | NPS |
| TCDS0301-NTW | G4 Delivery System | 05415067047724 | NPS |
| TCDS0301-XT | G4 Delivery System | 05415067047731 | NPS |
| TCDS0301-XTW | G4 Delivery System | 05415067047755 | NPS |
| TSGC0201 | Steerable Guide Catheter | 05415067047748 | DQY |
| SZR07 / SZR08 | Accessories Stabilizer（MitraClip & TriClip 共享） | 05415067035967 / 05415067046529 | QWA |
| LFT07 / PLT07 | Accessories Lift / Support Plate（共享） | 05415067035974 / 05415067035950 | QWA |

### G5（另一代，不属于 G4 范围）
- TCDS0801-NT / NTW / XT / XTW：G5 Delivery System（UDI 05415067050885 / 05415067050816 / 05415067050847 / 05415067050731）；TSGC0801 G5 guide catheter（05415067050724）。
- **G5 是新一代产品**；本档案只针对 G4，G5 记录仅用于避免把 G5 UDI 混入 G4。

## 2. G4 clip implant REF/UDI 现状
- 在 openFDA UDI 按 `brand_name:TriClip`（14 条）和 `brand_name:MitraClip AND company_name:Abbott`（13 条）查询中，未发现独立标注为 TriClip G4 implant 的 UDI 记录；返回的主要是输送系统/guide catheter/accessories 与 MitraClip G4 CDS。
- 这**不等于不存在**：可能记录使用其他品牌词、厂商提交方式、器械本体未在美国上市或记录暂未在 openFDA UDI 可检索；需要 FDA UDI/GUDID 精确检索、Abbott 包装/IFU 与 SSED 附件核实。
- 已有 SSED 指出 TriClip G4 implant 与 MitraClip G4 implant 使用相同配方、几何、灭菌和制造，G4 system 有四种 implant 尺寸（NT/NTW/XT/XTW）；但这**不能替代**厂商器械本体 REF/UDI。

## 3. 修订的边界
- 可确认：TriClip G4 Delivery System 四个型号/UDI、G4 guide catheter、共享配件；G5 系列独立存在；
- 仍待锁定：TriClip G4 implant 本体 REF/UDI；不能把 G4 delivery system UDI 当作 implant UDI；不能把 G5 UDI 当 G4。

## 4. 下一步
- 用 accessgudid/UDI 全量字段检索 TriClip implant 的 device description/product code NPS 及 Abbott 包装标签；
- 从 FDA PMA P230007 附件、Abbott IFU/包装说明核实 implant REF 与型号命名；
- 若无独立美国 UDI，明确记录原因与证据缺口。