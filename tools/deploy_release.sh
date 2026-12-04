#!/bin/sh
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

TARBALL=""
SHA=""
RELEASE="/srv/medradar/radar/releases/intel-v4-202611231850"
RESTART=1
PYTHON="${MEDRADAR_PYTHON:-/srv/medradar/radar-venv/bin/python}"
SERVICE="medradar-radar-web"
WARM="medradar-warm.service"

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

echo "[1/5] 解包到 $RELEASE"
# The tarball carries the four trees that make up a release. Refuse anything else: a tarball with a single file inside is
# how "sync whole trees" quietly becomes "copy what I listed" again.
CONTENTS=$(tar -tzf "$TARBALL" | awk -F/ '{print $1}' | sort -u | tr '\n' ' ')
for tree in medradar tools docs deploy; do
    case " $CONTENTS " in
        *" $tree "*) : ;;
        *) echo "deploy_release: 包里没有 $tree/（包内顶层：$CONTENTS）" >&2; exit 2 ;;
    esac
done
tar -xzf "$TARBALL" -C "$RELEASE" --overwrite
chown -R medradar:medradar "$RELEASE/medradar" "$RELEASE/tools" "$RELEASE/docs" "$RELEASE/deploy"

echo "[2/5] 安装 release 之外的副本"
# Round 47, found by the script's own check on its first real use: the release carried the new `deploy/preprint_nightly.sh` while the **installed**
# copy at /srv/medradar/intel/ still ran the old one, so `deploy_drift` reported one file that would be lost on a rebuild. The deploy therefore
# installs the files that live outside the release before it claims to be done.
if [ -f "$RELEASE/deploy/preprint_nightly.sh" ]; then
    install -m 755 -o root -g root "$RELEASE/deploy/preprint_nightly.sh" /srv/medradar/intel/preprint_nightly.sh
    echo "      /srv/medradar/intel/preprint_nightly.sh"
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

echo "[3/5] 记录部署的提交"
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

if [ "$FAILED" -ne 0 ]; then
    echo "deploy_release: 发布完成但校验未通过" >&2
    exit 1
fi
echo "deploy_release: $SHA 已发布并通过校验"
