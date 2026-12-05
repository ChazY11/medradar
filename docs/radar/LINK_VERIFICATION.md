# 外链能不能真的打开 — 2026-12-06 实测

用户的第一条要求是「页面上每个结论都要能点到它的第一手来源」，判据是**「阅者从页面出发，几下能到原始文件」**。
这份文件是那个判据的一次读数，不是一句保证。

## 结论

| | 部署版（`067305ea`） | 本分支 |
| --- | --- | --- |
| 美敦力页外链 | **0** | **20** |
| 雅培页外链 | **0** | **7** |

部署版两页一条外链都没有，所以「几下能到原始文件」在那里是「到不了」。分支上：

```
美敦力   NCT 10 · FDA 510(k) 原文 3 · FDA PMA 原文 3 · 专利 3 · 公司 IR 1
雅培     FDA 510(k) 原文 3 · FDA PMA 原文 3 · 公司 IR 1
```

**雅培只有 7 条，因为它在库里没有试验、没有专利**——没有数据就没有链接，这是对的，不是缺。

## 27 条唯一外链，能验的 12 条

```
逐条 curl -sSL -m 30 -A '<Chrome UA>' -H 'Accept: text/html'

200   临床 trials 10 条 + 美敦力 IR 1 条 + 雅培 IR 1 条（301 后 200）
```

**剩下 15 条，这台机器验不了，原因量到了：**

| 源 | 返回 | 证据 |
| --- | --- | --- |
| `accessdata.fda.gov` 的 12 条深路径 | **400** | `server: AkamaiGHost`，响应体是「Your request is being processed. Please be patient and wait for this page to refresh in a few seconds.」 |
| `patents.google.com` 的 3 条 | **503** | 已知 K-34：这个源拒绝这台主机 |

**那个 400 不是 URL 写错。** 同一次测量里：

```
https://www.accessdata.fda.gov/                                      200
https://www.accessdata.fda.gov/robots.txt                            200
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/search/          200
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/nonsense/xyz.cfm  404
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=… 400  ← Akamai 挑战
```

**随便编的路径给 404，说明站点在回答；只有被挑战的那几条深路径给 400。大写 `cfPMN`、小写 `cfpmn`、
`ID` / `id` 四种写法全部 400，所以不是形态问题。**

## 所以这一条是「查不出」，不是「查过没问题」

`tools/governance/check_links.py` **只检查 Markdown 里的相对链接，从不发 HTTP**——182 行，`external` 出现 4 次，
都是文档措辞。所以那 27 条外链**没有任何自动检查**。

**能做的和该做的**：把 15 条的清单留在这里，让人类用自己的浏览器过一遍。**一个在 Akamai 后面假装通过的检查器，
比没有检查器更糟**——它会让人以为验过了。

```
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K994239
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K991031
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K990952
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K981706
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K241921
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K241573
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P030036
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P840001
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P960009
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P220013
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P250022
https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P110028
https://patents.google.com/patent/US12697326B2
https://patents.google.com/patent/US12588833B2
https://patents.google.com/patent/US12527617B2
```

## 一个方法论上的记录

**第一次跑这个检查时，我把 16 条非 200 全当成了坏链。** 那是错的：一次用默认 UA、不跟随重定向的 `curl`，
在三个不同的源上量了三个不同的东西——Akamai 挑战、已知的 503、和一个 301。

**改对之后是 12 / 15，而 15 里有 12 条根本不该由这台机器来判。** 这和这次审计反复找到的是同一件事：
**一个数在对错的题目上。这一次，题目是我自己的检查方法。**
