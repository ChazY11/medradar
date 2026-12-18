import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_clean_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)

def test_clean_decodes_entities_before_stripping_tags():
    assert daily._clean("A &lt;i&gt;B&lt;/i&gt; &amp; C") == "A B & C"
    assert daily._clean("A &#160;\u200b B") == "A B"
    assert daily._clean("A <=0.5 - >=32 µg/mL") == "A <=0.5 - >=32 µg/mL"
