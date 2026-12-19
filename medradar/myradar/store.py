"""MY-RADAR profile persistence (own SQLite tables; does not touch HumanStore)."""
from __future__ import annotations
import json, sqlite3, time, uuid
from typing import Any, Mapping
from .catalogs import Catalogs
from .profile import normalize_profile, ProfileError

SCHEMA = ["CREATE TABLE IF NOT EXISTS my_radar_profile (profile_id TEXT PRIMARY KEY, profile_json TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)", "CREATE TABLE IF NOT EXISTS my_radar_profile_audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, profile_id TEXT NOT NULL, revision INTEGER, detail TEXT)"]

def _now(): return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

class ProfileStore:
    def __init__(self, path: str, catalogs: Catalogs):
        self.catalogs = catalogs
        self.con = sqlite3.connect(path, timeout=30, check_same_thread=False)
        self.con.row_factory = sqlite3.Row; self.con.execute('PRAGMA journal_mode=WAL')
        for s in SCHEMA: self.con.execute(s)
        self.con.commit()
    def _audit(self, actor, action, profile_id, revision, detail=None):
        self.con.execute('INSERT INTO my_radar_profile_audit (at, actor, action, profile_id, revision, detail) VALUES (?,?,?,?,?,?)', (_now(), actor or 'user', action, profile_id, revision, json.dumps(detail, ensure_ascii=False) if detail else None))
    def get(self, profile_id: str) -> dict[str, Any] | None:
        row = self.con.execute('SELECT * FROM my_radar_profile WHERE profile_id=?', (str(profile_id),)).fetchone()
        if row is None: return None
        out = dict(row); out['profile'] = json.loads(out.pop('profile_json')); return out
    def list(self) -> list[dict[str, Any]]:
        rows = self.con.execute('SELECT profile_id, revision, created_at, updated_at FROM my_radar_profile ORDER BY updated_at DESC').fetchall()
        return [dict(r) for r in rows]
    def save(self, profile: Mapping[str, Any], *, profile_id: str | None = None, actor: str = 'user', expected_revision: int | None = None) -> dict[str, Any]:
        clean = normalize_profile(profile, self.catalogs)
        pid = str(profile_id or clean.get('profile_id') or uuid.uuid4().hex[:12])
        clean['profile_id'] = pid
        existing = self.con.execute('SELECT revision FROM my_radar_profile WHERE profile_id=?', (pid,)).fetchone()
        if existing and expected_revision is not None and int(expected_revision) != int(existing['revision']):
            raise ProfileError(f'revision conflict for {pid}: expected {expected_revision}, current {existing["revision"]}')
        now = _now(); payload = json.dumps(clean, ensure_ascii=False, sort_keys=True)
        if existing:
            rev = int(existing['revision']) + 1
            self.con.execute('UPDATE my_radar_profile SET profile_json=?, revision=?, updated_at=? WHERE profile_id=?', (payload, rev, now, pid))
            action = 'profile.update'
        else:
            rev = 1; self.con.execute('INSERT INTO my_radar_profile (profile_id, profile_json, revision, created_at, updated_at) VALUES (?,?,?,?,?)', (pid, payload, rev, now, now)); action = 'profile.create'
        self._audit(actor, action, pid, rev, clean); self.con.commit(); return self.get(pid) or {}
    def delete(self, profile_id: str, *, actor: str = 'user') -> bool:
        row = self.con.execute('SELECT profile_id FROM my_radar_profile WHERE profile_id=?', (str(profile_id),)).fetchone()
        if row is None: return False
        self.con.execute('DELETE FROM my_radar_profile WHERE profile_id=?', (str(profile_id),)); self._audit(actor, 'profile.delete', str(profile_id), None); self.con.commit(); return True
    def audit_trail(self, profile_id: str | None = None) -> list[dict[str, Any]]:
        if profile_id: rows = self.con.execute('SELECT * FROM my_radar_profile_audit WHERE profile_id=? ORDER BY seq', (str(profile_id),)).fetchall()
        else: rows = self.con.execute('SELECT * FROM my_radar_profile_audit ORDER BY seq').fetchall()
        return [dict(r) for r in rows]
    def close(self): self.con.close()
