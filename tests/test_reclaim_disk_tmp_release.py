import importlib.util, os, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('reclaim_disk_test', ROOT / 'tools/reclaim_disk.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def _touch(path, age):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text('x', encoding='utf-8')
    t = time.time() - age; os.utime(path, (t, t))

def test_prune_tmp_release_only_old_matching_release_artifacts(tmp_path):
    _touch(tmp_path/'rel-old'/'a.txt', 600)
    _touch(tmp_path/'rel-new'/'a.txt', 30)
    _touch(tmp_path/'release-old.tgz', 600)
    _touch(tmp_path/'src-old.tgz', 600)
    _touch(tmp_path/'unrelated.txt', 600)
    t = time.time() - 600; os.utime(tmp_path/'rel-old', (t, t))
    removed, freed = mod.prune_tmp_release(tmp_path, min_age_seconds=300, now=time.time())
    assert removed == 3 and freed == 3
    assert not (tmp_path/'rel-old').exists() and not (tmp_path/'release-old.tgz').exists()
    assert not (tmp_path/'src-old.tgz').exists()
    assert (tmp_path/'rel-new').exists() and (tmp_path/'unrelated.txt').exists()
