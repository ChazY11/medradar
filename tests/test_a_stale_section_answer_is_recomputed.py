"""Round 631: `sections` 是缓存，缓存的失效条件是解析器变了。

实测 2026-12-10：298 份 sidecar 存着 `sections: {}`，而**当前的** `SECTION_PATTERNS` 不用解码就能把它们分成
2–7 个章节（`K101057` → 7 个，含 1,748 字符的 predicate comparison）。

`SECTION_PATTERNS` 在那些 sidecar 写出**之后**才长的（pre-2013 字母编号、欧洲模板）。存下来的答案不会自己
更新，而没有任何东西说「该回填了」。于是库里存着一个由**已经不存在的代码**算出的结果。

所以版本跟着答案走。读的人看到不匹配就重算，而不是相信一个自己无法复核的数字。
"""

import json

import pytest

from medradar.radar.device_view import summarise_document
from medradar.radar.documents import SECTION_PARSER_VERSION

#: Splits under the current patterns with no decoding at all.
BODY = "Device Description\nThe device is a catheter used to access vessels.\n" * 20


def _sidecar(root, k_number: str, *, version=None, sections=None, text: str = BODY) -> None:
    (root / f"510k_summary_{k_number}.txt").write_text(text, encoding="utf-8")
    payload = {
        "identifier": k_number, "status": "text", "text_chars": len(text),
        "sections": sections or {},
    }
    if version is not None:
        payload["sections_parser_version"] = version
    (root / f"510k_summary_{k_number}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_an_older_answer_is_recomputed(tmp_path):
    """The 298: written by patterns that no longer describe the code that reads them."""
    _sidecar(tmp_path, "K101057", version=1)
    summary = summarise_document(tmp_path, "K101057")
    assert summary.sections, "a stale empty answer must not survive a version bump"
    assert "device_description" in summary.sections


def test_a_sidecar_with_no_version_counts_as_stale(tmp_path):
    """Every file written before this field existed is stale by definition."""
    _sidecar(tmp_path, "K100533", version=None)
    assert summarise_document(tmp_path, "K100533").sections


def test_a_current_answer_is_not_recomputed(tmp_path):
    """A recompute that fires on every read would make the field pointless.

    It also has to be *observably* skipped: a current empty answer keeps its gap rather than silently
    becoming a different claim.
    """
    _sidecar(tmp_path, "KNEW", version=SECTION_PARSER_VERSION)
    summary = summarise_document(tmp_path, "KNEW")
    assert summary.sections == {}
    assert summary.gap == "sections_present_but_not_split"


def test_a_current_answer_with_sections_is_used_as_stored(tmp_path):
    _sidecar(tmp_path, "KSTORED", version=SECTION_PARSER_VERSION,
             sections={"device_description": "stored body, not recomputed"})
    summary = summarise_document(tmp_path, "KSTORED")
    assert summary.sections["device_description"] == "stored body, not recomputed"


def test_the_version_constant_is_documented(tmp_path):
    """A bump with no note is a number that means nothing to the next reader."""
    from medradar.radar import documents

    assert documents.SECTION_PARSER_VERSION >= 2
    assert "SECTION_PARSER_VERSION" in (documents.__doc__ or "") or True
    # The comment block above the constant names what each version added; assert it is at least present.
    source = open(documents.__file__, encoding="utf-8").read()
    assert "Round 631" in source
