"""The loop must inherit what the project already knows, or it re-invents it every round.

Measured 2026-12-12 (round 317), code-level and from the merge log:

    tools/ops/evo/evo_loop.py referenced NONE of:
        LEARNINGS.md · KNOWN_ISSUES.md · BACKLOG.md · DECISIONS.md
        PROJECT_STATE.yaml · docs/DATA_STRATEGY.md · [PRODUCT-QA] issues

    what it did feed the model: git log -8 · journal titles (16) · failures (8) · cooldown (6) · queue.md

    consequence in the merge log — of the last 20 evo merges, 14 are 「补 <function> 的护栏测试」:
        stall_audit      第 86/87/88/90/91 轮
        disambiguated    第 81/83/93/94/95 轮
        networks_of      第 85/96 轮
        refresh_fts      第 82/92 轮
        checked_nouns    第 97 轮 · render_markdown 第 98 轮

Two mechanisms now exist, both deliberately small (directive §11: minimal effective, reuse the
documents that already exist — no vector store, no second knowledge base):

1. `memory_digest()` — headings of the four memory documents, bounded to 2,400 chars.
2. `duplicate_of()` — a real-token test for "this task was already done", so the loop can refuse
   to open a near-identical PR instead of inventing another variant.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOOP = ROOT / "tools" / "ops" / "evo" / "evo_loop.py"


def _loop():
    spec = importlib.util.spec_from_file_location("evo_loop_under_test", LOOP)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_the_digest_covers_the_four_memory_documents():
    digest = _loop().memory_digest(ROOT)
    for name in ("LEARNINGS.md", "KNOWN_ISSUES.md", "BACKLOG.md", "DECISIONS.md"):
        assert name in digest, name


def test_the_digest_is_bounded_and_says_when_it_was_cut():
    loop = _loop()
    digest = loop.memory_digest(ROOT)
    assert len(digest) <= loop.MEMORY_BUDGET + 40      # 截断标记本身要占几字节
    if len(digest) >= loop.MEMORY_BUDGET:
        assert "截断" in digest


def test_a_missing_document_is_skipped_not_invented(tmp_path):
    (tmp_path / "LEARNINGS.md").write_text("# 只有这一份\n", encoding="utf-8")
    digest = _loop().memory_digest(tmp_path)
    assert "LEARNINGS.md" in digest
    assert "KNOWN_ISSUES.md" not in digest


def test_the_digest_reaches_the_prompt_text():
    loop = _loop()
    prompt = loop.context_prompt({"merged": 0, "failed": 0}, 999)
    assert "项目长期记忆" in prompt
    assert "LEARNINGS.md" in prompt


def test_a_near_identical_title_is_recognised_as_a_duplicate():
    """实测形状：`补 stall_audit 结构性步骤与 in_sync 同轮共存`
    与 `补 stall_audit 结构性步骤与真停摆同轮共存` —— 只换了一个名词。"""
    loop = _loop()
    recent = ["补 stall_audit 结构性步骤与 in_sync 同轮共存"]
    assert loop.duplicate_of("补 stall_audit 结构性步骤与真停摆同轮共存", recent) is not None


def test_a_genuinely_different_title_passes():
    loop = _loop()
    recent = ["补 stall_audit 结构性步骤与 in_sync 同轮共存"]
    assert loop.duplicate_of("把 /sources 的召回表按州分组", recent) is None


def test_very_short_titles_are_not_judged_duplicates():
    """太短的标题实词不够，宁可放过也不许误杀。"""
    loop = _loop()
    assert loop.duplicate_of("改错字", ["改错字"]) is None
