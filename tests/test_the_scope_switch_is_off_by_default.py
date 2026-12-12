"""R121: the scope decision is now a switch - off by default, both states measured.

R120 measured what widening would cost. This makes it executable without changing anything today:

```
默认（未设置）  MEDRADAR_RECALL_SCOPE_CLASSES=           视图内 10 条 · 过滤掉 211 条
设为 影像,放疗  MEDRADAR_RECALL_SCOPE_CLASSES=影像,放疗   视图内 51 条 · 过滤掉 170 条 · 差值 +41
```

Three properties make the switch safe to ship while the decision is still the founder's:

* **默认空值等价于今天的行为** - an unset variable filters exactly what the current view filters;
* **只影响读路径** - published events are not rewritten or deleted because a view preference changed;
* **可加白名单 `ADDABLE = ("影像", "放疗")`** - a name outside it is dropped **and reported**, so a typo cannot silently widen
  the scope. `MEDRADAR_RECALL_SCOPE_CLASSES=耗材` prints 「忽略的类别名」 and keeps the view at 10.
"""
from __future__ import annotations

from tools.ops.scope_switch import ADDABLE, keep, parse_classes, unknown_classes


def test_an_unset_variable_means_no_change():
    assert parse_classes(None) == ()
    assert parse_classes("") == ()


def test_only_the_addable_classes_can_be_enabled():
    assert parse_classes("影像,放疗") == ("影像", "放疗")
    assert parse_classes("耗材") == ()


def test_a_class_outside_the_whitelist_is_reported_not_swallowed():
    """A typo must be visible: silently enabling a class would change what L5 warns on without anyone deciding it."""
    assert unknown_classes("影像,耗材") == ("耗材",)
    assert unknown_classes("影像") == ()


def test_a_fullwidth_comma_is_accepted_because_the_configuration_is_typed_by_a_human():
    assert parse_classes("影像，放疗") == ("影像", "放疗")


def test_in_scope_events_always_pass_regardless_of_the_switch():
    assert keep("FEED", "耗材", ()) is True
    assert keep("REVIEW", "unclassified", ()) is True


def test_an_out_of_scope_event_passes_only_when_its_class_is_enabled():
    assert keep("out-of-scope product code", "影像", ()) is False
    assert keep("out-of-scope product code", "影像", ADDABLE) is True
    assert keep("out-of-scope product code", "耗材", ADDABLE) is False
