from __future__ import annotations

from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "deploy_release.sh"


def test_deploy_refuses_a_commit_that_is_not_the_current_github_main():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "repos/ChazY11/medradar/commits/main" in text
    assert '"$SHA" != "$MAIN_SHA"' in text, "a stale or non-main SHA must be refused"
    assert "exit 7" in text
    assert "MEDRADAR_ALLOW_NON_MAIN" in text, "an explicit escape hatch must exist"
    assert "${ROLLBACK:-false}" in text, "rollback deploys must stay possible"
