from __future__ import annotations

from ultron.core.config import UltronConfig
from ultron.server import postgres_config


class _ConfigStore:
    def __init__(self, value=None):
        self.value = value
        self.saved = []

    def initialize(self):
        return None

    def load_server_config(self):
        return self.value

    def save_server_config(self, value, *, only_if_absent=False):
        self.saved.append((value, only_if_absent))
        if self.value is None or not only_if_absent:
            self.value = value


def test_load_server_config_seeds_nonsecret_settings_from_toml(
    tmp_path, monkeypatch
):
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        '[analytics]\nenabled = true\nchoice_recorded = true\n'
        '[private]\napi_key = "must-not-be-saved"\n',
        encoding="utf-8",
    )
    config = UltronConfig()
    config._config_path = config_path
    store = _ConfigStore()
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "postgresql://configured")
    monkeypatch.setattr(postgres_config.postgres_audit, "_get_store", lambda: store)

    result = postgres_config.load_server_config(config)

    assert result.analytics.enabled
    assert result.analytics.choice_recorded
    assert store.saved == [
        ({"analytics": {"enabled": True, "choice_recorded": True}, "private": {}}, True)
    ]


def test_postgres_config_overrides_local_config_without_persisting_secrets(
    tmp_path, monkeypatch
):
    config_path = tmp_path / "config.toml"
    config_path.write_text("[analytics]\nenabled = false\n", encoding="utf-8")
    config = UltronConfig()
    config._config_path = config_path
    store = _ConfigStore({"analytics": {"enabled": True}})
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "postgresql://configured")
    monkeypatch.setattr(postgres_config.postgres_audit, "_get_store", lambda: store)

    postgres_config.load_server_config(config)

    assert config.analytics.enabled
    assert store.saved == []


def test_save_server_config_toml_filters_secret_fields(monkeypatch):
    store = _ConfigStore()
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "postgresql://configured")
    monkeypatch.setattr(postgres_config.postgres_audit, "_get_store", lambda: store)

    saved = postgres_config.save_server_config_toml(
        '[engine]\ndefault = "ollama"\napi_key = "must-not-be-saved"\n'
    )

    assert saved
    assert store.saved == [({"engine": {"default": "ollama"}}, False)]


def test_save_server_config_toml_keeps_local_only_mode(monkeypatch):
    monkeypatch.delenv("POSTGRES_CONNECTION_STRING", raising=False)

    assert not postgres_config.save_server_config_toml('[analytics]\nenabled = true\n')
