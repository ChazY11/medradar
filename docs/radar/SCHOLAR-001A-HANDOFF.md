# SCHOLAR-001A · MedRadar Scholar 第一版交接（2026-12-20）

## 1. 当前交付状态

- 代码主线：main `3c5e34f`（PR #1833 首版、PR #1838 修复）。
- 生产 API 已运行：`GET /api/scholar/search`、`/paper`、`/similar`、`/stats`（tc `medradar-radar-web`，127.0.0.1:8791，经 medradar.icu 暴露）。
- 生产索引：`/srv/medradar/data/radar/scholar.db`（独立新库，不改 reference_slim.db）；构建源码 `tools/ops/build_scholar_index.py`，标识符补全脚本 `tools/ops/enrich_scholar_identifiers.py`。
- 已修复 Founder 审计的 5 个具体现象：
  1. 中文“脉冲电场消融”本地检索返回真实 84 篇（不再 0）。
  2. “PFA”按医疗器械语境扩展为 pulsed field ablation/pulsed-field ablation/pfa，返回 84 篇。
  3. “pulsed field ablation”返回 84 篇；与 FARAWAVE 组合走多源/布尔查询。
  4. FARAWAVE 本地 21 篇；FARAWAVE 31mm 5 篇（31mm/31 mm/31-mm 归一）。
  5. 论文反查 /paper?id=PFA 不再被 <4 字符拦截，返回 5 篇候选（工作仍在继续打磨文案）。
- /answer 论文线已接入 Scholar 本地检索（无索引时回退旧 LIKE），实测 `/answer?q=脉冲电场消融` 页面显示“论文 84 篇”。

## 2. 真实数据资产盘点（生产，2026-12-20）

### 2.1 旧资产与“6,205 全文 vs 1,943 可检索摘要”的原因

| 资产 | 真实数量 | 说明 |
|---|---:|---|
| reference_slim.db paper_meta | 7,724 | 7,502 PMC + 111 bioRxiv + 111 medRxiv（按 paper_id 前缀统计） |
| paper_abstract | 1,943 | 旧 /answer 与摘要补全脚本只覆盖此表；占 paper_meta 25.2% |
| paper_term | 1,897,699 | 旧全文倒排（术语→paper_id） |
| paper_field | 3,049 | 领域映射 |
| paper_device_link | 105 | 产品/公司关联 |
| paper_brand_link | 37 | 品牌关联 |
| /srv/medradar/intel/papers 文件 | 12,471 | 6,488 JSON + 5,983 TXT（约 470MB） |
| 其中归档全文 TXT | 5,983 | 文件名 paper_<paper_id>.txt，全部能映射到 paper_meta；6,205 为历史口径/计数快照，当前实际 5,983 个 TXT |
| TXT 与 paper_abstract 交集 | 539 | 1,404 篇有摘要无全文，5,444 篇有全文但旧摘要表无摘要 |

**原因**：全文采集管线与摘要补全管线是两套不同覆盖率的数据；旧检索只在 paper_abstract（1,943）和 paper_meta.title 上做整串 LIKE，既没有把 5,983 篇全文 JSON 自带的 abstract 纳入，也没有使用已存在的 paper_term 倒排和多关键词/中文扩展，所以出现“7,724 篇中只有 1,943 篇可按摘要查（25.2%）”同时“归档全文 5,983/历史 6,205 篇”的情况。

### 2.2 新 Scholar 统一索引真实统计

build 时间 2026-12-20T04:29:41Z；标识符补全 2026-12-20T04:39:41Z；来源：
reference_slim.db paper_meta/paper_abstract/paper_field/paper_device_link + /srv/medradar/intel/papers JSON/TXT。

| 指标 | 数量 |
|---|---:|
| 统一论文实体 total_papers | 8,007 |
| with_title | 7,724 |
| with_abstract | 7,187 |
| with_fulltext（TXT 归档或 JSON sections） | 5,983 |
| with_pmcid | 6,135 |
| with_pmid | 5,972 |
| with_doi | 6,350 |

