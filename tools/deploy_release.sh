#!/bin/sh
# 第 299 轮实测：这台机器的会话与那台常开机器上的自主循环**同时**发布过——
# 生产上的 DEPLOYED_SHA 在几分钟里被先后改写两次（d231470b -> 05879051），
# 谁最后写谁生效，而两边都以为自己成功了。锁必须在这里（主机侧、唯一入口），
# 因为竞争者不在同一台机器上，客户端本地锁管不到对方。
LOCK=/tmp/medradar-deploy.lock
if [ "${MEDRADAR_DEPLOY_LOCKED:-0}" != "1" ] && command -v flock >/dev/null 2>&1; then
    # 第 300 轮：`flock` 要的是**一个文件**。有人（我自己，第 299 轮测试时）在同名路径上建过
    # 目录，flock 随后每次都失败，而失败信息只会说「拿不到锁」——看不出是被一个目录挡住。
    # 所以先把空壳状态说清楚，并给出可直接执行的修法。
    if [ -e "$LOCK" ] && [ ! -f "$LOCK" ]; then
        echo "说不了：$LOCK 存在但不是普通文件（可能是上次误建的目录）" >&2
        echo "修法：rmdir $LOCK || rm -f $LOCK" >&2
        exit 6
    fi
    export MEDRADAR_DEPLOY_LOCKED=1
    exec flock -w 900 "$LOCK" sh "$0" "$@"
fi
# Publish a release tree onto this host and prove it afterwards.
#
# Round 47 of the 200-round programme. Between rounds 39 and 46 the same defect bit four times: the deploy copied the
# files I happened to be thinking about, so an edited `OPS.md`, a new `checklist_review.py` entry or a changed unit file
# stayed stale inside the release and the only thing that noticed was a selfcheck **afterwards**. Measured examples:
#
#   round 39  release copy of medradar-radar-web.service lacked TimeoutStopSec=20 - a rebuild would restore the 76 s shutdown
#   round 43  preprint_nightly.sh in the release still ran selfcheck without --skip "night verdict"
#   round 44  PROJECT_STATE.yaml in the release was the 2026-11-18 version
#   round 46  OPS.md and checklist_review.py were stale; `ops doc` and `checklist review` failed after the deploy
#
# So the deploy is a script that syncs **whole trees**, and then runs the two checks that kept catching me, failing loudly
# if either disagrees. The tarball is built by the caller (`tar -czf release.tgz medradar tools docs deploy`), because the
# build belongs where the git checkout is and this host has none.
#
# Usage (on the host, as root):
#   sh tools/deploy_release.sh --tarball /tmp/release.tgz --sha <commit> [--release DIR] [--no-restart]
#
# Exit codes: 0 published and verified, 1 verification failed, 2 bad invocation.
set -eu

# Round 48, learned by breaking it: this script extracts a tarball that **contains a newer copy of itself**, and a shell reads a script by offset as
# it goes - so replacing the file mid-run made the interpreter read new bytes at old offsets and die with
# `Syntax error: Unterminated quoted string` at a line number the file no longer had. Re-exec from a temporary copy before touching anything.
SELF=$(readlink -f "$0" 2>/dev/null || echo "$0")
case "$SELF" in
    /tmp/deploy_release.*) : ;;
    *)
        if [ -f "$SELF" ]; then
            COPY="/tmp/deploy_release.$$"
            cp "$SELF" "$COPY" && chmod 700 "$COPY" && exec sh "$COPY" "$@"
        fi
        ;;
esac

