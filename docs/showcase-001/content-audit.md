# 36 份研究报告结构审计数据（机读内容）

生成时间：2026-12-19 12:15 CST；来源：`radar/library_data/manifest.json` 与 36 份 HTML 链接检查。
2026-12-19 12:15：已在 manifest 为 B/D/E 30 份回填 810 个稳定 source_id（格式 `B01-S01` 等）；现缺号 0/920。来源表由 `library_pages._source_table` 从 manifest 渲染，HTML 正文未直链不等同于来源缺失。

| ID | Track | 来源数 | 缺 source_id | HTML 外链数 | 正文未直链来源数 | structural | 质量标签 |
|---|---|---:|---:|---:|---:|---|---|
| A01 | A | 27 | 0 | 23 | 4 | pass | structural_pass_claim_spotcheck_pending |
| A02 | A | 21 | 0 | 12 | 9 | pass | structural_pass_claim_spotcheck_pending |
| A03 | A | 13 | 0 | 10 | 3 | pass | structural_pass_claim_spotcheck_pending |
| A04 | A | 17 | 0 | 12 | 5 | pass | structural_pass_claim_spotcheck_pending |
| A05 | A | 16 | 0 | 8 | 8 | pass | structural_pass_claim_spotcheck_pending |
| A06 | A | 16 | 0 | 8 | 8 | pass | structural_pass_claim_spotcheck_pending |
| B01 | B | 32 | 0 | 38 | 0 | warn | structural_warn_source_link_check_pending |
| B02 | B | 38 | 0 | 42 | 0 | warn | structural_warn_source_link_check_pending |
| B03 | B | 40 | 0 | 41 | 0 | warn | structural_warn_source_link_check_pending |
| B04 | B | 42 | 0 | 37 | 6 | warn | structural_warn_source_link_check_pending |
| B05 | B | 43 | 0 | 47 | 1 | warn | structural_warn_source_link_check_pending |
| B06 | B | 42 | 0 | 37 | 6 | warn | structural_warn_source_link_check_pending |
| B07 | B | 45 | 0 | 43 | 3 | warn | structural_warn_source_link_check_pending |
| B08 | B | 44 | 0 | 41 | 4 | warn | structural_warn_source_link_check_pending |
| B09 | B | 46 | 0 | 41 | 6 | warn | structural_warn_source_link_check_pending |
| B10 | B | 48 | 0 | 35 | 14 | warn | structural_warn_source_link_check_pending_missing_method |
| D01 | D | 15 | 0 | 14 | 1 | warn | structural_warn |
| D02 | D | 14 | 0 | 12 | 2 | warn | structural_warn |
| D03 | D | 14 | 0 | 11 | 3 | warn | structural_warn |
| D04 | D | 17 | 0 | 13 | 4 | warn | structural_warn |
| D05 | D | 14 | 0 | 12 | 2 | warn | structural_warn |
| D06 | D | 13 | 0 | 12 | 2 | warn | structural_warn |
| D07 | D | 14 | 0 | 13 | 1 | warn | structural_warn |
| D08 | D | 13 | 0 | 13 | 0 | warn | structural_warn |
| D09 | D | 13 | 0 | 11 | 4 | warn | structural_warn |
| D10 | D | 15 | 0 | 13 | 2 | warn | structural_warn |
| E01 | E | 24 | 0 | 19 | 7 | warn | structural_warn |
| E02 | E | 24 | 0 | 20 | 7 | warn | structural_warn |
| E03 | E | 22 | 0 | 14 | 11 | warn | structural_warn |
| E04 | E | 22 | 0 | 21 | 2 | warn | structural_warn |
| E05 | E | 24 | 0 | 17 | 7 | warn | structural_warn |
| E06 | E | 24 | 0 | 15 | 8 | warn | structural_warn |
| E07 | E | 28 | 0 | 20 | 10 | warn | structural_warn |
| E08 | E | 26 | 0 | 24 | 3 | warn | structural_warn |
| E09 | E | 27 | 0 | 19 | 10 | warn | structural_warn |
| E10 | E | 27 | 0 | 17 | 11 | warn | structural_warn |

## 原始 JSON（可复现）

