from medradar.radar.source_health import is_event_number


def test_event_number_rejects_path_separator():
    """带路径分隔符的编号不是纯编号，不得被当成事件编号。"""
    assert is_event_number("K263827/foo") is False
    assert is_event_number("K263827\\foo") is False
    assert is_event_number("K263827") is True
