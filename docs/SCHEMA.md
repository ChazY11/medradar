# MedRadar 数据契约（Data Contract v1）

`medradar analyze` 把 SQLite 里的事实表算成 **一个 JSON 文件**（默认 `out/metrics.json`）。
下游的看板、中文报告、模拟交易全部只读这个文件 + 事件表，互不耦合。

> 规则：**任何字段的语义改动都必须先改这份文档再改代码**。这是四个人并行开发不打架的前提。

## 1. `out/metrics.json` 顶层

```jsonc
{
  "meta": {
    "generated_at": "2026-10-31T02:10:00Z",   // UTC ISO
    "db": "data/medradar.sqlite",
    "window":  {"start": "2024-11-01", "end": "2026-10-31", "quarters": 8},
    "baseline":{"start": "2021-11-01", "end": "2024-10-31", "quarters": 20},
    "counts": {...},                          // 事件表各 kind 的条数
    "data_status": {                          // 哪些数据源真的加载了
      "device": "ok", "drug": "ok", "trials": "ok",
      "nmpa": "unavailable|demo|loaded", "prices": "ok|partial|missing"
    },
    "request_stats": {"requests": 123, "cache_hits": 900}
  },
  "device": {...},
  "drug": {...},
  "cn_gap": [...],
  "signals": [...],
  "alerts": {...},
  "timestamps": {...},                        // 时间质量与交易排除数（§9）
  "products": {...},                          // 产品族与新品雷达（§10，可选）
  "replay": {...},                            // 回放研究（§11，可选）
  "research": {...},                          // 样本划分/多重检验/生存偏差（§12，可选）
  "trading": {...}                            // 可选，只有跑 trade 时才有
}
```

## 9. `timestamps`（时间质量）

```jsonc
{
  "by_quality": {"datetime": 0, "date": 83578, "estimated": 0, "unknown": 0},
  "excluded_from_trading": 0,
  "exclusion_reasons": {"missing_public_timestamp": 0, "estimated_public_timestamp": 0},
  "policy": "只使用真实 available_at 且 quality=datetime/date；estimated/unknown 仅用于描述性分析"
}
```

## 10. `products`（产品级情报，可选）

```jsonc
{
  "families": [{"family_id","name_zh","name_en","recent","thi","prob_up","companies","new_entrants_12m","first_seen"}],
  "new_products": [{"date","company_zh","family_zh","code","device_name_zh","definition_zh","k_number","url"}],
  "company_portfolio": [{"company_zh","top_families":[["family_zh", 0.42]],"js_shift":0.11}],
  "coverage": {"families": 180, "top20_event_share": 0.56, "classified_event_share": 0.84}
}
```

## 11. `replay`（回放研究，可选）

```jsonc
{
  "status": "ok",
  "window": {"start": "2026-10-20", "end": "2026-10-30"},
  "steps": [{"t":"2026-10-29T13:45:00-04:00","ticker":"MRK","event_zh":"FDA 批准",
             "decision":"BUY","fill_price":88.4,"shares":56.0,
             "outcome_1d":0.01,"outcome_5d":null,"outcome_20d":null,"url":"https://www.sec.gov/..."}],
  "summary_by_cost": {"10": {"total_return":0.03,"max_drawdown":-0.02,"trades":4},
                      "25": {...}, "50": {...}},
  "assumptions_url": "docs/ASSUMPTIONS.md"
}
```

## 12. `research`（研究元信息，可选）

```jsonc
{
  "sample_split": {"dev":{"start":"2016-01-01","end":"2023-12-31"},
                   "validation":{"start":"2024-01-01","end":"2025-06-30"},
                   "holdout":{"start":"2025-07-01","end":"2026-10-30"}},
  "multiple_testing": {"method":"holm","raw_p":[...],"adjusted_p":[...],"n_tests":20},
  "survivorship": {"flagged": 37, "note": "退市/并购标的单独标注，未从样本中剔除"}
}
```

## 2. `device`

