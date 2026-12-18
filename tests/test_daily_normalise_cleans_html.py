import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_normalise_clean_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)

def test_normalise_cleans_html_entities_and_tags_globally():
    item = {"source": "X", "source_kind": "news", "title": "A &lt;i&gt;B&lt;/i&gt;",
            "summary": "C &amp; D<div>x</div>", "url": "https://example.test/a", "kind": "other"}
    items = daily.normalise([item], {})
    assert items[0]["title"] == "A B"
    assert items[0]["summary"] == "C & D x"
