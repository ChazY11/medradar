# ROUND 14 · Micra AV2 与 Hugo RAS 官方图片下载、核验与接入

> 日期：2026-12-19。方法：使用真实 Chrome + Playwright 页面上下文访问 Medtronic 官方页面，通过页面内 fetch 获取官方图片二进制；未绕过验证码，不修改/生成/重绘产品图。

## 1. 本轮下载并视觉核验的官方图片

### Micra AV2
- 官方页：`https://www.medtronic.com/en-ae/healthcare-professionals/products/cardiac-rhythm/pacing-systems/pacemakers/micra-av2-leadless-pacemaker.html`
- 官方图片 URL：`https://www.medtronic.com/content/dam/medtronic-wide/imagery/product/cardiac-rhythm/pacing-systems/micra-av2-pacemaker-prodmast.psd.thumb.3600.3600.png`
- 仓库路径：`docs/flagship-001/02-MICRA-AV2/assets/micra-av2-official.png`
- 尺寸/大小：2500×2500；1,769,537 bytes；SHA-256 `f8aa71af015ef6d1a8f84bf591cd339082eedb1acc0b115c50358b53a2907bf6`。
- 视觉核验：官方产品图，器械本体清晰带 “Medtronic Micra AV2” 标识；背景白色；无自绘/生成。
- 接入：`/flagship/assets/micra-av2-official.png`；`/flagship` 组合卡片已接入。

### Hugo RAS
- 官方页：`https://www.medtronic.com/en-us/healthcare-professionals/specialties/surgical-robotics/hugo-robotic-assisted-surgery/products-and-system.html`
- 官方图片 URL：`https://www.medtronic.com/content/dam/medtronic-wide/public/united-states/products/surgical-robotics/robotic-assisted-surgery/hugo-ras-system-numbered.jpg`
- 仓库路径：`docs/flagship-001/08-HUGO-RAS/assets/hugo-ras-system-numbered.jpg`
- 尺寸/大小：1922×1282；402,783 bytes；SHA-256 `82b9b7093f4e6c7b3c061eb2132585ea5b5a8f9a5171b301e0390c47b5c9971d`。
- 视觉核验：官方 Hugo RAS 系统编号总览图（术者控制台/机械臂车/塔/器械区与 Medtronic 标识）；背景为真实手术室风格场景。
- 接入：`/flagship/assets/hugo-ras-system-numbered.jpg`；`/flagship` 组合卡片已接入。
- 同页另找到 AVIF banner（90,011 bytes），本轮未视觉核验、不纳入卡片，不混用。

## 2. 当前官方图片资产统计

- 已上线/在用官方资产：9 个（FARAWAVE 4 + MX850 1 + EVOQUE tout 1 + Voluson 1 + Micra 1 + Hugo 1）。
- 已下载并视觉核验官方资产：10 个（含 EVOQUE brochure 1 个未接入卡片）。
- 仍待补官方原图：4 款 — Evita V800、TriClip G4、HARMONIC 1100、Masimo Root。
- 所有官方图版权归各厂商；仓库镜像仅供可追溯研究，生产使用前确认权限。

## 3. 边界与规则

- 不使用任何自绘 SVG、AI 图、示意图、经销商图、其他型号图或 redraw 候选。
- 官方图只代表产品外观，不代表内部结构、材料、公差或临床优效。
- 未改生产站点；生产发布由 ROLE03 负责。