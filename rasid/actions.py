"""Actions: previews, command plans, execution and maintenance helpers."""

import csv
import glob
import html
import json
import os
import re
import shutil
import signal
import time
import urllib.parse

from . import VERSION, state
from .i18n import tr
from .platform import platform
from .runners import day, du, human, lines, run

HOME = os.path.expanduser("~")
CORE = re.compile(
    r"^(kernel.*|systemd.*|glibc.*|libc6|bash|coreutils|dnf.*|rpm.*|apt|dpkg|pacman.*|sudo|"
    r"grub2?.*|shim.*|gnome-shell|gdm3?|sddm|lightdm|plasma-.*|NetworkManager|polkit.*|python3.*|"
    r"filesystem|base-files|busybox|alpine-baselayout)$"
)
PROTECTED_SERVICES = re.compile(r"^(systemd|dbus|gdm|sddm|lightdm|NetworkManager|polkit)")


class Entry(dict):
    """A command plan item: argv, root flag and a human label."""

    def __init__(self, cmd, root=False, label=""):
        super().__init__(cmd=list(cmd), root=bool(root), label=label or " ".join(cmd))


# --------------------------------------------------------------- removals

def plan_removal(rows):
    plat = platform()
    packages, commands, trash, skipped = [], [], [], []
    for row in rows:
        kind, key, *extra = row["key"]
        if kind == "unit":
            path = run("systemctl", "show", "-p", "FragmentPath", "--value", key)[1].strip()
            owner = plat.pkg.owner(path) if path else ""
            if owner:
                kind, key = "pkg", owner
        if kind == "pkg":
            if CORE.match(key):
                skipped.append(row["name"])
            else:
                packages.append(key)
        elif kind == "flatpak":
            scope = extra[0] if extra else "user"
            commands.append(Entry(["flatpak", "uninstall", "-y", f"--{scope}", key],
                                  root=scope == "system", label=f"flatpak uninstall {key}"))
        elif kind == "snap":
            commands.append(Entry(["snap", "remove", key], root=True, label=f"snap remove {key}"))
        elif kind == "box":
            engine = extra[0] if extra else plat.container
            commands.append(Entry([engine, "rm", "-f", key], label=f"{engine} rm {key}"))
        elif kind == "file" and key.startswith(HOME + "/"):
            trash.append(key)
        else:
            skipped.append(row["name"])

    packages = sorted(set(packages))
    preview = plat.pkg.remove_preview(packages) if packages else ""
    if packages:
        commands.insert(0, Entry(plat.pkg.remove(packages)[0], root=True,
                                 label=f"{plat.pkg.key} remove {' '.join(packages)}"))
    return {"commands": commands, "trash": trash, "skipped": skipped, "preview": preview,
            "packages": packages}


# --------------------------------------------------------------- execution

PRIVILEGE_FAILURES = ("a terminal is required", "a password is required", "no tty present",
                      "must have a tty", "incorrect password", "not in the sudoers",
                      "not authorized", "no authentication agent", "dismissed",
                      "authentication failure")


def privilege_hint(plat=None):
    """Localised reason when a privileged command cannot run in this session."""
    plat = plat or platform()
    if not plat.can_elevate():
        return tr("dialogs.no_privilege")
    if not plat.elevation_works():
        return tr("dialogs.privilege_locked")
    return ""


def execute(entries, timeout=1800):
    plat = platform()
    results = []
    for entry in entries:
        argv = plat.elevate(*entry["cmd"]) if entry.get("root") else entry["cmd"]
        code, out = run(*argv, timeout=timeout)
        if code and entry.get("root") and any(token in out.lower() for token in PRIVILEGE_FAILURES):
            hint = privilege_hint(plat)
            if hint:
                out = f"{out.strip()}\n{hint}".strip()
        results.append({"entry": entry, "code": code, "out": out})
    return results


def failures(results):
    return [r for r in results if r["code"] != 0]


def trash(paths):
    """Move files to the freedesktop trash through Gio (no GTK import needed)."""
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib

    errors = []
    for path in paths:
        try:
            Gio.File.new_for_path(path).trash(None)
        except GLib.Error as error:
            errors.append(f"{path}: {error.message}")
    return errors


def remove(rows, plan=None):
    plan = plan or plan_removal(rows)
    errors = trash(plan["trash"])
    results = execute(plan["commands"]) if plan["commands"] else []
    state.add_history([{**entry, "cmd": entry["cmd"]} for entry in plan["commands"]
                       if "remove" in " ".join(entry["cmd"]) or "uninstall" in " ".join(entry["cmd"])
                       or "rm" in entry["cmd"][:1]])
    return plan, results, errors


