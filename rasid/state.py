"""Configuration and cache storage: atomic writes plus legacy migration."""

import json
import os
import tempfile
import threading

from . import i18n

HOME = os.path.expanduser("~")
CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "rasid")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "rasid")
CONFIG = os.path.join(CONFIG_DIR, "config.json")
CACHE = os.path.join(CACHE_DIR, "ports.json")
LEGACY = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "appdeck.json")

DEFAULTS = {
    "lang": "ar",
    "theme": "system",
    "digits": "latin",
    "zoom": 1.0,
    "autoweb": True,
    "refresh": 20,
    "window": {},
    "notes": {},
    "groups": {},
    "log": [],
    "hidden_pages": [],
}

_lock = threading.RLock()
_data = None


def _read(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path, data):
    """Write JSON atomically so a failed write never corrupts the file."""
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    handle, tmp = tempfile.mkstemp(prefix=".rasid-", dir=folder, text=True)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=1)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _migrate(legacy):
    """Map the old AppDeck keys onto the new schema, keeping user choices."""
    mapped = {}
    if isinstance(legacy.get("lang"), str):
        mapped["lang"] = legacy["lang"]
    if isinstance(legacy.get("notes"), dict):
        mapped["notes"] = legacy["notes"]
    if isinstance(legacy.get("groups"), dict):
        mapped["groups"] = legacy["groups"]
    if isinstance(legacy.get("log"), list):
        mapped["log"] = legacy["log"]
    if isinstance(legacy.get("auto_web"), bool):
        mapped["autoweb"] = legacy["auto_web"]
    return mapped


def load():
    global _data
    with _lock:
        if _data is None:
            data = dict(DEFAULTS)
            if os.path.exists(CONFIG):
                data.update(_read(CONFIG))
            elif os.path.exists(LEGACY):
                data.update(_migrate(_read(LEGACY)))
                _write(CONFIG, data)
            _data = data
        return _data


def get(key, default=None):
    return load().get(key, DEFAULTS.get(key, default))


def set(key, value):
    with _lock:
        data = load()
        if data.get(key) == value:
            return
        data[key] = value
        _write(CONFIG, data)


def update(**values):
    with _lock:
        data = load()
        data.update(values)
        _write(CONFIG, data)


def apply_runtime():
    """Push language and digit settings into the i18n module."""
    i18n.set_language(get("lang", "ar"))
    i18n.set_digits(get("digits", "latin"))


def read_cache():
    return _read(CACHE)


def write_cache(data):
    with _lock:
        _write(CACHE, data)


def add_history(commands):
    """Remember applied commands so the removal history can offer a reinstall."""
    log = list(load().get("log") or [])
    today = __import__("time").strftime("%Y-%m-%d")
    for entry in commands:
        log.append({"t": today, "cmd": entry["cmd"], "root": bool(entry.get("root")), "label": entry.get("label", "")})
    set("log", log[-200:])