# SHOWCASE-001 emergency production freeze: one release owner, no concurrent restarts during the demo window.
# Reversible: remove the freeze file or set MEDRADAR_SHOWCASE_RELEASE=1 for an approved emergency release.
FREEZE_FILE="${MEDRADAR_DEPLOY_FREEZE_FILE:-/srv/medradar/radar/SHOWCASE_DEPLOY_FREEZE}"
if [ -f "$FREEZE_FILE" ] && [ "${MEDRADAR_SHOWCASE_RELEASE:-0}" != "1" ] && [ "${ROLLBACK:-false}" != "true" ]; then
    echo "deploy_release: SHOWCASE-001 发布冻结中（$FREEZE_FILE）。" >&2
    echo "并发部署会重启 medradar-radar-web 并制造 502 窗口；请勿在演示窗口发布非关键变更。" >&2
    echo "统一发布负责人确认发布后：设置 MEDRADAR_SHOWCASE_RELEASE=1，或移除该冻结文件；紧急回滚使用 --rollback。" >&2
    exit 9
fi

TARBALL=""
SHA=""
RELEASE="/srv/medradar/radar/releases/intel-v4-202611231850"
RESTART=1
PYTHON="${MEDRADAR_PYTHON:-/srv/medradar/radar-venv/bin/python}"
SERVICE="medradar-radar-web"
WARM="medradar-warm.service"
SCHEDULER="medradar-radar-scheduler"

while [ $# -gt 0 ]; do
    case "$1" in
        --tarball) TARBALL="${2:-}"; shift 2 ;;
        --sha) SHA="${2:-}"; shift 2 ;;
        --release) RELEASE="${2:-}"; shift 2 ;;
        --no-restart) RESTART=0; shift ;;
        *) echo "deploy_release: 不认识的参数 $1" >&2; exit 2 ;;
    esac
done

if [ -z "$TARBALL" ] || [ -z "$SHA" ]; then
    echo "deploy_release: 需要 --tarball 与 --sha" >&2
    exit 2
fi
if [ ! -f "$TARBALL" ]; then
    echo "deploy_release: 找不到 $TARBALL" >&2
    exit 2
fi
if [ ! -d "$RELEASE" ]; then
    echo "deploy_release: release 目录不存在：$RELEASE" >&2
    exit 2
fi

# P0: refuse a stale commit. Measured 2026-12-17: session A deployed bf4d958f at 14:35:21;
# session B deployed the older main commit 3af1808d at 14:35:59 and silently reverted a fix
# for 38 seconds (K-49, two sessions deploying at once). Non-rollback deploys must match
# GitHub main; rollback (ROLLBACK=true, set by tools/deploy.py --rollback) and an explicit
# MEDRADAR_ALLOW_NON_MAIN=1 remain possible. If GitHub is unreachable, warn and continue.
if [ "${ROLLBACK:-false}" != "true" ] && [ "${MEDRADAR_ALLOW_NON_MAIN:-0}" != "1" ] && command -v curl >/dev/null 2>&1; then
    MAIN_SHA=$(curl -fsSL --max-time 15 -H 'Accept: application/vnd.github+json' \
        -H 'User-Agent: medradar-deploy-guard' \
        https://api.github.com/repos/ChazY11/medradar/commits/main 2>/dev/null \
        | "$PYTHON" -c 'import json,sys; print(json.load(sys.stdin).get("sha",""))' 2>/dev/null || true)
    if [ -n "$MAIN_SHA" ] && [ "$SHA" != "$MAIN_SHA" ]; then
        echo "deploy_release: 拒绝部署 $SHA —— 当前 GitHub main 是 $MAIN_SHA。" >&2
        echo "deploy_release: 过期/非 main 提交会回退已上线修复；先同步 main，滚回用 --rollback，确需非 main 用 MEDRADAR_ALLOW_NON_MAIN=1。" >&2
        exit 7
    fi
    if [ -z "$MAIN_SHA" ]; then
        echo "deploy_release: 警告：无法读取 GitHub main（网络/限流），跳过 main 守卫" >&2
    fi
fi

echo "[1/5] 解包到 $RELEASE"
# The tarball carries the four trees that make up a release. Refuse anything else: a tarball with a single file inside is
# how "sync whole trees" quietly becomes "copy what I listed" again.
CONTENTS=$(tar -tzf "$TARBALL" | awk -F/ '{print $1}' | sort -u | tr '\n' ' ')
for tree in medradar tools docs deploy config; do
    case " $CONTENTS " in
        *" $tree "*) : ;;
        *) echo "deploy_release: 包里没有 $tree/（包内顶层：$CONTENTS）" >&2; exit 2 ;;
    esac
