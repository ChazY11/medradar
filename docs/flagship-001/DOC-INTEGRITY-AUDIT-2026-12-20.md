# FLAGSHIP-002 文档完整性与 404 替代探测（2026-12-20）

## 1. Markdown 相对链接审计

- 扫描 main 上 `docs/flagship-001/**/*.md`：**89 个 Markdown 文件**。
- 提取非 http/mailto/# 的相对链接：**130 个**。
- 解析规则：相对当前文件目录解析 `../`/`./`；绝对路径按仓库根解析；去除 `#fragment` 后与 main git tree 比对。
- 结果：**0 个断链**（所有 130 个相对链接均指向 main 中存在的文件）。
- 未检查外部 http(s) 链接的目标可达性（另见 LINK-CHECK-2026-12-20.md 与 MEDIA-INDEX-AUDIT-2026-12-20.md）；未检查锚点/标题片段有效性。

## 2. 404 官方链接替代探测（2026-12-20）

针对此前确认的两处 404：

- Evita E03 / V03 官方技术数据 PDF `evita-v800-pi-dmc-100381-en-us.pdf`：
  - 原 https URL：HTTP 404；
  - 候选 `Products/PI/en_neeur/Evita-V800-Product-Information-en-neeur.pdf`：HTTP 404；
  - 已有官方 datasheet V05 `evita-v800-ds-dmc-111230-en-2606-1.pdf`：HTTP 200（已在 sources/media 中；内容范围与 E03 不同，不替代 E03 的技术数据证据）。
- Masimo Root R05 NomoLine adapter sell sheet `lab8343a_sell_sheet_nomoline_adapter.pdf`：
  - https URL：HTTP 404；
  - http URL：HTTP 403（反爬/重定向）；
  - 搜索仅返回不同范围/语言的 NomoLine 资料，未找到同内容可用官方替代。
- 结论：未替换两条 404 URL；继续在 media-index 中标注 `link_status_2026_12_20=HTTP 404`，仅按原 snippet-only 边界使用；不使用 QA 域名/非官方镜像替代。

## 3. 边界

- 文档链接审计仅验证仓库内相对路径存在，不代表内容质量或事实正确；
- 外部链接健康另见 LINK-CHECK 与 MEDIA-INDEX-AUDIT 报告；
- 未改 UI/生产数据。

