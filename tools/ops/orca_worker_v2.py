#!/usr/bin/env python3
"""ORCA worker v2：从**终端 stdin** 接收注入的任务，做完回 `worker_done`。

v1 的教训（第 263 轮实测）
--------------------------
v1 用 `orca orchestration check --terminal <自己>` 去取任务，被 Orca 拒绝：

```
{"code":"consumer_fenced",
 "message":"This caller is not bound to Run run_…, which is bound to term_40ba…"}
```

**Run 绑定的是创建它的那个终端（协调者）**，worker 不是这个 Run 的 consumer，不能 check。
worker 拿到任务的方式是**派发时注入到它的终端**（`dispatch --inject`），
所以正确做法是：从 stdin 读那段注入文本，干完活再用 `send --type worker_done --from <自己的句柄>` 回报。

用法（由 Orca 终端启动）：
    python3 orca_worker_v2.py --workdir <自己的 worktree> [--timeout 180]
"""

from __future__ import annotations

import argparse
import os
import select
import subprocess
import sys
import time
from pathlib import Path

ORCA = "/home/medradar/orca/orca-ide"


def log(path: Path, line: str) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"[{time.strftime('%H:%M:%S')}] {line.rstrip()}\n")


def run(cmd: list[str]) -> tuple[int, str]:
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    return done.returncode, (done.stdout or "") + (("\n" + done.stderr) if done.stderr else "")


def read_injected(timeout: int) -> str:
    """等一段时间，把这段时间里 stdin 上出现的字节都读出来（注入是"像人打字"）。"""
    deadline = time.time() + timeout
    chunks: list[str] = []
    while time.time() < deadline:
        ready, _, _ = select.select([sys.stdin], [], [], 1.0)
        if not ready:
            continue
        data = os.read(sys.stdin.fileno(), 4096).decode("utf-8", "replace")
        if not data:
            break
        chunks.append(data)
        if "worker_done" in "".join(chunks) or len("".join(chunks)) > 400:
            break
    return "".join(chunks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workdir", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args(argv)

    handle = os.environ.get("ORCA_TERMINAL_HANDLE", "").strip()
    workdir = Path(args.workdir)
    logfile = workdir / "worker-v2.log"
    log(logfile, f"worker v2 start handle={handle or 'MISSING'} workdir={workdir}")
    if not handle:
        log(logfile, "FATAL: 没有 ORCA_TERMINAL_HANDLE")
        return 2
    if str(workdir) == "/home/medradar/medradar":
        log(logfile, "REFUSED: 拒绝在仓库主目录工作")
        return 3

    text = read_injected(args.timeout)
    log(logfile, f"received {len(text)} bytes from stdin: {text[:300]!r}")
    if not text.strip():
        log(logfile, "no injected text arrived")
        return 1

    marker = workdir / "worker-roundtrip.txt"
    marker.write_text(f"handle {handle}\nreceived {len(text)} bytes\n"
                      f"first line: {text.splitlines()[0][:120] if text.splitlines() else ''}\n"
                      f"at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n",
                      encoding="utf-8")
    code, out = run(["git", "-C", str(workdir), "add", "-A"])
    log(logfile, f"git add exit={code}")
    code, out = run(["git", "-C", str(workdir), "commit", "-m",
                     "orca worker v2: roundtrip marker from an injected dispatch"])
    log(logfile, f"git commit exit={code} {out.strip().splitlines()[:1]}")

    code, out = run([ORCA, "orchestration", "send", "--from", handle, "--type", "worker_done",
                     "--subject", "worker v2 finished",
                     "--body", f"wrote worker-roundtrip.txt in {workdir}; got {len(text)} bytes "
                               f"of injected task text",
                     "--outcome", "succeeded", "--json"])
    log(logfile, f"send worker_done exit={code} out={out.strip()[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