done
# Round 54, found by a digest that would not match: `tar --overwrite` **overwrites but never deletes**, so every deploy left behind the files that
# had been removed from the repository - an accumulating pile of stale code and stale tests inside the release, invisible because `deploy_drift`
# only compares the twenty files it knows about. Extract into a scratch directory first, then replace each tree whole: nothing stale survives, and a
# failed extraction leaves the running release untouched.
STAGE=$(mktemp -d /tmp/medradar-stage.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT INT TERM
tar -xzf "$TARBALL" -C "$STAGE"

# Round 71: content integrity guard. The SHA guard above only proves --sha equals GitHub main;
# a tarball built from a stale worktree can still carry old files while claiming the new SHA
# (measured 2026-12-17: production identity.py reverted after a concurrent stale deploy).
# Download the official codeload tarball for the same SHA and require every tree in the release
# package to match it byte-for-byte (ignoring generated caches).
if [ "${ROLLBACK:-false}" != "true" ] && [ "${MEDRADAR_ALLOW_NON_MAIN:-0}" != "1" ] && command -v curl >/dev/null 2>&1 && command -v diff >/dev/null 2>&1; then
    OFFICIAL=$(mktemp -d /tmp/medradar-official.XXXXXX)
    if curl -fsSL --max-time 60 "https://codeload.github.com/ChazY11/medradar/tar.gz/$SHA" -o "$OFFICIAL/src.tgz" 2>/dev/null \
        && mkdir -p "$OFFICIAL/src" \
        && tar -xzf "$OFFICIAL/src.tgz" -C "$OFFICIAL/src" --strip-components=1 2>/dev/null; then
        CONTENT_BAD=""
        for tree in medradar tools docs deploy tests config; do
            [ -d "$STAGE/$tree" ] || continue
            if [ ! -d "$OFFICIAL/src/$tree" ]; then
                echo "deploy_release: 内容守卫：发布包有 $tree/，GitHub $SHA 没有" >&2
                CONTENT_BAD="$CONTENT_BAD $tree"
                continue
            fi
            if ! diff -qr --exclude='__pycache__' --exclude='*.pyc' --exclude='*.pyo' \
                "$STAGE/$tree" "$OFFICIAL/src/$tree" > "$OFFICIAL/diff-$tree.txt" 2>&1; then
                echo "deploy_release: 内容守卫：$tree/ 与 GitHub main $SHA 不一致" >&2
                head -6 "$OFFICIAL/diff-$tree.txt" >&2 || true
                CONTENT_BAD="$CONTENT_BAD $tree"
            fi
        done
        if [ -n "$CONTENT_BAD" ]; then
            echo "deploy_release: 拒绝部署 $SHA：tarball 内容与 GitHub main 不一致（$CONTENT_BAD）。" >&2
            echo "deploy_release: 请用 codeload GitHub tar.gz/$SHA 或 git archive $SHA 重建 release.tgz。" >&2
            rm -rf "$OFFICIAL"
            exit 8
        fi
        rm -rf "$OFFICIAL"
    else
        echo "deploy_release: 警告：无法下载或解包官方 tarball，跳过内容一致性守卫" >&2
        rm -rf "$OFFICIAL"
    fi
fi

for tree in medradar tools docs deploy tests config; do
    [ -d "$STAGE/$tree" ] || continue
    # Never delete the live tree first: a running worker can write __pycache__ into it
    # during rm (measured 2026-12-17: 'rm: cannot remove .../medradar: Directory not empty'
    # left a release with only __pycache__ while DEPLOYED_SHA advanced). Rename the old
    # tree aside, then atomically move the staged tree into place; clean the old copy
    # best-effort afterwards without failing the deploy.
    OLD="$RELEASE/.old-$tree-$$"
    if [ -e "$RELEASE/$tree" ]; then
        mv "$RELEASE/$tree" "$OLD" || exit 3
    fi
    if ! mv "$STAGE/$tree" "$RELEASE/$tree"; then
        if [ -e "$OLD" ]; then mv "$OLD" "$RELEASE/$tree" || true; fi
        exit 3
    fi
    rm -rf "$OLD" 2>/dev/null || true
done
for tree in medradar tools docs deploy tests config; do
    [ -d "$RELEASE/$tree" ] && chown -R medradar:medradar "$RELEASE/$tree"
done
# The marker lives at the release root, not inside a tree: moving only the trees left it at its previous value once, which made the release
# claim an older commit than the code it held.
# 第 313 轮：双层包事故的守卫（2026-12-12 实测）。上一版解包脚本用
# `tar -C "$RELEASE/medradar"`，于是包装进了 `$RELEASE/medradar/medradar/`，
# 而 editable finder 期望 `$RELEASE/medradar/__init__.py`。后果：
#   站点 HTTP 000（`ModuleNotFoundError: medradar.product.web`）、
#   13/14 个扫描器 import 失败、账本却照写 `ok: false, found: 0`。
# 这条守卫让同样的布局错误**当场失败**，而不是等八分钟后的监控。
if [ -f "$RELEASE/medradar/medradar/__init__.py" ] && [ ! -f "$RELEASE/medradar/__init__.py" ]; then
    echo "[1/5] 包被嵌套了（medradar/medradar）——抬正"
    mv "$RELEASE/medradar" "$RELEASE/.pkg_nested" || exit 3
    mkdir -p "$RELEASE/medradar" || exit 3
    for entry in "$RELEASE/.pkg_nested/medradar"/* "$RELEASE/.pkg_nested/medradar"/.[!.]*; do
        [ -e "$entry" ] || continue
        mv "$entry" "$RELEASE/medradar/" || exit 3
    done
    rm -rf "$RELEASE/.pkg_nested"
fi

# 冒烟：服务与所有扫���器都靠这一句 import。失败就**停在这里**——
# 不重启服务、不写 DEPLOY_SHA，让线上继续跑上一版。
if ! ( cd "$RELEASE" && "$PYTHON" -c "import medradar.product.web" >/dev/null 2>&1 ); then
    echo "deploy_release: 发布树的包导不进（import medradar.product.web 失败），不重启服务、不记 DEPLOY_SHA" >&2
    echo "  修法：看是否又是 medradar/medradar 双层；本脚本会先抬正，抬正后仍失败说明包真的坏了" >&2
    exit 3
fi

for marker in DEPLOY_SHA; do
    if [ -f "$STAGE/$marker" ]; then
        mv -f "$STAGE/$marker" "$RELEASE/$marker"
        chown medradar:medradar "$RELEASE/$marker"
    fi
done

echo "[2/5] 安装 release 之外的副本"
# Round 142（硬化工期 14/30）：**分类配置必须装到发布之外**。
# 第 12–13 轮的教训：`config/` 住在 release 里会被整树替换抹掉；放 /etc 下才活得下来。可当时那份是**手工**装的，
# 换机或重建就会丢，而丢失的症状是接口 503 + `TaxonomyError`，看上去和代码 bug 一模一样。安装这一步归部署。
if [ -d "$RELEASE/config/radar" ]; then
    install -d -m 0755 -o medradar -g medradar /etc/medradar/config/radar
    for doc in "$RELEASE"/config/radar/*.json; do
        [ -f "$doc" ] || continue
        install -m 0644 -o medradar -g medradar "$doc" /etc/medradar/config/radar/
        echo "      /etc/medradar/config/radar/$(basename "$doc")"
    done
else
    echo "      ! 发布里没有 config/radar —— 分类体系不会更新（接口会 503）" >&2
fi
# Round 47, found by the script's own check on its first real use: the release carried the new `deploy/preprint_nightly.sh` while the **installed**
# copy at /srv/medradar/intel/ still ran the old one, so `deploy_drift` reported one file that would be lost on a rebuild. The deploy therefore
# installs the files that live outside the release before it claims to be done.
if [ -f "$RELEASE/deploy/preprint_nightly.sh" ]; then
    install -m 755 -o root -g root "$RELEASE/deploy/preprint_nightly.sh" /srv/medradar/intel/preprint_nightly.sh
    echo "      /srv/medradar/intel/preprint_nightly.sh"
fi
# Round 360: `deploy/intel/` held four scripts (fill_papers.sh, fill_patents.sh, harvest_papers.sh, pipeline.py)
# that **no loop installed** - every one reached /srv/medradar/intel/ by hand, which is the same defect rounds 81
# and 82 fixed for `deploy/ops/`. The daily brief joins them, and this loop is what makes a new intel script
# impossible to forget. Measured 2026-12-06: the four installed copies dated from Nov 25 while the repo had moved.
if [ -d "$RELEASE/deploy/intel" ]; then
    for script in "$RELEASE"/deploy/intel/*.sh "$RELEASE"/deploy/intel/*.py; do
        [ -f "$script" ] || continue
        target="/srv/medradar/intel/$(basename "$script")"
        if ! cmp -s "$script" "$target" 2>/dev/null; then
            install -m 755 -o root -g root "$script" "$target"
            echo "      $target"
        fi
    done
fi
if [ -d "$RELEASE/deploy/systemd" ]; then
    UNITS_CHANGED=0
    for unit in "$RELEASE"/deploy/systemd/*.service "$RELEASE"/deploy/systemd/*.timer; do
        [ -f "$unit" ] || continue
        target="/etc/systemd/system/$(basename "$unit")"
        if ! cmp -s "$unit" "$target" 2>/dev/null; then
            install -m 644 -o root -g root "$unit" "$target"
            echo "      $target"
            UNITS_CHANGED=1
        fi
    done
    if [ "$UNITS_CHANGED" -eq 1 ]; then
        systemctl daemon-reload
        echo "      systemd daemon-reload"
    fi
fi
# Round 49: the operational scripts in `deploy/ops/` live outside the release too, and a stale copy of one of them is exactly the drift this
# script exists to prevent. Installing them here means a new watch script cannot be forgotten on the next deploy.
if [ -d "$RELEASE/deploy/ops" ]; then
    # Round 81: this loop globbed `*.sh` only, so `radar_health.py` - the health probe the timer runs
    # from `/srv/medradar/ops/` - was copied once by hand and never again. Measured 2026-12-05: the
    # live copy and the Nov 30 release copy had the same md5, which looked like "in sync" and was
    # actually "never updated". `tools/deploy_drift.py` lists that path, so drift would have caught it
    # eventually; a deploy that silently skips a file the drift checker knows about is the worse deal.
    for script in "$RELEASE"/deploy/ops/*.sh "$RELEASE"/deploy/ops/*.py; do
        [ -f "$script" ] || continue
        target="/srv/medradar/ops/$(basename "$script")"
        if ! cmp -s "$script" "$target" 2>/dev/null; then
            install -m 755 -o medradar -g medradar "$script" "$target"
            echo "      $target"
        fi
    done
fi
# Round 82: `deploy/ops/` is not only scripts - it also holds the units for the warm timer, the
# watchdog, the patent window and the PMA projection, plus the polkit rule that lets the web unit
# start the warm one. None of that was copied by any loop: only `deploy/systemd/` was installed, and
# `deploy/ops/*.service` reached `/etc/systemd/system/` by hand. Measured 2026-12-05:
# `medradar-pma-project.service` - shipped in round 53 - was **never installed**, so the PMA
# projection timer has never run in production. Two directories holding units is the defect; copying
# both is the fix, and `deploy_drift.py` now watches the second one so the next omission is visible.
if [ -d "$RELEASE/deploy/ops" ]; then
    ops_units_changed=0
    for unit in "$RELEASE"/deploy/ops/*.service "$RELEASE"/deploy/ops/*.timer; do
        [ -f "$unit" ] || continue
        target="/etc/systemd/system/$(basename "$unit")"
        if ! cmp -s "$unit" "$target" 2>/dev/null; then
            install -m 644 -o root -g root "$unit" "$target"
            echo "      $target"
            ops_units_changed=1
        fi
    done
    if [ "$ops_units_changed" -eq 1 ]; then
        systemctl daemon-reload
    fi
    for rule in "$RELEASE"/deploy/ops/*.rules; do
        [ -f "$rule" ] || continue
        target="/etc/polkit-1/rules.d/$(basename "$rule")"
        if ! cmp -s "$rule" "$target" 2>/dev/null; then
            install -m 644 -o root -g root "$rule" "$target"
            echo "      $target"
        fi
    done
fi
# Timers are part of the deployment: a unit installed but not enabled does nothing, and nothing else notices.
if [ -d "$RELEASE/deploy/systemd" ]; then
    for timer in "$RELEASE"/deploy/systemd/*.timer; do
        [ -f "$timer" ] || continue
        name=$(basename "$timer")
        if ! systemctl is-enabled "$name" >/dev/null 2>&1; then
            systemctl enable --now "$name" >/dev/null 2>&1 && echo "      启用 $name"
        elif [ "$UNITS_CHANGED" -eq 1 ]; then
            systemctl restart "$name" >/dev/null 2>&1 || true
        fi
    done
fi

# Round 54: the digest of tests/ that the deploy packed, so `check sensitivity` can verify on this box that the suite belongs to the code instead
# of refusing to answer. Written next to DEPLOYED_SHA, which is where the check looks.


echo "[3/5] 记录部署的提交"
# Round 53: a rollback needs to know what came before. Until now the only record of "what was deployed when" was the single DEPLOYED_SHA - which
# overwrites itself, so `--rollback` had nothing to roll back to. One line per deploy, append-only.
HISTORY="/srv/medradar/radar/deploy_history.jsonl"
if [ -w "$(dirname "$HISTORY")" ] || [ -w "$HISTORY" ]; then
    printf '{"sha":"%s","at":"%s","rollback":%s}\n' "$SHA" "$(date -Is)" "${ROLLBACK:-false}" >> "$HISTORY"
    echo "      $HISTORY"
fi
if [ -f "$RELEASE/tools/deploy_stamp.py" ]; then
    ( cd /srv/medradar && sudo -u medradar "$PYTHON" "$RELEASE/tools/deploy_stamp.py" --root /srv/medradar/radar --sha "$SHA" >/dev/null )
fi
echo "      $(cat /srv/medradar/radar/DEPLOYED_SHA 2>/dev/null || echo '(没有 DEPLOYED_SHA)')"

if [ "$RESTART" -eq 1 ]; then
    echo "[4/5] 重启 $SERVICE，等预热结束"
    systemctl restart "$SERVICE"
    i=0
    while [ "$i" -lt 90 ]; do
        if [ "$(systemctl is-active "$WARM" || true)" = "inactive" ]; then break; fi
        i=$((i + 1)); sleep 3
    done
    sleep 5
    echo "      预热结果：$(systemctl show "$WARM" -p Result --value)"
    # Measured 2026-12-17: after a fix to openfda_recall was deployed, the web service was
    # restarted but the scheduler (pid started Dec 12) kept the old adapter module in memory
    # and wrote a future watermark from it at its next cycle. Restart the long-running
    # scheduler with the release, or adapter fixes exist on disk but not in the running loop.
    if systemctl cat "$SCHEDULER" >/dev/null 2>&1; then
        echo "      重启 $SCHEDULER（常驻进程不重启会继续用旧适配器）"
        systemctl restart "$SCHEDULER"
    fi
else
    echo "[4/5] 按要求不重启"
fi

echo "[5/5] 事后校验"
FAILED=0
( cd "$RELEASE" && "$PYTHON" tools/deploy_drift.py ) | tail -2 | sed 's/^/      /' || FAILED=1
if ( cd "$RELEASE" && "$PYTHON" tools/deploy_drift.py ) | tail -1 | grep -q "0 drifted"; then
    echo "      漂移：0"
else
    echo "      漂移：有文件与仓库不一致——这就是本脚本存在的理由，不要放过" >&2
    FAILED=1
fi
if ( cd "$RELEASE" && sudo -u medradar "$PYTHON" tools/db_open_check.py ) | sed 's/^/      /'; then
    echo "      参考库：服务的路径能打开"
else
    echo "      参考库：服务的方式打不开——读者会看到 500" >&2
    FAILED=1
fi

# Round 438. **Is the running process running the files we just unpacked?**
#
# Three rounds in one session ended with a correct build on disk and the previous build serving readers, because
# every check answered a different question: `/proc/<pid>/root/...` shows the file on disk, a fresh interpreter
# imports the file on disk, and `systemctl is-active` says nothing about which bytes are in memory. The one check that
# catches it is a timestamp comparison - the process started before the newest source was written, so it cannot be
# running it.
if [ -f "$RELEASE/tools/deploy_freshness.py" ]; then
    if ( cd "$RELEASE" && "$PYTHON" tools/deploy_freshness.py --root "$RELEASE" --unit "$SERVICE" ) | sed 's/^/      /'; then
        :
    else
        echo "      新鲜度：进程跑的不是刚部署的代码——重启 $SERVICE，别让读者看上一版" >&2
        FAILED=1
    fi
    if systemctl cat "$SCHEDULER" >/dev/null 2>&1; then
        if ( cd "$RELEASE" && "$PYTHON" tools/deploy_freshness.py --root "$RELEASE" --unit "$SCHEDULER" ) | sed 's/^/      /'; then
            :
        else
            echo "      新鲜度：调度器进程跑的不是刚部署的代码——重启 $SCHEDULER，别让它继续用旧适配器" >&2
            FAILED=1
        fi
    fi
fi

# Round 48: a latency figure without its conditions is not a measurement. Measured the hard way this round: the first external request after a
# deploy read **6.2 s**, and it was my own `selfcheck` loading the box - the isolated reading was 0.069 s. Every deploy now prints the conditions
# beside the number, so a claim of "0.05 s" can be checked against what the box was doing when it was taken.
if [ -f "$RELEASE/tools/latency_sweep.py" ]; then
    # Right after a deploy the box is always busy, so a report that says "busy" every time is a report nobody reads. Wait for the load to settle
    # for up to 30 s, then measure once; if it never settles the reading is labelled as contention.
    SETTLE=0
    while [ "$SETTLE" -lt 10 ]; do
        LOAD=$(awk '{print $1}' /proc/loadavg)
        if awk -v l="$LOAD" 'BEGIN{exit !(l <= 1.5)}'; then break; fi
        SETTLE=$((SETTLE + 1)); sleep 3
    done
    CONDITIONS=$("$PYTHON" "$RELEASE/tools/latency_sweep.py" --base http://127.0.0.1:8791 --json 2>/dev/null || true)
    if [ -n "$CONDITIONS" ]; then
        echo "$CONDITIONS" | "$PYTHON" -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
state = data.get("box") or {}
pages = data.get("pages") or []
first = pages[0] if pages else {}
print("      条件：load1=%s · verdict=%s · %s 首字节=%s ms" % (
    state.get("load1"), data.get("verdict"), first.get("label"), round(first.get("total_ms", 0))))
if data.get("verdict") == "busy":
    print("      注意：盒子忙，上面的数字描述的是争用，不是页面成本")
' 2>/dev/null || true
    fi
fi

if [ "$FAILED" -ne 0 ]; then
    echo "deploy_release: 发布完成但校验未通过" >&2
    exit 1
fi
echo "deploy_release: $SHA 已发布并通过校验"
