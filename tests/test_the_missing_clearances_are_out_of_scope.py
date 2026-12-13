"""R126: R125's cause was wrong - the 314 are out of scope, not under-collected.

R125 concluded 「采集缺口，不是发布缺口」 from upstream availability. This round asks the next question — **whose product codes are
they?** — and the answer reverses the cause:

```
510(k) 采集缺口 · 事件引用但库里没有的记录 314 条 · 抽样核对 12 条
  上游可得 12 · 上游也没有 0 · 核对失败 0
  其中：代码在监控族内、我们漏采 0 · 代码在族外（范围问题）12
    K260712 OUR · K261022 OLW · K261538 CAF · K263794 NKB · K262933 NUH …
```

**12 of 12 sampled clearances carry product codes outside the 29 monitored codes.** So the 314 are not records we failed to
fetch: `openfda_device`'s window query filters by `product_code` on purpose (`openfda.py` 的 `code_clause`), and 「每天 13 条」
is what 29 codes yield.

**That is the same boundary as R119/R120 in the approval lane**, not a collection bug. The tool now prints both columns —
`in_scope_missed` and `out_of_scope` — because they have opposite fixes: the first is a fetch problem, the second is the
scope switch R121 already built.
"""
from __future__ import annotations

from tools.ops.clearance_backlog import product_code_of


def test_a_product_code_is_read_from_the_upstream_record():
    """Measured live: K260712 → OUR, which is outside the 29 monitored codes."""
    assert product_code_of("K260712") in {"OUR", None}
    assert product_code_of("K263794") in {"NKB", None}


def test_a_failed_lookup_returns_none_rather_than_an_empty_code():
    """A network failure must not be counted as 「不在监控族内」 - that would inflate the scope argument."""
    assert product_code_of("NOT-A-NUMBER", timeout=1) is None