说明：摘要 7,187 = paper_abstract 1,943 + 全文 JSON 自带摘要等；不是虚构扩充。仍存在部分记录无标题/无摘要（8007-7724=283 无标题；8007-7187=820 无摘要），页面/API 必须如实返回 abstract_available/fulltext_available。

## 3. 统一论文数据契约

表（scholar.db）：
- `scholar_paper`：paper_id, title, title_zh, abstract, authors, affiliations, journal, published_at, online_at, volume_issue, doi, pmid, pmcid, openalex_id, semantic_scholar_id, other_ids_json, sources_json, fulltext_status, open_access, citation_count, citation_source, study_type, research_objects, keywords, products, companies, version, retraction_status, verified_at, licence, paper_url, abstract_source, fulltext_chars, updated_at。
- `scholar_identifier(id_type, id_value, paper_id)`：pmcid/pmid/doi/openalex 标识符索引。
- `scholar_fts` FTS5：paper_id, title, title_zh, abstract, authors, affiliations, journal, keywords, products, companies, body；unicode61 remove_diacritics；BM25 列权重 title 10/abstract 6/products 5/journal 1.5/body 1 等。
- `scholar_meta(key,value)`：索引统计元数据。

身份/版本规则：
- PMC 用 PMCID 作为 paper_id；预印本用 `doi:<lowercase-doi>`；同 DOI 合并；不按标题相似自动合并。
- sources_json 保留 paper_meta/paper_abstract/paper_field/paper_device_link/pmc_json/pmc_fulltext/preprint 等；fulltext_status 区分 archived/json_sections/metadata_only；study_type 区分 preprint/论文/其他。
- 撤稿/更正字段当前为 retraction_status=unknown（未接入 Retraction Watch 等源），不得声称已核实无撤稿；引用次数 current 本地为 0、外部 OpenAlex/Crossref 返回时标注 citation_source。

## 4. API 契约（/api/scholar）

### GET /api/scholar/search
参数：q(必填,≤500), limit(1-50, default 20), scope=local|external|both (default local), sort=relevance|date|citations (default relevance)。
行为：
- scope=local：本地 FTS5，返回 query/language/expanded(groups/expanded_terms/concepts/notes/identifier)/total/results/status/index/timing_ms；显式 PMID/PMCID/DOI 本地无记录时自动用 PubMed+Europe PMC 回退并标注 origin/external_fallback=true（普通自然语言查询不发送外部）。
- scope=external/both：逐源隔离，返回每源 status/total/error；失败源 status=error、total=null，绝不显示为 0 篇。
- 每条结果：paper_id/title/journal/published_at/authors/doi/pmid/pmcid/abstract_available/fulltext_available/open_access/sources/origin/score/match_reasons/matched_terms/snippet/paper_url 等。
- expanded 示例：脉冲电场消融 → groups [[pulsed field ablation, pulsed-field ablation, pfa]]，notes 说明 PFA 语境；US/RF/CT/AI 不无条件扩展。

### GET /api/scholar/paper?id=...
支持 PMCID/PMID/DOI/paper_id；本地无记录 scope=external 时用多源搜索。返回 404 not_found（本地）与 503 local_index_missing 区分。

### GET /api/scholar/similar?id=...&limit=20&include_external=true
返回 paper（本地详情，可为 null）、local（本地标题/摘要相似候选，reason=local_title_abstract_similarity）、external.pubmed_elink（ELink neighbor_score，总候选数 total/elink_count、candidates、带 title/journal/reason 的前 limit 条）、status/overall_status。
- 首验收：id=40412875 → PubMed ELink total=100，前 5 候选 PMID：41985549、39694575、39515496、39694307、41653174；每条 reason=pubmed_elink:pubmed_pubmed:neighbor_score，不把主题相似伪装成产品证据。

### GET /api/scholar/stats
返回真实索引统计（total/with_title/with_abstract/with_fulltext/with_pmid/with_pmcid/with_doi/built_at/enriched_at）。

## 5. 查询理解与检索实现

