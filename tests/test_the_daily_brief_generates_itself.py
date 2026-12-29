r"""The daily brief generates itself, and a deploy cannot forget how.

Round 360. Founder requirement 5 is 自动生成每日情报页面 — a page that only appears when a human runs a command is not
automatic.

**Installed and measured on the box 2026-12-06:**

    /srv/medradar/intel/daily_collect.py   755 root:root   (outside the release, like preprint_nightly.sh)
    /srv/medradar/intel/daily_brief.sh     755 root:root   sets the DB path and reads the key from /srv/medradar/.env
    medradar-daily.timer                   NEXT Mon 2026-12-07 07:01:28 CST   (OnCalendar 07:00, Persistent)
    systemctl start medradar-daily.service -> Result: success, ExecMainStatus: 0
    journal                                wrote .../2026-12-06.json · 12 items · linked 3 · 4/4 sources ok

**Why outside the release.** The box serves one release directory and two branches deploy to it (K-38). A collector
inside the release disappears the moment the other branch deploys. It lives at `/srv/medradar/intel/`, which is also
where `preprint_nightly.sh` lives for the same reason.

**And the bug this exposed.** `deploy/intel/` held four scripts - `fill_papers.sh`, `fill_patents.sh`,
`harvest_papers.sh`, `pipeline.py` - and **no install loop copied any of them**; all four reached `/srv/medradar/intel/`
by hand, with installed copies dated Nov 25 while the repo had moved on. That is the same defect rounds 81 and 82 fixed
for `deploy/ops/`, in a neighbouring directory. `deploy_release.sh` now has a `deploy/intel/*.sh|*.py` loop, so the
fifth script cannot be forgotten either.

**The page still ships in the release.** The timer produces the JSON; `/daily` needs `medradar/radar/daily.py`, which
only exists on the branch until the merge. So today the box accumulates dated briefs while production answers 404 -
visible in K-38, not hidden.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "tools" / "deploy_release.sh"


def _deploy() -> str:
    return DEPLOY.read_text(encoding="utf-8")


def test_the_unit_and_timer_ship_in_the_repo():
    """A unit installed by hand is a unit that disappears on the next rebuild."""
    service = ROOT / "deploy" / "systemd" / "medradar-daily.service"
    timer = ROOT / "deploy" / "systemd" / "medradar-daily.timer"
    assert service.exists() and timer.exists()
    assert "ExecStart=/srv/medradar/intel/daily_brief.sh" in service.read_text(encoding="utf-8")
    assert "OnCalendar=*-*-* 07:00:00" in timer.read_text(encoding="utf-8")
    assert "Persistent=true" in timer.read_text(encoding="utf-8"), "a missed 07:00 must still run"


def test_the_runner_and_collector_ship_in_deploy_intel():
    runner = (ROOT / "deploy" / "intel" / "daily_brief.sh").read_text(encoding="utf-8")
    assert "DEEPSEEK_API_KEY" in runner
    assert "--llm" in runner, "the runner must ask for the model, or the brief is rules-only"
    # Round 366: the collector is NOT shipped under deploy/intel - it lives in tools/ and the runner reads it from
    # the release, so there is one copy and nothing to drift.
    assert (ROOT / "tools" / "daily_collect.py").exists()


def test_the_runner_reads_the_key_from_the_root_only_file():
    """The key is never an argument, never in the repo, never in a command line another user can read."""
    runner = (ROOT / "deploy" / "intel" / "daily_brief.sh").read_text(encoding="utf-8")
    assert "/srv/medradar/.env" in runner
    assert not re.search(r"sk-[a-f0-9]{20,}", runner), "a literal key must never appear"


def test_the_deploy_installs_deploy_intel():
    """The loop that was missing: four scripts had no installer, so they were copied by hand."""
    text = _deploy()
    assert 'for script in "$RELEASE"/deploy/intel/*.sh "$RELEASE"/deploy/intel/*.py' in text
    assert 'target="/srv/medradar/intel/$(basename "$script")"' in text


def test_the_loop_sits_before_the_unit_installation():
    text = _deploy()
    assert text.index("deploy/intel/*.sh") < text.index("deploy/systemd/*.service")


def test_timers_are_enabled_by_the_deploy():
    """A unit installed but not enabled does nothing, and nothing else notices."""
    text = _deploy()
    assert 'systemctl enable --now "$name"' in text


def test_the_repository_holds_no_key():
    key_pattern = re.compile(r"sk-[a-f0-9]{20,}")
    offenders = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix in {".pyc", ".png", ".jpg", ".gz", ".tgz", ".db"}:
            continue
        if ".git" in path.parts:
            continue
        try:
            if key_pattern.search(path.read_text(encoding="utf-8", errors="ignore")):
                offenders.append(str(path.relative_to(ROOT)))
        except Exception:  # noqa: BLE001
            continue
    assert offenders == [], offenders

def test_the_runner_reads_the_release_copy_not_a_duplicate():
    """Round 366. deploy/intel/daily_collect.py was a copy, and it diverged.

    Measured 2026-12-06: a fix to 	ools/daily_collect.py passed every test and did not reach the box, because the
    deploy installs deploy/intel/ and the runner executed that stale copy. Two files holding the same code is the
    defect; one source of truth is the fix.
    """
    runner = (ROOT / "deploy" / "intel" / "daily_brief.sh").read_text(encoding="utf-8")
    assert "/srv/medradar/radar/app/tools/daily_collect.py" in runner
    assert (ROOT / "tools" / "daily_collect.py").exists()
    assert not (ROOT / "deploy" / "intel" / "daily_collect.py").exists(), (
        "a second copy under deploy/ will drift from tools/")


def test_a_stale_brief_says_how_old_it_is():
    """The 07:00 timer is the only step with no human in it, and a failed run leaves no trace on the page.

    Measured 2026-12-06: nothing on /daily compared its own date to the clock, so a reader looking for 「昨天发生了
    什么」 would see yesterday's brief and no way to tell it was not today's.
    """
    from medradar.radar import daily

    payload = {"date": "2026-12-04", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-04",
               "counts": {"items": 0, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": []}
    page = daily.page("2026-12-04", payload, dates=["2026-12-04"], today="2026-12-06")
    assert "最新一份不是今天的" in page
    assert "2026-12-04" in page and "2026-12-06" in page
    assert "2</b> 天前" in page


def test_todays_brief_carries_no_staleness_banner():
    from medradar.radar import daily

    payload = {"date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-06",
               "counts": {"items": 0, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": []}
    page = daily.page("2026-12-06", payload, dates=["2026-12-06"], today="2026-12-06")
    assert "最新一份不是今天的" not in page


def test_the_banner_states_the_fact_and_not_a_cause():
    """A dead source, a stopped timer and a full disk look identical from here, so the page claims none of them."""
    from medradar.radar import daily

    banner = daily._staleness_banner("2026-12-04", "2026-12-06")
    assert "你正在读的不是今天的简报" in banner
    assert "可能是采集失败，也可能是定时任务没有跑" in banner
    for guess in ("定时器故障", "磁盘已满", "源已失效"):
        assert guess not in banner


def test_historical_brief_does_not_claim_to_be_the_newest_brief(monkeypatch):
    """PRODUCT-STABILITY-001 #002: viewing /daily/2026-12-19 while 2026-12-20 exists must not compare 12-19 to today.

    Measured production 2026-12-20: /daily/2026-12-20 is correct, /daily/2026-12-19 claimed 「最新一份不是今天的…
    12-20 这一天简报还没有生成」 although the 12-20 brief existed and 「最新」 opened it.
    """
    from medradar.radar import daily

    payload = {"date": "2026-12-19", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-19",
               "counts": {"items": 0, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": []}
    page = daily.page("2026-12-19", payload, dates=["2026-12-20", "2026-12-19"], today="2026-12-20")
    assert "最新一份不是今天的" not in page
    # The newest brief itself still carries the staleness warning when it is older than today.
    latest = dict(payload, date="2026-12-19", run_date="2026-12-19")
    # The banner deliberately stays silent between 00:00 and 04:30 (before the 04:31 timer; see _staleness_banner).
    # This test is about a brief that is one day stale AFTER the timer hour, so pin the wall clock instead of depending
    # on when pytest runs (it passed at 23:50 and failed at 00:08 on the same code).
    class _AfterTimer(daily.dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 20, 9, 0, 0)
    monkeypatch.setattr(daily.dt, "datetime", _AfterTimer)
    newest_page = daily.page("2026-12-19", latest, dates=["2026-12-19"], today="2026-12-20")
    assert "最新一份不是今天的" in newest_page