```jsonc
{
  "tracks": [{
    "track_id": "ep_pfa",
    "name_zh": "电生理与脉冲场消融",
    "name_en": "Electrophysiology / PFA",
    "recent": 42,                 // 窗口内事件数
    "recent_per_q": 5.25,         // 每季度速率
    "baseline_per_q": 1.10,       // 基线每季度速率
    "thi": 4.8,                   // 热度指数 = 收缩后近期速率 / 基线速率
    "prob_up": 0.997,             // P(真实速率 > 基线速率)
    "ci": [3.1, 6.9],             // thi 的 95% 后验区间
    "major_share_recent": 0.55,   // 大厂在窗口内占比
    "major_share_base": 0.40,
    "new_entrants_12m": 7,        // 12个月内首次进入该赛道的公司数
    "recalls_recent": 1
  }],
  "companies": [{
    "key": "medtronic", "name_zh": "美敦力", "ticker": "MDT",
    "recent": 18, "recent_per_q": 2.25, "baseline_per_q": 2.05,
    "thi": 1.1, "prob_up": 0.58, "ci": [0.7, 1.5],
    "top_tracks": [["spine", 0.22], ["cardiac_rhythm", 0.18]],
    "novelty_12m": 3,             // 12个月内首次出现的产品码个数
    "recalls_recent": 2
  }],
  "migration": [{                 // 结构迁移，按 |delta| 降序
    "key": "intuitive_surgical", "name_zh": "直觉外科", "track_id": "surgical_robotics",
    "track_zh": "手术机器人", "share_recent": 0.35, "share_base": 0.12,
    "delta": 0.23, "js": 0.11
  }],
  "firstseen": [{                 // 首次出现清单（近 90 天）
    "event_date": "2026-10-20", "key": "medtronic", "name_zh": "美敦力",
    "track_id": "ep_pfa", "track_zh": "电生理与脉冲场消融",
    "product_code": "OAD", "device_name": "Pulsed Field Ablation System",
    "title": "…", "event_id": "…"
  }],
  "recalls": [{                   // 召回聚集
    "key": "philips", "name_zh": "飞利浦", "recent": 3,
    "baseline_per_q": 0.5, "reason_top": "Software"
  }]
}
```

## 3. `drug`

```jsonc
{
  "approvals": [{                 // NDA/BLA 原始批准
    "key": "lilly", "name_zh": "礼来", "ticker": "LLY",
    "recent": 5, "recent_per_q": 0.63, "baseline_per_q": 0.40,
    "thi": 1.6, "prob_up": 0.84, "nme_recent": 2
  }],
  "areas": [{ "track_id": "t_cardiometabolic", "name_zh": "心血管代谢（含GLP-1）",
              "recent": 31, "thi": 1.9, "prob_up": 0.95 }],
  "trials": [{                    // 试验启动
    "key": "lilly", "name_zh": "礼来",
    "starts_recent": 24, "recent_per_q": 3.0, "baseline_per_q": 2.1,
    "phase_mix": {"PHASE1": 0.4, "PHASE2": 0.3, "PHASE3": 0.3},
    "thi": 1.4
  }]
}
```

## 4. `cn_gap`（中国空白度）

美国某赛道近 24 个月事件数 vs 已加载的中国注册证数，按赛道对齐：

```jsonc
[{
  "track_id": "ep_pfa", "name_zh": "电生理与脉冲场消融",
  "us_recent": 42, "cn_count": 0,
  "us_share": 0.08, "cn_share": 0.00,
  "gap_index": 0.08,              // us_share - cn_share，>0 表示美国领先/国内空白
  "cn_data_status": "unavailable" // unavailable | demo | loaded
}]
```

**诚实原则**：没有中国数据时 `cn_count`/`cn_share` 为 `null`，`cn_data_status="unavailable"`，
报告里必须写明"中国空白度不可用（NMPA 数据未加载）"，**不允许**用 0 冒充真实空白。

## 5. `signals`（喂给模拟交易）

```jsonc
[{
  "signal_id": "9f2…",
  "event_id": "…",
  "signal_date": "2026-10-21",   // 最早可公开获知的日期（用于避免前视偏差）
  "company_key": "medtronic", "ticker": "MDT", "name_zh": "美敦力",
  "kind": "device_new_track|device_novel_code|drug_approval|trial_start|recall_cluster",
  "direction": 1,                 // +1 做多候选 / -1 做空候选
  "score": 0.72,                  // 0..1 置信度
  "track_id": "ep_pfa",
  "reason_zh": "首次进入脉冲场消融赛道"
}]
```

## 6. SQLite 事实表（采集层契约）

所有采集器只写 `events` 表，字段固定：

| 字段 | 说明 |
|---|---|
| `event_id` | 确定性哈希，重复采集幂等 |
| `source` | `openfda_device_510k` / `openfda_device_pma` / `openfda_device_recall` / `openfda_drug_drugsfda` / `openfda_drug_enforcement` / `ctgov` / `fda_advisory_committee` / `sec_edgar_8k` / `nmpa` |
| `kind` | `510k` / `pma` / `device_recall` / `drug_approval` / `drug_recall` / `trial` / `advisory_committee` / `8k_catalyst` / `nmpa_registration` |
| `event_date` | **事件发生日**（决策日/批准日/试验首次登记日），用于窗口统计 |
| `published_at` | 来源公开发布时间；没有该字段时不允许用决定日补齐 |
| `first_seen_at` | MedRadar 首次采集到该记录的时间 |
| `available_at` | **回测允许使用的时间**（默认等于真实 `published_at`，不回退 `event_date`） |
| `timestamp_quality` | `datetime` / `date` / `estimated` / `unknown`；只有前两者可进入交易研究 |
| `as_of` | 该数据的采集日期（point-in-time 标记） |
| `company_key` | 由 `CompanyRegistry.resolve()` 得出，未匹配为 `NULL` |
| `applicant_raw` | 原始公司名（永远保留，方便人工复核漏检） |
| `track_id` | 由 `TrackRegistry` 得出 |
| `product_code` | 器械产品码；药品为 NULL |
| `title` / `summary` | 人读摘要（中文报告直接用） |
| `payload` | 原始 JSON（截断），用于复核 |

