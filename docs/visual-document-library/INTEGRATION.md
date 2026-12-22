# 工程接入契约

## 现有资产机制

原始十款使用 `docs/data/flagship/<ID>.json`、`.media-index.json` 和 `.research-package-v1.json`。组合目录来自 `PORTFOLIO.json`，真实图片登记来自 `FLAGSHIP-002.real-product-images-v1.json`。fleet 200 同时使用 `docs/data/flagship-fleet/` 的产品数据和 `docs/flagship-fleet/<slug>/media-index.json`，总表为 `docs/flagship-fleet/MEDIA-INDEX.json`。

`medradar/radar/flagship_pages.py` 当前有两类图片路径：原始十款及少量 factory 图片走显式 `allowed` 映射 `/flagship/assets/{name}`；fleet 媒体走 `/flagship/assets/media/{slug}/{filename}`，并要求索引状态和本地文件同时满足。通用产品页的 PDF 页级入口从 research package 的 `fda_documents` / `fda_and_safety_documents` 读取。报告 PDF 是既有静态文件路由，不等于原始厂商 PDF 已入库。

页面已有懒加载、`object-fit: contain`、移动端单列和参数表卡片化样式。本轮没有修改这些组件，也没有把新 JSON 自动热链到远程图片。

## 推荐接入顺序

1. 先修数据，再修页面：把两条 MX750 图片的 MX850 用法列入阻断测试。
2. 以产品为单位读取 `products/<slug>.json`，不要批量覆盖原 `.media-index.json`。
3. `visual_assets[]` 用于图片、图注、接口、尺寸图、附件和监管表图；`documents[]` 用于 IFU、规格书、宣传册、监管文件及其页级定位。
4. 前端优先显示 `source_page_url` 和 `key_locators[].deep_link`。`#page=N` 是否自动跳页取决于阅读器，必须同时展示物理页码和章节／图号。
5. 需要本地展示时，先取得授权，再把原始文件放入项目批准的独立资产存储；生成 WebP 和缩略图时保留原文件、比例、哈希、像素、中文 alt 与来源。不要把大文件直接提交到公开仓库。

## 展示状态机

| 状态 | 工程行为 |
|---|---|
| `source_link_only` | 只显示正式来源卡片和页级入口；不远程热链，不复制到本地 |
| `permission_pending_existing_local_mirror` | 权利待复核；不得因已经存在本地文件而自动视为 cleared |
| `do_not_use_wrong_model` | 阻断目标产品页渲染；保留为错误回归证据 |
| `do_not_use_dead_link` | 不作为可用原文入口；保留历史探测记录 |
| `local_display_permitted` | 只有授权范围、地区、期限、署名和修改权均有记录时才允许使用；本轮没有新增该状态资产 |

空哈希、空尺寸和空物理页码表示“未取得／未核验”，不是让下游模型补值。HTTP 403、404、406、Web reader 可读和实际 PDF 二进制已下载必须分开记录。FDA 页面在一个通道可读、另一个通道 404 时，不得简单写成“文件已失效”。

## 首批最小验收

- MX850 页面不再出现 `7a1df1a54ca4420a9c76aa8b00db4b44` 或 `5ee0ec7c2b504c84a8f4ab0a010b56ff` 作为 MX850 主图。
- MX850 正确替代卡片指向官方宣传册 `#page=3`，图注明确写“22 英寸 IntelliVue MX850”。
- Evita 旧 E03 不再显示为可用技术资料；新入口指向 `Evita-V800-pi-100887-en-master.pdf`，至少提供第 1、5、6 页。
- FARAWAVE 的 31 mm、35 mm、NAV、FARASTAR、FARADRIVE 不混为同一产品；专利图不标为量产结构。
- 手机端图片保持原始比例，来源与权利状态在图片说明中可见；任何权限不明的新资产默认不渲染远程图。
- 部署不是本轮交付内容。接入后仍需单独执行端到端测试、截图、链接复验和发布验收。
