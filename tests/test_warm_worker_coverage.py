r"""Warm-up must cover every route on both uvicorn workers, not only choose two coin flips."""
from __future__ import annotations

from pathlib import Path

from tools import warm_pages

ROOT = Path(__file__).resolve().parents[1]


def test_default_warm_repeat_covers_both_workers_with_margin():
    # Two passes left a rotating cold route on the other worker in production (2026-12-31 03:06-03:10).
    # Six independent passes keep each route's miss probability at 2*(1/2)^6 = 3.125%.
    assert warm_pages.WARM_REPEAT_PASSES == 6
    source = (ROOT / "tools" / "warm_pages.py").read_text(encoding="utf-8")
    assert 'parser.add_argument("--repeat", type=int, default=WARM_REPEAT_PASSES,' in source
    assert warm_pages.WARM_OUTSIDE_RUN_SECONDS == 180.0


def test_check_mode_stays_single_pass_even_with_more_warm_passes():
    source = (ROOT / "tools" / "warm_pages.py").read_text(encoding="utf-8")
    assert "passes = 1 if args.check else max(1, int(args.repeat or 2))" in source
