from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_public_tunnel_start_limit_is_in_unit_section():
    text = (ROOT / 'deploy/systemd/medradar-public-tunnel.service').read_text(encoding='utf-8')
    unit = text.split('[Unit]',1)[1].split('[Service]',1)[0]
    service = text.split('[Service]',1)[1].split('[Install]',1)[0]
    assert 'StartLimitIntervalSec=0' in unit
    assert 'StartLimitIntervalSec' not in service
