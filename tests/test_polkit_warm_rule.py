"""The warm-up the web unit starts on restart must actually be allowed to start.

Why this file exists
--------------------
`medradar-radar-web.service` runs `systemctl --no-block start medradar-warm.service` in
ExecStartPost, because a `Type=oneshot` dependency does not re-run once it has succeeded - without
that line the pages stay cold after every restart.

Measured 2026-12-05: the call had never worked. `/etc/polkit-1/rules.d/` was empty, so systemd
answered every attempt with

    Failed to start medradar-warm.service: Interactive authentication required.

ten times in three hours. The warm-up therefore never ran on restart, and the first reader after a
deploy paid the cold build until the 5-minute timer caught up - which is the exact cost the unit was
written to remove.

Two things have to stay true, and neither is visible from the code alone:

* the rule ships with the repository, because `/etc/` is not in a release and a new box would
  otherwise inherit the same silent refusal;
* the rule stays narrow. A rule that grants `manage-units` to the `medradar` user would let a
  compromised web process stop the scheduler, the watchdog or anything else. The grant is one unit,
  one verb, one user.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULE = ROOT / "deploy" / "ops" / "50-medradar-warm.rules"


def test_the_rule_ships_with_the_repository():
    """`/etc/polkit-1/rules.d/` is not in a release, so the rule has to come from here."""
    assert RULE.is_file(), "a new box would refuse the warm-up start with no rule in the repo"


def test_the_rule_names_the_two_units_and_the_one_verb():
    text = RULE.read_text(encoding="utf-8")
    assert 'var unit = action.lookup("unit");' in text
    assert 'unit == "medradar-warm.service" || unit == "medradar-map.service"' in text
    assert 'action.lookup("verb") != "start"' in text
    assert 'subject.user != "medradar"' in text


def test_the_rule_is_scoped_to_that_unit_not_to_unit_management():
    """A grant of manage-units to medradar would let a compromised web process stop anything."""
    text = RULE.read_text(encoding="utf-8")
    assert "medradar-warm.service" in text
    assert "medradar-map.service" in text
    # No wildcard, no bare action grant, no other unit named.
    assert '"*"' not in text
    assert "polkit.Result.YES;" in text
    grants = [line for line in text.splitlines() if "polkit.Result.YES" in line]
    assert len(grants) == 1, "exactly one grant"


def test_the_web_unit_still_starts_the_warm_up_on_restart():
    """The rule only matters because this line exists; if it goes, the rule is dead weight."""
    web = (ROOT / "deploy" / "systemd" / "medradar-radar-web.service").read_text(encoding="utf-8")
    assert "systemctl --no-block start medradar-warm.service" in web
