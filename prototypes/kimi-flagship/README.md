# MedRadar FLAGSHIP-002 · FARAWAVE 1.0

独立、离线、零依赖的 FARAWAVE 1.0 31 mm 脉冲电场消融导管旗舰产品原型。

## 打开

- 直接双击 `index.html`：模块化页面已包含 `data.js`，可离线运行。
- 需要单文件版本时，先运行 `python3 build_single.py`，再双击生成的 `MedRadar-FARAWAVE.html`。
- HTTP 环境优先读取 `data.json`；`file://` 使用 `data.js`。
- 页面右上角「PDF / 打印」可保存页面 PDF；证据中心可筛选 FDA 原始 PDF。

## 文件

- `index.html`：语义化页面与 section 容器。
- `styles.css`：原创设计系统、响应式、打印与 reduced-motion。
- `app.js`：数据渲染、SVG 几何、交互与工程接口。
- `data.json`：可替换产品视图模型。
- `data.js`：离线 file:// 引导数据。
- `assets/medradar-mark.svg`：本地 favicon。
- `INTEGRATION.md`：DeepSeek / 后续工程 Agent 接入契约。
- `build_single.py`：仅用 Python 标准库的生成脚本。
- `MedRadar-FARAWAVE.html`：运行生成脚本后得到的自包含单文件产物。

## 核心体验

Flower / Basket 双形态与 20 电极联动、6 类组件检查、参数证据抽屉、ADVENT / ADVANTAGE AF 切换、召回定位电极带、上市后口径区分、竞争产品对比、研发启示，以及 25 条来源的分类与搜索。

## 证据边界

研究基线为 `docs/data/flagship/FARAWAVE-01.json` 与 `docs/flagship-001/FARAWAVE-01/`，日期 2026-12-19。精确身份：REF M004PF41M401、UDI-DI 00191506043148、PMA P230030、召回 Z-2278-2025。

所有器械图为公开拓扑的原创非比例示意，不是产品照片、内部 CAD 或专有波形。未披露的内部结构、材料层叠、算法和制造公差不作猜造。MAUDE 报告数不是发生率，Death report 不等于器械因果死亡；ADVENT 是系统级研究，不是 31 mm 单规格独立结果。

## 验证

本地完整交付验收 97 项通过、0 失败。推送后另从 GitHub 分支下载独立核验：JavaScript 与 JSON 语法、离线 index、生成单文件、20 电极、双形态、召回定位、证据过滤及五档视口全部通过，零控制台错误。

本目录为独立原型，不连接生产数据库，不修改 MedRadar 现有路由或服务器。临床、法规、专利自由实施与投资判断不以此原型替代专业意见。
