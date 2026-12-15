from medradar.radar.research_pages import is_new_disclosure, _looks_like_event_id, _source_url_reason


def test_recall_is_not_new_disclosure():
    assert is_new_disclosure("safety_event", "2024-1234") is False
    assert is_new_disclosure("recall", "https://www.fda.gov/x") is False
    assert is_new_disclosure("adverse_event", "") is False


def test_approval_and_launch_are_new_disclosure():
    assert is_new_disclosure("regulatory_approval", "https://www.fda.gov/x") is True
    assert is_new_disclosure("product_launch", "") is True


def test_unknown_kind_is_not_new_disclosure():
    assert is_new_disclosure("", "") is False
    assert is_new_disclosure(None, None) is False


def test_event_id_is_not_url():
    assert _looks_like_event_id("2024-1234") is True
    assert _looks_like_event_id("https://www.fda.gov/x") is False
    assert _looks_like_event_id("") is False


def test_event_id_reason_not_host_failure():
    reason = _source_url_reason("2024-1234")
    assert "事件编号" in reason
    assert "主机未通过核验" not in reason
