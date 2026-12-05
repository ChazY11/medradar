# 线上 vs 分支：第一手链接的差

> 一条命令，两边各跑一次。合并时看这张表。
>
> 测量：2026-12-05 第 313 轮，第 318 轮加了判死的门。

## 零、合并部署之后跑这一条

```bash
python tools/trail_gate.py --base http://127.0.0.1:8791
```

```
0   轨迹通了：每个页面都到得了源头
1   还有裸的，而且点名
3   说不出：服务没应答，不对任何一边下结论
```

**`3` 不是失败。** 合并到一个宕了的机器上，不构成关于链接的证据；把它报成缺陷，会训练读者不相信这个工具。

**第 319 轮把十家集团页加进清单**——它们一直有 URL（`/company?q=<集团名>` 被路由反转成集团页，第 286 轮），
所以「一家一页，每页可核查」是可以被门检查的。

**现在这一条的输出**：

```
116 unlinked identifier(s) / missing assertion(s) across 17 page(s)     exit 1

/trials?q=medtronic              16    /company?q=Baxter               5
/company?q=Zimmer%20Biomet       14    /company?q=Siemens…             5
/lineage                         16    /company?q=Boston%20Scientific  3
/device?query=K213506            21    /company?q=GE%20HealthCare      0
/company?q=Stryker                8    /code?code=NGY  0  缺 fda.gov
/company?q=Abbott                 5    /code?code=GCJ  0  缺 fda.gov
/company?q=Becton%20Dickinson     5    /preprints                     2
```

**`/groups` 本身答 404**（还没部署），门把它算作 cannot-say 而不是缺陷——那正是第 318 轮那个退出码 `3` 的用途。

**合并 + 部署之后，这条命令的退出码应当是 0。** 那是「第一手链接」这件事的完成判据。

## 一、命令

```bash
# 线上（部署着的那份）
python tools/first_party_audit.py --base http://127.0.0.1:8791

# 分支（渲染出来的那 20 页）
python tools/group_regression.py --db /srv/medradar/reference_slim.db
```

## 二、线上的基线（23 个默认页）

**第 315 轮加了 PMCID 和 DOI 两个形状之后，这个数从 57 变成 68——多出来的 11 个以前审计看不见。**

```
page                        linked  bare  unlinked  说明
/                                1     2         0  两个散文例子，capped
/trials?q=medtronic              0    16        16  NCT
/paper?q=medtronic               1     1         0  「例如 PMC13713206」，capped
/company?q=medtronic             0     3         3  patent
/company?q=abbott                0     5         5  **PMCID——以前报 0/0**
/device?query=infusion           0     1         0  510k，capped
/device?query=K213506            0    22        22  510k 20 + PMCID 2
/lineage                         0    16        16  510k
/code?code=NGY                   0     0         0  缺 fda.gov
/code?code=GCJ                   0     0         0  缺 fda.gov
/preprints                      70     2         2  PMCID 70/1 · DOI 0/1
/sources                         0     0         0

TOTAL  linked=72   bare=68   unlinked=64   failures=2
```

**审计认的形状从四个变六个：NCT / PMA / 510k / patent / PMCID / DOI。**

**第 317 轮又剥掉了 HTML 注释**——注释不是内容。全站五段开发理由注释（`/` 三处、`/device` 两处）里有标识符，被当成裸的算进去了。剥掉后 `bare` 68 → **66**，`/device?query=infusion` 从 1 裸变 0。

**`product_code` 和 `udi_di` 仍然不认**——三字母那个被量过、否掉了（见第五节）。

## 二之二、合并之后会长什么样（第 320 轮）

`tools/branch_trail.py` 把每条默认 URL 在**分支上**渲染出来，用审计同样的口径数一遍。于是「合并会修好多少」有了逐页的答案，而不是一句「合并一下就好了」。

```
url                                  deployed   branch  after merge
/trials?q=medtronic                        16        0  FIXED
/company?q=medtronic                        3        0  FIXED
/company?q=abbott                           5        0  FIXED
/device?query=K213506                      21        0  FIXED
/lineage                                   16        0  FIXED
/groups                                     0        0  clean
/company?q=Medtronic                        3        0  FIXED
/company?q=Johnson & Johnson                3        0  FIXED
/company?q=Boston Scientific                3        0  FIXED
/company?q=Zimmer Biomet                   14        0  FIXED
/company?q=Stryker                          8        0  FIXED
/company?q=Becton Dickinson                 5        0  FIXED
/company?q=Abbott                           5        0  FIXED
/company?q=Siemens Healthineers             5        0  FIXED
/company?q=Baxter                           5        0  FIXED
/company?q=GE HealthCare                    0        0  clean
/code?code=NGY                              1        0  FIXED
/code?code=GCJ                              1        0  FIXED
/                                           0   cannot say
/paper?q=medtronic                          0   cannot say
/device?query=infusion                      0   cannot say
/preprints                                  2   cannot say
/sources                                    0   cannot say

deployed 116 · branch 0 · 合并后归零 16 页 · 仍裸 0 页 · 投影不了 5 页
```

