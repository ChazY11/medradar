from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_deploy_release_checks_tarball_content_against_main():
    text = (ROOT / "tools" / "deploy_release.sh").read_text(encoding="utf-8")
    assert "diff -qr" in text
    assert "tarball 内容与 GitHub main 不一致" in text
    assert "exit 8" in text
