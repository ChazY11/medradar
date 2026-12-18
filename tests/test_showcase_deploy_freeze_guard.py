from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_deploy_release_has_showcase_freeze_guard():
    text = (ROOT / 'tools/deploy_release.sh').read_text(encoding='utf-8')
    assert 'SHOWCASE_DEPLOY_FREEZE' in text
    assert 'MEDRADAR_SHOWCASE_RELEASE' in text
    assert 'exit 9' in text
    assert 'ROLLBACK' in text
