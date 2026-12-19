# MedRadar FLAGSHIP-002｜素材接入指南

生成时间：2026-12-19T20:20:56+08:00。

## 1. 交付边界

主索引共有 118 条，其中 12 张为 MedRadar 原创 SVG。原始厂商图片、视频和完整 PDF 不进入 ZIP，也不应被直接提交到公开仓库。公开可访问只证明可读取，不证明获得商业转载授权。

JSON 中 `null` 是明确的“未读取／未公开／未核验”，不是让下游模型补值的邀请。`probe_history` 保存本会话的实际 URL 探测；HTTP 403、404、202、TLS 失败与 Web 阅读器可读是不同证据，不能相互覆盖。

## 2. DeepSeek Agent 导入

入口：`MedRadar-Flagship-Assets.json`。

- `assets[]`：每条含 `asset_id`、设备身份、来源页、素材直链、PDF 页码／图号、权利与验证记录。
- `device_research[]`：每款设备的五类数据边界、资料充分度和 3–5 个视觉重点。
- `packaged_file`：仅原创 SVG 使用，指向 ZIP 内路径。
- `source_asset_ids`：原创 SVG 的事实父级；前端应允许用户从图跳回这些证据。
- `video_duration_seconds` / `video_timecodes`：只有实测或页面明示才填写。

推荐伪代码：

```python
payload = json.load(open("MedRadar-Flagship-Assets.json", encoding="utf-8"))
for asset in payload["assets"]:
    if asset["recommended_usage"] == "可直接展示，有明确依据" and asset.get("packaged_file"):
        render_local_svg(asset["packaged_file"], alt=asset["technical_description"])
    elif asset["direct_asset_url"]:
        render_source_link(asset["direct_asset_url"])
```

不要把“建议使用原始链接”改成远程热链自动展示。远程热链还带来可用性、隐私和厂商条款风险。需要正式展示厂商图时，先取得许可并保存许可范围、地区、期限、修改权与署名要求。

## 3. 前端组件建议

1. **DeviceIdentityHeader**：产品名、具体 REF、UDI、地区、代际、软件版本。缺字段就显示“未核实”，不要显示通用家族身份来冒充目标型号。
2. **EvidenceAssetCard**：标题、类型、来源机构、原始链接、适用范围、`verification_status`、`recommended_usage`。
3. **PdfFigureLocator**：`PDF 物理页 + 图号／表号 + 印刷页（如有）`。例如 TriClip G4 Figure 1 为物理第 4 页；Root 前视为物理第 20 页、印刷第 18 页。
4. **ModelSegregationTag**：NAV／非 NAV、Signature 20／BT27、G4／G5、HAR 原厂／再处理、Root 各配置必须分开。
5. **OriginalSchematic**：直接读取 ZIP 内 SVG；图上保留“非比例”和来源 ID，不把示意图标成实物照片。
6. **VideoReference**：显示实测时长和分辨率；未审片的视频不生成假的章节秒点。

## 4. 图片与视频性能

- SVG 直接内联或作为静态资源加载；禁止外部字体、脚本和远程图片依赖。
- 原始图片只在获得授权后下载到受控资产库，并记录 SHA-256、实际像素和抓取时间。
- 不用低分辨率图反推尺寸。TriClip 四型号图、FARAWAVE 31／35 mm 图等都不能从像素比例推工程尺寸。
- 视频默认只展示原始链接；若取得使用权，再自托管经过授权的版本并保留原 URL、时长、codec 与哈希。

## 5. 权利状态机

- `可直接展示，有明确依据`：本包原创 SVG，或许可证与第三方图注均支持的开放论文内容。后者仍须按许可证署名。
- `建议使用原始链接`：默认状态；尤其是制造商官网、宣传册、IFU、视频与监管托管的厂商标签。
- `允许依据公开事实重新绘制原创示意图`：可提取事实并重画，不能描图复制独创表达，也不能补未公开内部结构。
- `版权状态待确认`：不得进入公开物料。
- `型号尚待核实`：不得进入目标型号页面；只可进入研究候选区。

## 6. 演示前最短复核

1. 打开 FARAWAVE 目标 UDI、IFU 型号表、召回页和官方 31 mm 图。
2. 核对 FARAWAVE NAV 图没有进入非 NAV 首屏；SSED 的 PMA 页脚异常未被“修正”为另一编号。
3. 核对 EVOQUE 56 mm 标注后续补充批准，不与原始三尺寸 PMA 混用。
4. 核对 Voluson BT27、Hugo 软件／地区、Root 配置、Evita 软件版本。
5. 运行交付包验收脚本；任何 URL 状态变化只追加新记录，不篡改历史探测。