`kind` 取值同时决定 `signals` 生成规则，新增 kind 必须同步更新 §5。

### 6.1 时间语义（研究级）

| 列 | 含义 | 谁可以读 |
|---|---|---|
| `event_date` | 事件发生的日期 | 统计分析窗口（行业趋势） |
| `published_at` | 来源公开发布时间 | 展示、审计 |
| `first_seen_at` | 系统首次采集时间 | 数据健康度 |
| `available_at` | 回测可用时间 | **只有交易/回放** |
| `timestamp_quality` | 精度等级 | 交易过滤器 |

规则：**交易研究必须使用真实 `available_at`，且 `timestamp_quality` 只能是 `datetime`/`date`**。
缺失、`estimated`、`unknown` 的记录只能进入行业分析，分别计入
`metrics.timestamps.exclusion_reasons` 与 `excluded_from_trading`，不得静默丢弃。
旧数据库中由 `event_date` 回填的 `estimated` 时间同样不可交易。

## 7. `trading`（模拟研究，可选）

`medradar trade` 写出 `out/trading.json`，`analyze` 若发现该文件会嵌入 `metrics["trading"]`，
报告据此渲染模拟盘面板。所有比率用小数（`0.12` 而非 `12%` 字符串）。

```jsonc
{
  "meta": {"generated_at": "ISO", "capital": 100000.0, "signal_kind": null,
           "engine": "long_only_v1",
           "disclaimer_zh": "模拟研究，非投资建议；未建模做空借券费与并购逼平。"},
  "summary": {"total_return": 0.12, "max_drawdown": -0.08, "win_rate": 0.55,
              "trades": 42, "avg_trade_return": 0.021, "sharpe": 0.9,
              "benchmark": "SPY", "start": "2024-01-02", "end": "2026-10-30"},
  "equity_curve": [{"date": "2024-01-02", "equity": 100000.0}],
  "attribution": [{"kind": "device_novel_code", "trades": 12,
                   "avg_return": 0.03, "total_pnl": 1200.0}],
  "event_study": {
    "benchmark": "SPY",
    "horizons": {"1": {"n": 42, "mean_ar": 0.004, "median_ar": 0.002,
                        "t": 0.9, "ci95": [-0.004, 0.012], "hit_rate": 0.52}},
    "curve": [{"t": -5, "ar": 0.0}]
  },
  "trades": [{"ticker": "MDT", "entry_date": "2025-01-06", "entry_price": 88.1,
              "exit_date": "2025-04-01", "exit_price": 92.4, "ret": 0.048,
              "pnl": 240.0, "reason": "time_exit"}]
}
```

`event_study.horizons` 的键是字符串 `"1"/"5"/"20"/"60"`；`curve[].t` 是相对信号日的
交易日偏移（负数 = 事件前）。数据不足时仍写该文件，`meta.status = "insufficient_data"`。

### 7.1 字段权威定义（2026-10-31 定稿）

`trading.json` 由 `paper.run_paper` 写出，**必须**包含以下键（可多不可少）：

| 键 | 类型 | 说明 |
|---|---|---|
| `status` | str | `ok` / `insufficient_data` |
| `as_of` | str | 数据截止日 |
| `meta` | obj | `generated_at` / `capital` / `signal_kind` / `engine` / `disclaimer_zh` |
| `method` | obj | 入场/持有/止损/仓位/成本/多空规则，可审计 |
| `summary` | obj | `total_return` / `final_equity` / `max_drawdown`(负) / `win_rate` / `avg_trade_return` / `sharpe` / `n_trades` / `n_signals` / `benchmark` / `start` / `end` |
| `equity_curve` | list | 按日期升序 `{"date","equity",...}`，周采样即可，但首末点必须有 |
| `by_kind` | obj | 按信号类型归因 |
| `attribution` | list | `by_kind` 的平表镜像：`{"kind","trades","avg_return","total_pnl"}` |
| `event_study` | obj | `{"benchmark","horizons":{str:{n,mean_ar,median_ar,t,ci95,hit_rate}},"curve":[{"t","ar"}]}` |
| `trades` | list | 成交明细（`reason`：`time_exit` / `stop` / `end`） |
| `benchmark` | obj | 基准同期收益（如有） |
| `disclaimer_zh` | str | 免责声明 |

