"""The patent block: three vocabularies, one denominator, and a sample small enough to state.

Round 271, porting `PATENT_NAMES` and `_patents` from the deployed release. The docstrings carried four
measurements and **all of them reproduce** through the branch code against the production store:

    美敦力        178 held    newest 2026-08-04     (docstring: 178, 2026-08-04)
    强生          219 held    newest 2026-06-23     (docstring: "the family holds 219", 2026-06-23)
    波士顿科学      52 held    newest 2026-01-27     (docstring: 52, 2026-01-27)
    Boston Scientific 52 / 125,037 = 0.0416%        (docstring: 0.04%)

That is the cheapest check on a port: the numbers the comments were written with either come back or the copy
is wrong.

**Three fixes live inside this function**, which is why it was read in full before copying:

- Round 71: the held count uses the **device-name family**, not the patent search names. Searching "DePuy
  Synthes" missed `DEPUY SPINE, LLC` (104) and reported 115 where the family holds **219** - and 219 is what
  the branch returns.
- Round 72: the newest three travel with their dates so a reader can see what the count is of.
- Round 271: a dead guard dropped. The deployed version had a line that skips a name when it is not in
  `PATENT_NAMES`, while the name was read *from* that same tuple on the line above - it can never fire.

**And one thing the release did not say**: `held` counts within a sample of **980 patents from 327
assignees**. Four groups - 碧迪, 雅培, 西门子医疗, GE 医疗 - come out at **0**, all four genuinely absent from
those 980. `sample` now travels with the count so 「专利持有 0 件」 cannot be read as a claim about Abbott.

**The tests below search the AST, not the source text.** Twice in two rounds a substring search found the
string it was looking for inside the comment explaining why that string is wrong - a `continue` quoted in a
docstring, a `sum(...)` quoted to say it must not be used. `ast` sees code; prose is not code.
"""

from __future__ import annotations

import ast
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402


def _body_nodes(fn) -> list[ast.AST]:
    """Every node in the function's body and below, excluding its docstring."""
    tree = ast.parse(inspect.getsource(fn).lstrip())
    body = tree.body[0].body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    return [node for stmt in body for node in ast.walk(stmt)]


def test_the_held_count_uses_the_device_name_family():
    """Round 71: counting on the patent search names reported 115 where the family holds 219."""
    ids = {node.attr for node in _body_nodes(groups._patents) if isinstance(node, ast.Attribute)}
    assert "entity_patterns" in ids


def test_the_dead_guard_stays_dropped():
    """No `continue` in the body at all - the only loop is the latest-three query, which has none."""
    continues = [n for n in _body_nodes(groups._patents) if isinstance(n, ast.Continue)]
    assert continues == [], (
        "a `continue` is back in _patents; the deployed guard could never fire because the name it tests "
        "is read from the tuple it tests it against")


def test_the_docstring_keeps_the_numbers_it_was_found_with():
    doc = groups._patents.__doc__ or ""
    for number in ("125,037", "219", "104", "0.04%"):
        assert number in doc, number


def test_the_sample_size_travels_with_the_count():
    """A 0 within a 980-patent sample is a fact about us, not about the company."""
    keys = {node.value for node in _body_nodes(groups._patents)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    assert "sample" in keys, "the returned dict no longer carries the sample size"
    doc = groups._patents.__doc__ or ""
    assert "980" in doc and "327" in doc


def test_only_three_groups_have_patent_search_names():
    """The other seven have no denominator because the source refuses this host."""
    assert set(groups.PATENT_NAMES) == {"美敦力", "强生", "波士顿科学"}
    doc = groups._patents.__doc__ or ""
    assert "K-34" in doc and "503" in doc


def test_summary_carries_the_patent_block():
    keys = {node.value for node in _body_nodes(groups.summary)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    assert "patents" in keys
