"""Settings persistence tests: defaults, atomic writes and legacy migration."""

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rasid import state  # noqa: E402


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    config = tmp_path / "config" / "config.json"
    legacy = tmp_path / "config" / "appdeck.json"
    cache = tmp_path / "cache" / "ports.json"
    monkeypatch.setattr(state, "CONFIG", str(config))
    monkeypatch.setattr(state, "LEGACY", str(legacy))
    monkeypatch.setattr(state, "CACHE", str(cache))
    monkeypatch.setattr(state, "_data", None)
    return config, legacy, cache


def test_defaults_are_returned_without_a_file(sandbox):
    config, _legacy, _cache = sandbox
    assert not config.exists()
    assert state.get("lang") == "ar"
    assert state.get("theme") == "system"
    assert state.get("unknown", "fallback") == "fallback"


def test_set_writes_atomically_and_keeps_previous_data(sandbox):
    config, _legacy, _cache = sandbox
    state.set("theme", "dark")
    state.set("zoom", 1.25)
    assert json.loads(config.read_text(encoding="utf-8"))["theme"] == "dark"
    assert json.loads(config.read_text(encoding="utf-8"))["zoom"] == 1.25
    assert os.stat(config).st_mode & 0o777 == 0o600
    leftovers = [name for name in os.listdir(config.parent) if name.startswith(".rasid-")]
    assert leftovers == []


def test_corrupt_config_falls_back_to_defaults(sandbox):
    config, _legacy, _cache = sandbox
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text("{not json", encoding="utf-8")
    assert state.get("lang") == "ar"


def test_legacy_file_is_migrated_once(sandbox):
    config, legacy, _cache = sandbox
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text(json.dumps({"lang": "de", "auto_web": False, "notes": {"bash": "keep"}}),
                      encoding="utf-8")
    assert state.get("lang") == "de"
    assert state.get("autoweb") is False
    assert state.get("notes") == {"bash": "keep"}
    assert json.loads(config.read_text(encoding="utf-8"))["lang"] == "de"


def test_history_is_capped(sandbox):
    _config, _legacy, _cache = sandbox
    for index in range(250):
        state.add_history([{"cmd": ["echo", str(index)], "root": False, "label": "x"}])
    log = state.get("log")
    assert len(log) == 200
    assert log[-1]["cmd"] == ["echo", "249"]


def test_cache_roundtrip(sandbox):
    _config, _legacy, cache = sandbox
    state.write_cache({"ports": [1, 2]})
    assert state.read_cache() == {"ports": [1, 2]}
    assert cache.exists()


def test_legacy_log_entries_are_normalised_on_load(sandbox):
    """AppDeck stored bare command lists; reading them must not crash."""
    config, _legacy, _cache = sandbox
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({
        "log": [["dnf", "remove", "htop"], "dnf remove nano", {"cmd": "apt remove vim"},
                {"t": "2026-01-02", "cmd": ["dnf", "remove", "wget"], "root": True},
                {"cmd": []}, 42],
    }), encoding="utf-8")

    log = state.action_log()
    assert [entry["cmd"] for entry in log] == [
        ["dnf", "remove", "htop"], ["dnf", "remove", "nano"], ["apt", "remove", "vim"],
        ["dnf", "remove", "wget"]]
    assert log[-1] == {"t": "2026-01-02", "root": True, "label": "", "cmd": ["dnf", "remove", "wget"]}
    assert json.loads(config.read_text(encoding="utf-8"))["log"] == log


def test_add_history_keeps_legacy_entries_usable(sandbox):
    config, _legacy, _cache = sandbox
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({"log": [["dnf", "remove", "htop"]]}), encoding="utf-8")
    state.add_history([{"cmd": ["dnf", "remove", "nano"], "root": True, "label": "x"}])
    log = json.loads(config.read_text(encoding="utf-8"))["log"]
    assert [entry["cmd"] for entry in log] == [["dnf", "remove", "htop"], ["dnf", "remove", "nano"]]
