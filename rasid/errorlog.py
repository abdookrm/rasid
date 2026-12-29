"""Crash and warning log the user can read, copy and send with one click.

Everything here must stay harmless: a failing logger never raises into the
caller, because it runs inside exception hooks and GTK callbacks.
"""

import datetime
import os
import platform as system_platform
import sys
import threading
import traceback

from . import VERSION, state

LOCK = threading.RLock()
MAX_BYTES = 512 * 1024
BACKUPS = 3
LEVELS = ("error", "warning", "info")

_context = {"page": "startup"}


def directory():
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "rasid", "logs")


def path():
    return os.path.join(directory(), "rasid.log")


def _rotate(target):
    try:
        if os.path.getsize(target) < MAX_BYTES:
            return
    except OSError:
        return
    for index in range(BACKUPS, 0, -1):
        older = f"{target}.{index}"
        if os.path.exists(older):
            if index == BACKUPS:
                os.unlink(older)
            else:
                os.replace(older, f"{target}.{index + 1}")
    os.replace(target, target + ".1")


def record(level, message, detail=""):
    """Append one entry; a disk error is ignored on purpose."""
    if level not in LEVELS:
        level = "info"
    stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    line = f"{stamp} [{level}] [{_context.get('page', '-')}] {message}".rstrip()
    if detail:
        line += "\n" + detail.rstrip()
    with LOCK:
        try:
            os.makedirs(directory(), exist_ok=True)
            target = path()
            _rotate(target)
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            pass
    return line


def set_page(name):
    _context["page"] = str(name or "-")


def page():
    return _context.get("page", "-")


def _hook(kind, exc_type, value, tb):
    name = exc_type.__name__ if exc_type else "Exception"
    record(kind, f"{name}: {value}", "".join(traceback.format_exception(exc_type, value, tb)))


def _excepthook(exc_type, value, tb):
    _hook("error", exc_type, value, tb)
    sys.__excepthook__(exc_type, value, tb)


def _thread_hook(args):
    if args.exc_type is SystemExit:
        return
    _hook("error", args.exc_type, args.exc_value, args.exc_traceback)


def _unraisable_hook(args):
    _hook("error", args.exc_type, args.exc_value, args.exc_traceback)


def _glib_handler(domain, level, message, _data):
    try:
        flags = type(level)
        severe = bool(level & (flags.LEVEL_CRITICAL | flags.LEVEL_ERROR))
        record("error" if severe else "warning", f"{domain or 'GLib'}: {message}")
    except Exception:
        pass


def install():
    """Route Python and GTK failures into the log file."""
    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
    if hasattr(sys, "unraisablehook"):
        sys.unraisablehook = _unraisable_hook
    try:
        from gi.repository import GLib

        flags = GLib.LogLevelFlags
        wanted = flags.LEVEL_WARNING | flags.LEVEL_CRITICAL | flags.LEVEL_ERROR
        for domain in ("Gtk", "GLib", "Gdk", "GdkPixbuf", "Pango", "Atk", "Gio"):
            GLib.log_set_handler(domain, wanted, _glib_handler, None)
    except Exception:
        pass
    record("info", f"Rasid {VERSION} started on {system_platform.platform()}")


def lines(limit=400):
    """Tail of the log, oldest first."""
    try:
        with open(path(), encoding="utf-8", errors="replace") as handle:
            return handle.read().splitlines()[-limit:]
    except OSError:
        return []


def text(limit=400):
    return "\n".join(lines(limit))


def clear():
    with LOCK:
        for name in [path()] + [f"{path()}.{index}" for index in range(1, BACKUPS + 1)]:
            try:
                os.unlink(name)
            except OSError:
                pass
    record("info", "log cleared by the user")


def environment():
    """System facts worth having next to a traceback."""
    facts = [
        ("rasid", VERSION),
        ("python", system_platform.python_version()),
        ("system", f"{system_platform.system()} {system_platform.release()}"),
        ("machine", system_platform.machine()),
        ("session", os.environ.get("XDG_SESSION_TYPE", "-")),
        ("desktop", os.environ.get("XDG_CURRENT_DESKTOP", "-")),
        ("language", os.environ.get("LANG", "-")),
        ("theme", state.get("theme", "-")),
        ("zoom", state.get("zoom", "-")),
        ("digits", state.get("digits", "-")),
        ("refresh", state.get("refresh", "-")),
        ("autoweb", state.get("autoweb", "-")),
    ]
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk

        facts.append(("gtk", f"PyGObject {gi.__version__} / GTK {Gtk.get_major_version()}."
                             f"{Gtk.get_minor_version()}.{Gtk.get_micro_version()}"))
    except Exception:
        pass
    try:
        from .platform import platform

        found = platform()
        facts.append(("distribution", f"{found.name} ({found.family})"))
        facts.append(("package_manager", found.pkg.key))
        facts.append(("service_manager", found.services.label))
        facts.append(("privilege", found.privilege or "none"))
        facts.append(("elevation", "ready" if found.elevation_works() else "needs a password"))
    except Exception as error:
        facts.append(("platform", f"unavailable: {error}"))
    return facts


def report(limit=400):
    """Everything a maintainer needs, as plain text ready to paste."""
    head = [f"Rasid {VERSION} report", "=" * 40]
    head += [f"{key}: {value}" for key, value in environment()]
    head += ["", "recent log", "-" * 40]
    body = text(limit)
    return "\n".join(head + [body or "(empty)"])


def save(target=None):
    target = target or os.path.join(os.path.expanduser("~"), f"rasid-report-{VERSION}.txt")
    try:
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(report())
        return target
    except OSError as error:
        return f"error: {error}"