def kill(pid):
    try:
        os.kill(int(pid), signal.SIGTERM)
        return ""
    except (OSError, ValueError) as error:
        return str(error)


# --------------------------------------------------------------- services

def service_commands(verb, rows):
    plat = platform()
    groups, commands, pids = {}, [], []
    for row in rows:
        kind, name, extra = row["key"]
        if kind == "unit":
            groups.setdefault(extra or "--system", []).append(name)
        elif kind == "box" and verb in ("start", "stop", "restart"):
            engine = extra or plat.container
            commands.append(Entry([engine, verb, name], label=f"{engine} {verb} {name}"))
        elif kind == "proc" and verb == "stop" and name:
            pids.append(name)
    for scope, names in groups.items():
        commands += [Entry(cmd, root=scope == "--system", label=" ".join(cmd))
                     for cmd in plat.services.commands(verb, names, scope)]
    return commands, pids


# ---------------------------------------------------------------- updates

def plan_updates(names):
    plat = platform()
    entries = []
    if names:
        entries = [Entry(cmd, root=True, label=" ".join(cmd)) for cmd in plat.pkg.upgrade(names)]
    return entries


def flatpak_updates(names):
    return [Entry(["flatpak", "update", "-y", name], label=f"flatpak update {name}") for name in names]


def pending_updates():
    plat = platform()
    found = list(plat.pkg.updates())
    for line in lines("flatpak", "remote-ls", "--updates", "--columns=application"):
        if line.strip():
            found.append({"name": line.strip(), "version": "", "source": "flatpak"})
    return found


def changelog(name):
    return platform().pkg.changelog(name)


# ------------------------------------------------------------ leftovers

def app_paths(name):
    candidates = {name, name.lower()}
    paths = [os.path.join(HOME, base, candidate)
             for base in (".config", ".cache", ".local/share", ".local/state", ".var/app")
             for candidate in candidates]
    return [path for path in paths if os.path.isdir(path)]


REMOVE_VERBS = ("remove", "uninstall", "del", "rm")


def removed_names():
    """Package names from removal commands: the tokens after the verb, not the manager."""
    removed = set()
    for item in state.action_log():
        cmd = item["cmd"]
        verb = next((index for index, token in enumerate(cmd) if token in REMOVE_VERBS), None)
        if verb is None:
            continue
        for token in cmd[verb + 1:]:
            if not token.startswith("-") and token not in REMOVE_VERBS:
                removed.add(token)
    return removed


def leftovers(installed):
    """Candidate orphan paths: unknown caches, Flatpak data, removed app data."""
    known = {str(item).lower() for item in installed}
    flatpak_apps = set()
    for line in lines("flatpak", "list", "--app", "--columns=application"):
        flatpak_apps.add(line.strip().lower())
    removed = {name.lower() for name in removed_names()} - known

    found = []
    for path in glob.glob(os.path.join(HOME, ".cache", "*")):
        if os.path.isdir(path):
            found.append((du(path), path, tr("maint.cache")))
    for path in glob.glob(os.path.join(HOME, ".var/app/*")):
        if os.path.basename(path).lower() not in flatpak_apps:
            found.append((du(path), path, tr("maint.leftovers")))
    for base in (".config", ".local/share"):
        for path in glob.glob(os.path.join(HOME, base, "*")):
            if os.path.basename(path).lower() in removed:
                found.append((du(path), path, tr("maint.orphans")))
    found = [(size, path, kind) for size, path, kind in found if size > 1024 * 1024]
    found.sort(reverse=True)
    return found[:80]


def caches():
    found = []
    for path in glob.glob(os.path.join(HOME, ".cache", "*")):
        if os.path.isdir(path):
            found.append((du(path), path))
    found.sort(reverse=True)
    return found


# ------------------------------------------------------------- autostart

def autostart_entries():
    user = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "autostart")
    entries = {}
    for folder in ("/etc/xdg/autostart", user):
        for path in glob.glob(os.path.join(folder, "*.desktop")):
            entries[os.path.basename(path)] = path
    result = []
    for name, path in sorted(entries.items()):
        try:
            with open(path, encoding="utf-8", errors="ignore") as handle:
                text = handle.read()
        except OSError:
            continue
        result.append((name, path, "Hidden=true" not in text))
    return result


def toggle_autostart(name, path, enabled):
    user = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "autostart")
    with open(path, encoding="utf-8", errors="ignore") as handle:
        text = handle.read()
    if enabled:
        text = text.replace("\nHidden=true", "")
    elif "Hidden=true" not in text:
        text = text.replace("[Desktop Entry]", "[Desktop Entry]\nHidden=true", 1)
    os.makedirs(user, exist_ok=True)
    target = os.path.join(user, name)
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(text)
    return target


