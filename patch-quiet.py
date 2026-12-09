"""Fix the quiet-swallows step: `$ROOT` was never defined, so it failed every night and reported ok.

The script sets `REL`, `PY`, `OUT` and `RADAR`; there is no `ROOT`. With `set -u` the command died, `|| true`
swallowed it, `report` came back empty, `top` came back empty, and the step reported 「这一窗口没有页面在吞掉异常」
with status ok — a clean bill produced by the tool being unable to run. Four nights in seven, per journalctl.
"""

import io

PATH = "deploy/preprint_nightly.sh"
text = io.open(PATH, encoding="utf-8").read()

OLD = '''if [ -f "$QUIET" ]; then
  report="$(/srv/medradar/radar-venv/bin/python "$ROOT/tools/quiet_report.py" "$QUIET" --top 5 2>"$WORK/step_quiet.log" || true)"
  if [ -s "$WORK/step_quiet.log" ]; then cat "$WORK/step_quiet.log" >> "$WORK/nightly.log"; fi
  top="$(echo "$report" | sed -n '2p' | sed 's/  */ /g')"
  if [ -z "$top" ]; then
    mark "quiet swallows" ok "这一窗口没有页面在吞掉异常"
  else
    mark "quiet swallows" warn "有页面在吞：$top"
  fi'''

NEW = '''if [ -f "$QUIET" ]; then
  # Round 592. **`$ROOT` was never defined, so this failed every night and reported ok.**
  #
  # Measured in `journalctl -u medradar-preprint.service` -- four times in seven days:
  #
  #     [2026-12-09T05:01:23+08:00] quiet swallows
  #     /srv/medradar/intel/preprint_nightly.sh: 292: ROOT: parameter not set
  #
  # The script sets `REL` (L18), `PY`, `OUT` and `RADAR`; there is no `ROOT`. With `set -u` the command died,
  # `|| true` swallowed it, `report` came back empty, `top` came back empty, and the step reported
  # 「ok：这一窗口没有页面在吞掉异常」 -- a clean bill of health produced by the tool being unable to run.
  # The variable is `REL`, and the exit code now decides which sentence is true.
  report="$(/srv/medradar/radar-venv/bin/python "$REL/tools/quiet_report.py" "$QUIET" --top 5 2>"$WORK/step_quiet.log")"
  quiet_rc=$?
  if [ -s "$WORK/step_quiet.log" ]; then cat "$WORK/step_quiet.log" >> "$WORK/nightly.log"; fi
  if [ "$quiet_rc" -ne 0 ]; then
    mark "quiet swallows" warn "报告工具退出 $quiet_rc，这一窗口的读数不可用（不是「没有吞掉」）"
  else
    top="$(echo "$report" | sed -n '2p' | sed 's/  */ /g')"
    if [ -z "$top" ]; then
      mark "quiet swallows" ok "这一窗口没有页面在吞掉异常"
    else
      mark "quiet swallows" warn "有页面在吞：$top"
    fi
  fi'''

if text.count(OLD) != 1:
    raise SystemExit(f"anchor count {text.count(OLD)}")

text = text.replace(OLD, NEW, 1)
io.open(PATH, "w", encoding="utf-8", newline="").write(text)
print("  patched")
