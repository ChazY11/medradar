from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_deploy_restarts_the_long_running_scheduler_and_checks_its_freshness():
    text = (ROOT / "tools" / "deploy_release.sh").read_text(encoding="utf-8")
    assert 'SCHEDULER="medradar-radar-scheduler"' in text
    assert 'systemctl restart "$SCHEDULER"' in text
    assert 'deploy_freshness.py --root "$RELEASE" --unit "$SCHEDULER"' in text
    # The restart belongs to the normal restart path, after the web restart block.
    restart_at = text.index('systemctl restart "$SCHEDULER"')
    assert restart_at > text.index('if [ "$RESTART" -eq 1 ]')


def test_scheduler_restart_is_skipped_for_no_restart_deploys():
    text = (ROOT / "tools" / "deploy_release.sh").read_text(encoding="utf-8")
    block = text[text.index('if [ "$RESTART" -eq 1 ]'):text.index('[5/5]')]
    assert 'else' in block
    assert block.index('systemctl restart "$SCHEDULER"') < block.index('else'), "restart must be in the RESTART=1 branch"
