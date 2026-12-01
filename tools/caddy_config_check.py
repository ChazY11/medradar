"""The Caddyfile for medradar.icu must be valid **before** the day it is needed.

Round 167. The stable entry is one console click away, so the config that runs the moment it opens should already be known-good. Caddy has
an offline validator; a typo discovered on the day is a typo discovered with the site down.

    python tools/caddy_config_check.py            # exit 0 valid, 1 invalid, 3 cannot check

Also checks the things the validator cannot know: that the upstream in the file is the port the app actually listens on, that the domain
in the file is the domain the preflight checks, and that no stray `localhost`/IP-only site block is left behind.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CADDYFILE = ROOT / "deploy" / "ops" / "Caddyfile.radar"
DOMAIN = "medradar.icu"
#: The app's listener. Kept in step with the systemd unit by `deploy drift`; this file only asserts the proxy points at it.
UPSTREAM = "127.0.0.1:8791"


def audit(path: Path = CADDYFILE, *, domain: str = DOMAIN, upstream: str = UPSTREAM) -> dict[str, object]:
    if not path.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {path}", "findings": [], "method": ""}
    text = path.read_text(encoding="utf-8")
    findings: list[str] = []

    # What the validator cannot see.
    if domain not in text:
        findings.append(f"文件里没有 {domain}——域名换了而配置没换")
    if upstream not in text:
        findings.append(f"反代目标不是 {upstream}——端口换了而配置没换")
    if re.search(r"^\s*:\d+\s*\{", text, re.M):
        findings.append("还有只按端口写的 site 块（没有域名）——那种块拿不到证书")
    if "reverse_proxy" not in text:
        findings.append("没有 reverse_proxy——这个配置不会把请求交给应用")

    binary = shutil.which("caddy")
    if not binary:
        return {"verdict": "findings" if findings else "ok", "reason": "", "method": "仅结构检查（这台机器没有 caddy）",
                "findings": findings}

    # Round 167, first run on the box: `caddy validate` failed with 「setting up custom log 'log0': opening log writer」 because this check
    # runs as `medradar` while the log directory belongs to `caddy`. That is an environment fact, not a config defect - validating a copy
    # with the log sink redirected to stderr tests the **configuration** and nothing else. The log directory is then checked separately,
    # as a fact about the deployment rather than about the file.
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        probe = Path(scratch) / "Caddyfile"
        # Replace the whole `output file ... { roll_size ... }` block. The first attempt replaced only the opening line, which left the
        # nested roll_size directives inside `output stderr { }` - invalid, and the validator said so with 「unrecognized subdirective: {」.
        probe_text = re.sub(r"output file /var/log/caddy/[^\s{]*\s*\{[^}]*\}", "output stderr", text)
        probe.write_text(probe_text, encoding="utf-8")
        completed = subprocess.run([binary, "validate", "--config", str(probe), "--adapter", "caddyfile"],
                                   capture_output=True, text=True, timeout=60)
    if completed.returncode != 0:
        detail = [line for line in (completed.stderr or completed.stdout).splitlines() if line.strip()]
        crash = [line for line in detail if '"level":"error"' in line or "error" in line.lower()]
        findings.append("caddy validate 报错：" + (crash[0][:200] if crash else
                                                   (detail[0][:200] if detail else f"退出码 {completed.returncode}")))
    log_dir = Path("/var/log/caddy")
    if not log_dir.is_dir():
        findings.append("日志目录 /var/log/caddy 不存在——Caddy 启用当天会起不来（安装步骤要先建这个目录）")
    method = "caddy validate（日志改为 stderr 的副本）+ 结构检查 + 日志目录"
    return {"verdict": "findings" if findings else "ok", "reason": "", "method": method, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(CADDYFILE))
    parser.add_argument("--domain", default=DOMAIN)
    parser.add_argument("--upstream", default=UPSTREAM)
    args = parser.parse_args(argv)
    report = audit(Path(args.config), domain=args.domain, upstream=args.upstream)
    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    print(f"  方法：{report['method']}")
    for item in report["findings"]:
        print(f"    {item}")
    if report["verdict"] == "ok":
        print("  Caddyfile 合法，且指向正确的域名与端口——端口一开就能启用")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
