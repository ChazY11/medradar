# 线上 vs 分支：第一手链接的差

> 一条命令，两边各跑一次。合并时看这张表。
>
> 测量：2026-12-05 第 313 轮。

## 一、命令

```bash
# 线上（部署着的那份）
python tools/first_party_audit.py --base http://127.0.0.1:8791

# 分支（渲染出来的那 20 页）
python tools/group_regression.py --db /srv/medradar/reference_slim.db
```

## 二、线上的基线（12 个默认页）

```
page                        linked  bare   页面断言
/                                1     1
/trials?q=medtronic              0    16   NCT
/paper?q=medtronic               0     0
/company?q=medtronic             0     3   patent
/company?q=abbott                0     0
/device?query=infusion           0     1   510k
/device?query=K213506            0    20   510k
/lineage                         0    16   510k
/code?code=NGY                   0     0   **missing fda.gov**
/code?code=GCJ                   0     0   **missing fda.gov**
/preprints                       0     0
/sources                         0     0

TOTAL  linked=1   bare=57   failures=2
```

**57 个裸标识符在 6 个页面上，加两条页面级失败。**

## 三、分支那边

```
group_regression.py
  basis_check        116 项，0 分歧
  first_party_audit  20 页，裸标识符 0
  PASS
```

**分支上是 0。所以这 57 个是纯部署差，不是代码差。**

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

**分支已经是 0，所以这个差是「合并」这一件事的度量，不是「还要做多少」的度量。**
