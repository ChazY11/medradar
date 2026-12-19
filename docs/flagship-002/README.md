# FLAGSHIP-002 · 产业深度与前端研究交付

FLAGSHIP-002 的阶段目标：以十款真实旗舰产品的**研究深度、前端可消费性、可信度与商业展示价值**为工作标准，停止以轮次/PR 数量作为完成标准。

## 角色

- ROLE 01：产业深度、研究与出版内容。
- ROLE 02：工程建设、研究引擎与数据接入。
- ROLE 03：技术整合、前端与唯一常规生产发布。

详见 [角色重新确认与历史发布角色更正](ROLE-ALIGNMENT.md)。

## 十款旗舰研究包（已交付）

组合索引：[FLAGSHIP-002.portfolio-index-v1.json](../data/flagship/FLAGSHIP-002.portfolio-index-v1.json)

- 参考档案：FARAWAVE 1.0 31 mm
- 第一梯队：Voluson Signature 20、IntelliVue MX850、Evita V800
- 第二梯队：Micra AV2、TriClip G4、EVOQUE
- 第三梯队：Hugo RAS、HARMONIC 1100、Masimo Root

每款均交付：研究包（`*.research-package-v1.json`）、机器可读媒体索引（`*.media-index.json`）、30秒/5分钟/20分钟展示、至少3个研发问题、中文出版稿、英文摘要。

## 真实产品图片与原始证据原则

- 公开前端只使用可核验的真实产品原图：官方产品页、官方 brochure/IFU、监管原始文件；图片必须有来源页与版权/使用状态。
- 禁止自绘 SVG、AI 生成图、原创示意图或 `redraw_required` 候选冒充产品图；没有官方原图的产品显示明确占位。
- 原始证据优先：所有规格、监管、临床、MAUDE、召回与竞品结论保留页级/记录级来源、证据等级与边界。
- 真实图片登记表：[FLAGSHIP-002.real-product-images-v1.json](../data/flagship/FLAGSHIP-002.real-product-images-v1.json)。当前 1 款（FARAWAVE）已上线 4 个官方原图资产；5 款（MX850、EVOQUE、Voluson、Micra AV2、Hugo RAS）已下载并视觉核验 6 个官方图片资产（其中 5 个新产品图已接入 `/flagship` 组合卡片，EVOQUE brochure 待接入）；4 款（Evita V800、TriClip G4、HARMONIC 1100、Masimo Root）官方原图待补。
- 第10轮组合审计：[ROUND10-PORTFOLIO-AUDIT.md](ROUND10-PORTFOLIO-AUDIT.md)。

## 当前验证状态

- 十款研究包结构校验全部通过：摘要≤150字、三层展示齐全、研发问题≥3、媒体索引路径有效、10份中文出版稿与10份英文摘要全部存在。
- 合计媒体资产 86 项；研发问题 31 个。
- 蓝白医疗高科技主题已合入前端代码（PR #1487）；自绘/生成图片在公开前端已下线或替换为真实官方图/明确占位。

## 下一步

1. 持续补齐 6 款旗舰的官方产品原图并逐款接入；3 款已收集 URL 的图片完成视觉审核与前端接入。
2. ROLE 02/ROLE 03 消费组合索引与真实图片登记表；不把内部 redraw 图表当作产品图。
3. 按 Founder 2026-12-19 指令继续十款深度研究与原始证据补强，不做无证据填充。

## 第15轮原始证据复核
- Evita V800（第一梯队）：2026-12-19 openFDA 实时复核 MAUDE **168** 条（Malfunction 152 / Injury 15 / Other 1）并更新研究包、原档案与中英文出版稿；详见 [ROUND15-EVITA-V800-EVIDENCE-RECHECK.md](ROUND15-EVITA-V800-EVIDENCE-RECHECK.md)。
