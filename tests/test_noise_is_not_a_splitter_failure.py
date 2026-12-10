"""Round 627: 「正文读出来是噪声」和「分段器认不出标题」是两件事。

上一轮把 818 份「解码成功但仍无章节」的摘要分了类，实测 2026-12-10：

    370  解码后仍是噪声      原文是 `ä¾ Öî¼7¬Ûê\\x90y…`，是没解开的 PDF 文本流
    362  同一类（被长度判据分到别处）
     53  真的是一份摘要，只是标题不在我们的模式里   ← 只有这些值得加正则
     27  行政变更通知信，本来就没有章节             ← 返回空是对的
      6  太短，不可能是摘要

所以 818 份里 732 份根本不是「卡在我们的分段器」——它们的正文从来没可读过。那样说会把读者（和下一个
维护者）引去找一套不可能起作用的标题模式。

判据用的是 **ASCII 字母占比**，不是 `isalpha()`：这些文件的噪声里全是 Latin-1 字母（`ä`、`¾`、`Ö`），
Unicode 感知的计数会把二进制垃圾读成散文。
"""

import json
import sqlite3  # noqa: F401 - 保持和其它 device_view 测试同一个 import 形状

from medradar.radar.device_view import (
    GAP_SECTION_ABSENT,
    GAP_SECTIONS_NOT_SPLIT,
    GAP_TEXT_UNREADABLE,
    summarise_document,
)

NOISE = "ä¾ Öî¼7¬Ûê\x90y\x86%!nFÀ\x96>ã ¾\x95ïúV£m«é¶ú"
PROSE = "Device Description\nThe device is a catheter used to access vessels and deliver therapy.\n"


def _document(root, k_number: str, text: str) -> None:
    """Written as *current* — Round 631 recomputes any sidecar whose parser version is behind."""
    from medradar.radar.documents import SECTION_PARSER_VERSION

    (root / f"510k_summary_{k_number}.txt").write_text(text, encoding="utf-8")
    (root / f"510k_summary_{k_number}.json").write_text(json.dumps({
        "identifier": k_number, "status": "text", "text_chars": len(text), "sections": {},
        "sections_parser_version": SECTION_PARSER_VERSION,
    }), encoding="utf-8")


def test_binary_noise_is_not_blamed_on_the_splitter(tmp_path):
    """The raw text of K102000 is an undecoded PDF stream; no heading pattern can help."""
    _document(tmp_path, "K102000", NOISE * 40)
    summary = summarise_document(tmp_path, "K102000")
    assert summary.gap == GAP_TEXT_UNREADABLE
    assert summary.gap != GAP_SECTIONS_NOT_SPLIT, (
        "saying the splitter failed sends the next maintainer to look for heading patterns")


def test_latin1_letters_do_not_count_as_prose(tmp_path):
    """`ä¾Öî¼` are Unicode letters; an `isalpha()` test reads this as text and the branch never fires."""
    _document(tmp_path, "K102001", "ä¾Öî¼" * 400)
    assert summarise_document(tmp_path, "K102001").gap == GAP_TEXT_UNREADABLE


def test_readable_text_with_unknown_headings_keeps_the_old_gap(tmp_path):
    """The 53 real summaries must not be swept into the new branch."""
    _document(tmp_path, "K141750", PROSE * 20)
    assert summarise_document(tmp_path, "K141750").gap == GAP_SECTIONS_NOT_SPLIT


def test_no_text_at_all_keeps_its_own_gap(tmp_path):
    """Three states, three codes: nothing to read, read-but-noise, read-but-unheaded."""
    _document(tmp_path, "K100000", "")
    assert summarise_document(tmp_path, "K100000").gap == GAP_SECTION_ABSENT


def test_a_missing_file_falls_through_rather_than_claiming_noise(tmp_path):
    """An unreadable `.txt` is not evidence about the content; the old gap is the honest fallback."""
    (tmp_path / "510k_summary_K999999.json").write_text(json.dumps({
        "identifier": "K999999", "status": "text", "text_chars": 5000, "sections": {},
    }), encoding="utf-8")
    assert summarise_document(tmp_path, "K999999").gap == GAP_SECTIONS_NOT_SPLIT


def test_the_new_code_has_a_sentence():
    """A code without text renders as a raw identifier on the page."""
    from medradar.radar.gaps import GAP_TEXT

    assert GAP_TEXT_UNREADABLE in GAP_TEXT
    text = GAP_TEXT[GAP_TEXT_UNREADABLE]
    assert "二进制" in text
    assert "PDF" in text


# ------------------------------------------------- PDF Portfolio is a third cause (round 632)
PORTFOLIO_NOTICE = (
    "For the best experience, open this PDF portfolio in\n"
    "Acrobat X or Adobe Reader X, or later.\n"
)


def test_a_portfolio_is_not_a_decoding_failure(tmp_path):
    """Measured 2026-12-10: 76 of the 78 text-less sidecars hold exactly this 90-character notice.

    `pdftoppm` renders precisely that page, so OCR returns the sentence and nothing else — the summary is a
    different PDF *inside* the container. Reporting it as 「文本流没解开」 names a cause that is not theirs.
    """
    from medradar.radar.device_view import GAP_DOCUMENT_IS_A_PORTFOLIO

    _document(tmp_path, "K183524", PORTFOLIO_NOTICE)
    assert summarise_document(tmp_path, "K183524").gap == GAP_DOCUMENT_IS_A_PORTFOLIO


def test_noise_is_still_not_a_portfolio(tmp_path):
    """The two causes must not collapse: one is a container, the other is a bad text layer."""
    _document(tmp_path, "K102000", NOISE * 20)
    assert summarise_document(tmp_path, "K102000").gap == GAP_TEXT_UNREADABLE


def test_a_long_document_mentioning_a_portfolio_is_not_one(tmp_path):
    """A real summary may discuss portfolios; only the short notice page is the container itself."""
    _document(tmp_path, "K999001", PORTFOLIO_NOTICE + (PROSE * 40))
    assert summarise_document(tmp_path, "K999001").gap != "document_is_a_portfolio"


def test_the_portfolio_code_has_a_sentence():
    from medradar.radar.device_view import GAP_DOCUMENT_IS_A_PORTFOLIO
    from medradar.radar.gaps import GAP_TEXT

    assert GAP_DOCUMENT_IS_A_PORTFOLIO in GAP_TEXT
    text = GAP_TEXT[GAP_DOCUMENT_IS_A_PORTFOLIO]
    assert "Portfolio" in text or "容器" in text
    assert "Acrobat" in text or "容器" in text
