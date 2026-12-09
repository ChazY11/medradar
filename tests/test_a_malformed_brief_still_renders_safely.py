r"""What a malformed brief must not do: take the page down, or run someone else's code.

Round 549. Fourteen payloads were rendered through the real `daily.page()` before anything was changed. Two failed:

```
importance = "高"      ValueError: invalid literal for int() with base 10: '高'
                       raised from _item, which runs once per row
                       -> one bad row took /daily/<date> to a 500

url = "javascript:alert(3)"   <a href="javascript:alert(3)" rel="noopener">危险链接</a>
                       html.escape turns " into &quot; and leaves the scheme alone
                       -> a reader who clicks the row runs the URL
```

The other twelve — no items, one item with only a title, an empty title, a 400-character title, a missing
`importance`, empty sources, five repeats and nothing fresh, a garbage date, empty counts, an unparseable
`published_raw`, an HTML-injecting title, a row that repeats itself — all rendered without error. That is the point of
testing them together: the two that broke were invisible to every existing test, because the existing tests use
well-formed payloads.

**Where the values come from.** `importance` is written by a language model; `url` comes from SEC, FDA, ClinicalTrials
and outlet RSS. Both are untrusted input, and a brief file that was already written stays on disk after the model
misbehaves, so the renderer cannot assume it was ever well-formed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily, pages  # noqa: E402


def _payload(items, *, counts=None, sources=None):
    return {
        "date": "2026-12-09",
        "counts": counts if counts is not None else {"items": len(items), "linked_to_register": 0},
        "items": items,
        "sources": sources if sources is not None else [{"source": "news", "ok": True, "items": len(items)}],
        "generated_at": "2026-12-09T00:00:00Z",
    }


def _render(items, **kw):
    return daily.page("2026-12-09", _payload(items, **kw), dates=["2026-12-09"])


def _row(**over):
    row = {"title": "T", "summary": "S", "kind": "other", "importance": 2,
           "published_raw": "2026-12-09", "sources": [{"name": "n", "url": "https://x/1"}]}
    row.update(over)
    return row


# ---------------------------------------------------------------- importance

@pytest.mark.parametrize("value", [3, "4", " 5 ", "高", None, True, False, 3.7, "", "2分", -1, 99, [1], {"a": 1}])
def test_a_score_that_is_not_a_number_does_not_take_the_page_down(value):
    """`int("高")` raised inside `_item`, so the exception escaped the whole page render."""
    html = _render([_row(importance=value)])
    assert "<ol" in html or "daily-list" in html


def test_the_score_is_clamped_to_the_scale():
    assert daily._score({"importance": 99}) == 5
    assert daily._score({"importance": -1}) == 0
    assert daily._score({"importance": 3.7}) == 0, "a float is not a 1-5 integer score"
    assert daily._score({"importance": True}) == 0, "bool is an int in Python; True would score 1 silently"
    assert daily._score({}) == 0


def test_a_non_numeric_score_counts_as_not_important():
    """0 is where an unparseable score belongs: not important, and not in the important tally.

    `page()` does not re-sort rows — ordering happens in the collector, where the score is already normalised — so what
    a bad score has to do here is stay out of the number a reader reads at the top of the page.
    """
    html = _render([_row(title="bad", importance="高"), _row(title="good", importance=5)])
    found = re.search(r"<b>(\d+)</b> 条重要", html)
    assert found, html[:300]
    assert int(found.group(1)) == 1, found.group(1)


def test_every_call_site_uses_the_guard():
    """There were twelve spellings of `int(... or 0)` and all twelve had the same hole.

    Checked through the syntax tree rather than the text: this round's docstring quotes the old spelling in order to
    explain it, so a substring search reports the explanation as a defect. `int(...)` applied to a
    `.get("importance")` call is the actual shape that raises.
    """
    import ast as _ast

    for name in ("daily.py", "pages.py"):
        tree = _ast.parse((ROOT / "medradar" / "radar" / name).read_text(encoding="utf-8"))
        for node in _ast.walk(tree):
            if not isinstance(node, _ast.Call):
                continue
            func = node.func
            if not (isinstance(func, _ast.Name) and func.id == "int"):
                continue
            for arg in node.args:
                if (isinstance(arg, _ast.Call) and isinstance(arg.func, _ast.Attribute)
                        and arg.func.attr == "get" and arg.args
                        and isinstance(arg.args[0], _ast.Constant)
                        and arg.args[0].value == "importance"):
                    raise AssertionError(f"{name}: int(...get('importance')) at line {node.lineno}")


# ---------------------------------------------------------------- schemes

@pytest.mark.parametrize("bad", [
    "javascript:alert(3)", "JavaScript:alert(3)", " javascript:alert(3)",
    "data:text/html,<script>alert(1)</script>", "vbscript:msgbox", "file:///etc/passwd",
])
def test_a_scheme_we_do_not_emit_becomes_a_hash(bad):
    html = _render([_row(sources=[{"name": "危险链接", "url": bad}])])
    assert 'href="javascript:' not in html
    assert 'href="data:' not in html
    assert 'href="vbscript:' not in html
    assert 'href="file:' not in html
    assert 'href="#"' in html, "the row still renders, it just cannot run anything"


@pytest.mark.parametrize("good", ["https://sec.gov/x", "http://a.example/1", "//cdn.example/x", "/daily/2026-12-09"])
def test_a_scheme_we_do_emit_survives(good):
    html = _render([_row(sources=[{"name": "n", "url": good}])])
    assert f'href="{good}"' in html


def test_both_modules_state_the_same_rule():
    """`pages` and `daily` each own an `esc` and cannot import from each other without a cycle."""
    for candidate in ("javascript:alert(1)", "data:text/html,x", "vbscript:x", "", "  "):
        assert daily.safe_href(candidate) == pages.safe_href(candidate), candidate
    for candidate in ("https://a/b", "/daily/x", "//cdn/x"):
        assert daily.safe_href(candidate) == pages.safe_href(candidate), candidate


def test_the_link_says_it_does_not_endorse_the_target():
    """An outbound link from a feed is not an endorsement; `nofollow` states that for a crawler."""
    html = _render([_row(sources=[{"name": "n", "url": "https://x/1"}])])
    assert "nofollow" in html


# ---------------------------------------------------------------- escaping

def test_a_title_and_a_summary_are_escaped():
    html = _render([_row(title="<script>alert(1)</script>", summary="<img src=x onerror=alert(2)>")])
    assert "<script>alert" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;img" in html


# ---------------------------------------------------------------- shapes

@pytest.mark.parametrize("items", [
    [],
    [{"title": "Only a title"}],
    [_row(title="")],
    [_row(title="长" * 400)],
    [_row(importance=None)],
    [_row(sources=[])],
    [_row(repeat_of="2026-12-08") for _ in range(5)],
    [_row(published_raw="Someday")],
    [_row(event_id="e1", repeat_of="e1")],
])
def test_an_odd_shape_still_renders(items):
    html = _render(items)
    assert "<main" in html
    assert "Traceback" not in html


@pytest.mark.parametrize("counts", [{}, {"items": 0}, {"items": 5, "linked_to_register": 0}])
def test_odd_counts_still_render(counts):
    html = _render([_row()], counts=counts)
    assert "<main" in html


def test_a_garbage_date_still_renders():
    html = daily.page("not-a-date", _payload([]), dates=["not-a-date"])
    assert "<main" in html


def test_an_empty_payload_does_not_print_the_word_none():
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _render([])))
    assert " None " not in text


# ---------------------------------------------------------------- round 550: nulls and words where numbers go

def test_a_null_link_is_dropped_not_fatal():
    """`sources: [None]` raised AttributeError from the label loop inside `_item`, taking the page down."""
    html = _render([_row(sources=[None])])
    assert "daily-list" in html


def test_a_null_link_does_not_hide_the_real_ones():
    html = _render([_row(sources=[None, {"name": "keep", "url": "https://x/1"}])])
    assert 'href="https://x/1"' in html


def test_a_count_that_is_a_word_does_not_break_the_selector():
    """`int(counts["items"])` in the round-547 selector: ValueError on 「三十三」 while `n()` beside it coped."""
    html = _render([_row()], counts={"items": "三十三", "linked_to_register": "十三"})
    assert "daily-list" in html


@pytest.mark.parametrize("value,expect", [
    (3, 3), ("4", 4), (" 5 ", 5), ("三十三", 0), (None, 0), (True, 0), (3.7, 0), ("", 0), (-1, -1), ([1], 0),
])
def test_count_converts_or_falls_back(value, expect):
    assert daily._count(value, 0) == expect


def _collector():
    import importlib.util as _u

    spec = _u.spec_from_file_location("dc_agree", ROOT / "tools" / "daily_collect.py")
    module = _u.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_renderer_and_the_collector_agree_on_a_score():
    """Two guards on the same value must not disagree about what a bad score means."""
    dc = _collector()
    for value in (3, "4", " 5 ", "高", None, True, False, 3.7, "", -1, 99, [1]):
        row = {"importance": value}
        assert daily._score(row) == dc._as_score(row), value


def test_the_collector_sorts_without_raising_on_a_bad_score():
    """`apply_seen` sorts rows read back from earlier files, which is where a pre-guard score would live."""
    dc = _collector()
    rows = [{"kind": "other", "importance": "高"}, {"kind": "other", "importance": 5}]
    ordered = sorted(rows, key=lambda item: (1 if item.get("repeat_of") else 0,
                                             dc.KIND_ORDER.get(str(item.get("kind")), 9),
                                             -dc._as_score(item)))
    assert ordered[0]["importance"] == 5
