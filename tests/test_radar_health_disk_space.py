from types import SimpleNamespace
from medradar.radar import health

class _FakeLedger:
    def __init__(self, path):
        self.path = str(path)

def _usage(total_gb, free_gb):
    total=int(total_gb*1024**3); free=int(free_gb*1024**3)
    return SimpleNamespace(total=total, used=total-free, free=free)

def test_disk_space_pass_warn_fail(tmp_path, monkeypatch):
    ledger = _FakeLedger(tmp_path/'radar.db')
    monkeypatch.setattr(health.shutil, 'disk_usage', lambda path: _usage(1000, 300))
    assert health._disk_space(ledger)['status'] == 'PASS'
    monkeypatch.setattr(health.shutil, 'disk_usage', lambda path: _usage(100, 7))
    chk = health._disk_space(ledger)
    assert chk['status'] == 'WARN' and chk['severity'] == health.SEVERITY_MAJOR
    monkeypatch.setattr(health.shutil, 'disk_usage', lambda path: _usage(100, 3))
    chk = health._disk_space(ledger)
    assert chk['status'] == 'FAIL' and chk['severity'] == health.SEVERITY_CRITICAL
