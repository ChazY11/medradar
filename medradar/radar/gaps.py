"""The one place a reason code becomes a sentence.

Every page and every export shows the same gaps, so they must not each keep their own copy: measured
at the first audit, the export table had drifted and was missing four codes that the pages explained
(section_absent_from_document, paper_not_in_index, device_index_absent,
no_registered_brand_shares_these_terms). A downloaded file that says only `paper_not_in_index` with
no sentence is worse than the page it came from.

The rule this table enforces: a code is never shown without a sentence, and the sentence says what
is missing and, where it helps, whose fault it is - ours (never collected), the publisher's (did not
publish the text), or the data's (the name is too generic to identify anything).
"""

from __future__ import annotations

GAP_TEXT: dict[str, str] = {
    # --- the device register and its filings
    "device_not_in_udi_register": "这个标识不在设备注册表里（K 号、DI、DUNS、型号、品牌、公司都试过了）",
    "name_scan_stopped_at_budget": ("按名称片段搜索时扫描到了时间上限就停了：注册表有 520 万台设备，"
                                    "名称中间的片段只能逐行比对。改成从名称开头输入，或者用 K 号、DI、DUNS、型号查，"
                                    "这些都能走索引"),
    "no_clearance_linked_to_this_device": "注册表没有把任何批文关联到这台设备",
    "no_readable_summary_for_any_clearance": "批文存在，但存储的文本读不出内容",
    "document_not_published_by_fda": "FDA 没有公布这份文件的正文",
    "document_present_but_unreadable": "文件在，但正文不可读",
    "section_absent_from_document": "这份文件里没有这一章节——不是我们没提取，是原文就没有",
    #: ENG-249：这两个 code 由 specs/material 侧新引入，CI 的「每个 code 都必须有解释」检查
    #: 立刻抓到它们会让页面只显示一个裸 code——那比不说还糟。
    "no_material_statement_in_summary": (
        "这份摘要里没有材料声明——FDA 的 510(k) 摘要与 PMA SSED 都**不要求**逐项列出材料，"
        "所以缺这一项常见于合规文件本身，不是我们漏抓。另外，材料信息更常出现在标签（Labeling）里。"
    ),
    #: ENG-259：并行会话新增的 code，CI 的「每个 code 必须有解释」检查立刻抓到。
    "no_component_word_in_summary": (
        "这份摘要里没有出现「部件/组件」这类词——所以无法从原文明确定位单个部件的规格。"
        "常见于整机描述型摘要（厂家只写系统，不拆部件），不是我们漏提取；"
        "要拆到部件级，得靠标签（Labeling）或器械注册表里的组成信息。"
    ),
    "no_sections_to_read": (
        "这份文件没有可读章节——正文要么没解出文字流，要么整篇没有可识别的章节标题。"
        "上面若有字数说明，那就是「有字但分不出章节」；若字数为 0，则是文本层本身就没有。"
    ),
    "sections_present_but_not_split": (
        "这份文件有正文（下面给了字数），但我们没能把它分成章节——卡在我们的分段器，"
        "不是原文没有内容。常见的三种原因：扫描件的 OCR 把标题打散了；厂家用的是欧洲模板"
        "（「2 Device name :」这类编号）；PDF 字体编码错乱。原文可以在下面的链接里自己读。"
    ),
    #: Round 632. 76 of the 78 text-less sidecars hold the same 90 characters: an instruction to open the PDF
    #: portfolio in Acrobat. The summary is a different PDF *inside* the container; nothing failed to decode.
    "document_is_a_portfolio": (
        "这份文件是 PDF Portfolio（一个装着附件的容器），不是一份普通 PDF。"
        "FDA 用它发布时，正文在容器里的另一个 PDF 里，而这一页拿到的是那句"
        "「请用 Acrobat 打开」的提示。不是文本流没解开，是我们没有往容器里再走一层。"
    ),
    #: Round 627. 732 of the 818 summaries that yielded no sections hold binary noise — an undecoded PDF
    #: stream, not prose with unusual headings. Saying the splitter failed sends the reader to look for the
    #: wrong cause.
    "text_layer_is_not_readable": (
        "这份文件的正文读出来是二进制噪声，不是文字——是 PDF 的文本流没解开，不是它没有摘要，"
        "也不是分段器认不出标题。换一种读法（重新下载并解析 PDF 流）才有可能拿到内容；"
        "在此之前，这一页拿不到这份文件的章节。"
    ),
    # --- field experience
    "product_code_not_swept": "这台设备的产品码还没有扫过失效记录（是我们的进度，不是它没有失效）",
    "device_has_no_product_code": "这台设备在注册表里没有产品码，无法确定该扫哪个类别",
    "no_failure_in_swept_window": "已扫过的窗口里没有这台设备的失效记录",
    # --- patents
    "patent_bulk_tables_absent": "专利表还没有导入过数据",
    "lineage_not_built": "510(k) 血缘还没有生成（跑 tools/k510_lineage.py --write）",
    "no_claimed_predecessor": "这份摘要没有声称任何前代器械——是它没有主张等同性，不是我们没提取到",
    # Round 83, audit 27's third question. Measured: /lineage?q=ZZZZZZ said 「这份摘要没有声称任何前代器械」 about a
    # clearance we do not have a summary for at all - a conclusion about a document nobody looked at.
    "summary_not_in_corpus": "这份批文的摘要不在本语料里——所以我们不知道它有没有主张等同性。"
                             "这不是「没有前代」，是「没读到」",
    "no_such_k_number": "这不是一个 K 号的写法（K 后面跟六位数字，例如 K000001）",
    # Round 726 (EVOLUTION-002 R8). The research pages read `research_report`; a 404 there is about our queue,
    # not about the product, and the sentence says which.
    "research_report_absent": ("这个提交号还没有研究记录——研究任务由发现的监管事件触发，"
                               "要么这条事件还没被发现，要么它还没被研究任务覆盖。"
                               "查 /research 看已生成的记录，或跑 `radar research-enqueue` 把新事件入队"),
    # Round 731 (EVOLUTION-002 R12). A direction key that is not in `specialties.SPECIALTIES`.
    "specialty_unknown": ("没有这个研发方向。现在有三个：patient_monitoring（患者监护）、"
                          "respiratory_anesthesia（呼吸与麻醉）、cardiovascular（心血管介入）。"
                          "方向是一份写死并随结果公布词表的判断，不是任意搜索词——加方向要连词表一起加"),
    "no_claiming_successor": "语料里没有别的摘要声称它是前代——可能它确实是新一代，也可能后继在 2000 年之前，"
                             "而本语料从 2000 年开始",
    "patent_source_needs_credential": "专利源需要凭据（EPO 账号审核中）",
    "patent_lane_blocked_operator": "专利覆盖率卡在这里，等一次运营动作：申请 EPO OPS 的 key，"
                                    "或在能访问 patents.google.com 的机器上跑一遍抓取。"
                                    "代码这边没有可做的事——八个候选源已逐条实测，全部被拒或在解析层面不通",
    "patent_assignee_not_fetched": "专利库里还没有这家受让人的记录——是还没抓过，不是它没有专利",
    "no_patent_for_this_assignee": "这个公司名我们搜过，专利表里没有结果——"
                                   "不是它没有专利，是这次搜索没有返回",
    "patent_only_searched_not_recorded": "专利库里有按这个名字搜到、但申请人字段并非本公司的记录；"
                                         "这类不算本公司的专利，所以这里不展示",
    # --- trials
    "trials_table_absent": "试验表还没有导入过数据",
    "no_trial_for_this_sponsor": "试验库里没有匹配到这个申办方——这个公司名我们搜过，结果为空",
    # The trial-official lane. Each of the four says which of the two things happened: our
    # progress, or the record's own emptiness. Collapsing them into one sentence would let a
    # not-yet-imported table read as "this company names nobody".
    "officials_not_imported": ("试验负责人表还没有导入（运行 tools/import_officials.py）——"
                               "这是我们的进度，不是这家公司没有负责人"),
    "no_trial_to_name_officials": ("按这个申办方名检索试验的结果为空，所以没有可列的负责人——"
                                   "这是我们搜过的结论，不是这家公司没有登记试验"),
    "no_official_named_for_these_trials": ("这些试验的登记里没有写负责人——不是我们没抓，"
                                          "是原文的 overallOfficials 就是空的"),
    "officials_table_unreadable": ("负责人表存在，但当前按页面的列读不出来——"
                                   "结构变了，需要按新结构改查询"),
    # The PMA lane. `pma_approval` holds the full openFDA pull (57,478 rows, all applicants), not a
    # per-query harvest, so "no row for this name" really is a fact about the data - unlike the
    # trials lane, where an empty result only means our search has not covered that company.
    "pma_not_imported": ("高风险批准表还没有导入（运行 tools/import_pma.py）——"
                         "这是我们的进度，不是这家公司没有高风险器械"),
    "no_pma_for_this_applicant": ("这个申请人名称下没有 PMA 记录。PMA 表是 openFDA 的全量拉取，"
                                  "所以这是数据本身的事实——但也可能只是这家公司在 PMA 记录里"
                                  "用了另一个名称写法"),
    "pma_table_unreadable": ("PMA 表存在，但当前按页面的列读不出来——"
                             "结构变了，需要按新结构改查询"),
    "no_trial_names_this_person": ("这个名字在试验登记里没有出现——"
                                   "要么他没被登记过，要么登记时用了另一种写法（比如加了职称）"),
    "trial_sponsor_not_searched": "我们还没有按这家公司名检索过试验：试验库是按已登记的若干公司名逐个抓的，"
                                  "不在这份名单里的公司不会有记录。是没查过，不是它没有在研试验",
    # --- papers
    "paper_index_absent": "论文索引还没有构建",
    "no_paper_mentions_this_device": "已入库的论文里没有提到这个名称",
    "only_generic_words_in_this_name": "这个名称里只有通用词（如 spinal、system），无法定位到具体论文",
    "paper_not_in_index": "这篇论文不在索引里（只收录已归档全文，摘要和付费墙后的正文不在内）",
    "no_registered_brand_shares_these_terms": "没有任何已注册品牌名共用这篇论文的识别性词",
    # --- companies
    "company_not_in_register": "设备注册表里没有匹配到这家公司",
    "company_not_in_technology_map": "这家公司不在科技地图覆盖的范围内"
                                     "（图谱目前只覆盖 Philips / GE / Dräger）",
    "no_brand_for_this_company": "这家公司名下没有任何登记了品牌的设备",
    # --- the graph
    "technology_map_unavailable": "科技地图快照还没有生成，或图谱库为空",
    "no_topic_evidence": "图谱里还没有任何主题证据（图谱只覆盖已收录的来源，不是全部行业活动）",
    # --- deployment
    "device_index_absent": "这台部署没有设备库",
    "public_url_absent": "这台部署没有记录对外地址：隧道没有启动，或者它还没有连上中继。"
                         "本页其余数据不受影响——它们读的是本地库。",
    "product_code_not_classified": "这个产品码在 FDA 分类库里没有记录（可能是已退市或区域性代码）",
    "product_classification_absent": "产品码分类表还没有导入（运行 tools/product_classes.py）",
    "no_classified_product_code": "这家公司的产品码都还没分类，无法归入技术领域",
    "no_company_in_this_specialty": "这个技术领域里没有登记了设备数的公司",
    "radar_health_unavailable": "读不到雷达源状态：台账缺失或没有源记录",
    "radar_sources_absent": "雷达源清单为空：这台部署没有配置任何追踪源",
    "no_papers_for_this_specialty": "这个领域还一篇论文都没抓进来：它的查询还没轮到，或者抓到了但没有全文",
    "specialty_stats_absent": "技术领域分布表还没有生成（运行 tools/specialty_stats.py --refresh）",
    # Same table, different state: it exists but its columns have moved. Telling the reader to run the build
    # tool would send them to a fix that does not apply - audit 14 broke a store by renaming a column and this
    # is the sentence the page printed.
    "failure_index_unreadable": ("失效数据表存在但按页面的列读不出来（结构变了），"
                                 "所以失效记录显示为「—」——这是\"读不到\"，不是\"没有\""),
    "papers_corpus_empty": ("论文语料目录里没有任何 paper_*.json——要么目录指错了，要么还没抓过；"
                            "这不是\"没有只有元数据的论文\""),
    "corpus_absent": "论文语料目录不在这台机器上（MEDRADAR_CORPUS_DIR 未指向已抓取的语料）",
    "specialty_stats_unreadable": ("技术领域分布表存在，但当前按页面的列读不出来——"
                                   "通常是表结构变了（重算工具与页面版本不一致）。"
                                   "重建一次可修好：tools/specialty_stats.py --refresh"),
    # --- should never appear
    "no_data": "这一项没有数据，而且没有记录原因（不该发生）",
}