```json
{
  "schema": "showcase-001-content-audit/1",
  "generated_at": "2026-12-19T12:15:00+08:00",
  "summary": {
    "reports": 36,
    "sources": 920,
    "missing_source_id": 0,
    "unlinked_sources": 174
  },
  "reports": [
    {
      "id": "A01",
      "track": "A",
      "title": "GE HealthCare CARESCAPE：从模块化监护仪到可重组临床采集平台",
      "source_count": 27,
      "missing_source_id": 0,
      "html_link_count": 23,
      "unlinked_source_count": 4,
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "partial_independent_verification",
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "verification_scope": "FDA 510(k) 8/8; all 155 regulatory/trial IDs existence checked"
    },
    {
      "id": "A02",
      "track": "A",
      "title": "Masimo SET：运动、低灌注与肤色差异下的无创血氧工程",
      "source_count": 21,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 9,
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "partial_independent_verification",
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "verification_scope": "FDA 510(k) 4/4; all 155 regulatory/trial IDs existence checked"
    },
    {
      "id": "A03",
      "track": "A",
      "title": "GE Aisys CS² / Avance CS²：从数字气体输送到受限闭环麻醉",
      "source_count": 13,
      "missing_source_id": 0,
      "html_link_count": 10,
      "unlinked_source_count": 3,
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "A04",
      "track": "A",
      "title": "Masimo Root / rainbow / Radius：多参数平台、可穿戴与医院自动化生态",
      "source_count": 17,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 5,
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "A05",
      "track": "A",
      "title": "Baxter / Hillrom：智慧病房、EarlySense 非接触监测与 Voalte 护理闭环",
      "source_count": 16,
      "missing_source_id": 0,
      "html_link_count": 8,
      "unlinked_source_count": 8,
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "A06",
      "track": "A",
      "title": "ZOLL：RBW 除颤、Real CPR Help 与院前复苏闭环",
      "source_count": 16,
      "missing_source_id": 0,
      "html_link_count": 8,
      "unlinked_source_count": 8,
      "quality_label": "structural_pass_claim_spotcheck_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "pass",
        "evidence_verified": false,
        "flags": [
          "rebuilt_by_hermes",
          "claim_spotcheck_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B01",
      "track": "B",
      "title": "FARAPULSE 脉冲电场消融系统：五瓣导管、波形平台与产业化门槛",
      "source_count": 32,
      "missing_source_id": 0,
      "html_link_count": 38,
      "unlinked_source_count": 0,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B02",
      "track": "B",
      "title": "Abbott EnSite 三维标测平台：磁电融合、全极信号与开放式工作流",
      "source_count": 38,
      "missing_source_id": 0,
      "html_link_count": 42,
      "unlinked_source_count": 0,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B03",
      "track": "B",
      "title": "Johnson & Johnson CARTO 与电生理技术生态：磁定位、能量闭环与系统间风险",
      "source_count": 40,
      "missing_source_id": 0,
      "html_link_count": 41,
      "unlinked_source_count": 0,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B04",
      "track": "B",
      "title": "Medtronic PulseSelect 与 Affera：固定环单能量和晶格双能量的路线选择",
      "source_count": 42,
      "missing_source_id": 0,
      "html_link_count": 37,
      "unlinked_source_count": 6,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B05",
      "track": "B",
      "title": "Edwards SAPIEN 经导管心脏瓣膜：球囊框架、组织处理与全生命周期管理",
      "source_count": 43,
      "missing_source_id": 0,
      "html_link_count": 47,
      "unlinked_source_count": 1,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B06",
      "track": "B",
      "title": "Abbott MitraClip：夹合机构、瓣叶管理与 TEER 临床证据的边界",
      "source_count": 42,
      "missing_source_id": 0,
      "html_link_count": 37,
      "unlinked_source_count": 6,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B07",
      "track": "B",
      "title": "Boston Scientific WATCHMAN：封堵结构、受控愈合与抗栓净获益",
      "source_count": 45,
      "missing_source_id": 0,
      "html_link_count": 43,
      "unlinked_source_count": 3,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B08",
      "track": "B",
      "title": "冠脉支架材料及结构演进：XIENCE、SYNERGY、Resolute Onyx 与 Orsiro 的系统比较",
      "source_count": 44,
      "missing_source_id": 0,
      "html_link_count": 41,
      "unlinked_source_count": 4,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B09",
      "track": "B",
      "title": "美国血管内影像 IVUS、OCT 技术竞争格局：传感器、工作流与临床决策链",
      "source_count": 46,
      "missing_source_id": 0,
      "html_link_count": 41,
      "unlinked_source_count": 6,
      "quality_label": "structural_warn_source_link_check_pending",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "B10",
      "track": "B",
      "title": "美国心血管介入下一代技术与并购方向：RDN、IVL、可吸收支架与三尖瓣",
      "source_count": 48,
      "missing_source_id": 0,
      "html_link_count": 35,
      "unlinked_source_count": 14,
      "quality_label": "structural_warn_source_link_check_pending_missing_method",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": [
          "missing_method",
          "source_link_check_pending"
        ]
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D01",
      "track": "D",
      "title": "GE HealthCare 高端超声平台及 Voluson 技术演进",
      "source_count": 15,
      "missing_source_id": 0,
      "html_link_count": 14,
      "unlinked_source_count": 1,
      "quality_label": "structural_warn",
      "evidence_label": "partial_independent_verification",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "FDA 510(k) 5/5 + PubMed 2/2; all 155 regulatory/trial IDs existence checked"
    },
    {
      "id": "D02",
      "track": "D",
      "title": "GE HealthCare LOGIQ 超声系统及人工智能应用",
      "source_count": 14,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 2,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D03",
      "track": "D",
      "title": "GE HealthCare SIGNA 磁共振技术与平台演进",
      "source_count": 14,
      "missing_source_id": 0,
      "html_link_count": 11,
      "unlinked_source_count": 3,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D04",
      "track": "D",
      "title": "GE HealthCare 高端 CT 与光子计数技术布局",
      "source_count": 17,
      "missing_source_id": 0,
      "html_link_count": 13,
      "unlinked_source_count": 4,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D05",
      "track": "D",
      "title": "Butterfly Network 半导体超声技术路线",
      "source_count": 14,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 2,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D06",
      "track": "D",
      "title": "Hologic 乳腺影像与数字断层成像技术",
      "source_count": 13,
      "missing_source_id": 0,
      "html_link_count": 12,
      "unlinked_source_count": 2,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D07",
      "track": "D",
      "title": "Abbott Alinity 体外诊断平台",
      "source_count": 14,
      "missing_source_id": 0,
      "html_link_count": 13,
      "unlinked_source_count": 1,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D08",
      "track": "D",
      "title": "Beckman Coulter 全实验室自动化及诊断设备体系",
      "source_count": 13,
      "missing_source_id": 0,
      "html_link_count": 13,
      "unlinked_source_count": 0,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D09",
      "track": "D",
      "title": "美国医疗影像人工智能技术、监管及商业化格局",
      "source_count": 13,
      "missing_source_id": 0,
      "html_link_count": 11,
      "unlinked_source_count": 4,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "D10",
      "track": "D",
      "title": "美国下一代精准诊断设备与技术融合趋势",
      "source_count": 15,
      "missing_source_id": 0,
      "html_link_count": 13,
      "unlinked_source_count": 2,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E01",
      "track": "E",
      "title": "美国医疗器械巨头并购地图：资本流向、技术兑现与失败样本（2021—2026）",
      "source_count": 24,
      "missing_source_id": 0,
      "html_link_count": 19,
      "unlinked_source_count": 7,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E02",
      "track": "E",
      "title": "Abbott 与 Dexcom：CGM 竞争从传感器精度走向多指标、闭环与支付",
      "source_count": 24,
      "missing_source_id": 0,
      "html_link_count": 20,
      "unlinked_source_count": 7,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E03",
      "track": "E",
      "title": "Boston Scientific：从连续并购到心血管平台组合的商业化验收",
      "source_count": 22,
      "missing_source_id": 0,
      "html_link_count": 14,
      "unlinked_source_count": 11,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E04",
      "track": "E",
      "title": "J&J MedTech：OTTAVA 获批后的机器人与数字外科战略",
      "source_count": 22,
      "missing_source_id": 0,
      "html_link_count": 21,
      "unlinked_source_count": 2,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E05",
      "track": "E",
      "title": "GE HealthCare 独立上市后：从影像设备商到精准诊疗与经常性收入平台",
      "source_count": 24,
      "missing_source_id": 0,
      "html_link_count": 17,
      "unlinked_source_count": 7,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E06",
      "track": "E",
      "title": "BD：高频耗材、输注装机与药物递送构成的长期商业壁垒",
      "source_count": 24,
      "missing_source_id": 0,
      "html_link_count": 15,
      "unlinked_source_count": 8,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E07",
      "track": "E",
      "title": "美国医疗器械巨头的 AI 投资：从授权数量到临床使用与持续收入",
      "source_count": 28,
      "missing_source_id": 0,
      "html_link_count": 20,
      "unlinked_source_count": 10,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E08",
      "track": "E",
      "title": "专利、研发人才与技术迁移：从创业团队到巨头平台的可验证路径",
      "source_count": 26,
      "missing_source_id": 0,
      "html_link_count": 24,
      "unlinked_source_count": 3,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E09",
      "track": "E",
      "title": "美国医疗器械下一代技术平台：证据强度、进入障碍与失败路径",
      "source_count": 27,
      "missing_source_id": 0,
      "html_link_count": 19,
      "unlinked_source_count": 10,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    },
    {
      "id": "E10",
      "track": "E",
      "title": "中国医疗器械企业未来五至十年研发优先级：从热门赛道到可交付平台",
      "source_count": 27,
      "missing_source_id": 0,
      "html_link_count": 17,
      "unlinked_source_count": 11,
      "quality_label": "structural_warn",
      "evidence_label": "not_independently_verified",
      "qc": {
        "structural": "warn",
        "evidence_verified": false,
        "flags": []
      },
      "verification_scope": "structural inspection only; no independent claim verification in this pass"
    }
  ]
}
```
