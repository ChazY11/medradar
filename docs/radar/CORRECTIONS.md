# 说过但说错了的

<!-- corrections:start -->

### 说过但说错了的（由 tools/corrections_doc.py 从 medradar/radar/corrections.py 生成）

这张表只收**说过的话是假的**，不收「做完了什么」。分成三类，读一遍就能看出这个项目最常犯哪一种：

| 类别 | 次数 | 它是什么 |
| --- | --- | --- |
| `counted-the-wrong-thing` | 7 | 数了一个不是那个东西的东西 |
| `failed-request-as-absence` | 3 | 请求没完成，却被记成了源方的事实 |
| `stale-constant` | 3 | 算术没错，输入已经变了 |

| 轮 | 当时说的话 | 类别 | 为什么错 | 怎么修的 |
| --- | --- | --- | --- | --- |
| 100 | 19 项自检从未红过 → 它们没在检查 | `counted-the-wrong-thing` | 「从未红」不是「测不出」的证据，但也不是「能测出」的证据；当时没有任何一项有故障注入测试。 | selfcheck_sensitivity：把「能变红」做成可量的数，25/25 有证据 |
| 106 | bioRxiv/medRxiv 与 Europe PMC 都没有这个 DOI 的记录 | `failed-request-as-absence` | 那是两次超时，不是两次「没有」。请求失败被记成了源方的事实。 | _get_json 置 LAST_FETCH_FAILED，回退失败返回 None（记 missed） |
| 108 | （无人说过，但这是一个动作）删除孤立的 _start 行 | `counted-the-wrong-thing` | 脚本按「孤立 _start」批量匹配，删了 6 条，其中 5 条是历史遗留。我没有回填——重建等于伪造历史。 | 如实记录删除清单；手工批次改记 manual_runs.jsonl |
| 113 | 照 Caddyfile 注释里的命令安装即可 | `stale-constant` | 注释指向 /srv/medradar/radar/app/…，部署迁到 releases/<tag>/ 之后该路径已不存在。 | 注释改成 <release>/…；entry_plan_audit 对账配置与命令 |
| 115 | 页面上四个数都能重算出来 | `counted-the-wrong-thing` | 四个正则只解析出两个（数字有时被 <b> 包住），而缺项时它仍报 ok——它只比较了读到的那部分。 | 失败闭合：四个里缺一个即「说不了」，并点名缺哪几个 |
| 119 | 每晚 2 家，就是 413 晚（约 14 个月） | `stale-constant` | 第 97 轮已把夜间改成 3 家/晚，页面仍除以字面量 2。数字错了三分之一，且这句话自称「不是估值」。 | 两处改用 NIGHTLY_COMPANIES，并对脚本断言；276 晚 |
| 123 | Biomet 拿到了，现在贡献 0 条 | `counted-the-wrong-thing` | 它的 120 行全是 query_matched（检索命中），按规则不算申请人记录。数字正确，但读起来像失败。 | 两列分开：申请人记录 / 检索命中（不计） |
| 129 | 215 条已降级为摘要 | `counted-the-wrong-thing` | 其中 9 条其实是撤稿或撤版声明。计数对，描述错——它告诉读者「你在读作者摘要」。 | notice_kind 分类，页面并排标出，preprints_audit 一并重算 |
| 125 | （页面渲染）0 条还没有查过 → 省略整句 | `failed-request-as-absence` | 省掉零值让检查在状态最好时答「说不了」——缺席被当成了读不到。 | 零也渲染；审计把「缺句且值为 0」视为一致 |
| 130 | 118 条源方本来就没有摘要（…其中 9 条其实是撤稿声明…） | `counted-the-wrong-thing` | 声明子句被插进了「源方没有」的括号里，读起来像 118 条里有 9 条是声明。 | 子句移回降级句之后 |
| 165 | （登录门禁）loopback 可以免口令 | `counted-the-wrong-thing` | 为了省掉调试时的口令弹窗，我加了「来自 127.0.0.1 免口令」的开关。一开就把公网匿名访问打开了——中继是先从本机转出去的，服务看到的客户端就是 127.0.0.1，于是每个匿名访客都被当成 loopback。实测：不带凭据 curl 公网返回 200。已回滚，并给开关加了「公开部署模式下强制失效」的护栏。 | `self.trust_loopback = trust_loopback and not public_entry`；公开部署时该开关被忽略并告警 |
| 155 | （2026-12-01 04:20 那一夜）账本里什么都没有 | `failed-request-as-absence` | 那一夜的定时运行跑了 20 分钟并在第 116 行崩掉（journal 有记录），而账本连 _start 都没写——因为每个记账调用都带 2>/dev/null || true，写不进去等于不存在。 | 脚本开头加 canary：记账工具不可达就写 nightly_fallback.log；mark 失败也留一行 |
| 132 | （每条自检记录）最近一次全绿 | `stale-constant` | 记录里找 DEPLOYED_SHA 找错了目录，自第 88 轮起每条都没有版本戳记，所以「全绿」从来没有对应到某一版。 | 向上搜索戳记；页面并排显示「当时部署的是 X｜就是当前这一版」 |

共 13 条。下一类错误如果出现，也应该先进这张表。
<!-- corrections:end -->
