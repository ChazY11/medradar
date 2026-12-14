"""R44: 研究记录正文里的裸库表名加中文释义（渲染层替换，旧记录也生效）."""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.research_pages import _gloss_tables  # noqa: E402


def test_a_bare_table_name_gets_a_chinese_gloss_before_it():
    out = _gloss_tables("K263333 在 pma_approval 与 product_name 中都没有行——这个提交号可能不是器械提交号")
    assert "PMA 批文（pma_approval）" in out
    assert "产品名（product_name）" in out


def test_an_already_glossed_name_is_not_doubled():
    text = "PMA 批文（pma_approval）里没有行"
    assert _gloss_tables(text) == text


def test_a_longer_identifier_with_the_table_name_as_prefix_is_untouched():
    out = _gloss_tables("product_codes 不算表名")
    assert out == "product_codes 不算表名"
