"""R201: the outside observer's documented public beacon path must reach the real endpoint.

Production measured loopback GET /api/outside-beacon ->404 (catch-all) and POST ->405;
the route existed only under /api/radar/outside-beacon, so /ops always said unmeasured.
"""
from __future__ import annotations

import pytest


def _client(tmp_path, monkeypatch, token="test-beacon-token"):
    # The lightweight offline CI suite intentionally lacks FastAPI. Skip there;
    # the FastAPI/workbench environments execute the real integration test.
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from medradar.product.api import create_app
    from medradar.radar.alpha_gate import AlphaGate

    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    monkeypatch.setenv("MEDRADAR_BEACON_TOKEN", token)
    raw = create_app(radar_dir=tmp_path)
    # Production has MEDRADAR_PUBLIC_ALPHA=1: a bare TestClient missed that the
    # read-only gate returned405 for every POST before routing. Wrap the real gate
    # with public-entry auth off, exactly like the deployed observer path.
    gated = AlphaGate(raw, username="alpha", password_hash="test-hash-is-nonempty",
                      public_entry=True, auth_required=False, public_per_minute=90)
    return TestClient(gated)


def test_public_beacon_get_and_authenticated_post_share_real_state(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    empty = client.get("/api/outside-beacon")
    assert empty.status_code == 200, empty.text
    assert empty.json()["state"] == "unmeasured" and empty.json()["configured"] is True
    # The original internal path remains available for existing consumers.
    assert client.get("/api/radar/outside-beacon").json()["state"] == "unmeasured"

    payload = {"observer": "tc2-nanjing", "routes": {"/": {"status": 200, "last_ms": 123}},
               "streak": 0, "failing": None}
    unauth = client.post("/api/outside-beacon", json=payload)
    assert unauth.status_code == 403 and unauth.json()["detail"]["code"] == "bad_beacon_token"
    # The exception is exact-path POST only: unlisted API paths stay invisible (404)
    # and an allowed prefix without the exception still rejects writes at the gate (405).
    assert client.post("/api/other-write", json=payload).status_code == 404
    assert client.post("/api/radar/outside-beacon", json=payload).status_code == 405

    posted = client.post("/api/outside-beacon", json=payload, headers={"X-Medradar-Beacon": "test-beacon-token"})
    assert posted.status_code == 200, posted.text
    assert posted.json()["stored"] is True
    assert (tmp_path / "outside_probe.json").is_file()

    state = client.get("/api/outside-beacon").json()
    assert state["state"] == "answering" and state["observer"] == "tc2-nanjing"
    assert state["received_at"] and state["facts"]["ok"] == 1

    # Token remains enforced on the alias; an unset process token refuses service.
    client.get("/api/outside-beacon").json()
    monkeypatch.delenv("MEDRADAR_BEACON_TOKEN", raising=False)
    refused = client.post("/api/outside-beacon", json=payload, headers={"X-Medradar-Beacon": "test-beacon-token"})
    assert refused.status_code == 503 and refused.json()["detail"]["code"] == "beacon_not_configured"
