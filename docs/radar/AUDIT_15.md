# Audit 15 — rounds 140–149

Fifteenth audit. This one ran the tool audit 14 was built from, and then asked its second question: **which
page prints a number from a table it never checks the state of.**

## 1. The tool, run on production

```
2 silent of 8
specialty_stats    areas:sizes          honest
field_trend        areas:trends         silent   <-  the raw read
field_trend        areas:trends(page)   honest   <-  paired with field_trends_status
code_leader        device:peers         silent   <-  the raw read
code_leader        device:peers(page)   honest   <-  paired with status
paper_field        radar:recent         honest
paper_field        radar:recent(page)   honest
store_stats        home:counts(page)    honest
```

Every page-level path is honest. The two silent rows are the raw helpers, which the pages pair with a status
call - and both pairs are now covered by a failing test if the pairing is removed.

## 2. The defect: `scalar()` answered 0 for a failure

The company page's six headline numbers come through one helper:

```python
def scalar(sql, args):
    try:
        return int(store.conn.execute(sql, args).fetchone()[0])
    except Exception:
        return 0          # <- a broken table becomes "zero devices"
```

A missing or moved `maude_failure_index` therefore printed:

```
注册设备 45,433   批文 121   失效记录 0
```

The first two are right and the third is a lie with no marker - the worst shape of this defect family, because
the row is *mostly* correct, so nothing looks wrong.

Fixed: `scalar` returns **None** and records `{sql, error}`; `n(None)` renders `—`; the page prints one note
naming the tables and reasons:

```
上面有几个数字读不出来（显示为 —）。这些计数直接查表失败，是"读不到"而不是"是 0"：
maude_failure_index：no such table …；udi_premarket：no such column …
```

## 3. Reachability of the gap sentences

Audit 14's third question. A static pass in round 141 found all 39 codes in `gaps.py` had a reference somewhere;
that proves a sentence is *mentioned*, not that a branch can *reach* it. This round added two codes
(`papers_corpus_empty`, `specialty_stats_unreadable`) each with a test that emits it, which is the only kind of
proof available. **The remaining 39 are still only statically referenced** - stated, not claimed.

## 4. Counts and availability

```
company page 0.53 s with correct cards (45,433 / 121 / 53,128)
public / 1.04 s · /sources 1.21 s · /preprints 0.97 s
gate 401 · failed units 0 · tunnel restarts 2 (both today, self-healed)
```

## 5. Known and not fixed

- **`scalar`-style helpers elsewhere.** This audit found one helper that turned a failure into a plausible zero.
  The same pattern (catch, return a default that looks like data) is the thing to look for; it has not been
  enumerated.
- **39 gap sentences lack a reachability test.**
- **`/device`'s cards** come from typed objects, not `scalar`, so they were unaffected - verified by reading the
  render path, not by breaking the tables.
- Standing gaps unchanged: patent lane 92 applicants / 264 patents; `paper_field` 2,414 of 5,560; nine of twenty
  fields unrankable; 285 bodyless corpus records (now listed on `/preprints`).

## 6. What the next audit should ask

1. Grep every `except …: return 0` / `return {}` / `return []` in the page layer and ask, for each, "what would a
   reader see if this fired for real?" - the scalar case was one of four.
2. Break `maude_failure_index` on a copy and check the *device* page too, which was reasoned about but not run.
3. Pick three of the 39 unreached gap codes and write the test that makes each one reachable or deletes it.
