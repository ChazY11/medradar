"""R104: a letter is not a summary - but it is an official statement, and it can be read as one.

R102 named 53 documents `letter`. This round extracts the three things such a letter actually states, into their own table:

```
fda_letter_fact · 53/53 份解析成功
  有决定日期 53 · 有提交编号 52 · 有商品名 46
  K253508: October 29, 2026 · Powder Free Nitrile Examination Glove, Cobalt Blue, Violet Blue, and White
  K254226: October 27, 2026 · PulseAPI SmartWatch
  K263560: September 30, 2026 · Sterile Insulin Syringes for
```

**Deliberately no spec values.** A letter is a decision notice, not a device description: its numbers are page numbers,
dates and phone numbers. Counting them as parameters is exactly the R94 failure (a form notice read as a specification), so
the tool's output says so on its own last line.

The `decision_date` + `submission_no` pair is the useful part: for 46 subjects we can now say **when the agency decided and
about which product**, from the original document, without pretending the letter contains a summary.
"""
from __future__ import annotations

from tools.ops.letter_facts import parse

LETTER = """U.S. Food & Drug Administration
10903 New Hampshire Avenue
Silver Spring, MD 20993
October 29, 2026
Trade Name: Vietglove C
Re: K253508
Dear Mr. Smith,
We have reviewed your premarket notification and find it substantially equivalent.
"""


def test_the_decision_date_is_read_as_written():
    assert parse(LETTER, "K253508")["decision_date"] == "October 29, 2026"


def test_the_submission_number_is_read():
    assert parse(LETTER, "K253508")["submission_no"] == "K253508"


def test_the_trade_name_is_read_without_the_colon():
    assert parse(LETTER, "K253508")["trade_name"] == "Vietglove C"


def test_a_letter_without_a_trade_name_reports_none_rather_than_guessing():
    text = LETTER.replace("Trade Name: Vietglove C\n", "")
    assert parse(text, "K253508")["trade_name"] is None


def test_nothing_is_invented_when_the_field_is_absent():
    result = parse("Dear Sir,\nWe acknowledge receipt.\n", "K253508")
    assert result["decision_date"] is None
    assert result["submission_no"] is None
    assert result["trade_name"] is None
