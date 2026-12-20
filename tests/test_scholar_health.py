from medradar.radar import scholar_external as se

def test_health_recording_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(se, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(se, "HEALTH_FILE", tmp_path / "health.json")
    se.record_source_health("pubmed", "ok", total=12)
    se.record_source_health("openalex", "error", error="HTTP 429")
    se.record_source_health("openalex", "error", error="HTTP 429 again")
    h = se.source_health()
    assert h["sources"]["pubmed"]["last_status"] == "ok"
    assert h["sources"]["pubmed"]["consecutive_failures"] == 0
    assert h["sources"]["openalex"]["last_status"] == "error"
    assert h["sources"]["openalex"]["consecutive_failures"] == 2
    assert "429" in h["sources"]["openalex"]["last_error"]
    se.record_source_health("openalex", "ok", total=3)
    h2 = se.source_health()
    assert h2["sources"]["openalex"]["consecutive_failures"] == 0
    assert h2["sources"]["openalex"]["last_total"] == 3


def test_failure_cooldown_after_two_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(se, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(se, "HEALTH_FILE", tmp_path / "health.json")
    se.record_source_health("openalex", "error", error="HTTP 429")
    assert se.cooldown_remaining("openalex") == 0.0
    se.record_source_health("openalex", "error", error="HTTP 429 again")
    assert se.cooldown_remaining("openalex") > 0
    se.record_source_health("openalex", "ok", total=1)
    assert se.cooldown_remaining("openalex") == 0.0
