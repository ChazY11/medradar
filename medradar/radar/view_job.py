"""在**独立进程**里算一次技术图谱视图并落盘，让 web 进程连"计算"都不用做。

为什么（硬化工期第 9 轮）
--------------------------
第 8 轮把**快照解析**移进了子进程，实测冷建期间站点全程健康（healthz 200，watchdog 0 次重启）。
但下一次实测暴露了最后一块：`technology_map` 自己要在这 11.3 万条边上做 Python 计算，仍在父进程里跑，
于是 `/`、`/sources`、`/map` 一起被打成 000，本该 5 秒发出的 503 拖到了 **19.7 秒**。

所以视图也交给子进程：它建快照、算视图、把结果写成 JSON；父进程只读一个小文件。

用法：
    python -m medradar.radar.view_job --data-dir /srv/medradar/data/radar \
        --view technology-map --params '{"max_products":25,"max_evidence":10}' --out /tmp/x.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


#: 页面默认参数。**api 与预计算必须用同一份**，否则产物与请求的签名对不上，等于白算。
#: 页面默认参数。**api 与预计算必须用同一份**——第 11 轮实测踩过：handler 多带了 product_offset/evidence_offset，
#: 签名于是与预计算产物对不上，产物白算、接口继续 503。
DEFAULT_PARAMS: dict[str, object] = {"max_products": 25, "max_evidence": 10,
                                     "product_offset": 0, "evidence_offset": 0}


def _signature(params: dict) -> str:
    import hashlib
    import json as _json

    return hashlib.sha256(_json.dumps(params, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def payload_path(graph_path: str | Path, params: dict) -> Path:
    """产物的唯一权威路径。api 与预计算都从这里取，不各算一遍签名。"""
    return Path(graph_path).parent / f".technology-map.{_signature(params)}.json"


def ensure_payload(graph_path: str | Path, params: dict | None = None, *, force: bool = False) -> Path | None:
    """确保产物存在（warm 任务在部署后调用）。存在且不强制就跳过；否则在本进程里算一次并落盘。

    这里**刻意在调用者进程里算**：调用者是 warm 任务，不是 web 服务。第 10 轮的教训是"别在服务进程里算"，
    不是"永远只能子进程算"。请求路径仍然只读文件。
    """
    import json as _json

    params = dict(params or DEFAULT_PARAMS)
    target = payload_path(graph_path, params)
    if target.is_file() and not force:
        return target
    payload = compute_view(None, "technology-map", params, str(graph_path))
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        _json.dump(payload, handle, ensure_ascii=False)
    os.replace(temporary, target)
    return target


def compute_view(data_dir: str | None, view: str, params: dict, graph_path: str | None = None) -> dict:
    """在子进程里算一次视图。**只支持 technology-map**：这一项是唯一实测会冻住整个服务的那一个。"""
    if view != "technology-map":
        raise ValueError(f"unsupported view: {view}")
    import sys as _sys

    root = str(Path(__file__).resolve().parents[2])
    if root not in _sys.path:
        _sys.path.insert(0, root)

    from medradar.radar.graph import open_graph
    from medradar.radar.taxonomy import load_taxonomy
    from medradar.radar.paths import radar_paths

    # 第 10 轮踩的坑：调用方传 `--data-dir` 时少了一层，child 去找 `/srv/medradar/data/graph.db` 然后死掉。
    # 图库路径由调用方直接给出，比让它猜目录可靠。
    if graph_path is None:
        graph_path = str(radar_paths(data_dir).graph)
    if not Path(graph_path).is_file():
        raise FileNotFoundError(str(graph_path))
    # **我自己就是子进程**，所以快照就在这里建，不要走"再生一个子进程"的路：
    # 第 9 轮实测踩过这个坑——view_job 冷缓存时抛 SnapshotBuilding 直接死掉，父进程于是回落到进程内计算，冻结原样复现。
    from medradar.tkg.snapshot_job import build_to_disk

    try:
        build_to_disk(str(graph_path))
    except Exception:  # noqa: BLE001 - 建不出来就让下面的 technology_map 自己报错，不要静默
        pass
    graph = open_graph(graph_path, load_taxonomy(), read_only=True)
    try:
        allowed = {key: params[key] for key in (
            "companies", "topics", "known_at", "valid_at", "max_products", "max_evidence",
            "product_offset", "evidence_offset") if key in params}
        return graph.technology_map(**allowed)
    finally:
        close = getattr(graph, "close", None)
        if callable(close):
            close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="medradar.radar.view_job")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--graph", default=None, help="图库文件路径（优先于 --data-dir）")
    parser.add_argument("--view", required=True)
    parser.add_argument("--params", default="{}")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if not args.graph and not args.data_dir:
            parser.error("需要 --graph 或 --data-dir")
        payload = compute_view(args.data_dir, args.view, json.loads(args.params or "{}"), args.graph)
        target = Path(args.out)
        temporary = target.with_suffix(target.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        os.replace(temporary, target)
        return 0
    except Exception as error:  # noqa: BLE001 - 子进程失败要让父进程能看出来
        print(f"view_job failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
