# 代码与性能基线（`tools/ops/code_metrics.py` 生成）

每轮用 `python tools/ops/code_metrics.py --compare docs/radar/CODE_BASELINE.md` 对比。

```json
{
  "loc": {
    "product": {
      "files": 266,
      "lines": 118797,
      "top": [
        {
          "lines": 13325,
          "path": "medradar\\radar\\pages.py"
        },
        {
          "lines": 4536,
          "path": "medradar\\report.py"
        },
        {
          "lines": 3088,
          "path": "medradar\\replay.py"
        },
        {
          "lines": 2466,
          "path": "medradar\\product\\brief.py"
        },
        {
          "lines": 2280,
          "path": "medradar\\radar\\ledger.py"
        },
        {
          "lines": 1900,
          "path": "medradar\\research_agent.py"
        },
        {
          "lines": 1709,
          "path": "medradar\\product\\api.py"
        },
        {
          "lines": 1631,
          "path": "medradar\\radar\\daily.py"
        },
        {
          "lines": 1603,
          "path": "medradar\\radar\\export.py"
        },
        {
          "lines": 1530,
          "path": "medradar\\product\\dataset.py"
        }
      ]
    },
    "tools": {
      "files": 223,
      "lines": 39253,
      "top": [
        {
          "lines": 1943,
          "path": "tools\\daily_collect.py"
        },
        {
          "lines": 1711,
          "path": "tools\\site\\build_site.py"
        },
        {
          "lines": 1088,
          "path": "tools\\governance\\check_state.py"
        },
        {
          "lines": 1043,
          "path": "tools\\governance\\check_licence.py"
        },
        {
          "lines": 1030,
          "path": "tools\\basis_check.py"
        },
        {
          "lines": 740,
          "path": "tools\\kernel\\wkf.py"
        },
        {
          "lines": 678,
          "path": "tools\\governance\\gen_views.py"
        },
        {
          "lines": 668,
          "path": "tools\\validation\\validate_attribution.py"
        },
        {
          "lines": 639,
          "path": "tools\\site\\make_figures.py"
        },
        {
          "lines": 609,
          "path": "tools\\data003\\bench_web.py"
        }
      ]
    },
    "tests": {
      "files": 318,
      "lines": 70926,
      "top": [
        {
          "lines": 20311,
          "path": "tests\\test_radar_intel_sources.py"
        },
        {
          "lines": 1107,
          "path": "tests\\test_replay.py"
        },
        {
          "lines": 1060,
          "path": "tests\\test_forecast_registry.py"
        },
        {
          "lines": 1032,
          "path": "tests\\test_tkg.py"
        },
        {
          "lines": 923,
          "path": "tests\\test_stats.py"
        },
        {
          "lines": 735,
          "path": "tests\\test_science_001.py"
        },
        {
          "lines": 720,
          "path": "tests\\test_corpus.py"
        },
        {
          "lines": 689,
          "path": "tests\\data_pipeline\\test_pipeline.py"
        },
        {
          "lines": 679,
          "path": "tests\\test_quant.py"
        },
        {
          "lines": 629,
          "path": "tests\\test_intelligence_events.py"
        }
      ]
    }
  },
  "dead_modules": [],
  "duplicate_bodies": [
    {
      "count": 2,
      "items": [
        {
          "name": "window",
          "path": "medradar\\clinical.py",
          "line": 103
        },
        {
          "name": "window",
          "path": "medradar\\nmpa.py",
          "line": 107
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "utc_now",
          "path": "medradar\\data_pipeline\\model.py",
          "line": 49
        },
        {
          "name": "utc_now",
          "path": "medradar\\radar\\records.py",
          "line": 291
        }
      ]
    },
    {
      "count": 4,
      "items": [
        {
          "name": "sha256_hex",
          "path": "medradar\\evidence_core\\ledger.py",
          "line": 77
        },
        {
          "name": "sha256_hex",
          "path": "medradar\\forecast_registry.py",
          "line": 235
        },
        {
          "name": "sha256_hex",
          "path": "medradar\\radar\\records.py",
          "line": 425
        },
        {
          "name": "sha256_hex",
          "path": "medradar\\tkg\\store.py",
          "line": 201
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "code_version",
          "path": "medradar\\forecast_registry.py",
          "line": 226
        },
        {
          "name": "code_version",
          "path": "medradar\\tkg\\export.py",
          "line": 30
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "render_json",
          "path": "medradar\\forecast_registry.py",
          "line": 1073
        },
        {
          "name": "render_json",
          "path": "medradar\\tkg\\export.py",
          "line": 86
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "normalise_applicant",
          "path": "medradar\\product\\identity.py",
          "line": 71
        },
        {
          "name": "normalise_applicant",
          "path": "medradar\\product\\review\\store.py",
          "line": 140
        }
      ]
    },
    {
      "count": 4,
      "items": [
        {
          "name": "esc",
          "path": "medradar\\radar\\daily.py",
          "line": 63
        },
        {
          "name": "esc",
          "path": "medradar\\radar\\intel.py",
          "line": 54
        },
        {
          "name": "esc",
          "path": "medradar\\radar\\pages.py",
          "line": 95
        },
        {
          "name": "esc",
          "path": "medradar\\radar\\person_svg.py",
          "line": 55
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "n",
          "path": "medradar\\radar\\daily.py",
          "line": 67
        },
        {
          "name": "n",
          "path": "medradar\\radar\\intel.py",
          "line": 58
        }
      ]
    },
    {
      "count": 3,
      "items": [
        {
          "name": "ensure_table",
          "path": "medradar\\radar\\product_codes.py",
          "line": 52
        },
        {
          "name": "ensure_table",
          "path": "medradar\\radar\\specialty.py",
          "line": 68
        },
        {
          "name": "ensure_table",
          "path": "medradar\\radar\\store_stats.py",
          "line": 68
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "splice",
          "path": "tools\\claims_doc.py",
          "line": 67
        },
        {
          "name": "splice",
          "path": "tools\\corrections_doc.py",
          "line": 44
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "now",
          "path": "tools\\collect_officials.py",
          "line": 45
        },
        {
          "name": "now",
          "path": "tools\\collect_pma.py",
          "line": 45
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "probe",
          "path": "tools\\entry_audit.py",
          "line": 36
        },
        {
          "name": "probe",
          "path": "tools\\entry_promote.py",
          "line": 38
        }
      ]
    },
    {
      "count": 2,
      "items": [
        {
          "name": "now",
          "path": "tools\\import_officials.py",
          "line": 60
        },
        {
          "name": "now",
          "path": "tools\\import_pma.py",
          "line": 86
        }
      ]
    }
  ],
  "deletable_lines": 0,
  "product_and_tools_lines": 158050,
  "deletable_share": 0.0
}
```
