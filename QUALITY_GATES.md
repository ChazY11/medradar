# QUALITY_GATES.md — what must pass before a commit is called done

Measured values are from 2026-12-03 unless stated. If a gate is red, the round does not close.

| # | Gate | Command | Current | Blocks |
| --- | --- | --- | --- | --- |
| 1 | Unit + integration suite | `python -m pytest -q` | **2,284 passed, 2 skipped, 297 subtests** | anything |
| 2 | Licence / data inventory | `python tools/governance/check_licence.py` | PASS (20 checks) | anything |
| 3 | CI on GitHub | `gh run list` | **7/7 jobs green** | merge to `main` |
| 4 | Server self-check | `tools/selfcheck.py --record` | 36 items, 0 fail (2 "cannot say") | deployment |
| 5 | Real HTTP check of touched pages | `curl -s -o /dev/null -w '%{http_code}'` | must be 200, and the changed sentence present | the round |
| 6 | Public entry | `https://medradar.icu` | 200, Let's Encrypt valid to 2027-03-02 | any release |
| 7 | Rows-vs-records disclosure | `/ops` block | 4 tables, both counts printed | quoting a count |
| 8 | Nightly job completion | `/ops` ledger | last run **aborted** at the 1 h timeout; fix ships next night | claiming data freshness |
| 9 | Performance regression | external median over 16 routes; first visit after restart | 0.61 s median; after round 2 a restart warms all 13 pages in ~8 s so first visits are 0.04-0.10 s (`/compare` 6.6 s is the outlier) | a performance claim |
| 10 | Mobile layout | CDP emulation 390×844 | overflow 0, tables scroll in place, nav contained | a UI release |
| 11 | Answer-first sweep | `python tools/verdict_sweep.py --require 15` | 16 pages · **8** render a `.verdict` block · **16/16** have a number in the first 300 characters of main text | any page that stops answering first |
| 12 | Latency with the box's state | `python tools/latency_sweep.py --require-quiet` | every page under ~1 s on a quiet box; `/area?name=X` was 2707 ms cold until the warm-up covered the 21 specialty pages, now 0.9 ms | a latency claim whose load1 and warm-up state are not recorded |
| 13 | Kernel / governance meta | `python tools/kernel/wkf.py check` | 4 pass, 2 warn, 0 fail (2026-12-04) | a rule with no source, a resolved entry that lost its numbers, a lowered `--require`, or two current-state files disagreeing |
| 14 | 第一手来源可达（本机，有库时） | `python tools/fda_id_check.py` | **53/53 resolved**（2026-12-06） | 说某个批文链接能用 |

Gates 1-3 and 13 run in CI. Gate 13 is the meta layer: `state`/`views` verify
`PROJECT_STATE.yaml` itself, while gate 13 asks whether the rules that govern the
repository still cite the failures they came from (`tools/kernel/VENDORED.md`).

### Gate 14 is not in CI, and that is measured rather than forgotten

`governance.yml` runs eight jobs - `state`, `views`, `frozen`, `licence`, `links`, `tool-index`, `rule-audit`, `kernel` - and none of
them can host this one. `tools/fda_id_check.py` opens the **3.74 GB** reference store to render the ten group pages
before it checks anything, and a GitHub runner does not have it.

**So gate 14 is a local gate.** It is written down with its reading instead of being left implied, because the
alternative is worse: a check that nobody runs still gets counted as coverage.

What makes it worth writing down anyway: it answers the user's first requirement mechanically. `accessdata.fda.gov`
returns **400 behind an Akamai challenge** to this host, so 55 of the 113 outbound links on the ten pages cannot be
verified the way a reader would verify them. The same 53 K/P numbers resolve **53/53 through openFDA**. Without this
row, 「网页跳转做好」 would be a claim with no instrument behind it.

Run it after any change to `_first_party_url` or to a group page:

```
python tools/fda_id_check.py          # 53/53 resolved through openFDA
python tools/fda_id_check.py --json   # same, as an object
```

Exit `0` all resolved, `1` any unresolved (printed with status), `2` could not check. **A `404` and a network failure
are both reported and neither is reported as fine.**

## How a gate may fail without breaking the rules

- **Blocked, not skipped**: state the blocker and switch to a task that does not depend on it.
- **Never** delete a test, loosen an assertion, or move the goalposts to manufacture a pass.
- A gate that "cannot say" (e.g. export audit on a machine without the corpus) is reported as **skip with a reason**, never as success.
- A threshold in a `--require` gate is a floor that only rises: the highest value ever
  committed to this file is recovered from git history by `tools/kernel/wkf.py`. Raising it
  the round after the measured value reaches it is the intended move; lowering it to get
  green is a gate deleted.
