"""Flagship static images receive a short private cache policy."""
from medradar.radar.alpha_gate import cache_policy


def test_flagship_image_cache():
    assert cache_policy("/flagship/assets/farawave-31mm-flower.jpg") == b"private, max-age=86400"
    assert cache_policy("/flagship/assets/micra-av2-official.png") == b"private, max-age=86400"
    assert cache_policy("/flagship") == b"no-store"
    assert cache_policy("/api/radar/my-radar/history") == b"public, max-age=300"


def test_flagship_report_cache():
    assert cache_policy("/flagship/access-nt-probnp-k262109/report.pdf") == b"private, max-age=86400"
    assert cache_policy("/flagship/not-a-report.txt") == b"no-store"


def test_flagship_cover_cache():
    assert cache_policy("/flagship/assets/cover/access-nt-probnp-k262109.svg") == b"private, max-age=86400"
