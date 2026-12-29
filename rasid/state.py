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
        mapped["log"] = _normalise_log(legacy["log"])
    if isinstance(legacy.get("auto_web"), bool):
        mapped["autoweb"] = legacy["auto_web"]
    return mapped


def _normalise_log(entries):
    """Action log entries as {"t","cmd","root","label"}.

    AppDeck stored one bare command list per entry, so a file upgraded from it
    mixes shapes; anything that is not a usable command is dropped.
    """
    clean = []
    for item in entries or []:
        if isinstance(item, dict):
            cmd = item.get("cmd")
            entry = {"t": str(item.get("t") or ""), "root": bool(item.get("root")),
                     "label": str(item.get("label") or "")}
        else:
            cmd, entry = item, {"t": "", "root": False, "label": ""}
        if isinstance(cmd, str):
            cmd = cmd.split()
        if not isinstance(cmd, (list, tuple)):
            continue
        parts = [str(part) for part in cmd if str(part).strip()]
        if not parts:
            continue
        entry["cmd"] = parts
        clean.append(entry)
    return clean


def load():
    global _data
    with _lock:
        if _data is None:
            data = dict(DEFAULTS)
            migrated = False
            if os.path.exists(CONFIG):
                data.update(_read(CONFIG))
            elif os.path.exists(LEGACY):
                data.update(_migrate(_read(LEGACY)))
                migrated = True
            clean = _normalise_log(data.get("log"))
            if migrated or clean != data.get("log"):
                data["log"] = clean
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


def action_log():
    """Normalised action log, safe for files written by older releases."""
    return _normalise_log(load().get("log"))


def add_history(commands):
    """Remember applied commands so the removal history can offer a reinstall."""
    log = action_log()
    today = __import__("time").strftime("%Y-%m-%d")
    for entry in commands:
        log.append({"t": today, "cmd": entry["cmd"], "root": bool(entry.get("root")), "label": entry.get("label", "")})
    set("log", log[-200:])
