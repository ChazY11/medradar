# ROUND 12 · 官方图片落地与 `/flagship` 卡片接入

> 日期：2026-12-19。目标：把已收集的官方图片实际下载到仓库、视觉核验并接入旗舰组合卡片；仍以真实产品原图为唯一图片来源。

## 1. 已下载到仓库并视觉核验的官方图片（4 个）

| 产品 | 文件 | 官方来源 | 尺寸 | 状态 |
|---|---|---|---|---|
| IntelliVue MX850 | `docs/flagship-001/06-INTELLIVUE-MX850/assets/intellivue-mx850-official.jpg` | Philips 官方产品页主图 | 1400×933 | 已核验整机实拍；接入 `/flagship` 卡片 |
| EVOQUE | `docs/flagship-001/04-EVOQUE/assets/evoque-tout.png` | Edwards 官方产品页 `evoque-tout.png` | 1440×764 | 已核验官方产品图；接入 `/flagship` 卡片 |
| EVOQUE | `docs/flagship-001/04-EVOQUE/assets/evoque-system-brochure.jpg` | Edwards 官方系统 brochure 图 | 514×328 | 已核验；官方 brochure 封面图，未单独接入卡片 |
| Voluson Signature 20 | `docs/flagship-001/05-VOLUSON-SIGNATURE-20/assets/voluson-signature-20-hero.png` | GE HealthCare 官方 Hero Banner | 1600×467 | 已核验整机图；接入 `/flagship` 卡片 |

## 2. 前端接入

- `flagship_pages.py` 新增官方卡片图片映射：FARAWAVE（原有 4 资产）、IntelliVue MX850、EVOQUE、Voluson Signature 20。
- `/flagship/assets/{name}` 路由扩展为服务仓库内 8 个官方图片资产（原 4 个 FARAWAVE + 4 个新下载资产）。
- 其余 6 款（Evita V800、Micra AV2、TriClip G4、Hugo RAS、HARMONIC 1100、Masimo Root）卡片继续显示“官方原图待补”文字占位，不使用自绘/生成图。
- 图片版权归各自厂商；仓库仅作官方来源可追溯镜像，正式生产上线前需确认使用许可与缓存策略。

## 3. 官方图片登记统计

- 已上线/在用官方资产：7 个（FARAWAVE 4 + MX850 1 + EVOQUE tout 1 + Voluson 1）。
- 已下载并视觉核验官方资产：8 个（含 EVOQUE brochure 1 个，暂未接入卡片）。
- 官方原图待补：6 款。

## 4. 不改变内容边界

- 真实监管、临床、MAUDE、召回数据不因图片接入而改变。
- 官方图只代表产品外观，不代表内部结构、材料、公差或临床优效。
- 生产站点未直接改动；ROLE03 负责发布与前端最终验收。