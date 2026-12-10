# 论文语料的真实规模：**5,862 篇**，不是 181 万（232 轮实测）

多轮审计里我都在报「`paper_term` 1,812,398 行」。这个数被我自己和并行会话反复引用，
**本轮实测证明它不能当论文数用**。同时实测出第二件更严重的事。

## 一、行数不是文档数

```
paper_term 行数        1,812,398
真实论文数（distinct paper_id）   **5,862**
平均每篇词数           309.2
```

`paper_term` 是**词级索引**：一篇论文贡献约 309 行。把 181 万行说成「181 万篇论文」，
正是指令 §10 禁止的「用低质量匹配制造功能强大的假象」——只不过这次虚高的不是匹配，是**基数**。

**从今天起报论文数只能用 5,862。**

## 二、更严重的一件：品牌名精确匹配在这个语料上基本是噪声

```
UDI 品牌名去重                    331,844
品牌名精确命中 (paper, term) 对    248,551
  涉及论文                        5,771
  涉及品牌                        1,377
```

看起来是「5,771 篇论文提到了我们的器械」——**抽样一看全塌**：

```
absolute     | PMC10024719 | 2023 | In-field assessment of change-of-direction ability …
absorbent    | PMC12228770 | 2025 | A point-of-care diagnostic for drug-induced liver injury …
abutment     | PMC11016829 | 2024 | Modeling of a New Percutaneous Orthopedic Implant System …
accessories  | PMC10401120 | 2023 | Passive and Wireless All-Textile Wearable Sensor System
accelerator  | PMC11629417 | 2024 | RemoteHealthConnect: patient monitoring with wearables
```

`absolute`、`absorbent`、`abutment`、`accessories` 都是**通用英文词**，它们恰好也是某台器械的品牌名。
结论：**精确字符串匹配不能作为「论文直接研究某台器械」的判据**；
命中数越大，噪声越多——这个指标方向是反的。

## 三、这对 Level B 意味着什么

指令要求的 Level B 是「论文与**这台器械**的直接研究关系」。当前语料**支撑不了**这件事，原因有二：

1. **语料太小**：5,862 篇，不是百万级；以器械名在其中找直接研究，召回注定很低；
2. **匹配方法无效**：词表级精确匹配把 `absolute` 当成器械，必须换成**上下文判据**
   （品牌名 + 厂商名同时出现、或器械名出现在方法段而非参考文献），而这需要**全文**，不只是词表。

**所以 Level B 的正确顺序是**：先扩语料到能支撑判断的规模，再谈关联；用现在的语料硬建关联表，
只会把 5,771 篇噪声写进库里，然后被当成「5,771 篇直接研究」。

## 四、本轮做了什么

```
新增 tools/probes/probe-paper-corpus.py   一条命令复现上面全部数字（--db 即可）
探针在 tc 实测通过：5,862 · 309.2 · 248,551 · 5,771 · 1,377
```

## 五、下一轮

1. 用这个探针的输出**回写所有引用过 181 万的地方**（`docs/radar` 下的审计文件）；
2. Level B 改为先做**语料扩容**（Europe PMC / PubMed 按器械名检索并落全文），
   而不是先建关联表——顺序错了就是在噪声上盖楼。
