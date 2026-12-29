"""Application scanning: native packages, Flatpak, Snap, AppImage and manual installs."""

import glob
import os
import re

from . import model
from .i18n import tr
from .platform import platform
from .runners import du, lines, mtime, run

HOME = os.path.expanduser("~")
DESKTOP_DIRS = [
    "/usr/share/applications",
    "/usr/local/share/applications",
    os.path.join(HOME, ".local/share/applications"),
    "/var/lib/flatpak/exports/share/applications",
    os.path.join(HOME, ".local/share/flatpak/exports/share/applications"),
    "/var/lib/snapd/desktop/applications",
]
APPIMAGE_DIRS = ["", "/Applications", "/Downloads", "/Desktop", "/.local/bin", "/opt"]


def desktop_info(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            text = handle.read().split("\n[Desktop Action")[0]
    except OSError:
        return {}
    fields = dict(re.findall(r"^(Name|Icon|Comment|Exec|NoDisplay|Terminal|X-Flatpak)=(.*)$", text, re.M))
    fields["file"] = path
    return fields


def desktop_index():
    index = {}
    for folder in DESKTOP_DIRS:
        for path in glob.glob(os.path.join(folder, "*.desktop")):
            info = desktop_info(path)
            if info.get("NoDisplay", "").lower() == "true":
                continue
            index.setdefault(os.path.basename(path)[: -len(".desktop")], info)
    return index


def _match_desktop(index, *candidates):
    for candidate in candidates:
        if not candidate:
            continue
        if candidate in index:
            return index[candidate]
        lowered = candidate.lower()
        for key, info in index.items():
            if key.lower() in (lowered, lowered.replace("_", "-")):
                return info
    for candidate in candidates:
        if not candidate:
            continue
        prefix = candidate.lower()[:6]
        if len(prefix) < 4:
            continue
        for key, info in index.items():
            if key.lower().startswith(prefix):
                return info
    return {}


def exec_path(info):
    """First absolute path of the Exec line, when it exists."""
    command = info.get("Exec", "")
    for token in command.replace("%U", "").replace("%F", "").split():
        if token.startswith("/") and os.path.exists(token):
            return token
    return ""


def _icon(info, fallback="package-x-generic"):
    name = (info.get("Icon") or "").strip()
    if not name:
        return fallback
    if name.startswith("/"):
        return name if os.path.exists(name) else fallback
    return name


def scan_native(index):
    pkg = platform().pkg
    rows = []
    if not pkg.available():
        return rows
    manual = pkg.manual_names()
    for item in pkg.listing():
        name = item["name"]
        info = _match_desktop(index, name)
        if info or name in manual:
            source = tr("source.app") if info else tr("source.user_pkg")
        else:
            source = tr("source.system_pkg")
        path = exec_path(info)
        if not path:
            for candidate in (f"/usr/bin/{name}", f"/usr/sbin/{name}", f"/usr/libexec/{name}"):
                if os.path.exists(candidate):
                    path = candidate
                    break
        detail = " · ".join(filter(None, [item.get("version"), item.get("vendor")]))
        rows.append(model.app_row(name, source, item.get("size", 0), item.get("date", 0),
                                  detail, ("pkg", name), _icon(info), path, info))
    return rows


def scan_flatpak(index):
    rows = []
    for scope in ("system", "user"):
        base = "/var/lib/flatpak" if scope == "system" else os.path.join(HOME, ".local/share/flatpak")
        for line in lines("flatpak", "list", "--app", f"--{scope}", "--columns=name,application,size,version"):
            name, app_id, size, version = (line.split("\t") + [""] * 4)[:4]
            if not app_id:
                continue
            match = re.match(r"([\d.,]+)\s*([kMG]?)B", size.replace("\xa0", " "))
            scale = {"": 1, "k": 1e3, "M": 1e6, "G": 1e9}
            total = int(float(match.group(1).replace(",", ".")) * scale[match.group(2)]) if match else 0
            info = index.get(app_id) or _match_desktop(index, app_id, name)
            rows.append(model.app_row(name or app_id, tr("source.flatpak"), total,
                                      int(mtime(os.path.join(base, "app", app_id))),
                                      " · ".join(filter(None, [version, app_id])),
                                      ("flatpak", app_id, scope), _icon(info), f"{base}/app/{app_id}", info))
    return rows


def scan_snap(index):
    rows = []
    for line in lines("snap", "list")[1:]:
        parts = line.split()
        if len(parts) < 3:
            continue
        name, version, revision = parts[:3]
        path = f"/var/lib/snapd/snaps/{name}_{revision}.snap"
        info = _match_desktop(index, name)
        rows.append(model.app_row(name, tr("source.snap"), du(path) if os.path.exists(path) else 0,
                                  int(mtime(path)), version, ("snap", name), _icon(info),
                                  f"/snap/{name}", info))
    return rows


def scan_manual(index):
    rows, seen = [], set()
    pkg = platform().pkg

    def add(path, source, name=None):
        if path in seen or not os.path.exists(path):
            return
        seen.add(path)
        info = index.get(os.path.basename(path)[: -len(".desktop")]) if path.endswith(".desktop") else {}
        rows.append(model.app_row(name or os.path.basename(path), source, du(path), int(mtime(path)),
                                  path, ("file", path), _icon(info), path, info))

    for key, info in index.items():
        path = info.get("file", "")
        if "X-Flatpak" in info or not path:
            continue
        if path.startswith(HOME) or not pkg.owner(path):
            add(path, tr("source.shortcut"), info.get("Name") or key)

    for folder in APPIMAGE_DIRS:
        for path in glob.glob(HOME + folder + "/*.AppImage") + glob.glob(HOME + folder + "/*.appimage"):
            add(path, tr("source.appimage"))

    for path in glob.glob("/opt/*"):
        if os.path.isdir(path) and not pkg.owner(path):
            add(path, tr("source.opt"))

    for path in glob.glob("/usr/local/bin/*"):
        add(path, tr("source.manual"))
    return rows


def scan():
    index = desktop_index()
    rows = scan_native(index) + scan_flatpak(index) + scan_snap(index) + scan_manual(index)
    rows.sort(key=model.sort_key)
    return rows


def details(row):
    """Text block for the details panel (path plus package metadata)."""
    kind, key = row["key"][:2]
    info = []
    if kind == "pkg":
        info = [platform().pkg.info(key)]
    elif kind == "flatpak":
        info = [run("flatpak", "info", key)[1]]
    elif kind == "snap":
        info = [run("snap", "info", key)[1]]
    comment = row.get("desktop", {}).get("Comment", "")
    text = "\n".join(part.strip() for part in [comment, *info] if part and part.strip())
    return row.get("path", ""), text
