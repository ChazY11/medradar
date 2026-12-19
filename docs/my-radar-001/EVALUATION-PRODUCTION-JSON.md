# MY-RADAR-001A · 生产 daily JSON 实际字段评估

> 来源：生产 `/srv/medradar/data/radar/daily` 的只读副本，2026-12-05 至 2026-12-19 共 15 个每日 JSON 文件；与前几轮 HTML 解析样本不同，本评估直接使用生产 JSON 实际字段（company/product_code/sources/analysis/unknown 等），更接近工程侧真实输入。

## 1. 数据与字段覆盖

- 每日 JSON 文件：**15 个**（12-05 至 12-19）
- 输入行：**622 行**
- 唯一事件：**256 个**
- 跨日重复行：**366 行**，重复率 **58.84%**
- 行级字段覆盖：`company` **490/622**；`product_code` **164/622**；`summary` **620/622**；`source_url` **622/622**
- 说明：实际 JSON 比公开 HTML 多出部分字段/行（HTML 解析为 603 行/244 唯一）；以生产 JSON 评估作为工程接入的权威基线。

## 2. 原型覆盖与事件分布（唯一事件 256）

| 指标 | 覆盖率 |
|---|---:|
| 企业直接命中（扩充企业主表后） | 0.2812 |
| 企业任意匹配（扩充后） | 0.3242 |
| 领域原文明确 | 0.25 |
| 技术原文明确 | 0.0703 |
| 产品家族解析 | 0.1289 |
| 标准事件类型非 other | 0.9375 |
| 未分类 other | 0.0625 |

事件类型分布（唯一事件）：`{"acquisition":7,"regulatory_clearance_other":3,"regulatory_change_other":24,"fda_510k_clearance":31,"financing":7,"other":16,"financial_report":23,"partnership":2,"clinical_trial_status_change":97,"clinical_trial_results":3,"new_product_launch":1,"product_recall":34,"organization_people_change":5,"paper_publication":1,"guideline_update":1,"manufacturing_change":1}`

说明：企业主表已根据生产 daily 高频商业企业补充到 109 家 canonical 企业（76 家 curated + 自动合并上游 51 家去重；大学/医院/个人未当公司），企业直接命中由 10.94% 提升至 28.12%。产品家族解析依赖生产 `product_code` 字段（164/622 行），因此 12.89% 是实际结构化产品码带来的可用覆盖率，高于 HTML 样本的 0%。

## 3. 八个场景（同一批 daily JSON，去重后 256 事件）

| 场景 | personal | discovery | safety_alerts |
|---|---:|---:|---:|
| s1_patient_monitoring_algorithm | 2 | 0 | 18 |
| s2_anesthesia_mechanical | 4 | 1 | 18 |
| s3_ep_catheter | 12 | 4 | 18 |
| s4_regulatory | 90 | 0 | 18 |
| s5_rd_director | 60 | 4 | 18 |
| s6_single_company_philips | 0 | 0 | 18 |
| s7_technology_only | 2 | 0 | 18 |
| s8_zero_result_strict | 0 | 0 | 18 |

## 4. 复跑

```bash
PYTHONPATH=. python tools/my_radar_evaluate_daily.py <daily-json-dir> --out evaluation.json
```

评估只读；未写生产数据。s6 在窗口内无 Philips 事件，真实 0 结果；s8 极严格无匹配真实 0 结果。