# --------------------------------------------------------------- exports

def export_path(suffix):
    base = None
    try:
        from gi.repository import GLib

        base = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    except Exception:
        base = None
    folder = base or os.path.join(HOME, "Downloads")
    if not os.path.isdir(folder):
        folder = HOME
    stamp = day(time.time())
    return os.path.join(folder, f"rasid-{stamp}.{suffix}")


def export_rows(rows, kind):
    path = export_path(kind)
    counter = 1
    while os.path.exists(path):
        path = export_path(f"{counter}.{kind}")
        counter += 1
    if kind == "csv":
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow([tr("common.name"), tr("common.source"), tr("common.size"),
                             tr("common.date"), tr("common.path")])
            for row in rows:
                writer.writerow([row["name"], row["source"], human(row["size"]),
                                 day(row["date"]), row.get("path", "")])
    elif kind == "json":
        payload = [{key: row.get(key) for key in ("name", "source", "size", "date", "path", "info")}
                   for row in rows]
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=1)
    else:
        body = "\n".join(
            f"<tr><td>{html.escape(str(row['name']))}</td><td>{html.escape(str(row['source']))}</td>"
            f"<td>{human(row['size'])}</td><td>{day(row['date'])}</td>"
            f"<td><code>{html.escape(str(row.get('path', '')))}</code></td></tr>" for row in rows)
        page = (f"<!doctype html><meta charset='utf-8'><title>Rasid</title>"
                f"<style>body{{font-family:system-ui;margin:2rem}}table{{border-collapse:collapse}}"
                f"td,th{{border-bottom:1px solid #ddd;padding:.4rem .8rem;text-align:start}}</style>"
                f"<h1>{html.escape(tr('apps.title'))}</h1><table><tr><th>{tr('common.name')}</th>"
                f"<th>{tr('common.source')}</th><th>{tr('common.size')}</th><th>{tr('common.date')}</th>"
                f"<th>{tr('common.path')}</th></tr>{body}</table>")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(page)
    return path


def reinstall_list(rows):
    plat = platform()
    packages = [row["key"][1] for row in rows if row["key"][0] == "pkg"]
    flatpaks = [row["key"][1] for row in rows if row["key"][0] == "flatpak"]
    path = export_path("txt")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(f"# {plat.name}\n")
        if packages:
            handle.write(" ".join(plat.pkg.install(packages)[0]) + "\n")
        if flatpaks:
            handle.write("\n".join(f"flatpak install -y flathub {app}" for app in flatpaks) + "\n")
    return path


# ---------------------------------------------------------------- health

def disk_free(path="/"):
    try:
        usage = shutil.disk_usage(path)
        return usage.free, usage.total
    except OSError:
        return 0, 0


def health_report(rows_apps, rows_servers, updates_count):
    failed = sorted(platform().services.failed())
    free, total = disk_free()
    lines_out = [
        tr("app.title") + " " + VERSION,
        "",
        f"{tr('dash.apps')}: {len(rows_apps)}",
        f"{tr('dash.installed')}: {human(sum(row.get('size', 0) for row in rows_apps))}",
        f"{tr('dash.running')}: {sum(1 for row in rows_servers if row.get('running'))}",
        f"{tr('dash.updates')}: {updates_count}",
        f"{tr('dash.failed')}: {len(failed)}" + (f" ({', '.join(failed[:10])})" if failed else ""),
        f"{tr('dash.disk')}: {human(free)} / {human(total)}",
        "",
        f"{tr('settings.platform')}: {platform().name}",
    ]
    info = platform().summary()
    for key, value in info.items():
        lines_out.append(f"  {key}: {value}")
    return "\n".join(lines_out)


def open_path(path):
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio

    folder = path if os.path.isdir(path) else os.path.dirname(path)
    if folder and os.path.exists(folder):
        Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(folder).get_uri(), None)
        return ""
    return tr("details.no_path")


def search_urls(name):
    query = re.sub(r"(\.service| \(PID.*)$", "", name)
    quoted = urllib.parse.quote(query)
    return [
        ("Flathub", "https://flathub.org/apps/search?q=" + quoted),
        ("Snap Store", "https://snapcraft.io/search?q=" + quoted),
        ("Fedora", "https://packages.fedoraproject.org/search?query=" + quoted),
        ("GitHub", "https://github.com/search?q=" + quoted),
        ("Docker Hub", "https://hub.docker.com/search?q=" + quoted),
        ("DuckDuckGo", "https://duckduckgo.com/?q=" + quoted),
    ]
