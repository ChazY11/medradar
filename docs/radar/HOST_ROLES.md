# 主机分工（2026-12-10 创始人指令）

创始人当日的指令很直接：**新大机转向主力，tc 不再是主力，tc2 不能闲置。**
这份文件是分工的唯一定义。下次会话（包括没有聊天记录的）按这里干活，别按旧习惯往 tc 上堆活。

## 一、三台机器与它们的角色

| 机器 | 角色 | 事实依据（实测） |
|---|---|---|
| **新大机**（ASUS P500SV · Win11 + WSL2 Ubuntu） | **主力**：抓取、抽取、OCR、大语料跑批 | 12 核 · 7.7G 内存 · **952G 可用磁盘** · Python 3.14 · poppler 26.01.0 · 6 份 SSED 并发抓取+抽文本 **1.881 秒**（8.1MB → 847KB 文本） |
| **tc**（170.106.142.49） | **前端**：Web（8791）、反代隧道、轻量调度 | 2 核 · 3.7G · 磁盘 **89%**（剩 6.8G）。它跑不动批量 PDF/OCR，这就是分工的原因 |
| **tc2**（119.45.119.164） | **出网哨兵**：公网侧可用性 + 监管增量 | Python **3.6**（跑不了仓库代码）· 1.9G · 38G 空闲 · openFDA/GitHub 出网 200。`/srv/tc2probe` + `tc2probe.timer` 每 15 分钟 |

## 二、关键设计：主力与前端之间怎么交接

抓取发生在主力机上，库在 tc 上，中间必须有**一步可复核的搬运**，否则「主力」只是换了个地方跑脚本。

```
新大机                          tc
  ingest_fda_document.py   →   sync_device_docs.py import
  （写本地 device_docs.db）      （写 reference_slim.db）
        ↓ export JSONL  →   scp   →
```

用 JSONL 而不是拷库文件：一次增量几十行，拷 1.2GB 的库既慢又危险（拷到一半切换就是半个库）。

### 一条因事故写下的硬约束

**业务键是 `(product_id, submission_kind, source_url)`，不是 `document_id`。**

第一版工具把 `document_id` 一起搬了，而它是**主机本地的自增键**。生产库里 `id=1/2/3`
属于 `K263827` / `P120003` 等既有文件，`INSERT OR REPLACE` 撞主键后触发
`ON DELETE CASCADE`，连带删掉它们的段落：

```
改前  15 个文件 / 44 段
改坏  13 个文件 / 34 段 / 10 条孤儿段落
修好  15 个文件 / 39 段 / 0 孤儿        （K263827 与 P120003 重新抓取补回）
```

`K263827` 的 URL 也顺带纠正：它在 `pdf26/`，不在 `pdf23/`（四个年份八个变体实测只有 `pdf26/K263827.pdf` 是 200）。

## 三、主力机的第一条真实产线（已跑通）

```
新大机 ingest：P230035（6 段）· P240001（2 段）· P230040（8 段）· K263827（4 段）· P120003（1 段）
        ↓ export JSONL
tc import：15 个文件 / 39 段 / 0 孤儿，三个 Level A 查询全部 200
```

## 四、还没做的（下一轮开始做）

1. **nightly 批次**：主力机按 `docs/radar/DEVICE_SOURCES` 的清单每晚抓新提交，产出 JSONL 落到固定目录；
2. **回灌入流水线**：tc 侧定时 `import`，并把结果写进 `source_registry` 的一次运行记录（现在只是手工跑）；
3. **tc 磁盘清理**：`var/backup` 5.2G（保留最近 3 份）· journald 500M（压到 200M）· `release-gate/001` 1.5G
   —— 合计可回收约 5.8G，89% → 约 78%。**清理是可回收动作，需创始人确认后执行**（不确认不动生产文件）；
4. **tc2 的第二条活**：现在只有探针。可以接 offsite 备份（tc → tc2），但需要两机之间建立 SSH 信任，未做。

## 五、主力机的装配步骤（照抄即可，2026-12-10 实测）

换一台机器重新做「主力」时，按顺序执行；每一步后面都写了**为什么**和**踩过的坑**。

### 1. 仓库与工具链

```bash
git clone https://github.com/ChazY11/medradar.git && cd medradar
python3 -m venv .venv && .venv/bin/python -m pip install -q -e ".[dev]"
sudo -n apt-get install -y -qq poppler-utils          # pdftotext：PDF → 文本
```

> 坑：系统自带 `python3` 里**没有 pytest**。第一次冒烟就撞上
> `/usr/bin/python3: No module named pytest`，验证链是断的。服务必须指向 `.venv/bin/python`，
> 并且把 `.venv/bin` 放进 PATH——否则模型敲 `python -m pytest` 仍然落到系统解释器。

### 2. 常驻工程师（systemd --user）

```bash
loginctl enable-linger medradar          # 不 login 也能跑
mkdir -p ~/.config/systemd/user
# 单元见 deploy/systemd 的同名文件；关键是这三行：
#   EnvironmentFile=/home/medradar/.config/medradar/deepseek.systemd.env
#   Environment=PATH=/home/medradar/medradar/.venv/bin:/usr/local/bin:/usr/bin:/bin
#   ExecStart=/home/medradar/medradar/.venv/bin/python …/tools/ops/agent_loop.py --rounds 0
systemctl --user enable --now medradar-agent
```

> 坑：`EnvironmentFile` **不接受 `export` 前缀**（那是 shell 语法）。写成 `export KEY=…` 时
> systemd 只会认为变量名是 `export KEY`，进程里 `DEEPSEEK_API_KEY is not set`，而服务看起来是 active。
> 两份文件分工：`deepseek.env`（带 export，给交互 shell）与 `deepseek.systemd.env`（`KEY=value`，给 systemd），
> 权限都是 0600。

### 3. 凭据边界（都不进仓库）

```
~/.config/medradar/deepseek.systemd.env   0600   模型密钥
~/.config/gh/hosts.yml                           gh 登录（token 经 stdin 传，落盘后立刻删除临时文件）
```

### 4. 合并闸门

`tools/ops/agent_merge.py`：模型只能 `merge_pr(pr)` 请求，判定在代码里（CI 全绿 + 至少 10 条检查、
不碰 `.github/`/`deploy/`/`tools/deploy.py`/`CONSTITUTION.md`/`docs/DATA_STRATEGY.md`、
diff ≤ 800 行、不删测试、不减少 assert、每天 ≤ 6 次）。`run_shell` 同时拦裸 `gh pr merge` 防绕过。

### 5. 记一笔：这一轮的方向

`docs/AGENT_OBJECTIVE.md` 决定它每轮做什么，**不是提交信息**。两轮没有可验证产出就该停下写 checkpoint。