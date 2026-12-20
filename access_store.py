"""Access-control store for the tdx-quant data gateway.

Design goal: hand a data source to other people, and be able to cut any one of
them off (or everyone) instantly. The gateway reloads this file on every
request, so any edit here takes effect on the very next call without a restart.

Layout of access_keys.json:
    {
      "enabled": true,
      "clients": {
        "<name>": {"token": "...", "enabled": true, "created": "..."}
      }
    }
"""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "access_keys.json"


def _default() -> dict:
    return {"enabled": True, "clients": {}}


def load() -> dict:
    """Read the current state. A missing/corrupt file fails closed (no clients)."""
    if not CONFIG_PATH.exists():
        return _default()
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _default()
    if not isinstance(data, dict):
        return _default()
    data.setdefault("enabled", True)
    data.setdefault("clients", {})
    if not isinstance(data["clients"], dict):
        data["clients"] = {}
    return data


def save(state: dict) -> None:
    CONFIG_PATH.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def init_if_missing() -> None:
    if not CONFIG_PATH.exists():
        save(_default())


def add_client(name: str) -> str:
    state = load()
    token = "tq_" + secrets.token_urlsafe(24)
    state["clients"][name] = {
        "token": token,
        "enabled": True,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    save(state)
    return token


def find_by_token(token: str) -> dict | None:
    state = load()
    for name, client in state["clients"].items():
        if client.get("token") == token:
            return {"name": name, **client}
    return None


def set_client_enabled(name: str, enabled: bool) -> bool:
    state = load()
    client = state["clients"].get(name)
    if client is None:
        return False
    client["enabled"] = enabled
    save(state)
    return True


def remove_client(name: str) -> bool:
    state = load()
    if name not in state["clients"]:
        return False
    del state["clients"][name]
    save(state)
    return True


def set_global(enabled: bool) -> None:
    state = load()
    state["enabled"] = enabled
    save(state)


def rotate_token(name: str) -> str | None:
    state = load()
    client = state["clients"].get(name)
    if client is None:
        return None
    token = "tq_" + secrets.token_urlsafe(24)
    client["token"] = token
    save(state)
    return token
