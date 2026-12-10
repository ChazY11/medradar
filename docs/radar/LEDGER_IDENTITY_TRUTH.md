# 台账身份：两条 id 推导，542,605 行没有父记录的历史

**轮次**：EVOLUTION-002 R1（2026-12-11）
**状态**：已定位、已修写入端、待执行修复（修复工具已写、7 条测试通过）
**一句话**：六个 `scan_*.py` 用自己的公式算 `observation_id`，台账用另一个公式；由此产生的 542,605 行
"变更记录"没有任何观测行，而 `ledger_integrity` 因此永远是 FAIL，且**每批重跑都在增加**。

---

## 一、怎么发现的（不是读文档读出来的）

生产 `medradar-radar-health.service` 是 `failed`，而我此前只看「页面 200」。

```
systemctl --failed
medradar-ocr-summary.service       failed
medradar-radar-health.service      failed
medradar-radar-scheduler.service   failed
```

`radar_health.py --json` 的判定：

```
.state = UNHEALTHY
.layers.product.checks[0].id     = ledger_integrity
.layers.product.checks[0].status = FAIL        ← CRITICAL
.layers.product.checks[0].detail = "The stored history contradicts itself; no derived view can be trusted
                                   until this is explained."
.observed.problems = [ {orphan_versions: 500}, {orphan_changes: 542605} ]
.layers.pipeline.checks[0].observed.sources[1] = openalex: 710 consecutive failed checks
```

## 二、量出来的事实（`/srv/medradar/data/radar/radar.db`，只读查询）

| 表 | 行数 | 其中孤儿 |
| --- | ---: | ---: |
| `observation` | 82,426 | — |
| `observation_change` | 626,629 | **542,605（86.6 %）** |
| `observation_status_history` | 623,674 | **542,605** |
| `observation_version` | 84,504 | **500** |

孤儿行的分布说明它不是长期积累，而是**一次循环**：

```
source                     rows   distinct_obs   distinct_runs   observed_at
usaspending_procurement  405,505          300                1   2026-12-09T23:29 → 2026-12-10T17:43
uspto_patents            137,100          200                1   2026-12-09T23:29 → 2026-12-10T17:43
```

`distinct_runs = 1`，`run_id = reclassify:radar-rules-2026.11.3`，`change_state` 全是 `NEW`，
每个 observation 名下约 **1,352 行**（405,505 / 300）与 **685 行**（137,100 / 200）。

## 三、根因（代码级，两处，缺一不可）

**（1）两套 id 公式。**

```python
# medradar/radar/records.py —— 台账
observation_id = sha256(f"{source}|{source_record_id}")[:32]

# tools/ops/scan_{patents,procurement,cninfo,mhra,health_canada,rss_media}.py —— 直写器
digest        = sha256(f"{source}|{record_id}|{payload}")     # 内容摘要
observation_id = digest[:32]                                  # ← 把摘要当身份
```

实测：**82,426 行里有 1,357 行（1.6 %）携带台账算不出来的 id**：

```
uspto_patents 830 · usaspending_procurement 304 · epo_publication_server 121 · cninfo_announcements 63 ·
mhra_alerts 12 · news_mpo 10 · news_odt 10 · health_canada 3 · news_devicetalks 3 · news_medcity 1
```

**（2）`INSERT OR IGNORE` 把身份决策失败伪装成成功。**

`ledger.record_observation()` 用规范 id 去查，查不到（行在另一个 id 下），于是走插入分支；
插入被 `UNIQUE(source, source_record_id)` 丢弃，**但没人检查 `rowcount`**，随后
version / change / status 三张表都按那个不存在的 id 写了行。下一批同样的 500 条又因为
"没有 mapping" 被选中，再写一遍。**行数随批次数增长，不随事件数增长。**

## 四、修了什么

| 改动 | 位置 |
| --- | --- |
| 身份只有一个定义，六个直写器导入它 | `tools/ops/version_row.py::canonical_observation_id`，六个 `scan_*.py` |
| 插入被丢弃时**报错并回滚**，不再产生孤儿 | `medradar/radar/ledger.py::LedgerIdentityConflict` |
| 迁移工具：先删无父历史、再把 1,357 行移到规范 id、后验证 | `tools/ops/repair_observation_ids.py` |
| 7 条测试固定身份规则、拒绝行为、修复顺序、守卫恢复 | `tests/test_observation_identity_is_source_and_record.py` |

**为什么修复要先删再迁**：孤儿行的父 id 正是迁移后要创建的规范 id。先迁移，542,605 行伪历史就会
"合法地"挂到真观测上。

**为什么工具默认不写**：schema 自己有两类触发器

```
trg_obs_identity_immutable   'observation identity and first_observed_at are immutable'
trg_change_no_delete / trg_version_no_delete / trg_status_no_delete / …
                             '… is append-only: DELETE rejected'
```

修复必须在一笔事务里**暂时**摘掉守卫、做完再装回去（工具会打印装回数量）。这是决定，不是清理：
`DECISIONS.md` 2026-12-11 那条是为它写的，CLI 也要求 `--allow-append-only-rewrite`。

## 五、这与产品价值的关系

`/radar` 与 `/ops` 上任何"我们观察到多少变化"的数字，都建在 `observation_change` 上。
86.6 % 的行没有父记录时，这个数字回答的不是"行业变了多少次"，而是"那个 bug 跑了多少批"。
这正是 `LEARNINGS.md` 里反复出现的形状：**一个数在对错的题目上**。

## 六、还没做

1. 在生产库执行修复（需先备份；备份后 `--apply --i-have-a-backup --allow-append-only-rewrite`）。
2. 修复后 `ledger_integrity` 必须回到 PASS；`radar-health` 的 710 连败源（openalex）是另一件事。
3. `graph.db` 是否也存在同类非规范 id，未查。
