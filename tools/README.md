# tools/ — 这个目录里有什么

**这份文件是生成的，不要手改。**

```
python tools/governance/gen_tool_index.py           # 重新生成
python tools/governance/gen_tool_index.py --check   # 过期时 exit 1
```

`tools/*.py` **149** 个，其中 **107** 个被某份文档或某个测试点名；**42** 个没有任何东西引用——它们仍然列出来，但那一列写着「否」，因为一个被点名却没人跑的工具和一个没被点名的工具都不是答案，而看不出区别最糟。

「点名」统计的是：`AGENTS.md`、`QUALITY_GATES.md`、`BACKLOG.md`、`docs/radar/AUDIT_20_ROUNDS.md`、`docs/radar/LINK_VERIFICATION.md`、`docs/radar/MERGE_PLAN.md`、`LEARNINGS.md`、`KNOWN_ISSUES.md`、`CONSTITUTION.md`，以及 `tests/test_*.py` 的全文。

| 文件 | 它说自己是干什么的（模块 docstring 首行） | 有东西点名吗 |
| --- | --- | --- |
| `abstract_backfill.py` | Retry the records both previous sources called absent, against Crossref. | **否** |
| `acceptance.py` | Acceptance for the five capabilities: five real devices × the sixteen ledger rows, asserted one by one. | 是 |
| `access_paths.py` | What stands between this host and a stable public HTTPS address, measured piece by piece. | 是 |
| `anchor_check.py` | Given a file and a candidate anchor, print every place it matches - before you edit. | 是 |
| `answer_audit.py` | Does /answer show what the code computed, and does the code agree with the database? | 是 |
| `audit_evidence.py` | Round 139: check that the numbers AUDIT_31 cites still match the database and the files. | 是 |
| `audit_objectives.py` | Audit the mission objective against the repository, and emit evidence rather than assertions. | **否** |
| `audit_pubmed_citations.py` | Audit every PubMed reference in the research library manifest against NCBI. | 是 |
| `backfill_510k_corpus.py` | Backfill the 510(k) summary corpus for a date range. | 是 |
| `backfill_daily_entity_names.py` | 把 `intel_event.entities_json` 的 subject 补进已有的 `daily/<date>.json` 的 `entity_name`。 | **否** |
| `backfill_daily_recall_cards.py` | Backfill historical daily FDA recall cards from stored observation payloads. | **否** |
| `backfill_shifted_summaries.py` | Recover the 510(k) summaries whose text arrived through a broken font, and rewrite their sidecars. | 是 |
| `backup_reference.py` | One verified copy of the reference store, taken with SQLite's online backup API. | 是 |
| `basis_check.py` | Does the page and the database agree about the same quantity? | 是 |
| `branch_trail.py` | What the trail looks like **after** the merge, per page, before the merge happens. | 是 |
| `budget_audit.py` | Do the page's budget constants match the arguments the nightly script actually passes? | **否** |
| `budget_rows.py` | Round 140 (audit 31's fix): a night that ran the patent step must have recorded its request budget. | **否** |
| `build_agg_cache.py` | Materialise the three whole-database aggregates so a cold process reads numbers instead of computing them. | 是 |
| `build_code_stats.py` | Pre-aggregate the per-product-code numbers that /code needs, so the page reads one row instead of scanning 5.2M. | 是 |
| `build_lineage.py` | Build `k510_lineage` from the archived 510(k) text. | 是 |
| `build_map.py` | Snapshot the technology map so the page can answer in milliseconds. | 是 |
| `build_overlap_snapshot.py` | Write the overlap-depth snapshot `/groups` reads. | 是 |
| `build_paper_links.py` | Link papers to devices by **product name AND company name in the same title**. | 是 |
| `build_product_names.py` | Product names taken from the receipts themselves: `submission_identity` says 「Device Name X」. | **否** |
| `bulk_patents.py` | Load ODP bulk patent tables into the device register, then report what is queryable. | **否** |
| `caddy_config_check.py` | The Caddyfile for medradar.icu must be valid **before** the day it is needed. | **否** |
| `call_sites.py` | List every public function a module exports and whether anything outside it calls that function. | 是 |
| `checklist_audit.py` | Verify the round-135 review of the checks against the code, not against my memory. | **否** |
| `claims_doc.py` | Write or check `docs/radar/CLAIMS.md` - the hand-written claims and what stands behind each. | **否** |
| `closure_scan.py` | Find module-level functions that reach for a name defined only inside the router factory. | 是 |
| `code_leaders.py` | Materialise the biggest registrants per product code, so a device page can say who else is in its category. | 是 |
| `collect_officials.py` | Collect the people a trial names, so the graph can carry a `person` node. | **否** |
| `collect_pma.py` | Collect FDA premarket approvals (PMA) - the high-risk half of the device record. | **否** |
| `corrections_doc.py` | Write or check `docs/radar/CORRECTIONS.md` - the register of claims that were wrong. | **否** |
| `cpu_by_path.py` | How much CPU each route costs, measured on the process that serves it. | 是 |
| `cpu_per_request.py` | Measure CPU spent per request, instead of quoting a CPU percentage. | 是 |
| `daily_collect.py` | MedRadar Daily: fetch today's real medtech events from four primary sources into one dated brief. | 是 |
| `db_open_check.py` | Open the reference store the way the **service** opens it, and say what happens. | 是 |
| `deploy.py` | Publish this checkout to the host that serves medradar.icu, in one command. | 是 |
| `deploy_drift.py` | Compare the files this deployment actually runs against the copies in the repo. | 是 |
| `deploy_freshness.py` | Is the running service actually running the code that is on disk? | 是 |
| `deploy_stamp.py` | Record which commit is actually deployed, and check it against the release tree. | 是 |
| `device_view.py` | Query one device's full public life: clearance, document sections, failures, gaps. | 是 |
| `disk_headroom.py` | Will the next write fit? | 是 |
| `domain_preflight.py` | Preflight for the stable entry: is medradar.icu actually pointing here, and are the two ports open? | 是 |
| `entry_audit.py` | Probe the public entry from **outside** and record the answer where the site can read it. | 是 |
| `entry_first_ok.py` | Record when a relay address first answered after it was issued. | 是 |
| `entry_plan_audit.py` | Do the reverse-proxy config and the promotion commands describe the same deployment? | 是 |
| `entry_probe_check.py` | Is the recorded external measurement of our entry still current? | 是 |
| `entry_promote.py` | Promote the public entry from the free relay to a stable address - or refuse, with the one step that is missing. | 是 |
| `export_audit.py` | Find export columns that are present but empty for every row. | 是 |
| `export_parity.py` | Do the exports carry the same numbers as the pages they came from? | 是 |
| `export_sizes.py` | How much data the public entry will hand out, measured rather than assumed. | **否** |
| `extract_portfolio_summaries.py` | Extract the 510(k) Summary that FDA ships *inside* a PDF Portfolio, and read its sections. | 是 |
| `fda_id_check.py` | Every K and P number on the ten group pages, resolved through openFDA. | 是 |
| `fetch_510k_index.py` | Download the whole 510(k) index — k_number, decision_date, device_name, applicant, product_code. | **否** |
| `fetch_510k_pages.py` | Fill what the empty PDFs lost, from the FDA decision page. | 是 |
| `field_trends.py` | Materialise the top rising term per field, so /areas can show it without paying for it. | **否** |
| `filing_text.py` | Read an SEC filing's **text**, not its XBRL numbers. | 是 |
| `fill_abstracts.py` | Fill abstracts for records whose full text we could not get. | 是 |
| `final_audit.py` | End-to-end audit: re-run the record's load-bearing scripts and check every claim-bearing artifact. | **否** |
| `first_party_audit.py` | Which identifiers does a page show, and which of them actually open the record? | 是 |
| `fix_claim_p2.py` | Repair claim P2: point it at a committed artifact instead of an uncommitted 5.6 MB prediction dump. | **否** |
| `flagship_blind_probe.py` | Generic read-only blind probe for an unstudied device (no flagship JSON, no hardcoded conclusions). | **否** |
| `flagship_citation_probe.py` | Does a dossier's citation *reproduce* the record it cites? (FLAGSHIP-001, network probe) | 是 |
# tools/ — 这个目录里有什么

**这份文件是生成的，不要手改。**

```
python tools/governance/gen_tool_index.py           # 重新生成
python tools/governance/gen_tool_index.py --check   # 过期时 exit 1
```

`tools/*.py` **149** 个，其中 **107** 个被某份文档或某个测试点名；**42** 个没有任何东西引用——它们仍然列出来，但那一列写着「否」，因为一个被点名却没人跑的工具和一个没被点名的工具都不是答案，而看不出区别最糟。

「点名」统计的是：`AGENTS.md`、`QUALITY_GATES.md`、`BACKLOG.md`、`docs/radar/AUDIT_20_ROUNDS.md`、`docs/radar/LINK_VERIFICATION.md`、`docs/radar/MERGE_PLAN.md`、`LEARNINGS.md`、`KNOWN_ISSUES.md`、`CONSTITUTION.md`，以及 `tests/test_*.py` 的全文。

| 文件 | 它说自己是干什么的（模块 docstring 首行） | 有东西点名吗 |
| --- | --- | --- |
| `abstract_backfill.py` | Retry the records both previous sources called absent, against Crossref. | **否** |
| `acceptance.py` | Acceptance for the five capabilities: five real devices × the sixteen ledger rows, asserted one by one. | 是 |
| `access_paths.py` | What stands between this host and a stable public HTTPS address, measured piece by piece. | 是 |
| `anchor_check.py` | Given a file and a candidate anchor, print every place it matches - before you edit. | 是 |
| `answer_audit.py` | Does /answer show what the code computed, and does the code agree with the database? | 是 |
| `audit_evidence.py` | Round 139: check that the numbers AUDIT_31 cites still match the database and the files. | 是 |
| `audit_objectives.py` | Audit the mission objective against the repository, and emit evidence rather than assertions. | **否** |
| `audit_pubmed_citations.py` | Audit every PubMed reference in the research library manifest against NCBI. | 是 |
| `backfill_510k_corpus.py` | Backfill the 510(k) summary corpus for a date range. | 是 |
| `backfill_daily_entity_names.py` | 把 `intel_event.entities_json` 的 subject 补进已有的 `daily/<date>.json` 的 `entity_name`。 | **否** |
| `backfill_daily_recall_cards.py` | Backfill historical daily FDA recall cards from stored observation payloads. | **否** |
| `backfill_shifted_summaries.py` | Recover the 510(k) summaries whose text arrived through a broken font, and rewrite their sidecars. | 是 |
| `backup_reference.py` | One verified copy of the reference store, taken with SQLite's online backup API. | 是 |
| `basis_check.py` | Does the page and the database agree about the same quantity? | 是 |
| `branch_trail.py` | What the trail looks like **after** the merge, per page, before the merge happens. | 是 |
| `budget_audit.py` | Do the page's budget constants match the arguments the nightly script actually passes? | **否** |
| `budget_rows.py` | Round 140 (audit 31's fix): a night that ran the patent step must have recorded its request budget. | **否** |
| `build_agg_cache.py` | Materialise the three whole-database aggregates so a cold process reads numbers instead of computing them. | 是 |
| `build_code_stats.py` | Pre-aggregate the per-product-code numbers that /code needs, so the page reads one row instead of scanning 5.2M. | 是 |
| `build_lineage.py` | Build `k510_lineage` from the archived 510(k) text. | 是 |
| `build_map.py` | Snapshot the technology map so the page can answer in milliseconds. | 是 |
| `build_overlap_snapshot.py` | Write the overlap-depth snapshot `/groups` reads. | 是 |
| `build_paper_links.py` | Link papers to devices by **product name AND company name in the same title**. | 是 |
| `build_product_names.py` | Product names taken from the receipts themselves: `submission_identity` says 「Device Name X」. | **否** |
| `bulk_patents.py` | Load ODP bulk patent tables into the device register, then report what is queryable. | **否** |
| `caddy_config_check.py` | The Caddyfile for medradar.icu must be valid **before** the day it is needed. | **否** |
| `call_sites.py` | List every public function a module exports and whether anything outside it calls that function. | 是 |
| `checklist_audit.py` | Verify the round-135 review of the checks against the code, not against my memory. | **否** |
| `claims_doc.py` | Write or check `docs/radar/CLAIMS.md` - the hand-written claims and what stands behind each. | **否** |
| `closure_scan.py` | Find module-level functions that reach for a name defined only inside the router factory. | 是 |
| `code_leaders.py` | Materialise the biggest registrants per product code, so a device page can say who else is in its category. | 是 |
| `collect_officials.py` | Collect the people a trial names, so the graph can carry a `person` node. | **否** |
| `collect_pma.py` | Collect FDA premarket approvals (PMA) - the high-risk half of the device record. | **否** |
| `corrections_doc.py` | Write or check `docs/radar/CORRECTIONS.md` - the register of claims that were wrong. | **否** |
| `cpu_by_path.py` | How much CPU each route costs, measured on the process that serves it. | 是 |
| `cpu_per_request.py` | Measure CPU spent per request, instead of quoting a CPU percentage. | 是 |
| `daily_collect.py` | MedRadar Daily: fetch today's real medtech events from four primary sources into one dated brief. | 是 |
| `db_open_check.py` | Open the reference store the way the **service** opens it, and say what happens. | 是 |
| `deploy.py` | Publish this checkout to the host that serves medradar.icu, in one command. | 是 |
| `deploy_drift.py` | Compare the files this deployment actually runs against the copies in the repo. | 是 |
| `deploy_freshness.py` | Is the running service actually running the code that is on disk? | 是 |
| `deploy_stamp.py` | Record which commit is actually deployed, and check it against the release tree. | 是 |
| `device_view.py` | Query one device's full public life: clearance, document sections, failures, gaps. | 是 |
| `disk_headroom.py` | Will the next write fit? | 是 |
| `domain_preflight.py` | Preflight for the stable entry: is medradar.icu actually pointing here, and are the two ports open? | 是 |
| `entry_audit.py` | Probe the public entry from **outside** and record the answer where the site can read it. | 是 |
| `entry_first_ok.py` | Record when a relay address first answered after it was issued. | 是 |
| `entry_plan_audit.py` | Do the reverse-proxy config and the promotion commands describe the same deployment? | 是 |
| `entry_probe_check.py` | Is the recorded external measurement of our entry still current? | 是 |
| `entry_promote.py` | Promote the public entry from the free relay to a stable address - or refuse, with the one step that is missing. | 是 |
| `export_audit.py` | Find export columns that are present but empty for every row. | 是 |
| `export_parity.py` | Do the exports carry the same numbers as the pages they came from? | 是 |
| `export_sizes.py` | How much data the public entry will hand out, measured rather than assumed. | **否** |
| `extract_portfolio_summaries.py` | Extract the 510(k) Summary that FDA ships *inside* a PDF Portfolio, and read its sections. | 是 |
| `fda_id_check.py` | Every K and P number on the ten group pages, resolved through openFDA. | 是 |
| `fetch_510k_index.py` | Download the whole 510(k) index — k_number, decision_date, device_name, applicant, product_code. | **否** |
| `fetch_510k_pages.py` | Fill what the empty PDFs lost, from the FDA decision page. | 是 |
| `field_trends.py` | Materialise the top rising term per field, so /areas can show it without paying for it. | **否** |
| `filing_text.py` | Read an SEC filing's **text**, not its XBRL numbers. | 是 |
| `fill_abstracts.py` | Fill abstracts for records whose full text we could not get. | 是 |
| `final_audit.py` | End-to-end audit: re-run the record's load-bearing scripts and check every claim-bearing artifact. | **否** |
| `first_party_audit.py` | Which identifiers does a page show, and which of them actually open the record? | 是 |
| `fix_claim_p2.py` | Repair claim P2: point it at a committed artifact instead of an uncommitted 5.6 MB prediction dump. | **否** |
| `flagship_blind_probe.py` | Generic read-only blind probe for an unstudied device (no flagship JSON, no hardcoded conclusions). | **否** |
| `flagship_citation_probe.py` | Does a dossier's citation *reproduce* the record it cites? (FLAGSHIP-001, network probe) | 是 |
| `flagship_evidence_check.py` | Evidence gate for the FLAGSHIP-001 machine-readable dossiers under ``docs/data/flagship/``. | 是 |
| `flagship_live_check.py` | Read-only production integration check for FLAGSHIP-002 unified evidence APIs and pages. | **否** |
| `fulltext.py` | Fetch open-access full text into the same sidecar shape the 510(k) corpus uses. | 是 |
| `gap_audit.py` | Every gap code a page can print must exist in the catalogue, and must say whose fact it is. | 是 |
| `github_api.py` | Use the repository's existing git credentials to talk to the GitHub API, without printing them. | **否** |
| `google_patents.py` | Fill the patent tables from Google Patents while the EPO account is under review. | 是 |
| `group_attribution.py` | Group attribution for patent assignees - a small, hand-checked table with its size stated. | **否** |
| `group_regression.py` | One command for the two things that must stay true about the ten group pages. | 是 |
| `host_audit.py` | What is listening on a non-loopback address, and is it something we put there on purpose? | 是 |
| `import_officials.py` | Load the collected trial officials into a table the rest of the code can query. | 是 |
| `import_pma.py` | Backfill PMA records into the store from the full pull, once. | 是 |
| `k510_lineage.py` | Build the 510(k) lineage: which clearance claims which earlier clearance as its predicate. | 是 |
| `latency_sweep.py` | Measure page latency together with the state of the box that produced it. | 是 |
| `link_audit.py` | Every link this site emits must name parameters its route actually accepts. | 是 |
| `link_observed.py` | Link observed papers to fields, using the query that found them. | **否** |
| `live_breakage.py` | Break a copy of the store, load every page in-process, and print what each one says. | 是 |
| `marked_cells_check.py` | 标记格数量的棘轮：census 看不见被标记的格子，所以**盲区本身**要有上限。 | 是 |
| `maude_code_scope.py` | How many MAUDE events sit under the product codes a company registers devices in. | 是 |
| `merge_plan_counts.py` | Print the numbers `docs/radar/MERGE_PLAN.md` states, so the file never has to carry them by hand. | 是 |
| `night_consistency.py` | Do the ages the pages print agree with each other, and with the last night that actually finished? | 是 |
| `night_verdict.py` | Did the last acquisition run finish, and did any of its steps fail? | 是 |
| `nightly_log.py` | One line per nightly step, so a stalled lane is visible without reading the journal. | 是 |
| `nightly_syntax.py` | Check the nightly shell script parses, before a timer discovers it does not. | **否** |
| `number_census.py` | Round 138: count the numbers on the pages that have a named source, and list the ones that do not. | 是 |
| `number_census_check.py` | Round 138, part 2: fetch the three pages and run the census ratchet - the form self-check can call. | 是 |
| `number_provenance.py` | Round 137: where each number on the pages comes from, recomputed rather than asserted. | **否** |
| `ocr_scan.py` | OCR the scanned 510(k) Summaries that the stdlib PDF reader cannot see. | 是 |
| `ocr_scanned_summaries.py` | OCR the scanned 510(k) summaries whose PDFs carry no text layer. | 是 |
| `odp_setup.py` | Install and validate a USPTO ODP API key, then lock the response schema. | **否** |
| `ops_doc.py` | Generate the parts of `docs/radar/OPS.md` that a machine already knows. | 是 |
| `ops_patents.py` | Fill the patent tables from EPO OPS instead of USPTO bulk files. | 是 |
| `ops_snapshot.py` | Write tonight's ops snapshot: self-check totals, dataset ages, nightly steps, deployed commit. | 是 |
| `overlap_depth.py` | How much of the overlap matrix is substance, measured in one pass. | 是 |
| `papers_index.py` | Build the paper-to-device index that the device view uses for its fifth section. | **否** |
| `patent_audit.py` | Every patent number on the coverage page, re-derived from the database and compared. | **否** |
| `patent_hygiene.py` | Find (and optionally drop) patent rows that contradict themselves. | 是 |
| `patent_sources.py` | Which patent sources can this host actually reach, and what does each one need? | 是 |
| `perf_audit.py` | Re-measure every number PERF_20_ROUNDS.md claims, and say which still hold. | 是 |
| `person_audit.py` | Audit the person layer of the trial-officials collection. | **否** |
| `preprints_audit.py` | Re-derive the four numbers on `/preprints` from the files behind them and compare. | 是 |
| `probe_healthz.py` | 在 healthz 失败的那一秒抓现场，而不是事后猜。 | 是 |
| `product_classes.py` | Fill product code -> device class from the FDA classification database. | **否** |
| `project_pma.py` | Project PMA observations from the ledger into `pma_approval` - the checkout-side entry point. | **否** |
| `prune_backups.py` | 按保留份数裁剪三类备份，避免磁盘被无尽增长吃满。 | 是 |
| `query_audit.py` | Find the queries that scan a big table, by exercising the pages and reading their plans. | 是 |
| `quiet_report.py` | Turn the swallow log into "which silent path actually fires, and how often". | 是 |
| `read_page.py` | Read a rendered page as blocks, not as one flattened line. | 是 |
| `rebuild_spec_counts.py` | Recompute `spec_counts` from the corpus — it is five days stale and the extractor changed under it. | 是 |
| `reclaim_disk.py` | Reclaim disk the nightly can afford to lose, before aborting a night for lack of space. | 是 |
| `refresh_fts.py` | Keep the trigram indexes in step with `udi_device`. | **否** |
| `remeasure.py` | Re-measure the numbers that were measured once by hand. | 是 |
| `rising_terms.py` | Materialise the top rising terms per field into ``field_rising``. | 是 |
| `round_end.py` | Run the round-end verification routine in one command. | **否** |
| `selfcheck.py` | Run every check this deployment has, in one command. | 是 |
| `selfcheck_history.py` | Which self-check item failed, when, and how often - the part a live status cannot tell you. | 是 |
| `selfcheck_sensitivity.py` | Which self-check items have evidence that they can actually fail? | 是 |
| `showcase_acceptance.py` | SHOWCASE-001 public production acceptance probe. Read-only, sequential, low-risk. | 是 |
| `source_freshness.py` | Is the product still receiving data, or has a source been dead for weeks without anyone noticing? | 是 |
| `source_parity.py` | Does the coverage page admit every source the health probe knows about? | 是 |
| `spec_counts.py` | 把「每份 510(k) 摘要抽出多少条规格」落成一张小表，供页面与检查互相对照。 | 是 |
| `specialty_stats.py` | Refresh the specialty distribution the /areas page reads. | **否** |
| `stall_audit.py` | Does any data lane report ok while producing nothing, night after night? | 是 |
| `stats_parity.py` | Do the numbers the pages read still match the numbers in the database? | 是 |
| `store_probe.py` | Break each materialised table in turn and record what the reader-facing path does with it. | 是 |
| `store_stats.py` | Refresh the materialised counts the landing page reads. | 是 |
| `sweep_failures.py` | Sweep the MAUDE failure corpus for product codes that have never been covered. | **否** |
| `sync_company_spelling.py` | Record the company spellings that appear in `udi_device` but not in `udi_company`. | **否** |
| `tests_digest.py` | A digest of `tests/`, so a deployment can prove its test suite belongs to its code. | 是 |
| `tool_smoke.py` | Run every server-only tool once, in a throwaway environment, before trusting it on the server. | 是 |
| `top_ten_entities.py` | The ten US medtech groups, resolved to legal entities by WORD, not by substring. | 是 |
| `trail_gate.py` | Is the first-hand trail live yet? One question, one exit code. | 是 |
| `trials.py` | Load clinical trials for a set of sponsors, then report what is queryable. | 是 |
| `truncation_audit.py` | A count must describe the population it names, not the slice that happened to be printed. | 是 |
| `tunnel_history.py` | How long the public address actually survives, measured from its own history. | 是 |
| `update_state_cycle33.py` | Update STATE and BACKLOG for cycle 33 (round-end routine + paper limitations). | **否** |
| `update_state_cycle37.py` | Update STATE and BACKLOG for cycle 37 (roadmap rewrite + mission position update). | **否** |
| `update_state_cycle38.py` | Update STATE and BACKLOG for cycle 38 (methods paper Figure 1). | **否** |
| `update_state_cycle39.py` | Update STATE and BACKLOG for cycle 39 (static figure layout check). | **否** |
| `update_state_final.py` | Final state update: record the completion position and close the consolidation task. | **否** |
| `verdict_sweep.py` | Does every page put an answer in front of the reader? | 是 |
| `verify_pdf_urls.py` | Ask the FDA host whether each derived 510(k) PDF URL exists, and record the answer. | 是 |
| `voices_collect.py` | MedRadar Voices — collect original thinking from people who build medical devices. | 是 |
| `wal_health.py` | WAL 大小与"谁持着参考库"：一个僵持的读者会把 WAL 顶大、并把 CPU 烧掉。 | 是 |
| `warm_pages.py` | Touch the expensive pages once, right after a deploy, so the first reader does not pay for a cold box. | 是 |

## 子目录

- `data003/`
- `governance/`
- `homepage/`
- `kernel/`
- `ops/`
- `probes/`
- `site/`
- `validation/`
 Evidence gate for the FLAGSHIP-001 machine-readable dossiers under ``docs/data/flagship/``. | 是 |
| `fulltext.py` | Fetch open-access full text into the same sidecar shape the 510(k) corpus uses. | 是 |
| `gap_audit.py` | Every gap code a page can print must exist in the catalogue, and must say whose fact it is. | 是 |
| `github_api.py` | Use the repository's existing git credentials to talk to the GitHub API, without printing them. | **否** |
| `google_patents.py` | Fill the patent tables from Google Patents while the EPO account is under review. | 是 |
| `group_attribution.py` | Group attribution for patent assignees - a small, hand-checked table with its size stated. | **否** |
| `group_regression.py` | One command for the two things that must stay true about the ten group pages. | 是 |
| `host_audit.py` | What is listening on a non-loopback address, and is it something we put there on purpose? | 是 |
| `import_officials.py` | Load the collected trial officials into a table the rest of the code can query. | 是 |
| `import_pma.py` | Backfill PMA records into the store from the full pull, once. | 是 |
| `k510_lineage.py` | Build the 510(k) lineage: which clearance claims which earlier clearance as its predicate. | 是 |
| `latency_sweep.py` | Measure page latency together with the state of the box that produced it. | 是 |
| `link_audit.py` | Every link this site emits must name parameters its route actually accepts. | 是 |
| `link_observed.py` | Link observed papers to fields, using the query that found them. | **否** |
| `live_breakage.py` | Break a copy of the store, load every page in-process, and print what each one says. | 是 |
| `marked_cells_check.py` | 标记格数量的棘轮：census 看不见被标记的格子，所以**盲区本身**要有上限。 | 是 |
| `maude_code_scope.py` | How many MAUDE events sit under the product codes a company registers devices in. | 是 |
| `merge_plan_counts.py` | Print the numbers `docs/radar/MERGE_PLAN.md` states, so the file never has to carry them by hand. | 是 |
| `night_consistency.py` | Do the ages the pages print agree with each other, and with the last night that actually finished? | 是 |
| `night_verdict.py` | Did the last acquisition run finish, and did any of its steps fail? | 是 |
| `nightly_log.py` | One line per nightly step, so a stalled lane is visible without reading the journal. | 是 |
| `nightly_syntax.py` | Check the nightly shell script parses, before a timer discovers it does not. | **否** |
| `number_census.py` | Round 138: count the numbers on the pages that have a named source, and list the ones that do not. | 是 |
| `number_census_check.py` | Round 138, part 2: fetch the three pages and run the census ratchet - the form self-check can call. | 是 |
| `number_provenance.py` | Round 137: where each number on the pages comes from, recomputed rather than asserted. | **否** |
| `ocr_scan.py` | OCR the scanned 510(k) Summaries that the stdlib PDF reader cannot see. | 是 |
| `ocr_scanned_summaries.py` | OCR the scanned 510(k) summaries whose PDFs carry no text layer. | 是 |
| `odp_setup.py` | Install and validate a USPTO ODP API key, then lock the response schema. | **否** |
| `ops_doc.py` | Generate the parts of `docs/radar/OPS.md` that a machine already knows. | 是 |
| `ops_patents.py` | Fill the patent tables from EPO OPS instead of USPTO bulk files. | 是 |
| `ops_snapshot.py` | Write tonight's ops snapshot: self-check totals, dataset ages, nightly steps, deployed commit. | 是 |
| `overlap_depth.py` | How much of the overlap matrix is substance, measured in one pass. | 是 |
| `papers_index.py` | Build the paper-to-device index that the device view uses for its fifth section. | **否** |
| `patent_audit.py` | Every patent number on the coverage page, re-derived from the database and compared. | **否** |
| `patent_hygiene.py` | Find (and optionally drop) patent rows that contradict themselves. | 是 |
| `patent_sources.py` | Which patent sources can this host actually reach, and what does each one need? | 是 |
| `perf_audit.py` | Re-measure every number PERF_20_ROUNDS.md claims, and say which still hold. | 是 |
| `person_audit.py` | Audit the person layer of the trial-officials collection. | **否** |
| `preprints_audit.py` | Re-derive the four numbers on `/preprints` from the files behind them and compare. | 是 |
| `probe_healthz.py` | 在 healthz 失败的那一秒抓现场，而不是事后猜。 | 是 |
| `product_classes.py` | Fill product code -> device class from the FDA classification database. | **否** |
| `project_pma.py` | Project PMA observations from the ledger into `pma_approval` - the checkout-side entry point. | **否** |
| `prune_backups.py` | 按保留份数裁剪三类备份，避免磁盘被无尽增长吃满。 | 是 |
| `query_audit.py` | Find the queries that scan a big table, by exercising the pages and reading their plans. | 是 |
| `quiet_report.py` | Turn the swallow log into "which silent path actually fires, and how often". | 是 |
| `read_page.py` | Read a rendered page as blocks, not as one flattened line. | 是 |
| `rebuild_spec_counts.py` | Recompute `spec_counts` from the corpus — it is five days stale and the extractor changed under it. | 是 |
| `reclaim_disk.py` | Reclaim disk the nightly can afford to lose, before aborting a night for lack of space. | 是 |
| `refresh_fts.py` | Keep the trigram indexes in step with `udi_device`. | **否** |
| `remeasure.py` | Re-measure the numbers that were measured once by hand. | 是 |
| `rising_terms.py` | Materialise the top rising terms per field into ``field_rising``. | 是 |
| `round_end.py` | Run the round-end verification routine in one command. | **否** |
| `selfcheck.py` | Run every check this deployment has, in one command. | 是 |
| `selfcheck_history.py` | Which self-check item failed, when, and how often - the part a live status cannot tell you. | 是 |
| `selfcheck_sensitivity.py` | Which self-check items have evidence that they can actually fail? | 是 |
| `showcase_acceptance.py` | SHOWCASE-001 public production acceptance probe. Read-only, sequential, low-risk. | 是 |
| `source_freshness.py` | Is the product still receiving data, or has a source been dead for weeks without anyone noticing? | 是 |
| `source_parity.py` | Does the coverage page admit every source the health probe knows about? | 是 |
| `spec_counts.py` | 把「每份 510(k) 摘要抽出多少条规格」落成一张小表，供页面与检查互相对照。 | 是 |
| `specialty_stats.py` | Refresh the specialty distribution the /areas page reads. | **否** |
| `stall_audit.py` | Does any data lane report ok while producing nothing, night after night? | 是 |
| `stats_parity.py` | Do the numbers the pages read still match the numbers in the database? | 是 |
| `store_probe.py` | Break each materialised table in turn and record what the reader-facing path does with it. | 是 |
| `store_stats.py` | Refresh the materialised counts the landing page reads. | 是 |
| `sweep_failures.py` | Sweep the MAUDE failure corpus for product codes that have never been covered. | **否** |
| `sync_company_spelling.py` | Record the company spellings that appear in `udi_device` but not in `udi_company`. | **否** |
| `tests_digest.py` | A digest of `tests/`, so a deployment can prove its test suite belongs to its code. | 是 |
| `tool_smoke.py` | Run every server-only tool once, in a throwaway environment, before trusting it on the server. | 是 |
| `top_ten_entities.py` | The ten US medtech groups, resolved to legal entities by WORD, not by substring. | 是 |
| `trail_gate.py` | Is the first-hand trail live yet? One question, one exit code. | 是 |
| `trials.py` | Load clinical trials for a set of sponsors, then report what is queryable. | 是 |
| `truncation_audit.py` | A count must describe the population it names, not the slice that happened to be printed. | 是 |
| `tunnel_history.py` | How long the public address actually survives, measured from its own history. | 是 |
| `update_state_cycle33.py` | Update STATE and BACKLOG for cycle 33 (round-end routine + paper limitations). | **否** |
| `update_state_cycle37.py` | Update STATE and BACKLOG for cycle 37 (roadmap rewrite + mission position update). | **否** |
| `update_state_cycle38.py` | Update STATE and BACKLOG for cycle 38 (methods paper Figure 1). | **否** |
| `update_state_cycle39.py` | Update STATE and BACKLOG for cycle 39 (static figure layout check). | **否** |
| `update_state_final.py` | Final state update: record the completion position and close the consolidation task. | **否** |
| `verdict_sweep.py` | Does every page put an answer in front of the reader? | 是 |
| `verify_pdf_urls.py` | Ask the FDA host whether each derived 510(k) PDF URL exists, and record the answer. | 是 |
| `voices_collect.py` | MedRadar Voices — collect original thinking from people who build medical devices. | 是 |
| `wal_health.py` | WAL 大小与"谁持着参考库"：一个僵持的读者会把 WAL 顶大、并把 CPU 烧掉。 | 是 |
| `warm_pages.py` | Touch the expensive pages once, right after a deploy, so the first reader does not pay for a cold box. | 是 |

## 子目录

- `data003/`
- `governance/`
- `homepage/`
- `kernel/`
- `ops/`
- `probes/`
- `site/`
- `validation/`