兼容别名：`summary.trades` = `summary.n_trades` 的数值别名（两者语义都是**笔数**，与顶层
`trades` 成交列表无关）。报告渲染以 `summary` + `equity_curve` 为核心，其余为增强项。

### 7.2 案例事件研究的异常收益审计

`cases.event_study_summary()` 顶层增加 `audit`：

```jsonc
{"audit": {"extreme_threshold_abs_abnormal_return": 1.0,
           "flagged_observations": 2, "excluded_from_inference": 2,
           "flagged_cases": [{"case_id":"case-…", "ticker":"AAA", "date":"2024-01-01",
                              "horizon_days":20, "abnormal_return":45.2,
                              "review":"check adjusted prices, splits, ticker mapping and corporate actions"}]}}
```

每个 `category × horizon` 同时暴露 `raw_n`、`n`、`extreme_n`、`excluded_n`、
`unfiltered_raw_mean`、审计后 `raw_mean` 与缩尾后 `mean`。绝对超额收益 >100% 的观测退出推断样本，
但原始均值和案例审计信息保留，不能用缩尾掩盖价格/ticker/公司行动问题。

### 7.3 `frontier.json`（前沿事件流）

`medradar frontier` 固定输出 `schema="medradar.frontier.v1"`：

| 键 | 内容 |
|---|---|
| `events[]` | `event_id` / `date` / `stage` / `domain` / `track_id` / `source` / `url` / `timestamp_quality` / `documents` |
| `summary` | 按阶段、领域统计，以及公开材料数和未分类数 |
| `coverage` | 配置赛道数、领域数和活跃赛道 |
| `sources` | FDA AdCom、ClinicalTrials.gov、SEC 官方入口 |
| `capabilities` | `public_pre_decision_signals=true`；`pending_510k_pma_monitoring=false` 及原因 |

`stage` 只允许 `advisory_committee` / `clinical_trial` / `pre_submission` / `designation`。
`domain` 来自赛道配置的显式字段，例如 `life_support` / `ivd` / `brain_computer`。

## 8. 实时层表（`medradar live`）

实时层与批处理共用同一个 SQLite，但写入独立的事实表，互不干扰。

| 表 | 关键字段 | 说明 |
|---|---|---|
| `live_alerts` | `alert_id`(PK) `source` `kind` `ticker` `direction` `score` `headline` `url` `event_time` `detected_at` | 秒级催化剂告警；`alert_id` 确定性去重 |
| `paper_orders` | `order_id`(PK) `alert_id` `ticker` `side` `qty` `fill_price` `quote_time` `slippage_bps` `status` | 模拟成交；`fill_price` = 真实报价 ± 滑点 |
| `positions` | `ticker`(PK) `qty` `avg_price` `opened_at` `track_id` `last_price` `market_value` `unrealized_pnl` `status` | 持仓，按最新真实报价重估 |
| `live_equity` | `ts`(PK) `cash` `market_value` `equity` `n_positions` `note` | 每分钟净值点，`note` 记录回撤 |
| `llm_verdicts` | `content_hash`(PK) `model` `verdict` `created_at` | LLM 判定缓存，`content_hash = sha1(prompt版本|模型|标题|正文前24k)` |

`llm_verdicts.verdict` 是 `medradar/llm.py` 校验后的 JSON：

```jsonc
{"direction": 1, "materiality": 0.82, "confidence": 0.9, "catalyst_type": "approval",
 "asset": "Keytruda", "indication": "first-line NSCLC", "is_pivotal": true,
 "revenue_relevance": "high", "evidence_quotes": ["逐字引用"], "rationale_zh": "…",
 "judge": "llm:deepseek-chat"}   // 或 "heuristic(no-llm-key)" / "heuristic(budget-exhausted)"
```

**仓位契约**：`qty = size_order(cash, equity, price, track_exposure, params, materiality)`，
其中 `scale = clamp(materiality, 0.2, 1.0)`，作用于单票 5% 上限。`catalyst_type == "earnings"`
的告警不进交易；`payload.backfill = true` 的回填告警永不成交。

规则：仅做多；单票 ≤5% 权益、单赛道 ≤25%；`--stop-loss -0.20`；`--max-hold-days 84`（≈60 个
交易日）。`payload.backfill = true` 的回填告警**永不成交**（用今天价格成交一周前的催化剂属于前视偏差）。

延迟事实（实测 2026‑10‑31）：EDGAR 8-K 秒级；FDA 新闻 RSS 滞后数天；CT.gov 小时级；
openFDA 器械 12 天；FDA 在审队列不存在公开数据。**实时层不承诺"提前知道审批中"。**
