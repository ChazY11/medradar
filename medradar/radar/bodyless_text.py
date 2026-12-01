"""The four sentences `/preprints` uses for its numbers, in one place, so the check and the page cannot drift.

Why this module exists
----------------------
Round 115 made `tools/preprints_audit.py` recompute the four numbers from the files behind them and compare them with what the page
renders. The comparison worked, but it matched **Chinese prose** with hand-written regexes: changing one word on the page made the
check answer 「说不了」 and nothing warned anybody. That is a silent failure mode with a delay fuse.

So the sentences live here, and both sides read them:

- `pages.py` renders them with `render(...)`;
- `preprints_audit.py` builds its patterns from them with `patterns()`.

Wording changes in exactly one place, and the checker moves with it. A number that gets dropped from a template is a `KeyError` at
render time, not a quietly unparsed page.
"""

from __future__ import annotations

import re

#: The four sentences. `{name}` placeholders are the numbers `preprints_audit` recomputes.
SENTENCES: dict[str, str] = {
    "total": "语料一共收录了 {total} 条「知道它存在、但拿不到正文」的记录",
    "downgraded": "其中 {downgraded} 条已经<b>降级为摘要</b>（作者摘要，不是全文）",
    "absent": "{absent} 条<b>源方本来就没有摘要</b>（查过，不是我们没取到",
    "unseen": "{unseen} 条还没有查过",
    # Round 130: a subset, not a fourth category. 「215 条已降级」 was true as a count and misleading as a description: 9 of them are
    # retraction or withdrawal notices, which the level label called an author abstract.
    "notices": "其中 {notices} 条其实是撤稿或撤版声明——不是摘要",
}

#: Which numbers each sentence carries, in order - used by the checker to know what to look for.
PLACEHOLDERS: dict[str, tuple[str, ...]] = {
    "total": ("total",),
    "downgraded": ("downgraded",),
    "absent": ("absent",),
    "unseen": ("unseen",),
    "notices": ("notices",),
}


def render(key: str, **values: int) -> str:
    """One sentence with its numbers filled in. A missing value raises rather than rendering `{absent}`."""
    template = SENTENCES[key]
    needed = PLACEHOLDERS[key]
    missing = [name for name in needed if name not in values]
    if missing:
        raise KeyError(f"{key} 缺少数值：{'、'.join(missing)}")
    return template.format(**{name: f"{int(values[name]):,}" for name in needed})


def patterns() -> dict[str, re.Pattern[str]]:
    """The same sentences as patterns, with each number captured.

    Built from the templates rather than written by hand: a hand-written regex is a second copy of the wording, which is the
    defect this module exists to remove.
    """
    out: dict[str, re.Pattern[str]] = {}
    for key, template in SENTENCES.items():
        pattern = re.escape(template)
        for name in PLACEHOLDERS[key]:
            # The page bolds some numbers and not others, so a captured number may sit inside `<b>…</b>`. Without this the
            # `absent` sentence - the one the page bolds - never matched, and the checker would have called a correct page wrong.
            pattern = pattern.replace(re.escape("{" + name + "}"), r"(?:<b>)?([\d,]+)(?:</b>)?")
        out[key] = re.compile(pattern)
    return out
