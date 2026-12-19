# ROUND 11 · 官方真实产品图片调研记录

> 日期：2026-12-19。目标：优先补齐第一梯队 Evita V800 官方产品原图；其余待补旗舰继续寻找官方原图。原则：只记录官方产品页、官方 brochure/IFU、官方新闻稿中的真实产品图片；自绘图、AI 图、示意图和 redraw 候选不得进入公开前端。

## 1. Evita V800（第一梯队，优先）

- 目标官方页：`https://www.draeger.com/en-us_us/Products/Evita-V800`（及 `https://www.draeger.com/en_US/Products/Ventilation/Evita-V800`）。
- 当前结果：服务器请求返回 HTTP 403 / Cloudflare Security Check；未取得可核验的官方产品图片 URL。
- 官方 PDF（包含 Evita V800 产品照片）尝试：
  - `https://www.draeger.com/Content/Documents/Content/38en-V-series.pdf`（Dräger 官方新闻稿，Image material / Photo 1 明确为 Evita V800 & Evita V600 产品图）— 403。
  - `https://www.draeger.com/Content/Documents/Products/evita-v800-sw2n-pi-dmc-106133-en-master.pdf`（Dräger Evita V800 产品资料）— 403。
  - QA 镜像域 `www-qa.draeger.net` 同样 403。
- 结论：Evita V800 仍为 `pending_official_image`；不以第三方经销商图片、自绘图或产品线稿代替。下一批需通过可访问的 Dräger 官方渠道或经确认的官方授权镜像补齐。

## 2. EVOQUE（第二梯队）新增官方图片

- 官方产品页：`https://www.edwards.com/healthcare-professionals/products-services/transcatheter-mitral-tricuspid-technologies/evoque-tricuspid-valve-replacement-system-old`。
- 新增官方图片 URL：`https://assets-us-01.kc-usercontent.com:443/6239a81e-8f0f-0040-a1df-b4932a10f6ae/40ad7a9e-12df-4f15-bf89-579e8c923fc4/evoque-tout.png`（`evoque-tout.png`，来自 Edwards 官方产品页）。
- 加上此前收集的官方系统 brochure 图，EVOQUE 目前有 2 个官方图片 URL 待视觉审核/接入。

## 3. 其他待补旗舰的官方渠道检查

- Micra AV2、Hugo RAS：Medtronic 官方产品页与 `news.medtronic.com` 官方新闻稿从当前服务器请求均返回 403/1105 字节访问拒绝；未取得官方图片 URL。保留官方页面链接作为下一步访问目标。
- TriClip G4：Abbott 官方产品页 HTTP 200，但页面仅返回通用企业 OG 图，不是 TriClip 产品特定图片；未获取官方产品照片 URL。
- HARMONIC 1100、Masimo Root：官方产品页返回 HTTP 403；保留官方页面链接作为下一步访问目标。

## 4. 当前官方图片资产统计

- 已上线官方原图：1 款（FARAWAVE），4 个资产（FARAWAVE flower、basket-angle、FARASTAR generator、FARADRIVE sheath）。
- 已收集官方图片 URL：3 款，4 个资产：
  - IntelliVue MX850：1 个（Philips 官方 og:image）
  - EVOQUE：2 个（Edwards 官方 brochure 图 + evoque-tout.png）
  - Voluson Signature 20：1 个（GE HealthCare 官方 Hero Banner）
- 官方原图待补：6 款（Evita V800、Micra AV2、TriClip G4、Hugo RAS、HARMONIC 1100、Masimo Root）。
- 公开前端继续执行：真实官方图片或明确占位；禁止自绘、生成图和 redraw 候选。

## 5. 登记表与验证

- 图片登记表：`../data/flagship/FLAGSHIP-002.real-product-images-v1.json`。
- 本轮更新只修改登记表与文档，不改生产站点、不部署；待 ROLE03 接入已核验的官方图片并在前端做视觉核验。
