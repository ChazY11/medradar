from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_pma_project_documentation_is_absolute_file_url():
    text = (ROOT / 'deploy/ops/medradar-pma-project.service').read_text(encoding='utf-8')
    line = next(l for l in text.splitlines() if l.startswith('Documentation='))
    assert line == 'Documentation=file:/srv/medradar/radar/app/docs/radar/OPS.md'
    assert not line.endswith('=docs/radar/OPS.md')
