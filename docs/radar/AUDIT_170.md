# 数据源与情报能力审计 · 第 170 轮

按 FOUNDER DIRECTIVE 001 §6：每 10 轮提交一次**数据源与情报能力**审计（不是纯工程审计）。
本轮覆盖第 161–170 轮（S-170…S-178）。所有数字都是 2026-12-09 07:1x 在 `tc` 上读出来的。

---

## 1. 这 10 轮新增的有效来源（4 个，覆盖 3 个网络）

| 来源 | 网络 | 状态 | 兑现的事实 |
|---|---|---|---|
| `mhra_alerts` | C 监管 | OPERATIONAL | 英国 MHRA 安全通告 → **C 网络第一条非美国来源**；11 观测 · 11 事件 · live 1 |
| `health_canada` | C 监管 | OPERATIONAL | 加拿大卫生部器械召回 → C 网络第二条非美国来源；3 观测 · 3 事件 |
| `cninfo_announcements` | A 商业与战略 | OPERATIONAL | 巨潮 A 股公告 → **A 网络第一条中国来源**；61 观测 · 61 事件 · live 5 |
| `news_mpo` / `news_odt` | B 媒体与长尾 | OPERATIONAL | 器械向行业媒体 RSS；各 10 观测 · 10 事件 |

外加一条**已有来源的召回翻倍**：巨潮从 31 条提到 61 条（翻页 + 按公司名检索），覆盖公司 14 → 34 家。

**同时退休一个源**：`news_medcity`（MedCity News）。理由：30 条标题里没有一条是器械新闻，它唯一"通过"筛选的是 `Project Operational` 里 `ct ` 造成的假阳性。

```
python tools/ops/source_registry.py
数据源 28 个 · BLOCKED 2 · CONNECTED 6 · DEGRADED 1 · IMPLEMENTED 1 · OPERATIONAL 18
今天能产出情报的网络 6/6；缺口：无
```

## 2. 六大网络（今天）

```
A  sec_edgar · hkex_news · cninfo_announcements            ← 本轮新增中国来源
B  draeger(BLOCKED) · philips · medtechdive · mdo · prnews · devicetalks · mpo · odt
C  openfda_device/recall/pma/maude/510k · mhra_alerts · health_canada   ← 本轮新增两个非美国
D  crossref · openalex(BLOCKED) · europepmc · pubmed · nih_reporter · preprints
E  uspto_patents
F  usaspending_procurement
```

## 3. 事件库：1,341 条（10 轮前 794 条）

```
patent 400 · procurement_award 300 · regulatory_approval 211 · investment 143
corporate_change 141 · acquisition 73 · safety_event 53 · product_launch 12 · licensing 8

相位  backfill 1,320 · live 21
观测  活跃 67,436（其中 uspto 400 · procurement 300 · cninfo 62 · mhra 11 · mpo 10 · odt 10 · health_canada 3）
      —— 之前写的「799」是只数了小写 `active` 的行，漏掉了老流水线写入的 66,636 行大写 `ACTIVE`（第 180 轮更正）
```

## 4. 发现延迟：这一轮最实质的进展是「能测的比例」

```
监控起点 2026-12-06T17:17 · 此后发布并已发现的披露 15 条 · ≤48h 发现 15 条
带完整时间 1,324 / 1,341（98.7%）   ← 十轮前是 537 / 1,254（57%）
```

十轮前 717 条「算不了延迟」；现在 17 条。做法是**修正两处我自己的错误判断**：

* 专利：授权日**就是**授权文本公开的那天（第 159 轮我判成"不是发布时间"）；
* 采购：改用 FPDS 记录的 `last_modified_date`，并标明它是**下界**（真实公开时刻 ≤ 它）。

各来源的可测延迟（live 才有意义）：

```
来源                      n  live      中位h     最快h   扫描节奏h
cninfo_announcements     61     5    851.02    12.46        —
mhra_alerts              11     1    943.52     4.51        —
sec_edgar               192     0   3798.57    78.58       0.8
uspto_patents           400     0  28746.52  2178.52        —
```

回填中位 3,126 小时（约 130 天）说的是「我们补的课有多老」，不是雷达速度——报告把两件事分节，这是它的意义。

## 5. 覆盖与跨源

```
公司 1,041 家（十轮前 294）· 跨 ≥2 个网络的 6 家
  Boston Scientific   3 个网络 (A,B,C) · 23 条
  Medtronic           2 个 (A,C) · 15 条
  Edwards Lifesciences 2 个 (A,C) · 13 条
  Abbott / Stryker / STAAR  各 2 个
```

