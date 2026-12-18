from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_health_probe_includes_disk_space_in_pipeline_checks():
    script = (ROOT / 'deploy' / 'ops' / 'radar_health.py').read_text(encoding='utf-8')
    assert '"disk_space"' in script
    assert 'critical_sources' in script and 'watermark_legal' in script
