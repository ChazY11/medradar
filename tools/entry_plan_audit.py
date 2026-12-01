"""Do the reverse-proxy config and the promotion commands describe the same deployment?

Why this exists
---------------
`deploy/ops/Caddyfile.radar` carries the commands to install it in a comment at the top, and `tools/entry_promote.py` carries the
same procedure as data. Two copies of one procedure drift, and this one had: the Caddyfile said to install from
`/srv/medradar/radar/app/deploy/ops/Caddyfile.radar`, a path that stopped existing when deploys moved to `radar/releases/<tag>/`.
Someone following the file's own instructions would have got "No such file" at best.

    python tools/entry_plan_audit.py --root /srv/medradar/radar/releases/<tag>
    exit 0 agree, 1 drift or a missing piece, 3 cannot check

What it compares
----------------
1. the Caddyfile exists and proxies to the port the app binds;
2. every path named in `entry_promote.APPLY_STEPS` exists under `--root`;
3. any `sudo install …` command **inside the Caddyfile's own comment** points at a path that exists - the instruction a human
   would follow, not the one the script would run.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

#: The port the app binds on loopback. If the proxy pointed elsewhere, the stable entry would answer 502 while the page said
#: the ports were open - so the two are checked together.
APP_PORT = "127.0.0.1:8791"

INSTALL_IN_COMMENT = re.compile(r"#\s*sudo install[^\n]*?(\S+\.radar)\s+/etc/caddy/Caddyfile")


def audit(root: str | Path) -> dict[str, object]:
    base = Path(root)
    caddyfile = base / "deploy" / "ops" / "Caddyfile.radar"
    findings: list[dict[str, str]] = []

    if not caddyfile.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {caddyfile}", "findings": [], "checked": 0}
    text = caddyfile.read_text(encoding="utf-8")

    # 1. The config must point at the port the app actually listens on.
    if "reverse_proxy" not in text:
        findings.append({"what": "Caddyfile", "detail": "没有 reverse_proxy——装上去也只是一个空壳"})
    elif APP_PORT not in text:
        findings.append({"what": "Caddyfile",
                         "detail": f"reverse_proxy 指向的不是 {APP_PORT}，装着也只会回 502"})

    # 2. Every path the promotion script installs from must exist under this root.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        from tools.entry_promote import APPLY_STEPS
    except Exception as error:  # noqa: BLE001
        return {"verdict": "unknown", "reason": f"读不到 entry_promote（{type(error).__name__}）",
                "findings": [], "checked": 0}
    for step in APPLY_STEPS:
        for token in re.findall(r"/\S*\.radar", step):
            relative = token.replace("{release}", "").lstrip("/")
            candidate = base / relative
            if not candidate.is_file():
                findings.append({"what": "entry_promote", "detail": f"这条命令指向一个不存在的文件：{token}"})

    # 3. The instruction **inside the Caddyfile** must also work. This is the copy a human reads first.
    for path in INSTALL_IN_COMMENT.findall(text):
        if path.startswith(("/srv/", "/etc/")):
            if not Path(path).is_file() and not (base / Path(path).name).is_file():
                findings.append({"what": "Caddyfile 注释",
                                 "detail": f"注释里让人从这里装：{path}——这个路径不存在"})

    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings,
            "checked": 3}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit(args.root)

    if args.json:
        import json

        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        for item in report["findings"]:
            print(f"    [{item['what']}] {item['detail']}")
        if report["verdict"] == "ok":
            print("  反代配置与升级命令说的是同一件事")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