跨源仍是短板（6/1,041）。根因不是匹配算法：来源覆盖的人群不同（专利与采购覆盖大量小公司，SEC 只追 24 家大公司）。

## 6. 仍失效的来源（一次性列清）

| 来源 | 事实 | 需要 |
|---|---|---|
| `draeger_official` | 403 Refused，三次换端点带浏览器 UA 全拒 | 代理，或决定放弃 |
| `openalex` | 401 需要凭据；3,122 条历史观测仍在 | 一个免费 API key |
| `openfda_maude` | 400 Bad Request（本轮新出现，3 次） | 下一轮查窗口参数 |
| GDELT | 429 持续（按 IP 限流，"one request every 5 seconds"） | 换出口或降频 |
| NMPA | 412 WAF | 只能靠上市公司公告间接覆盖 |

## 7. 下一轮 10 轮的方向（按劳动分配）

1. **45% 新来源**：`PMDA`（日本，页面 200）或省级药监局（江苏/广东均 200）；GDELT 若解除限流优先接；
2. **25% 事件抽取**：D 网络 `crossref` 14,091 条观测仍 0 事件——先给"论文侧的什么算变化"一个判据；
3. **15% 跨源**：扩 SEC 与港交所的公司面，把 6 家这个数字推上去；收购两侧建边；
4. **10% 来源恢复**：`openfda_maude` 400 先查参数；`draeger`/`openalex` 等决定；
5. **5% 工程维护**：自检红项（`deploy drift`、`number census`、`/ops` basis、`stats parity`、`entry probe`）。

## 8. 证据行（`tools/audit_evidence.py` 读取；2026-12-09 首次实测，2026-12-19 在 tc 复测更新；**2026-12-30 11:04 CST 在 tc 再次只读复测更新**为：申请人 1,130 / 受让人 271 / 检索命中 1,987 / 无正文 559 / 降级 264 / 声明 0；**2026-12-31 05:34 CST 在 tc 再次只读复测更新**为：申请人 1,130 / 受让人 271 / 检索命中 1,987 / 无正文 565 / 降级 298 / 声明 6；历史审计正文其余数字仍为原测量日期口径）

| 证据 | 数 |
|---|---|
| 申请人记录 | 1,130 条 |
| 受让人 | 271 家 |
| 检索命中 | 1,987 条 |
| 「有记录无正文」 | 565 条 |
| 已降级为摘要 | 298 条 |
| 撤稿/撤版声明 | 6 条 |

夜间账本 `nightly.jsonl` 400 行（其中 26 行带请求数；2026-12-31 复测）。

**2026-12-30 11:04 CST 复测说明**：12-19 证据行的降级 371 / 声明 9 已随夜间处理变为 **264 / 0**；增长型计数与「有记录无正文」也有变化（工具对增长型/±20%带内差异会打印但放行）。`tools/audit_evidence.py` 以旧证据行运行时报 `downgraded 报告写 371，实际 264`、`notices 报告写 9，实际 0` 并以 exit 1 失败，因此据实更新本证据表，保留旧值于此说明，不静默改写历史正文。

**2026-12-31 05:34 CST 复测说明**：12-30 证据行的无正文 559 / 降级 264 / 声明 0 经夜间任务后变为 **565 / 298 / 6**（声明数在旧文档中为 0，工具对非零声明不能套用 0 的容差带）。`tools/audit_evidence.py` 以旧证据行运行时报 `notices 报告写 0，实际 6` 并以 exit 1 失败，因此据实更新本证据表与复测日期，旧值保留于此说明，不静默改写历史正文。

这几行是**给工具读的**：`tools/audit_evidence.py` 会把审计引用的数与库、与文件逐项比对。它们随夜间抓取增长（工具按 ±20% 放行），所以引用时必须写实测时刻。

## 9. 这十轮里被实测抓到的三个真问题（都会再犯，记在这里）

1. **用源的身份当记录的身份**：MHRA、Health Canada、RSS 三处各犯一次——同一天/同一 feed 的事件互相覆盖（RSS 一度 10 观测只剩 1 事件）。判据现在是 `IDENTIFYING_ROLES` + 每条记录自己的标识。
2. **「算不了」被当成「没有」**：717 条被算成延迟不可测，其实 700 条算得了。一个不区分"不知道"与"零"的指标会自己骗自己。
3. **在没有完整工作区时跑会重写汇总文件的工具**：`check_licence --write-inventory` 删掉了别人 round 357 的清单条目。回滚并把名单放进代码。