**五个「投影不了」是因为它们需要服务端组装的 payload**（快照、配置、语料）。裸渲染出来会是一页没人部署的页面，量它没有意义——所以它们报 `cannot say`，和门的第三个退出码同一个区分。

**那五页里只有 `/preprints` 的 2 个是非零**，其余部署侧本来就是 0。所以合并之后还有一件事：重新量 `/preprints`。

命令：

```bash
python tools/branch_trail.py --db /srv/medradar/reference_slim.db
```

## 三、分支那边

```
group_regression.py
  basis_check        116 项，0 分歧
  first_party_audit  20 页，裸标识符 0
  PASS
```

**但那 20 页是集团页和法人页。`/lineage` 和 `/trials` 从来没在那个回归里渲染过——所以第 313 轮写的「分支上是 0」对这两页是没验过的。**

## 三之二、补验（第 314 轮）

直接调分支的页面函数，逐个量：

```
                    修前                  修后
/lineage            510k 15/1  (excused)  510k 15/1  (excused)   unlinked 0
/trials?q=medtronic NCT   0/50             NCT  50/0             unlinked 0
```

**`/trials` 在分支上和线上一样是 50 个裸 NCT。那不是部署差，是两边都有的代码差。**

原因：`trials_page` 第 1916 行把 NCT 当纯文本印了 —— `esc(str(nct or ""))` —— 而同一页的别处早就用了 `_first_party_link`。**一个列表页里，标识符是表格那一列，而那一列没走助手。**

**`/lineage` 那 1 个是搜索框的 `placeholder="K213440"`**，正是 `EXCUSED` 里 `/lineage` cap=1 管的那一条——所以它一直是 0，只是线上那 16 个（真列表行）盖住了它。

## 四、审计认四个形状，而链接器处理六种

`_first_party_url` 有六种：trial / patent / pma / clearance / product_code / udi_di。
`SHAPES` 只有四种：NCT / PMA / 510k / patent。

**`product_code` 和 `udi_di` 两个形状没有守。**

**而加一个裸三字母模式被量过、被否掉了：**

```
/code?code=NGY            bare=7    NGY×4 · CFR · FDA · UDI
/trials?q=medtronic       bare=5    RAS×2 · URO · FDA · UDI
/device?query=K213506     bare=109  ISO×24 · IRU×17 · DQG×16 · ELI×6 · DZE×5 · FDA×4
```

**一页 109 条，`ISO` 一个就 24 次——那不是守门，那是训练读者忽略这个工具。**

**所以改用页面级断言**：`/code` 开头的那类页面必须有一个到 `fda.gov` 的出站链接。零误报，而且恰好抓住产品码页最要紧的那件事。

**上线后立刻抓到两条：`/code?code=NGY` 和 `/code?code=GCJ` 都没有。**

## 五、合并时要看什么

**这 57 个不该在手抄的清单里，而该在一条命令的输出里。** 合并后重跑第二节那条命令，`bare` 回到 0、`failures` 回到 0，才算接上。

**而这 57 个的性质不一样，得分开说**：

| 页面 | 线上 | 分支 | 性质 |
| --- | --- | --- | --- |
| `/trials?q=…` | 16 裸 | 50 裸 → **修后 0** | **代码差，第 314 轮修了** |
| `/lineage` | 16 裸 | 15 链 / 1 裸（excused） | 部署差 |
| `/company?q=…` | 3 + **5 PMCID** | patent 已链；**PMCID 仍裸** | 部署差 + **链接器缺形状** |
| `/device?query=K…` | 20 + **2 PMCID** | 510k 已链；**PMCID 仍裸** | 部署差 + **链接器缺形状** |
| `/code?code=…` | 缺 FDA 链接 | 有 | 部署差（第 312 轮验过） |
| `/preprints` | 70 链 / 2 裸 | 同类 | **链接器缺形状** |

**「合并一下就好了」只对 `/lineage` 和 `/code` 成立。**

**而 `_first_party_url` 到现在只认六种，没有 `pmcid`、没有 `doi`**——所以 `/company?q=abbott` 那 5 个、`/device` 那 2 个、`/preprints` 那 1 个，**分支上也修不了，得先给链接器加形状。**

**那是下一件该做的事，不是合并能带过去的。**
