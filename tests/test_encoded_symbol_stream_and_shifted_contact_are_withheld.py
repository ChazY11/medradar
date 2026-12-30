"""Encoded symbol streams and shifted administrative/contact blocks must not publish numeric values."""
from __future__ import annotations

from medradar.radar import specs


SYMBOL_WHY = "garbled text: encoded symbol stream"
SHIFT_WHY = "garbled text: shifted-font words"

# Real effective K261816 clause (page uses refreshed sections, not the stale stored snapshot).
K261816_OFFICE_FOOTER = (
    "Office of In Vitro Diagnostics Office of Product Evaluation and Quality Center for Devices and "
    "Radiological Health Enclosure = = = = = = > ? = > =@ = =A =B= = C = =D = E F = = D = G HIJIK "
    "=LAJJ? =M = N =O A I A = B = = D D P= = D F = F = C D = =QRS= T RC = U = C D = = RE II NJV? "
    "RE II NJ > = = > =O =J? V = B = C D P= = D F = > =O J IJ = = ?@= > A > B W = B = = D D P= "
    "= D F HXB D DY X D DYK = = U H"
)
K252918_CORRUPT_LINE = "Breast size, $ % $ ! 0 ! + 1 & 0 & 65 mm and > 65 mm."
# Real shifted-font contact header from effective K263063. The numeric hit is appended only to exercise
# withholding on the same decoded vocabulary; the production block also yields 7 h / 5 h hits.
CONTACT_HEADER = "%DQQRFN 6XLWH %RLVH ,' 86$ &RQWDFW 3HUVRQ DQG 7LWOH"


def test_real_k261816_encoded_office_footer_does_not_publish_1_watt():
    # The page's clause string is capped at 400 characters; the numeric hit can sit further inside the
    # same sentence. Put a readable 1 W at the start of this real encoded stream to exercise extraction.
    assert specs._unreadable_clause_reason(K261816_OFFICE_FOOTER) == SYMBOL_WHY
    diagnostics: dict = {}
    assert specs.extract_parameters("1 W " + K261816_OFFICE_FOOTER, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_statistics"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {SYMBOL_WHY}


def test_real_k252918_corrupted_breast_size_line_does_not_publish_65mm():
    diagnostics: dict = {}
    assert specs.extract_parameters(K252918_CORRUPT_LINE, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert diagnostics["rejected"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {SYMBOL_WHY}


def test_shifted_contact_vocabulary_recalls_multiple_distinct_words_and_withholds_numeric_hit():
    words = specs._shifted_font_words(CONTACT_HEADER)
    assert {"suite", "person", "title", "and"} <= words
    diagnostics: dict = {}
    assert specs.extract_parameters(CONTACT_HEADER + " 7 h.", diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert diagnostics["rejected"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {SHIFT_WHY}


def test_one_short_decoded_administrative_token_alone_does_not_withhold_a_normal_spec():
    text = "The FRP adapter measures 5 mm."
    assert specs._shifted_font_words(text) == {"com"}
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert ("5", "mm") in [(item.value, item.unit) for item in found]
    assert diagnostics["excluded_unreadable"] == 0


def test_legitimate_operator_bearing_technical_clauses_stay_below_stream_threshold():
    for text in (
        "15%~80% RH Temperature:",
        "90% RH At +60°C:",
        "+1% / + 4.3 % with bolus volume at 5 mL with bolus rate of 1200 mL/h -1.1 % / + 6.",
        "Humidity 15% to 95%, non - condensing 15% to 95%, non - condensing Same.",
    ):
        assert specs._unreadable_clause_reason(text) == ""
