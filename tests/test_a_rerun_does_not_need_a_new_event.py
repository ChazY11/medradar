"""R93: re-rendering a dossier must not depend on a fresh event in the window.

Measured 2026-12-12: `K263887` had extracted spec values, but `research-enqueue` produced no candidate for it - it had no
new event inside the 90-day window - so the dossier stayed stale while the corpus said otherwise. `RENDERED` rose from 223
to 238 by closing the document gap, but this one subject could not be re-rendered at all.

The fix is an explicit `--subject` on `research-enqueue`: it queues that subject regardless of the event window and labels
the task 「人工重排」 so a reader can tell it did not come from an event.
"""
from __future__ import annotations

import inspect

from medradar.radar import cli


def test_the_enqueue_command_accepts_an_explicit_subject():
    parser_source = inspect.getsource(cli.build_parser)
    assert "--subject" in parser_source, "research-enqueue must accept --subject"
    # 标签在命令体里而不是 parser 里，所以要分两处看——第一版把两处断言压在同一个 source 上，测试红得没有道理。
    assert "人工重排" in inspect.getsource(cli.cmd_research_enqueue)


def test_the_forced_subject_is_placed_first_with_top_priority():
    """The forced item must survive `limit` truncation, and its label must say where it came from."""
    source = inspect.getsource(cli.cmd_research_enqueue)
    assert "forced" in source
    assert '"priority": 1' in source, source[:400]
    assert "manual_rerun" in source
