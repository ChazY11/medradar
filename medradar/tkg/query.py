"""As-of queries over the append-only bitemporal store.

Query semantics (system-knowledge clock only in this MVP):

1. ``known_at`` gates ``recorded_at``: only revisions the system had recorded
   at ``known_at`` are candidates.
2. Per assertion identity (a node, or one directed edge), the **latest**
   revision visible at ``known_at`` is selected first - by
   ``(recorded_at, seq)``.
3. Only then is the optional ``valid_at`` cutoff applied to the *selected*
   revision's half-open valid interval ``[valid_from, valid_to)``.

The order matters: applying the valid filter before picking the latest
revision would resurrect old revisions that a later correction or retraction
had already superseded (a later retraction never brings an older revision
back to life).
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from .store import TKGStore, normalize_moment

#: Serving process snapshot cache, keyed by file identity (path + mtime + size) and the two
#: cutoffs, so a scheduler write invalidates it without any explicit signalling.
#:
#: The TTL used to be 20 s, which was shorter than the thing it was caching. Measured on the
#: production store 2026-12-05: rebuilding this snapshot takes **17.1 s** (138,417 nodes and
#: 108,808 edges after the as-of cut), and *technology_map* on top of a warm snapshot takes 1.6 s.
#: A 20 s entry therefore expired before the next request could benefit, so roughly every third
#: request paid the full rebuild - and on a single-worker process that rebuild also stops every
#: other request. The earlier note here said "22k nodes and 17k edges", which was true when it was
#: written and is now six times too small; the numbers in a comment are a measurement with a date,
#: not a fact.
#:
#: 600 s is two scheduler cycles. The answer cannot change faster than a cycle, so one cycle would
#: already be correct; the second is headroom so that a rebuild landing just before a cycle boundary
#: does not force another one immediately. It also stops the cache from expiring between two runs
#: that could not have produced a different answer.
_SNAPSHOT_CACHE: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}
_SNAPSHOT_CACHE_LOCK = threading.Lock()
SNAPSHOT_CACHE_TTL_SECONDS = 600.0
#: Two entries is deliberate: the live cutoff plus one historical cutoff (the changes diff).
#: Each entry is the whole graph in Python objects - and that is now hundreds of megabytes, not
#: the ~100 MB this note used to claim. Two entries on a 3.7 GB host that already runs a 2.9 GB
#: SQLite store and a swap file is a real cost, so the count stays two and the TTL does the work.
_SNAPSHOT_CACHE_MAX = 2


class SnapshotBuilding(RuntimeError):
    """快照正在子进程里重建：调用方应当回 503 + Retry-After，而不是阻塞等待。

    Round 136 的实测依据：父进程里等重建 = 整个事件循环被 `json.loads` 的 GIL 冻住，连这个 503 都发不出去。
    所以"正在建"必须是一个**立刻可答**的状态，而不是一次等待。
    """


#: 起过的子进程（避免同一把 key 并发起多个）。值是 Popen，进程活着就说明还在建。
_BUILD_PROCS: dict[tuple, Any] = {}
_BUILD_PROCS_LOCK = threading.Lock()
#: 父进程等子进程的预算。子进程建一次约 12–35 秒，这里只等一个短窗；超了就回 503，让它继续建。
_BUILD_WAIT_SECONDS = 5.0


def _build_in_subprocess(db_path: str, identity: tuple, known: str | None,
                         valid: str | None) -> dict[str, Any] | None:
    """起子进程建快照；预算内建成则从磁盘读回，否则返回 None（调用方 503）。

    子进程持有它自己的 GIL，父进程的事件循环全程可跑——这是本轮唯一想要的效果。
    """
    import subprocess
    import sys

    from . import snapshot_job

    key = (db_path, identity, known, valid)
    started = False
    with _BUILD_PROCS_LOCK:
        process = _BUILD_PROCS.get(key)
        if process is None or process.poll() is not None:
            try:
                process = subprocess.Popen(
                    [sys.executable, "-m", "medradar.tkg.snapshot_job",
                     "--db", db_path, *(["--known", known] if known else []),
                     *(["--valid", valid] if valid else [])],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                _BUILD_PROCS[key] = process
                started = True
            except Exception:  # noqa: BLE001 - 起不了子进程就退回到最保守的行为
                return None
    if started:
        try:
            process.wait(timeout=_BUILD_WAIT_SECONDS)
        except Exception:  # noqa: BLE001 - 超预算：让它继续建，本轮先回 503
            return None
    else:
        # 已经在建：也只用预算等一次，不等第二遍
        try:
            process.wait(timeout=_BUILD_WAIT_SECONDS)
        except Exception:  # noqa: BLE001
            return None
    return _snapshot_disk_load(db_path, identity, known, valid)


#: 落盘快照的格式版本。**改动快照结构就要 +1**，否则旧文件会被当成新结构读进来。
_SNAPSHOT_DISK_VERSION = 1


def _snapshot_disk_path(db_path: str, known: str | None, valid: str | None) -> Path | None:
    """快照文件路径：与库同目录，名字带上两把时间刀，避免不同 as-of 互相覆盖。"""
    try:
        base = Path(db_path)
        if not base.parent.is_dir():
            return None
        stamp = f"{known or 'now'}__{valid or known or 'now'}".replace(":", "").replace("+", "p").replace(" ", "T")
        return base.parent / f".{base.stem}.snapshot.v{_SNAPSHOT_DISK_VERSION}.{stamp}.pickle"
    except Exception:  # noqa: BLE001 - 拿不到路径就不要缓存，不能因此让快照失败
        return None


def _snapshot_disk_load(db_path: str, identity: tuple, known: str | None, valid: str | None) -> dict[str, Any] | None:
    """读上次落盘的快照。**身份不匹配就当没有**——过期的东西绝不冒充当前。"""
    path = _snapshot_disk_path(db_path, known, valid)
    if path is None or not path.is_file():
        return None
    try:
        import pickle

        with path.open("rb") as handle:
            payload = pickle.load(handle)
        if not isinstance(payload, dict):
            return None
        if payload.get("version") != _SNAPSHOT_DISK_VERSION:
            return None
        if tuple(payload.get("identity") or ()) != tuple(identity):
            return None
        if (payload.get("known"), payload.get("valid")) != (known, valid):
            return None
        snapshot = payload.get("snapshot")
        return snapshot if isinstance(snapshot, dict) else None
    except Exception:  # noqa: BLE001 - 读坏了就重建，缓存不该让请求失败
        return None


def _snapshot_disk_store(db_path: str, identity: tuple, known: str | None, valid: str | None,
                         snapshot: dict[str, Any]) -> None:
    """原子写入（临时文件 + os.replace）：读者永远看不到半个快照。"""
    path = _snapshot_disk_path(db_path, known, valid)
    if path is None:
        return
    try:
        import os
        import pickle

        payload = {"version": _SNAPSHOT_DISK_VERSION, "identity": tuple(identity),
                   "known": known, "valid": valid, "snapshot": snapshot}
        temporary = path.with_suffix(path.suffix + ".tmp")
        with temporary.open("wb") as handle:
            pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(temporary, path)
        # 只留最近的两个 as-of 文件：磁盘不是档案室。
        siblings = sorted(path.parent.glob(f".{Path(db_path).stem}.snapshot.v*"), key=lambda item: item.stat().st_mtime)
        for stale in siblings[:-2]:
            try:
                stale.unlink()
            except OSError:
                pass
    except Exception:  # noqa: BLE001 - 写不进去只是慢一次，不是错误
        pass


def _file_identity(path: str) -> tuple[int, int] | None:
    try:
        stat = Path(path).stat()
    except OSError:
        return None
    return (stat.st_mtime_ns, stat.st_size)


def _latest_by_identity(rows: Iterable[Mapping[str, Any]], key_fields: tuple[str, ...]) -> dict[tuple, dict[str, Any]]:
    """Keep, per identity, the revision with the greatest (recorded_at, seq)."""
    latest: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        current = latest.get(key)
        if current is None or (row["recorded_at"], row["seq"]) > (current["recorded_at"], current["seq"]):
            latest[key] = dict(row)
    return latest


def _valid_at_cut(row: Mapping[str, Any], valid_at: str) -> bool:
    if row["valid_from"] > valid_at:
        return False
    return row["valid_to"] is None or row["valid_to"] > valid_at


def _decode(row: Mapping[str, Any], identity: dict[str, Any]) -> dict[str, Any]:
    import json

    return {
        **identity,
        "attrs": json.loads(row["attrs"]),
        "valid_from": row["valid_from"],
        "valid_to": row["valid_to"],
        "valid_precision": row["valid_precision"],
        "recorded_at": row["recorded_at"],
        "seq": row["seq"],
        "assertion_id": row["assertion_id"],
        "source_locator": row["source_locator"],
        "evidence_sha256": row["evidence_sha256"],
        "evidence_kind": row["evidence_kind"],
        "confidence": row["confidence"],
        "public_time": row["public_time"],
        "public_time_basis": row["public_time_basis"],
    }


class TKGQuery:
    """Read-only as-of access to a :class:`TKGStore`."""

    def __init__(self, store: TKGStore) -> None:
        self.store = store

    # ------------------------------------------------------------------ nodes
    def _node_rows(self, known_at: str) -> list[dict[str, Any]]:
        return self.store.raw("SELECT * FROM nodes WHERE recorded_at <= ?", (known_at,))

    def latest_node_revisions(self, known_at: Any, valid_at: Any = None) -> list[dict[str, Any]]:
        """The revision of every node assertion visible at ``known_at``.

        With ``valid_at`` set, only revisions whose valid interval covers
        ``valid_at`` survive; with ``valid_at=None`` every latest revision is
        returned regardless of validity.
        """
        known, _ = normalize_moment(known_at, "known_at")
        latest = _latest_by_identity(self._node_rows(known), ("node_type", "node_id"))
        if valid_at is None:
            selected = latest.values()
        else:
            valid, _ = normalize_moment(valid_at, "valid_at")
            selected = [row for row in latest.values() if _valid_at_cut(row, valid)]
        nodes = [
            _decode(row, {"node_type": row["node_type"], "node_id": row["node_id"]})
            for row in selected
        ]
        nodes.sort(key=lambda n: (n["node_type"], n["node_id"]))
        return nodes

    # ------------------------------------------------------------------ edges
    def _edge_rows(self, known_at: str) -> list[dict[str, Any]]:
        return self.store.raw("SELECT * FROM edges WHERE recorded_at <= ?", (known_at,))

    def latest_edge_revisions(self, known_at: Any, valid_at: Any = None) -> list[dict[str, Any]]:
        """Latest revision of every directed edge assertion visible at ``known_at``.

        Edge rows reference their endpoint nodes; node metadata is *never*
        joined here, so an edge view cannot leak node attributes from revisions
        recorded after ``known_at`` (see the exporter, which pairs edges with
        the node revisions selected under the same cutoffs).
        """
        known, _ = normalize_moment(known_at, "known_at")
        identity = ("edge_type", "src_type", "src_id", "dst_type", "dst_id")
        latest = _latest_by_identity(self._edge_rows(known), identity)
        if valid_at is None:
            selected = latest.values()
        else:
            valid, _ = normalize_moment(valid_at, "valid_at")
            selected = [row for row in latest.values() if _valid_at_cut(row, valid)]
        edges = [
            _decode(
                row,
                {
                    "edge_type": row["edge_type"],
                    "src": {"node_type": row["src_type"], "node_id": row["src_id"]},
                    "dst": {"node_type": row["dst_type"], "node_id": row["dst_id"]},
                },
            )
            for row in selected
        ]
        edges.sort(
            key=lambda e: (
                e["edge_type"], e["src"]["node_type"], e["src"]["node_id"],
                e["dst"]["node_type"], e["dst"]["node_id"],
            )
        )
        return edges

    # --------------------------------------------------------------- snapshot
    def snapshot_cached(self, known_at: Any = None, valid_at: Any = None) -> dict[str, Any]:
        """``snapshot`` with a short-lived, file-identity-keyed cache for read-only serving.

        Writes, in-memory stores and any store that is not read-only always go straight to
        ``snapshot()``: the cache exists to stop the *serving* process from rebuilding the same
        immutable projection for every request, never to hide a writer's changes.
        """
        path = str(getattr(self.store, "path", "") or "")
        if path in ("", ":memory:") or not getattr(self.store, "read_only", False):
            return self.snapshot(known_at=known_at, valid_at=valid_at)
        identity = _file_identity(path)
        if identity is None:
            return self.snapshot(known_at=known_at, valid_at=valid_at)
        known: str | None = None
        valid: str | None = None
        if known_at is not None:
            known, _ = normalize_moment(known_at, "known_at")
        if valid_at is not None:
            valid, _ = normalize_moment(valid_at, "valid_at")
        key = (path, identity, known, valid)
        now = time.monotonic()
        with _SNAPSHOT_CACHE_LOCK:
            hit = _SNAPSHOT_CACHE.get(key)
            if hit is not None and now - hit[0] < SNAPSHOT_CACHE_TTL_SECONDS:
                return hit[1]
        # Round 135（硬化工期 7/30）：先在**磁盘**上找上次建好的快照。
        # 实测 2026-12-07：重建 12–25 秒（262,008 次 `json.loads`，节点 14.9 万 + 边 11.3 万），pickle 落盘后读回只要 **2.69 秒**。
        # 缓存以 (库、文件身份、known_at、valid_at) 为键，身份变了就作废——它只是"同一次重建的加速"，绝不冒充新数据。
        from_disk = _snapshot_disk_load(path, identity, known, valid)
        if from_disk is not None:
            with _SNAPSHOT_CACHE_LOCK:
                _SNAPSHOT_CACHE[key] = (time.monotonic(), from_disk)
            return from_disk
        # Round 136（硬化工期 8/30）：**不再在 web 进程里建**。
        # 实测：一次重建让整个进程停 35 秒，连 async 的 /healthz 都答不出来，预算内该发出的 503 被拖到 12.9 秒。
        # 现在起一个子进程去建并落盘，父进程只等一个短预算、然后从磁盘读 pickle（2.63 秒）。
        value = _build_in_subprocess(path, identity, known, valid)
        if value is None:
            raise SnapshotBuilding(path)
        with _SNAPSHOT_CACHE_LOCK:
            if len(_SNAPSHOT_CACHE) >= _SNAPSHOT_CACHE_MAX:
                oldest = min(_SNAPSHOT_CACHE, key=lambda item: _SNAPSHOT_CACHE[item][0])
                _SNAPSHOT_CACHE.pop(oldest, None)
            _SNAPSHOT_CACHE[key] = (now, value)
        return value

    def snapshot(self, known_at: Any = None, valid_at: Any = None) -> dict[str, Any]:
        """Full as-of snapshot: one selected revision per node and per edge.

        ``known_at=None`` means "everything recorded so far" (now). ``valid_at``
        defaults to ``known_at`` - the intuitive "what was true and known at T"
        reading - but the two cutoffs are independent inputs everywhere else.

        **Endpoint contract**: an edge is emitted only if *both* endpoints are
        visible among the nodes selected under the same ``(known_at, valid_at)``
        cutoffs. Nodes and edges are versioned as separate assertion lineages,
        so an edge's own selected revision can survive while an endpoint's does
        not (retraction, not-yet-valid window, endpoint never recorded under
        this cutoff). Such an edge is *excluded* - never emitted with a
        dangling reference, never patched with future node metadata, and the
        node is never resurrected just to justify the edge.
        """
        if known_at is None:
            known_at = datetime.now(timezone.utc)
        known, _ = normalize_moment(known_at, "known_at")
        effective_valid = valid_at if valid_at is not None else known
        nodes = self.latest_node_revisions(known, effective_valid)
        node_keys = {(n["node_type"], n["node_id"]) for n in nodes}
        edges = [
            e for e in self.latest_edge_revisions(known, effective_valid)
            if (e["src"]["node_type"], e["src"]["node_id"]) in node_keys
            and (e["dst"]["node_type"], e["dst"]["node_id"]) in node_keys
        ]
        return {
            "known_at": known,
            "valid_at": normalize_moment(effective_valid, "valid_at")[0] if effective_valid else None,
            "nodes": nodes,
            "edges": edges,
        }
