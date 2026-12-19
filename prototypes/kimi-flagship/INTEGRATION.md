# DeepSeek 工程 Agent 接入说明 · MedRadar FLAGSHIP-002

## 接入边界

零依赖静态原型，不需要 npm、Vite、后端或数据库。建议保留在独立目录 `prototypes/kimi-flagship/`。后续生产路由挂载属于另一项需明确授权的变更。

## 启动契约

```text
file:// → window.MEDRADAR_DATA（data.js）
http(s) → fetch("data.json") → 失败回退 window.MEDRADAR_DATA
单文件 → __MEDRADAR_SINGLE_FILE__ = true → 直接读取内嵌数据
```

所有运行资源使用相对路径。HTTP 部署只需更新 `data.json`；同时支持双击离线时，修改后运行 `python3 build_single.py` 同步 `data.js` 与单文件版。

## 数据字段

| 字段 | 用途 |
|---|---|
| `schemaVersion` / `productId` / `asOf` | 视图模型版本、产品 ID、研究日期 |
| `product` | 精确身份、名称、REF、UDI、PMA、召回与官方 URL |
| `anatomy` | 6 个组件；`id` 是 SVG 与检查器联动键 |
| `specifications` | 参数、数值、单位、适用范围、等级与来源 |
| `system` | 鞘、导管、连接线、发生器、记录模块 |
| `principle` | 通用 PFA 原理与未披露波形边界 |
| `timeline` | 临床、监管、安全节点 |
| `trials` | 研究设计、样本、终点、原始计数与限制 |
| `engineering` | bench、动物、生物相容、灭菌及口径冲突 |
| `postmarket` | 31 mm 品牌级、精确 UDI、事件类型与警示 |
| `recall` | 召回身份、状态、原因、19 批次与关联组件 |
| `competitors` | 三个产品及比较行，保留跨试验限制 |
| `implications` / `unknowns` | 研发问题与公开未披露项 |
| `sources` | 证据主表，其他模块只用 ID 引用 |

`anatomy.id` 固定为 `splines`、`electrodes`、`shaft`、`tip`、`guidewire`、`flush`。增加组件需要同时扩展 SVG 生成器。

`specifications.value` 是展示字符串，避免把 `0.035 in`、`CF` 等强行数值化。生产若需计算，应扩展 `numericValue` 与 `unitCode`。

`sources.category` 支持 `fda`、`clinical`、`literature`、`patent`、`postmarket`、`vendor`；`pdf: true` 进入 PDF 过滤。所有来源引用必须能解析到 `sources` 主表。

## DOM 与渲染

| 容器 | 函数 / 行为 |
|---|---|
| `#heroDevice` / `#anatomyDevice` | `renderDevices()` / `deviceMarkup()`；形态、组件、召回高亮 |
| `#componentRail` / `#componentInspector` | `renderComponents()` / `selectComponent()` |
| `#specLedger` | `renderSpecs()`；参数到证据 |
| `#systemFlow` | 系统节点到证据 |
| `#timelineList` | 时间线到证据 |
| `#trialTabs` / `#trialPanel` | `renderTrial()` |
| `#engineeringMetrics` / `#benchMatrix` | `renderEngineering()` |
| `#recallFeature` / `#eventBars` | `renderSafety()` |
| `#comparisonTable` | `renderCompetitors()` |
| `#evidenceList` | `renderEvidence()`；分类、搜索、空状态 |
| `#evidenceDrawer` | `openEvidence()` / `closeEvidence()`；桌面侧栏、手机底部面板 |

## 工程接口

页面就绪后 `document.documentElement.dataset.ready === "true"`：

```js
const api = window.MedRadarFlagship;
api.setShape("basket");                 // 或 flower
api.selectComponent("electrodes");
api.openEvidence(["S05", "S07"], "召回关联的电极带");
api.closeEvidence();
const viewModel = api.getData();
```

接口不持久化、不发送网络请求、不修改数据。iframe 集成时可通过 `iframe.contentWindow.MedRadarFlagship` 调用。

## SVG 与样式

`geometry(shape)` 生成五条 spline；`cubic()` 与 `cubicDerivative()` 计算每条曲线 4 个电极的位置和切线角度。召回定位给 20 个电极增加 `recall-alert`。

主断点为 600 / 768 / 1024 / 1280px，已实测 375 / 390 / 430 / 768 / 1440px。桌面证据栏宽 460px；手机为最高 88dvh 的底部面板。必须保留 `:focus-visible`、键盘抽屉循环、Esc、遮罩关闭、`prefers-reduced-motion` 和打印样式。

## 复制到其他产品

1. 从上游产品 JSON 建立 adapter，生成新的展示 `data.json`。
2. 替换身份和来源主表，保证所有 `sources` 引用可解析。
3. 根据真实公开结构更新 `anatomy`；电极数或支撑臂不同必须改 `geometry()`，禁止沿用 FARAWAVE 图。
4. 无数据进入 `unknowns`，不填示例数字。
5. 保留品牌级、型号级、UDI 级、系统级口径。
6. 运行离线、核心交互、五档响应式、零控制台错误与新产品身份断言。
