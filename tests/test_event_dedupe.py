"""SHOWCASE-001: event dedupe uses explicit same-source identity only, never title alone."""
from medradar.radar.event_dedupe import dedupe_key


def test_same_source_accession_is_same_key_but_cross_source_is_not():
    a = {"source_id": "sec_edgar", "extra_json": '{"accession": "0001193125-26-467272"}'}
    b = {"source_id": "sec_edgar", "extra_json": '{"accession": "0001193125-26-467272"}'}
    c = {"source_id": "hkex_news", "extra_json": '{"accession": "0001193125-26-467272"}'}
    assert dedupe_key(a) == dedupe_key(b)
    assert dedupe_key(a) != dedupe_key(c)
    assert dedupe_key(a) == "sec_edgar:accession:0001193125-26-467272"


def test_title_only_or_unidentified_is_not_deduped():
    assert dedupe_key({"source_id": "cninfo_announcements", "title": "Same title"}) == ""
    a = {"source_id": "cninfo_announcements", "extra_json": '{"announcement_id": "1225705229"}'}
    b = {"source_id": "cninfo_announcements", "extra_json": '{"announcement_id": "1225664702"}'}
    assert dedupe_key(a) != dedupe_key(b)


def test_bfarm_notice_id_is_used_instead_of_title_or_listing_date():
    a = {"source_id": "bfarm_fsn", "extra_json": '{"notice_id": "51148-26"}'}
    b = {"source_id": "bfarm_fsn", "extra_json": '{"notice_id": "53874-26"}'}
    assert dedupe_key(a) != dedupe_key(b)
    assert dedupe_key(a) == "bfarm_fsn:notice_id:51148-26"
