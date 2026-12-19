# FLAGSHIP-002 媒体索引一致性审计（2026-12-20）

## 汇总

- 十款 media-index 资产总数：**91**（FARAWAVE 12、Micra 9、TriClip 10、EVOQUE 8、Voluson 11、IntelliVue 10、Evita 9、Hugo 6、HARMONIC 7、Masimo Root 9）。
- 每款均有 **2** 个 `original_redraw_candidate` / `original_chart_candidate` 候选，且其 `usage_status` 均为 **`redraw_required`**（候选不可直接作为产品照片/厂商图渲染）。
- 全部资产均有 `source_url`；未发现缺失来源链接。
- 资产类型包括官方产品页、官方宣传册/IFU/规格表、监管 510(k)/SSED/召回/FSN PDF、专利图、以及原创重绘/图表候选；候选与官方来源在类型与 usage_status 上分离。
- 通用 usage_status 分布：link_only（多数）；link_only_access_403/blocked/denied（受限来源）；redraw_required（原创候选，共 20 项）；FARAWAVE 另有 link_and_redraw_from_public_facts（1 项）。

## 真实产品图片登记表（FLAGSHIP-002.real-product-images-v1.json）

- 政策：仅官方厂商产品页、官方宣传册/IFU 或监管文件；禁止生成图片/自绘 SVG 作为产品图；link original source，版权归原来源；发布镜像前确认复用许可。
- counts（登记表当前值）：products=10；in_use_official=1；official_image_ready=5；pending_official_image=4；official_assets_in_use=9；official_assets_downloaded_reviewed=10；official_assets_total=10。
- 当前仅 FARAWAVE 为 in_use_official；其余产品按登记表为 official_image_ready 或 pending_official_image，未把 redraw 候选登记为真实产品图。

## 审计方法

- 逐款读取 `docs/data/flagship/<id>.media-index.json`，统计 assets 数、material_type、usage_status、缺失 source_url；
- 检查 `original*` 类型资产的 usage_status 是否为候选/需重绘，不得为真实产品图可渲染状态；
- 读取 `FLAGSHIP-002.real-product-images-v1.json` 的 policy/counts/products 进行交叉核对。

## 边界与后续

- 本次为结构/策略审计，不验证每个官方图片链接的版权许可或页面可持续访问性；
- media-index 中的 `link_only` 资产仍需 ROLE03 按版权与页面规范决定最终展示；
- 真实图片登记表未在本轮修改（未新增真实产品图）；如后续下载/登记官方图，应按其 policy 更新 counts 与来源。


## 媒体索引链接健康检查（2026-12-20）

- 十款 media-index 共提取 62 个唯一 source_url；只读 GET（8 秒超时、并发 10）。
- 50 个 HTTP 200；202（AccessGUDID XML）；403（Dräger 产品页、J&J HARMONIC 页面、Masimo 产品页）；若干 TypeError/AbortError（imda.moh.gov.vn、vimda.moh.gov.vn、Google Patents 网络/反爬）；其余为官方文档。
- **确认 404**：
  - Evita V800 E03：`https://www.draeger.com/Content/Documents/Products/evita-v800-pi-dmc-100381-en-us.pdf`；
  - Masimo Root R05：`https://www.masimo.com/globalassets/image/capnography-and-multigas-monitoring/nomoline/lab8343a_sell_sheet_nomoline_adapter.pdf`。
- 以上两条在媒体条目中新增 `link_status_2026_12_20 = HTTP 404` 并在 notes 记录；URL 保留、未删除证据，使用仍须按原 snippet-only 边界。
- 未找到同内容可用官方替代链接（搜索仅返回不同范围/语言的 NomoLine 资料）；ROLE03 不应把两条 404 链接作为完整原文展示。
- 其余 202/403/超时/TypeError 不据此判死链；与来源链接报告解释一致。
