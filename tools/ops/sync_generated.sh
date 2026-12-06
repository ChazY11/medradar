#!/usr/bin/env bash
# 生成物（tools/README.md、README.md、CHANGELOG.md、docs/RESEARCH_INDEX.md）必须在**干净克隆**里生成。
#
# 为什么（round 123/124 各踩一次）：本地 Windows 工作区与 LF 检出在字节层面不同，`gen_tool_index.py --check`
# 在本地报 current、在 CI 报 stale——同一份代码，两个答案。结论不是"本地对 CI 错"，而是**生成器读的是工作区**，
# 所以"生成它的那个工作区"必须与 CI 看到的一致：一个只含提交内容的克隆。
#
# 用法：bash tools/ops/sync_generated.sh [branch]
set -euo pipefail
BRANCH=${1:-feat/intel-v2}
REPO=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d "${TMPDIR:-/tmp}/medradar-gen.XXXXXX")
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

echo "  克隆 $BRANCH → $TMP"
git clone -q --depth 1 --branch "$BRANCH" "https://github.com/ChazY11/medradar.git" "$TMP"

cd "$TMP"
PYTHONPATH="$TMP" python tools/governance/gen_views.py --write >/dev/null 2>&1 || true
PYTHONPATH="$TMP" python tools/governance/gen_tool_index.py >/dev/null 2>&1 || true

changed=0
for f in CHANGELOG.md README.md docs/RESEARCH_INDEX.md tools/README.md; do
  [ -f "$TMP/$f" ] || continue
  if ! cmp -s "$TMP/$f" "$REPO/$f"; then
    cp "$TMP/$f" "$REPO/$f"
    echo "    updated $f"
    changed=$((changed + 1))
  fi
done
echo "  $changed file(s) copied back"
echo "  复核（在克隆里，与 CI 同一视角）:"
PYTHONPATH="$TMP" python tools/governance/gen_tool_index.py --check 2>&1 | tail -1 | sed 's/^/    /'
PYTHONPATH="$TMP" python tools/governance/gen_views.py --check 2>&1 | tail -1 | sed 's/^/    /'