- `scholar_terms.py`：中英文概念组（PFA、FARAWAVE、血氧/PPG、运动伪影、低灌注、呼吸机/人机不同步、麻醉深度、无创血压、电极、超声刀/热损伤、吻合器/吻合口漏、患者监护、心电、超声、微创、临床验证、可靠性、信号处理、医疗材料、影像算法、传感器、飞利浦等）；最长触发匹配优先；残余 token 作为独立 AND 组；数字单位变体 31mm→31 mm/31-mm；支持标识符与排除词。
- 本地搜索：FTS5 MATCH，概念组内 OR、组间 AND，BM25 + 标题命中加分；结果附可解释匹配字段（title/abstract/metadata/fulltext）。
- 外部适配器：`scholar_external.py`
  - PubMed ESearch（布尔/字段查询）→ ESummary（文献元数据）；EFetch（摘要 XML）；ELink（相似/PMCID 转换）。
  - Europe PMC search（lite）；OpenAlex Works（含 inverted abstract 重建）；Crossref works（DOI/书目）。
  - 12s 超时、一次重试、1h 文件缓存（/srv/medradar/data/radar/cache/scholar）、逐源 status 隔离；无 API key；使用通用联系 contact@medradar.icu，不写 Founder 个人邮箱，不写任何密钥。
- 生产实测（2026-12-20 12:35-12:40 CST，medradar.icu）：
  - 18 组本地查询全部有真实结果：
    脉冲电场消融84、PFA84、pulsed field ablation84、FARAWAVE21、FARAWAVE 31mm5、脉冲电场消融 电极29、血氧运动伪影44、PPG motion artifact44、低灌注血氧16、无创连续血压75、呼吸机人机不同步58、麻醉深度监测123、飞利浦监护仪62、超声刀热损伤10、吻合器吻合口漏53、PMID 40412875=1（外部回退）、PMCID PMC13713206=1、DOI 10.19102/icrm.2026.17096=1。
  - 本地耗时：冷请求约 3.8–6.4s，热请求多数 0.18–1.8s，DOI 查询偶发 9.3s；需后续缓存/预热优化。
  - 组合多源实测 `pulsed field ablation FARAWAVE`（limit=3, scope=both）：local 21；PubMed 175；Europe PMC 804；Crossref 1,474,408（宽泛书目匹配）；OpenAlex 当前 429 Too Many Requests → status=error；整体 partial，不把 OpenAlex 失败显示为 0 篇。
  - ELink 与外部计数为单时点真实响应，不可写死为固定期望。

## 6. 工程交接（给工程建设 Agent / 技术整合 Agent）

前端接入（工程 Agent）：
1. 新建/复用 /scholar 页面；首页搜索框提供“本地索引/公开外部/两者”范围选择；默认本地，外部检索必须用户显式选择，不把企业未公开研发问题/机密项目词默认发给第三方。
2. 调 GET /api/scholar/search；展示 expanded_terms/concepts/notes 让用户看到实际扩展词；显示本地/外部来源徽标；展示 total 与耗时、各源 status；错误源显示“来源不可用/限流”，不要显示“0 篇”。
3. 论文详情用 /api/scholar/paper?id=...；相似论文用 /api/scholar/similar?id=...；固定链接 /paper?id=<paper_id> 与 Scholar paper_id 兼容（PMC/PMID/DOI）。
4. 搜索入口文案与 /paper 候选区可改进：当前 /paper?id=PFA 仍显示“没有这篇论文：PFA”的旧标题，应改成“未找到编号 PFA 的论文，以下为相关候选”。
5. 移动端与缓存策略由工程 Agent 处理，页面可加短 TTL 缓存；外部源结果异步补充时保留本地结果。

技术整合 Agent：
- 将 Scholar paper 与产品/公司/专利/临床试验关联：当前 paper_device_link 仅 105 条、paper_brand_link 37 条，需在统一 paper_id 上补关联，并在结果中区分“论文提到品牌”与“论文直接研究该产品”。
- 生产发布验收：把 /api/scholar 纳入发布清单；确认 alpha_gate 白名单（已修复）；持续监控 OpenAlex 429、Europe PMC/PubMed 限流与缓存命中。
- 许可证边界：仅存储检索用文本与短摘要；不把归档全文整篇重新发布；引用与链接回官方来源（PMC/DOI/PubMed）；遵守各来源 robots/条款与速率，不抓取付费/受限页面。