#: Round 71. Of the gap codes above, some are **conclusions** ("we looked; it is empty") and some are **our backlog** ("we
#: have not looked"). A backlog sentence that leaves the reader with nothing to do is a dead end; this table gives each one a
#: next step. `{where}` is substituted with the entity being shown (company name, product code, …), URL-quoted.
GAP_ACTIONS: dict[str, tuple[str, str]] = {
    "trial_sponsor_not_searched": ("用这个公司名去查试验 →", "/trials?q={where}"),
    "no_trial_for_this_sponsor": ("换一种写法再查 →", "/trials?q={where}"),
    "officials_not_imported": ("负责人数据从哪来 →", "/sources"),
    "no_official_named_for_these_trials": ("这些试验的登记原文 →", "/trials?q={where}"),
    "pma_not_imported": ("高风险批准从哪来 →", "/sources"),
    "no_pma_for_this_applicant": ("用同一个名字再查四条线 →", "/answer?q={where}"),
    "pma_table_unreadable": ("PMA 表的状态 →", "/sources"),
    "officials_table_unreadable": ("负责人表的状态 →", "/sources"),
    "patent_assignee_not_fetched": ("看专利线现在的覆盖与三条补法 →", "/sources"),
    "patent_bulk_tables_absent": ("看专利线怎么补 →", "/sources"),
    "patent_source_needs_credential": ("需要什么凭据 →", "/sources"),
    "patent_lane_blocked_operator": ("需要哪一步运营动作 →", "/sources"),
    "product_code_not_swept": ("失效索引覆盖到哪里了 →", "/sources"),
    "no_failure_in_swept_window": ("同品码的总体有多大 →", "/sources"),
    "no_paper_mentions_this_device": ("用这个词查论文 →", "/answer?q={where}"),
    "no_papers_for_this_specialty": ("这个领域现在有哪些 →", "/area?name={where}"),
    "technology_map_unavailable": ("科技地图的覆盖范围 →", "/map"),
    "company_not_in_technology_map": ("科技地图覆盖了谁 →", "/map"),
    "lineage_not_built": ("血缘是什么 →", "/lineage"),
    "paper_index_absent": ("论文索引的状态 →", "/sources"),
    "corpus_absent": ("语料在哪里 →", "/sources"),
    "device_index_absent": ("设备库的状态 →", "/sources"),
    "public_url_absent": ("对外入口的状态 →", "/ops"),
    "trials_table_absent": ("试验库的状态 →", "/sources"),
    "specialty_stats_absent": ("领域分布的状态 →", "/sources"),
    "product_classification_absent": ("产品码分类的状态 →", "/sources"),
    "no_classified_product_code": ("这个产品码查过吗 →", "/sources"),
    "radar_health_unavailable": ("雷达源状态 →", "/radar"),
    "radar_sources_absent": ("雷达源清单 →", "/radar"),
}

__all__ = ["GAP_ACTIONS", "GAP_TEXT"]
