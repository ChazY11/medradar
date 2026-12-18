# 可复用工具

- `build_index.py`：读取十份报告的 Markdown、PDF、CSV 和 metadata，生成 manifest、研究记录与接入说明，并计算 SHA-256、来源数、信号数和页数。
- `render_report.py`：将完整 Markdown 投影为带封面、表格、图表和页码的专业 PDF，并调用全页视觉检查。
- `render_r01_charts.js` 至 `render_r10_charts.js`：各报告的 ECharts 静态图生成脚本。首次使用前将 ECharts 5.6.0 的 `echarts.min.js` 下载到 `tools/vendor/echarts.min.js`，通过本地文件而非运行时 CDN 保证可复现。

通用顺序：准备报告目录和 metadata → 生成图表 → 渲染 PDF → 全页检查 → 构建 index → 运行 `python3 verifier/v15/verify.py`。
