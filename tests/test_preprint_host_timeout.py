from __future__ import annotations

from pathlib import Path

from medradar.radar.scheduler import build_fetcher
from medradar.radar.taxonomy import load_taxonomy

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "radar"


def test_biorxiv_and_medrxiv_get_the_longer_preprint_policy():
    fetcher = build_fetcher(load_taxonomy(str(CONFIG_DIR)))
    for url in ("https://api.biorxiv.org/details/biorxiv/2026-12-16/2026-12-17",
                "https://api.medrxiv.org/details/medrxiv/2026-12-16/2026-12-17"):
        policy = fetcher.policy_for(url)
        assert policy.timeout_seconds == 60.0, policy
        assert policy.max_attempts == 4, policy
        assert policy.backoff_cap_seconds == 30.0, policy
    assert fetcher.policy_for("https://example.test/").timeout_seconds == 30.0
