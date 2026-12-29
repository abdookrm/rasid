"""Row shapes shared by scanners, actions and the UI (plain dicts, no GTK)."""

APP = "app"
SERVER = "server"


def app_row(name, source, size, date, info, key, icon="package-x-generic", path="", desktop=None):
    return {
        "kind": APP,
        "name": name,
        "source": source,
        "size": size,
        "date": date,
        "info": info,
        "key": key,
        "icon": icon,
        "path": path,
        "desktop": desktop or {},
    }


def server_row(name, source, running, boot, ports, key, icon="network-server", main=True,
               scope="system", state=""):
    return {
        "kind": SERVER,
        "name": name,
        "source": source,
        "running": running,
        "state": running,
        "unit_state": state,
        "boot": boot,
        "ports": ports,
        "key": key,
        "icon": icon,
        "main": main,
        "scope": scope,
    }


UNIT_STATE_KEYS = {
    "active": "servers.running",
    "inactive": "servers.stopped",
    "failed": "servers.state.failed",
    "activating": "servers.state.activating",
    "deactivating": "servers.state.deactivating",
    "reloading": "servers.state.reloading",
    "masked": "servers.state.masked",
}


def unit_state_key(row):
    """Locale key for a service row's state cell, so failed units are not just "stopped"."""
    state = str(row.get("unit_state") or "").lower()
    if state in UNIT_STATE_KEYS:
        return UNIT_STATE_KEYS[state]
    return "servers.running" if row.get("running") else "servers.stopped"


def is_app(row):
    return row.get("kind") == APP


def has_size(row):
    return row.get("kind") == APP and "size" in row


def cells_app(row, tr, human):
    return [row["name"], row["source"], human(row["size"]), row["date_text"]]


def sort_key(row):
    return (row.get("name") or "").lower()
