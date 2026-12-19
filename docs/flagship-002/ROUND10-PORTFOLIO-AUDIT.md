# FLAGSHIP-002 · 第10轮十款旗舰组合审计（ROLE 01）

> 生成：2026-12-19。数据来源：组合索引 [FLAGSHIP-002.portfolio-index-v1.json](../data/flagship/FLAGSHIP-002.portfolio-index-v1.json)、官方图片登记表 [FLAGSHIP-002.real-product-images-v1.json](../data/flagship/FLAGSHIP-002.real-product-images-v1.json)。

## 1. 结构完整性校验

- 十款研究包全部为 `flagship-002.research-package.v1`，并带 `contract_compatibility`（`flagship-001.contract.v1` / `flagship-001.ui.v1`）。
- 每款 `executive_summary_zh` ≤150 字；三层展示字段齐全；每款 ≥3 个研发问题；每款媒体索引路径有效。
- 10 份中文出版稿、10 份英文摘要全部存在。
- 合计媒体资产 86 项；研发问题 31 个；结构校验全部通过。

## 2. 十款覆盖表

| 优先级 | 产品 | 品牌 | 摘要字数 | 研发问题 | 媒体资产 | 未知/冲突/边界 |
|---|---|---|---:|---:|---:|---|
| 第reference梯队 | Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm） | Boston Scientific | 141 | 4 | 12 | 6/5/4 |
| 第1梯队 | GE HealthCare Voluson Signature 20 妇产超声系统 | GE HealthCare | 145 | 3 | 10 | 7/4/4 |
| 第1梯队 | Philips IntelliVue MX850 床旁患者监护仪 | Philips | 145 | 3 | 9 | 6/4/5 |
| 第1梯队 | Dräger Evita V800 重症监护呼吸机 | Draeger | 143 | 3 | 8 | 6/4/4 |
| 第2梯队 | Medtronic Micra AV2 无导线起搏器 | Medtronic | 137 | 3 | 9 | 6/4/4 |
| 第2梯队 | Abbott TriClip G4 经导管三尖瓣缘对缘修复系统 | Abbott | 150 | 3 | 10 | 6/4/6 |
| 第2梯队 | Edwards EVOQUE 经导管三尖瓣置换系统 | Edwards Lifesciences | 140 | 3 | 8 | 6/4/4 |
| 第3梯队 | Medtronic Hugo RAS 机器人辅助手术系统 | Medtronic / Covidien | 149 | 3 | 6 | 7/4/5 |
| 第3梯队 | Ethicon HARMONIC 1100 超声剪 | J&J MedTech / Ethicon | 150 | 3 | 7 | 6/3/5 |
| 第3梯队 | Masimo Root 多参数患者监护平台 | Masimo | 144 | 3 | 7 | 7/3/5 |

## 3. 真实产品图片资产状态

- **已上线官方原图（1款）**：FARAWAVE（4 个官方产品图：`/flagship/assets/farawave-31mm-flower.jpg`、`farawave-31mm-basket-angle.jpg`、`farastar-generator-official.png`、`faradrive-sheath-official.jpg`，来源 Boston Scientific 官方产品页）。
- **已下载并视觉核验官方图片（3款，4资产）**：MX850 整机图（Philips）、EVOQUE brochure 封面图 + `evoque-tout.png`（Edwards）、Voluson Hero Banner（GE HealthCare）；其中 3 个已接入 `/flagship` 组合卡片，EVOQUE brochure 待接入。
- **已收集官方图片 URL、待下载核验（2款）**：Micra AV2（Medtronic 官方页 `micra-av2-pacemaker-prodmast...png`）、Hugo RAS（Medtronic 官方页 `hugo-ras-system-numbered.jpg`、`hugo-product-system-banner-supp.jpg`）；直接下载图片仍被 Medtronic 访问保护拦截。
- **官方原图待补（4款）**：Evita V800、TriClip G4、HARMONIC 1100、Masimo Root。对应厂商页面存在 403/Cloudflare/Akamai 或仅通用图片；前端保持明确占位。
- **规则**：公开前端只允许官方产品页、官方 brochure/IFU、监管原始文件中的真实产品图片；禁止 AI 生成图、自绘 SVG、原创示意图、redraw 候选冒充产品图。媒体索引中 `redraw_required` 资产仅作为内部图表研究记录，不得作为前端产品图渲染。

## 4. 各款待补与边界（不补空字段）

- **farawave-31mm**：摘要 141 字；研发问题 4 个；媒体资产 12 项；风险边界 4 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **voluson-signature-20**：摘要 145 字；研发问题 3 个；媒体资产 10 项；风险边界 4 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **intellivue-mx850**：摘要 145 字；研发问题 3 个；媒体资产 9 项；风险边界 5 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **evita-v800**：摘要 143 字；研发问题 3 个；媒体资产 8 项；风险边界 4 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **micra-av2**：摘要 137 字；研发问题 3 个；媒体资产 9 项；风险边界 4 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **triclip-g4**：摘要 150 字；研发问题 3 个；媒体资产 10 项；风险边界 6 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **evoque**：摘要 140 字；研发问题 3 个；媒体资产 8 项；风险边界 4 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **hugo-ras**：摘要 149 字；研发问题 3 个；媒体资产 6 项；风险边界 5 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **harmonic-1100**：摘要 150 字；研发问题 3 个；媒体资产 7 项；风险边界 5 条。关键缺口见其研究包 `unknowns` / `conflicts`。
- **masimo-root**：摘要 144 字；研发问题 3 个；媒体资产 7 项；风险边界 5 条。关键缺口见其研究包 `unknowns` / `conflicts`。

## 5. ROLE 02 / ROLE 03 交接

- ROLE 02：可直接消费组合索引中的 `package` / `media_index` / `publication_zh` / `publication_en` 路径与 `validation` 字段；`media_asset_types` 中含 `original_redraw_candidate` / `original_chart_candidate` 的资产应继续排除在前端产品图之外。
- ROLE 03：蓝白医疗主题已合入；真实产品图登记表已列出 1 个已上线、3 个官方 URL 待接入、6 个待补；前端产品页只能使用登记表中 `in_use_official` 或经审核接入的 `official_image_url_collected` 资产。生产发布由 ROLE 03 执行。
- 本审计不改变任何生产站点、不直接部署。
