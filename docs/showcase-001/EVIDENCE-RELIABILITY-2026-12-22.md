# 原始证据可靠性专项（2026-12-22）

## 自动探测结果
- 当前 109 条 claims 中 104 行有主来源 URL，共 27 个唯一地址。
- 自动无代理探测：18 个地址 HTTP 200（60 行）；8 个 FDA PDF 地址被重定向到 abuse-detection apology 页返回 404（41 行）；1 个 J&J 页面返回 403（3 行）；未发现 503 或真实失效 PDF。
- abuse-detection/403 属于自动化访问/反爬限制，不是文件真实 404；这些 PDF/页面此前已通过合法下载或可见 Chrome 核实页码原文。流水线应退避、缓存已核实原文并记录状态，不绕过访问限制。

## 重点产品
- **Micra AV2**：官方页/性能页/UDI 自动探测 200；体积 0.8mL（官方产品页）与 1cc（性能页）冲突保留；规格 PDF 返回 HTML 反爬未作主来源。
- **Evita V800**：官方 datasheet 200 且 20/20 已验证；K253647/K222024 自动探测为 FDA abuse-detection；官方页 18.3in 与 Specifications/datasheet 18.5in 不一致已标 corrected。
- **Hugo RAS**：K250725 自动探测为 FDA abuse-detection；此前已下载核实 p5/8/9/10/20；用户指南 PDF 反爬，物理尺寸保持 unverified。
- **HARMONIC 1100**：J&J 官方页自动 403、Chrome 可读取并核实规格；K254196 自动探测为 FDA abuse-detection、此前已核实 p5/7/8；IFU 不可达，轴连续旋转保持 unverified。
- **Masimo Root**：手册/宣传册/UDI 200；K151644 自动探测为 FDA abuse-detection、此前已核实；宣传册与手册/FDA 重量/功率冲突保留。
- **Voluson Signature 20**：K233692/官方宣传册为有效来源；采购线索 G04 未绑定主来源 URL，未用政府采购首页冒充证据，工作深度保持 unverified。

## 结论
当前 109 条 claims 的证据主链接没有伪造链接/首页冒充证据；自动化受限的地址均有此前合法核实记录或明确标 unverified。剩余 4 项 unverified：MX850 重量尺寸、Hugo 尺寸、Voluson 工作深度、HARMONIC 轴旋转。