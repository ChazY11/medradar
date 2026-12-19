"""Config-driven device-type technical parameter schema classification."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "config" / "flagship" / "spec_schemas.json"


def load_schemas(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else SCHEMA_PATH
    return json.loads(p.read_text(encoding="utf-8"))


def groups_for(device_type: str | None, schemas: dict[str, Any] | None = None) -> dict[str, list[str]]:
    data = schemas or load_schemas()
    entry = (data.get("device_types") or {}).get(str(device_type or "")) or {}
    return {k: list(v) for k, v in (entry.get("groups") or {}).items()}


def classify_parameter(parameter: str, device_type: str | None, schemas: dict[str, Any] | None = None) -> str:
    text = str(parameter or "").casefold()
    for group, keywords in groups_for(device_type, schemas).items():
        if any(str(k).casefold() in text for k in keywords):
            return group
    return "other"


__all__ = ["load_schemas", "groups_for", "classify_parameter", "SCHEMA_PATH"]
