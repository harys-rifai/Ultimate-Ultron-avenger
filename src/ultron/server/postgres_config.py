"""PostgreSQL-backed non-secret configuration for the web/server runtime."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from ultron.core.config import UltronConfig, apply_config_overrides
from ultron.server import postgres_audit

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[no-redef]

_SECRET_FIELD = re.compile(
    r"(?:api[_-]?key|password|token|secret|credential|private[_-]?key)",
    re.IGNORECASE,
)


def _without_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _without_secrets(item)
            for key, item in value.items()
            if not _SECRET_FIELD.search(str(key))
        }
    if isinstance(value, list):
        return [_without_secrets(item) for item in value]
    return value


def _store():
    if not os.environ.get("POSTGRES_CONNECTION_STRING", "").strip():
        return None
    store = postgres_audit._get_store()
    if store is None:
        raise RuntimeError("PostgreSQL config storage is not configured correctly.")
    store.initialize()
    return store


def load_server_config(config: UltronConfig) -> UltronConfig:
    """Seed from local TOML once, then apply PostgreSQL as the server source."""
    store = _store()
    if store is None:
        return config

    persisted = store.load_server_config()
    if persisted is None:
        path = Path(config._config_path)
        if not path.is_file():
            return config
        with path.open("rb") as handle:
            local = tomllib.load(handle)
        store.save_server_config(_without_secrets(local), only_if_absent=True)
        persisted = store.load_server_config()

    if persisted is not None:
        if not isinstance(persisted, dict):
            raise RuntimeError("PostgreSQL server config has an invalid shape.")
        apply_config_overrides(config, persisted)
    return config


def save_server_config_toml(text: str) -> bool:
    """Save TOML-shaped non-secret settings; return False when PostgreSQL is off."""
    store = _store()
    if store is None:
        return False
    parsed = tomllib.loads(text)
    store.save_server_config(_without_secrets(parsed))
    return True


__all__ = [
    "load_server_config",
    "save_server_config_toml",
]
