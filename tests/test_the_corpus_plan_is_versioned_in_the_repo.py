"""A corpus needs a versioned plan, not a shell history.

Rounds 333–336 built the ingest pipeline and made it faster. What was missing is the *plan*: which queries
constitute 「D 网络 for these two competitors」, where they live in the repo, and how to re-run them
identically later. `docs/radar/CORPUS_QUERIES.json` is that plan, grouped by device family; `--queries-file`
loads it and merges with any `--query`.

These tests pin the parts that would silently rot: the file must stay loadable, duplicates must collapse,
an empty plan must fail loudly, and a typo in `--families` must not run zero queries and look successful.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "ingest_papers_by_query", ROOT / "tools" / "ops" / "ingest_papers_by_query.py")
assert SPEC and SPEC.loader
ingest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ingest)

PLAN = ROOT / "docs" / "radar" / "CORPUS_QUERIES.json"


def test_the_repository_plan_loads_and_covers_the_six_families():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    families = plan["families"]
    assert set(families) == {"ultrasonic_shears", "vessel_sealing", "linear_staplers",
                             "circular_staplers", "energy_platforms", "clinical_outcomes"}
    queries = ingest.load_plan(str(PLAN))
    assert len(queries) >= 18, f"六个族加起来只有 {len(queries)} 条，太薄"


def test_every_family_contributes_at_least_one_query():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    for name, group in plan["families"].items():
        assert group.get("queries"), f"{name} 没有检索式"
        assert group.get("label"), f"{name} 没有中文标签（页面/报告要用人话说明这一族是什么）"


def test_a_plain_list_plan_is_accepted(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(["a", "b"]), encoding="utf-8")
    assert ingest.load_plan(str(path)) == ["a", "b"]


def test_duplicates_collapse_and_whitespace_is_normalised(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(["vessel  sealing", "vessel sealing", "stapler"]), encoding="utf-8")
    assert ingest.load_plan(str(path)) == ["vessel sealing", "stapler"]


def test_case_differences_are_kept_because_the_api_is_not_case_insensitive(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(['"vessel sealing" AND x', '"vessel sealing" AND X']), encoding="utf-8")
    assert len(ingest.load_plan(str(path))) == 2


def test_an_empty_plan_fails_loudly(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"families": {}}), encoding="utf-8")
    with pytest.raises(SystemExit):
        ingest.load_plan(str(path))


def test_running_with_no_query_at_all_exits_with_code_2(tmp_path, capsys):
    """没有检索式却跑完并打印 0，就是又一个「看起来成功的零」。"""
    db = tmp_path / "reference.db"
    assert ingest.main(["--db", str(db), "--limit", "1"]) == 2
    assert "没有检索式" in capsys.readouterr().err


def test_a_single_family_can_be_selected_for_deepening():
    """第 337 轮全计划只取 60 条/式；要加深某一族就得能只跑那一族，否则又回到手打检索式。"""
    assert len(ingest.load_plan(str(PLAN), ("ultrasonic_shears",))) == 4
    assert len(ingest.load_plan(str(PLAN), ("ultrasonic_shears", "vessel_sealing"))) == 8


def test_an_unknown_family_name_fails_with_the_valid_list():
    """家族名打错不能静默跑 0 条——那是这条线上「看起来成功的零」的又一次。"""
    with pytest.raises(SystemExit) as error:
        ingest.load_plan(str(PLAN), ("no_such_family",))
    message = str(error.value)
    assert "未知家族" in message and "ultrasonic_shears" in message


def test_selecting_every_family_equals_the_full_plan():
    full = ingest.load_plan(str(PLAN))
    filtered = ingest.load_plan(str(PLAN), ("ultrasonic_shears", "vessel_sealing",
                                            "linear_staplers", "circular_staplers",
                                            "energy_platforms", "clinical_outcomes"))
    assert full == filtered
