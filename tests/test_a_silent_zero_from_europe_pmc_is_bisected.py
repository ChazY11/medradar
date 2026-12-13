"""Europe PMC can answer a long OR query with a silent zero, so the tool must bisect before believing it.

Measured from the production server (2026-12-13), the same 37 PMC ids:

    1 id  → hitCount 1      10 ids → hitCount 10     37 ids → hitCount 0

A chunk that comes back empty is therefore indistinguishable from "no abstract", which is the failure
mode this repository keeps recording (`LEARNINGS.md` 「一个数在对错的题目上」).
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "backfill_paper_abstracts", ROOT / "tools" / "ops" / "backfill_paper_abstracts.py")
assert SPEC and SPEC.loader
backfill = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backfill)


def test_a_silent_zero_is_bisected_until_every_id_is_answered(monkeypatch):
    calls: list[int] = []

    def _fake(ids, retries=2):
        calls.append(len(ids))
        return {} if len(ids) >= 20 else {one: f"abstract for {one}" for one in ids}

    monkeypatch.setattr(backfill, "fetch_batch", _fake)
    got = backfill.fetch_batch_verified([f"PMC{index}" for index in range(37)])

    assert len(got) == 37, "二分之后不能再丢论文"
    assert calls[0] == 37, "先整批问一次"
    assert all(size < 20 for size in calls[1:]), "空结果后必须拆到能被回答的规模"


def test_a_single_missing_abstract_is_accepted_as_missing(monkeypatch):
    """拆到 1 个还是空，才能判定「这篇没有摘要」——不能无限二分。"""
    monkeypatch.setattr(backfill, "fetch_batch", lambda ids, retries=2: {})
    calls: list[int] = []

    def _fake(ids, retries=2):
        calls.append(len(ids))
        return {}

    monkeypatch.setattr(backfill, "fetch_batch", _fake)
    assert backfill.fetch_batch_verified(["PMC1"]) == {}
    assert calls == [1]


def test_the_default_batch_size_is_the_measured_safe_one():
    source = (ROOT / "tools" / "ops" / "backfill_paper_abstracts.py").read_text(encoding="utf-8")
    assert 'parser.add_argument("--batch", type=int, default=10' in source