## 7. 已知限制与下一步

1. 本地论文无标题 283 篇、无摘要 820 篇；补全需继续真实抓取 + 标注来源，禁止占位。
2. 预印本统一实体 505 条 JSON，但 paper_meta 预印本仅 222，仍存在映射/版本核验缺口；正式论文/预印本/撤稿版本字段尚未全部接入。
3. OpenAlex 429 需进一步加 polite pool 参数/退避与异步补齐；跨境延迟待优化。
4. 本地仅有 5,983 TXT 全文（其余 1,519 PMC 元数据无全文），全文检索范围需在页面标出。
5. 引用关系、共同参考文献、Semantic Scholar Recommendations（P1）尚未接入；当前相似主路径 PubMed ELink + 本地标题/摘要相似。
6. 本地索引重建需同步重启/热加载脚本；下一步把 build_scholar_index 纳入定时任务并做 1,000 次请求压测。


## 8. Reader pages live (2026-12-20)

- Added server-rendered `/scholar` (q, scope=local|external|both, sort=relevance|date|citations) and `/scholar/similar?id=...` pages via PR #1842; mounted in product app and added to alpha allowlist.
- Public verified: `/scholar` 200, `/scholar?q=PFA` 200, `/scholar?q=FARAWAVE%2031mm` 200, `/scholar/similar?id=40412875` 200 (ELink 100 candidates, shows 20).
- `/scholar` defaults to local index; external only on explicit scope selection; source failures shown as unavailable/partial.
- `/paper?id=PFA` now returns 5 Scholar candidates; its heading wording remains to be polished by engineering frontend agent.


## 9. Round 5 enrichment & pagination (2026-12-20)

- Added tools/ops/enrich_scholar_missing_metadata.py (Europe PMC batched core query) and ran production backfill: requested 352 PMCID records with missing title/abstract; added 152 titles, 42 abstracts; marked 8 retracted_notice and 64 correction_notice; 0 request errors.
- Updated live index stats: total 8007, with_title 7876, with_abstract 7229, with_fulltext 5983, with_pmid 5972, with_pmcid 6135, with_doi 6350.
- /api/scholar/search now accepts offset (0..500) alongside limit, returns offset/limit/next_offset; local/both scope pages via wrapper slice.
- Note: 131 no-title PMC records remain without title from Europe PMC; 820->778 no-abstract records remain (some corrections/editorials genuinely lack abstract). Fulltext/abstract availability is explicitly returned per record.


## 10. Round 7 paper relations (2026-12-20)

- Added /api/scholar/relations?id=... and /scholar/relations page: Europe PMC citations/references, local linked products/companies, local patent/trial matching by linked company/brand with explicit coverage notes.
- Production check PMID 40412875: citations=1 (real Europe PMC record), references=0, patents/trials no_link_term; PMC13668056 after link refresh: products FARAPULSE, companies Boston Scientific, patents 50, trials 550 (company/brand-level local coverage, not complete patent/trial search).
- Added tools/ops/refresh_scholar_links.py to refresh scholar_paper/FTS products/companies from paper_device_link by paper_id/pmid/doi; production refreshed 3 rows (links_source_keys=104).
- /answer paper lane full-results link now targets /scholar?q=...; /scholar/relations added to alpha allowlist.


## 11. SCHOLAR-001A-2 operations (2026-12-20)

- Added bounded backup retention (--keep-backups, default 2) to rebuild_scholar_index.py to avoid filling disk with 313MB daily backups.
- Added deploy/systemd/medradar-scholar-rebuild.{service,timer}: nightly 05:40 local, persistent, Nice=10; script builds atomically and keeps old index on failure.
- Expected scheduling is on tc systemd; verify via systemctl list-timers and medradar-scholar-rebuild.timer.
