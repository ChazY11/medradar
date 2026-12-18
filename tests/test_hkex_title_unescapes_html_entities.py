from medradar.intelligence.events.hkex import events_from_records


def test_hkex_title_and_summary_unescape_html_entities():
    record = {
        "TITLE": "公告 - 公司人員 &#x2f; 董事名單\u200b和他們的地位和作用",
        "SHORT_TEXT": "A &amp; B<div class='tooltip'>X</div>",
        "DATE_TIME": "15/12/2026 17:00",
        "FILE_LINK": "/listedco/listconews/sehk/2026/1215/2026121501566.pdf",
        "NEWS_ID": "1",
        "STOCK_NAME": "微創醫療",
        "FILE_TYPE": "PDF",
    }
    events = events_from_records([record], company="微創醫療", code="00853")
    assert len(events) == 1, events
    assert "&#x2f;" not in events[0].title
    assert "/" in events[0].title
    assert "\u200b" not in events[0].title
    assert "A & B" in events[0].summary
    assert "<div" not in events[0].summary
    assert "A & B X" in events[0].summary
