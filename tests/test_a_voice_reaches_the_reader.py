r"""A source that was just given a timer still reached no reader.

Round 468. Round 467 gave the network G collector a daily timer at 05:10 and proved it writes
`data/radar/voices/2026-12-08.json`. Measured immediately after:

    grep -c voices tools/daily_collect.py medradar/radar/daily.py   ->   0 0

Nothing read the file. The source was collected, scheduled, and invisible.

The block is filtered, not merely rendered, and the filter is the one founder directive 004 asks for:
**「跟踪真正在做产品、持有原创观点的人，而不是搬运信息的账号」**. The collector already records `channel`; measured
2026-12-08, the file held **7 voices and the two `media` ones produced five of the seven items** - so an unfiltered
block would have been an aggregator feed under a heading claiming to be people.

It says what it is, too: 「不等同于新闻事实」 and 「点进去是作者自己的原文」, because a voice is an opinion and the rest
of the brief is a filing.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _write(root: Path, voices, date="2026-12-08") -> None:
    directory = root.parent / "voices"
    directory.mkdir(exist_ok=True)
    (directory / f"{date}.json").write_text(json.dumps({"date": date, "voices": voices}, ensure_ascii=False),
                                            encoding="utf-8")


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _voice(name, channel, title, published="2026-12-07", role="独立作者"):
    return {"name": name, "role": role, "channel": channel,
            "items": [{"title": title, "url": "https://example.test/" + name, "published": published}]}


def test_an_outlet_is_not_a_voice():
    """Measured: the two `media` channels produced five of the file's seven items."""
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _write(root, [_voice("MedCity News", "media", "媒体的一条", role="媒体"),
                      _voice("The Device Files", "substack", "作者的一条")])
        out = _text(daily._voices_block("2026-12-08", root))
        assert "作者的一条" in out
        assert "媒体的一条" not in out


def test_an_empty_file_says_nothing():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _write(root, [_voice("MedCity News", "media", "只有媒体")])
        assert daily._voices_block("2026-12-08", root) == ""


def test_a_missing_file_says_nothing():
    with tempfile.TemporaryDirectory() as raw:
        assert daily._voices_block("2026-12-08", Path(raw)) == ""


def test_the_block_states_that_a_voice_is_not_a_filing():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _write(root, [_voice("The Device Files", "substack", "作者的一条")])
        out = _text(daily._voices_block("2026-12-08", root))
        assert "不等同于新闻事实" in out
        assert "行业里的声音" in out


def test_the_author_is_named_with_their_role():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _write(root, [_voice("The Device Files", "substack", "作者的一条", role="独立作者")])
        out = _text(daily._voices_block("2026-12-08", root))
        assert "The Device Files" in out
        assert "独立作者" in out


def test_the_brief_used_to_print_it_and_no_longer_does():
    """Round 518, superseding round 468.

    The block reached the reader from round 468 until the founder removed it in 508: 「首页行业之声换成别的吧，说实话这
    方面真的没有什么信息」. The function stays because /voices still answers and the collector still runs; what this
    file used to assert - that the brief prints it - is now the thing that must not hold.
    """
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "+ _voices_block(date, root)" not in source
    assert "def _voices_block(" in source
