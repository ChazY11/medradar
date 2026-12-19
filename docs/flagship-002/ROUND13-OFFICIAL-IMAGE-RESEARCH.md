# ROUND 13 · 官方产品图片调研记录

> 日期：2026-12-19。目标：继续补齐待补旗舰官方原图，优先 Evita V800；新增 Micra AV2 / Hugo RAS 的官方图片 URL。

## 1. 本轮通过本机 Chrome 获取的官方图片 URL

### Micra AV2
- 官方页：`https://www.medtronic.com/en-ae/healthcare-professionals/products/cardiac-rhythm/pacing-systems/pacemakers/micra-av2-leadless-pacemaker.html`。
- 官方图片 URL：`https://www.medtronic.com/content/dam/medtronic-wide/imagery/product/cardiac-rhythm/pacing-systems/micra-av2-pacemaker-prodmast.psd.thumb.3600.3600.png`。
- 来源证据：Medtronic 官方页面 DOM 的 preload 与 `og:image` 均指向该文件（文件名含 `micra-av2-pacemaker-prodmast`）。
- 下载状态：直接通过服务器或本机 PowerShell 下载返回 1105 字节 HTML 访问保护页；尚未取得图片二进制，未做视觉核验。

### Hugo RAS
- 官方页：`https://www.medtronic.com/en-us/healthcare-professionals/specialties/surgical-robotics/hugo-robotic-assisted-surgery/products-and-system.html`。
- 官方图片 URL：
  - `https://www.medtronic.com/content/dam/medtronic-wide/public/united-states/products/surgical-robotics/robotic-assisted-surgery/hugo-ras-system-numbered.jpg`
  - `https://www.medtronic.com/content/dam/medtronic-wide/public/united-states/products/surgical-robotics/robotic-assisted-surgery/hugo-product-system-banner-supp.jpg`
- 来源证据：Medtronic 官方页面 DOM 中的官方产品资产。
- 下载状态：图片二进制下载返回 1105 字节访问保护页；尚未视觉核验，前端保持占位。

## 2. 其他待补产品本轮结果

- **Evita V800**：本机 Chrome 尝试 Dräger 官方页仍返回 Cloudflare Security Check/Turnstile；官方 38en-V-series.pdf、evita-v800-sw2n-pi-dmc-106133-en-master.pdf 与 QA 镜像域均 403；无官方图片 URL。
- **Masimo Root / HARMONIC 1100**：本机 Chrome 返回 Akamai “请稍候…”挑战页（约 45KB），未获得产品页面或官方图片 URL。
- **TriClip G4**：Abbott 官方页 HTTP 200 但只有通用企业 OG 图，无 TriClip 产品特定图片 URL。
- **EVOQUE / MX850 / Voluson Signature 20**：已下载、视觉核验并在上轮接入；本轮保持不变。

## 3. 当前登记统计

- 已上线/在用官方资产：7 个（FARAWAVE 4 + MX850 1 + EVOQUE tout 1 + Voluson 1）。
- 已下载并视觉核验官方资产：8 个（含 EVOQUE brochure 1 个未接入卡片）。
- 已收集官方图片 URL 待下载核验：2 款（Micra AV2 1 个 URL；Hugo RAS 2 个 URL）。
- 官方原图待补：4 款（Evita V800、TriClip G4、HARMONIC 1100、Masimo Root）。

## 4. 规则

- 所有公开前端只允许真实官方产品图；未取得可验证本地图或获准热链前，继续使用“官方原图待补”占位。
- 不使用自绘 SVG、AI 图、示意图、经销商图或 redraw 候选作为产品图。
- 生产站点未改动；ROLE03 负责后续图片接入与发布验收。