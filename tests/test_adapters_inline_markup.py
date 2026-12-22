"""Inline markup inside a word must not split the word.

``2<sup>nd</sup>-line`` and ``<i>Escherichia coli</i>`` arrive in openFDA / Europe PMC /
vendor text. A naive ``re.sub("<[^>]+>", " ")`` turns the first into ``2 nd -line``, so a reader
searching ``2nd-line`` still misses the record after cleaning. The shared helper collapses inline
tags to nothing, turns block tags into a space (so two words cannot be glued), and leaves
comparison operators (``P<0.05``, ``<=0.5``, ``>=32``) intact.
"""

from medradar.radar.adapters._text import plain_text
from medradar.radar.adapters.crossref import _strip_markup as strip_crossref
from medradar.radar.adapters.draeger import _clean as clean_draeger
from medradar.radar.adapters.europepmc import _plain_title as plain_europepmc
from medradar.radar.adapters.maude import _plain as plain_maude
from medradar.radar.adapters.nih_reporter import _plain as plain_nih
from medradar.radar.adapters.openalex import _plain as plain_openalex
from medradar.radar.adapters.openfda import _plain as plain_openfda
from medradar.radar.adapters.openfda_recall import _plain as plain_recall
from medradar.radar.adapters.philips import _clean as clean_philips
from medradar.radar.adapters.pma import _plain as plain_pma


def test_plain_text_keeps_inline_word_whole_and_block_boundary():
    assert plain_text("2<sup>nd</sup>-line") == "2nd-line"
    assert plain_text("<i>Escherichia coli</i>") == "Escherichia coli"
    assert plain_text("A<br>B") == "A B"
    assert plain_text("A<div>B</div>") == "A B"
    # Comparisons start with '<' then a non-letter, so they are not tags.
    assert plain_text("P<0.05 and <=0.5 and >=32") == "P<0.05 and <=0.5 and >=32"
    assert plain_text("Device &amp; <i>Model</i>\u200b") == "Device & Model"
    # <span>/<small> are layout wrappers on web pages, sometimes holding a bare separator
    # space; they must become a space, not vanish, or two words get glued together.
    assert plain_text("Hello<span> </span>world") == "Hello world"
    assert plain_text("A<small>Note</small>B") == "A Note B"


def test_every_adapter_cleaner_shares_the_inline_rule():
    for cleaner in (
        plain_maude,
        plain_recall,
        plain_nih,
        plain_openfda,
        plain_openalex,
        plain_europepmc,
        strip_crossref,
        clean_philips,
        clean_draeger,
        plain_pma,
    ):
        assert cleaner("2<sup>nd</sup>-line catheter") == "2nd-line catheter", cleaner
        assert cleaner("Device &amp; <b>Model</b> <=0.5") == "Device & Model <=0.5", cleaner


def test_pma_plain_keeps_none_for_empty_and_repairs_cp1252():
    assert plain_pma(None) is None
    assert plain_pma("   ") is None
    # CP1252 0x99 (trade mark) still repaired before the markup rule.
    assert plain_pma("AGENT\u0099 <i>X</i>") == "AGENT™ X"
