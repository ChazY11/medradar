# Audit 16 — rounds 150–159

Sixteenth audit. Ten rounds went into stopping silent degradation: the probe (150), DDL on read paths
(151-152, 154), and three pages that lost content without a word (156-158). This audit asks a different
question, because that class is now covered for the six tables tested and continuing to hunt it would be
tidying rather than finding.

## 1. What ten rounds of honesty text did to readability

Measured on the live deployment: how much of each page is caveat text, and where the first table sits.

```
page                        总字符   说明文字   占比   首个表格
/                             1963     475     27%   @2320
/areas                        4950     273      7%   @868
/area?name=Dental             8925    1257     16%   @2267
/device?query=K213506        14839     681      5%   @1947
/company?q=Medtronic          5151     934     21%   @958
/compare?q=Medtronic,Stryker  2122     689     37%   @522
/sources                      5855     954     18%   @296
/radar                       10522     391      4%   @6508
/map                         11987    1242     12%   @595
/preprints                    1915     193     11%   @264
/paper?id=PMC13713206         1310     107     10%   @1049
```

**`/compare` is 37% caveat** — the highest, and five separate paragraphs. Every sentence is true and
load-bearing; the page had simply never been read as a page since they were added one audit at a time.

## 2. The fix: promote the three that change a conclusion

No claim deleted. Three promoted to a single visible line, the full wording one click away:

```
读这张表前要知道的三件事：专利库只覆盖 92 家已抓取的受让人（「未收录」不等于没有专利）；
论文列是名称匹配，不等于研究这家公司；失效记录是自愿上报的报告数，不是故障率。
  ▸ 完整口径
```

The brand-report block got the same treatment (`名称匹配，不是法定主体归属` visible; the rest behind
`这意味着什么`).

**Two of my own tests failed on this** — one asserted `这是名称匹配`, the other counted `<details>` blocks.
Both were rewritten to assert the claim rather than the phrasing. That is the test doing its job, and it is
worth naming: folding a paragraph changes strings that other people's tests (and mine) pin.

## 3. What the last ten rounds actually closed

```
silent degradation, six tables      fixed: specialty_stats, field_trend, code_leader, paper_field,
                                    maude_failure_index, udi_premarket
writes on read paths                fixed: 12 helpers across 6 modules; probe now fails on a dirty read
crashes on schema drift             fixed: /device 500 -> 200 with "—" (round 154)
tests that expire                   fixed: one (round 158)
```

## 4. What remains, honestly

- **`/` first table at 2320 characters.** The front page's only live data sits below the fold. Not fixed.
- **51 un-instrumented `except Exception`** in the page layer. The six that mattered are fixed; the rest are
  "not proven safe" rather than "known good".
- **The probe's blind spot**: it detects content that shrinks. Content that keeps its size and changes meaning
  (round 158's unfiltered word list) is invisible to it and was found by reading.
- Standing data gaps unchanged: patents 264 records / 92 assignees; `paper_field` covers 2,414 of 5,560
  papers; nine of twenty fields unrankable; 285 bodyless corpus records listed on `/preprints`.

## 5. What the next audit should ask

1. Read `/` and `/device` as a stranger: is the answer above the fold, or is the page a wall of cards?
2. Take the 51 remaining broad excepts and instrument them in one pass — count how often each fires in a week
   of production traffic, then fix the ones that fire.
3. `/map` is the longest page (11,987) and the least audited. It has never been in a breakage run.
