from medradar.radar.research_pages import _source_url_reason, _source_url_label


def test_empty_source_url_is_not_host_failure():
    assert _source_url_reason("") == "没有原件链接"
    assert _source_url_reason(None) == "没有原件链接"
    assert _source_url_label("") == "没有原件链接"
    assert "主机未通过核验" not in _source_url_label("")


def test_event_number_is_not_host_failure():
    reason = _source_url_reason("2024-1234")
    assert "事件编号" in reason
    assert "主机未通过核验" not in reason


def test_fda_url_has_no_reason():
    assert _source_url_reason("https://www.fda.gov/medical-devices/foo") == ""
    assert _source_url_label("https://www.fda.gov/medical-devices/foo") == ""


def test_non_fda_host_is_host_failure():
    assert "主机未通过核验" in _source_url_reason("https://example.com/x")
