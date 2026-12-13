"""#926：事件编号不是 URL，不得被当成原件链接。

日报曾把 TREO 召回的事件编号写进 source_url，页面把它渲染成「原文链接」。
`research._is_fda_source_url` 现在要求 http(s) + 含点主机名 + FDA 白名单；
这里锁住「纯编号一律拒绝」这一条，防止回退。
"""

from medradar.radar.research import _is_fda_source_url


REJECTED = [
    "TREO-2024-001",
    "#12345",
    "12345",
    "Z-1234-2024",
    "event:98765",
    "",
    "fda.gov",
    "www.fda.gov/cdrh",
    "ftp://www.fda.gov/x.pdf",
    "https://evil.com/x.pdf",
    "https://fda.gov.evil.com/x.pdf",
]

ACCEPTED = [
    "https://www.fda.gov/x.pdf",
    "http://fda.gov/y",
    "https://www.accessdata.fda.gov/cdrh_docs/pdf/K213799.pdf",
]


def test_event_numbers_are_not_source_urls():
    for value in REJECTED:
        assert _is_fda_source_url(value) is False, value


def test_fda_urls_are_accepted():
    for value in ACCEPTED:
        assert _is_fda_source_url(value) is True, value
