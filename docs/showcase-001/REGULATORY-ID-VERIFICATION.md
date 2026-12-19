# SHOWCASE-001 · 监管/试验编号全量存在性核验记录

核验时间：2026-12-19 12:05 CST（服务器/外部查询时间约 UTC 04:05）。
核验对象：`medradar/radar/library_data/manifest.json` 36 份报告的 `regulatory_ids` 字段。

## 结果
- 唯一编号总数：**155**。
- FDA 510(k) K 号：openFDA `device/510k.json?search=k_number:<id>&limit=1` —— 全部查到。
- FDA PMA P 号：openFDA `device/pma.json?search=pma_number:<id>&limit=1` —— 全部查到。
- ClinicalTrials.gov NCT：v2 API `studies/<id>?fields=NCTId,BriefTitle,OverallStatus` —— 24/24 查到。
- De Novo DEN：openFDA `device/510k.json?search=k_number:DEN250068&limit=1` 返回 OTTAVA Robotic Surgical System，2026-07-21。
- 未发现 404/缺失编号；**未核验**每个编号与报告具体语句、型号描述、数字、图表或结论的逐条一致性；也未核验 manifest 来源 URL 全部有效。

## 方法
- K/P 以 HTTP 200 且 `results[0].k_number`/`pma_number` 存在为通过；NCT 以 HTTP 200 且返回 study JSON 为通过；DEN 以 openFDA 返回匹配 `k_number` 为通过。
- 查询用户代理：MedRadar-Showcase-Audit/1.0；只使用公开只读接口。

## 按报告分布
| 报告 | regulatory_ids 条数 | K | P | NCT | DEN |
|---|---:|---:|---:|---:|---:|
| A01 | 8 | 8 | 0 | 0 | 0 |
| A02 | 6 | 4 | 0 | 2 | 0 |
| A03 | 5 | 3 | 1 | 1 | 0 |
| A04 | 8 | 7 | 0 | 1 | 0 |
| A05 | 6 | 6 | 0 | 0 | 0 |
| A06 | 6 | 4 | 2 | 0 | 0 |
| B01 | 4 | 0 | 2 | 2 | 0 |
| B02 | 20 | 15 | 2 | 3 | 0 |
| B03 | 15 | 11 | 2 | 2 | 0 |
| B04 | 3 | 0 | 2 | 1 | 0 |
| B05 | 4 | 1 | 1 | 2 | 0 |
| B06 | 3 | 0 | 2 | 1 | 0 |
| B07 | 6 | 0 | 2 | 4 | 0 |
| B08 | 7 | 0 | 6 | 1 | 0 |
| B09 | 10 | 9 | 0 | 1 | 0 |
| B10 | 8 | 0 | 6 | 2 | 0 |
| D01 | 5 | 5 | 0 | 0 | 0 |
| D02 | 6 | 6 | 0 | 0 | 0 |
| D03 | 4 | 4 | 0 | 0 | 0 |
| D04 | 4 | 4 | 0 | 0 | 0 |
| D05 | 2 | 2 | 0 | 0 | 0 |
| D06 | 1 | 0 | 1 | 0 | 0 |
| D07 | 6 | 6 | 0 | 0 | 0 |
| D08 | 3 | 2 | 1 | 0 | 0 |
| D09 | 1 | 1 | 0 | 0 | 0 |
| D10 | 3 | 2 | 1 | 0 | 0 |
| E01 | 1 | 0 | 1 | 0 | 0 |
| E02 | 0 | 0 | 0 | 0 | 0 |
| E03 | 1 | 0 | 1 | 0 | 0 |
| E04 | 1 | 0 | 0 | 0 | 1 |
| E05 | 0 | 0 | 0 | 0 | 0 |
| E06 | 0 | 0 | 0 | 0 | 0 |
| E07 | 0 | 0 | 0 | 0 | 0 |
| E08 | 1 | 0 | 1 | 0 | 0 |
| E09 | 3 | 1 | 0 | 1 | 1 |
| E10 | 1 | 0 | 0 | 0 | 1 |

## 注意
- 这是「编号存在性」全量核验（155/155），不是「36 份报告内容全量核验」。报告中的产品代际、参数、临床结论、来源引句和图表仍需逐项核验。