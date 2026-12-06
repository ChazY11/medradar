"""The resource guard must name the true reason it refuses, because the remedies differ.

Why this file exists
--------------------
Measured 2026-12-05 on the 2 vCPU / 4 GB production box: the AI lane passes `estimated_model_mb`
of 3,300, the guard multiplies by 1.5 and demands **4,950 MB of headroom** against a **3,724 MB
total**. The guard was always going to refuse, and it said:

    available memory 2095 MB is below the 4950 MB floor

which reads as "free four gigabytes and retry". No amount of freeing helps when the requirement
exceeds the machine, so that sentence sends the operator to a remedy that cannot work while the real
choice - a smaller model - stays invisible.

The two cases now have different sentences, and this file pins that:

* a model larger than the host's total memory is refused with the arithmetic stated, and the
  decision is independent of how much memory happens to be free;
* a model that fits is judged against what is currently available, as before.
"""

from __future__ import annotations

from types import SimpleNamespace

import medradar.radar.resources as resources
from medradar.radar.resources import ResourceGuard as Guard


class _Snapshot(SimpleNamespace):
    """Mimics ResourceSnapshot: attribute access plus a self-description for `detail`."""

    def as_dict(self) -> dict:
        return dict(vars(self))


def _pin(monkeypatch, *, available_mb, total_mb, disk_free_mb=50_000.0):
    def fake(*_args, **_kwargs):
        return _Snapshot(available_mb=available_mb, total_mb=total_mb,
                         disk_free_mb=disk_free_mb, cpu_count=2, load_average=0.4,
                         peak_rss_mb=None)
    monkeypatch.setattr(resources, "snapshot", fake)


def test_a_model_bigger_than_the_host_is_refused_with_the_arithmetic(monkeypatch):
    _pin(monkeypatch, available_mb=2095.0, total_mb=3724.0)   # the production box
    decision = Guard().evaluate(None, estimated_model_mb=3300.0)
    assert decision.allowed is False
    assert "more than this host's" in decision.reason
    assert "cannot help" in decision.reason
    assert decision.detail["needed_mb"] == 4950.0
    assert decision.detail["total_mb"] == 3724.0


def test_that_refusal_does_not_depend_on_how_much_is_free(monkeypatch):
    """Even a perfectly idle host cannot hold a model larger than its own memory."""
    _pin(monkeypatch, available_mb=3700.0, total_mb=3724.0)
    decision = Guard().evaluate(None, estimated_model_mb=3300.0)
    assert decision.allowed is False
    assert "more than this host's" in decision.reason


def test_a_model_that_fits_is_judged_against_what_is_free(monkeypatch):
    _pin(monkeypatch, available_mb=2095.0, total_mb=3724.0)
    decision = Guard().evaluate(None, estimated_model_mb=200.0)   # wants 300 MB headroom
    assert decision.allowed is True


def test_a_small_model_can_still_be_refused_when_the_host_is_busy(monkeypatch):
    """The ordinary floor still applies: this is not a way to bypass it."""
    _pin(monkeypatch, available_mb=10.0, total_mb=3724.0)
    decision = Guard().evaluate(None, estimated_model_mb=200.0)
    assert decision.allowed is False
    assert "below the" in decision.reason
