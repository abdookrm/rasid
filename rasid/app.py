"""Entry point: command line options, then the GTK window."""

import argparse
import json
import sys

from . import VERSION, errorlog, i18n, state


def build_parser():
    parser = argparse.ArgumentParser(
        prog="rasid",
        description="Apps, servers and ports for every Linux distribution.",
        add_help=True,
    )
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    parser.add_argument("--lang", choices=i18n.CODES, help="override the interface language")
    parser.add_argument("--json", action="store_true",
                        help="print the application and service inventory as JSON")
    parser.add_argument("--apps", action="store_true", help="with --json, only applications")
    parser.add_argument("--servers", action="store_true", help="with --json, only services")
    return parser


def inventory(apps=True, servers=True):
    from . import scan_apps, scan_servers

    payload = {}
    if apps:
        payload["apps"] = [{key: row.get(key) for key in ("name", "source", "size", "date", "path", "info")}
                           for row in scan_apps.scan()]
    if servers:
        payload["servers"] = [{key: row.get(key) for key in ("name", "source", "running", "state",
                                                             "boot", "ports")}
                              for row in scan_servers.scan()]
    return payload


def main(argv=None):
    args = build_parser().parse_args(argv)
    errorlog.install()
    if args.version:
        print(f"Rasid {VERSION}")
        return 0
    state.load()
    if args.lang:
        state.set("lang", args.lang)
    state.apply_runtime()
    if args.json:
        only_apps = args.apps and not args.servers
        only_servers = args.servers and not args.apps
        payload = inventory(apps=not only_servers, servers=not only_apps)
        payload["version"] = VERSION
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0

    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        gi.require_version("Gio", "2.0")
        from gi.repository import Gtk
    except (ImportError, ValueError) as error:
        print("Rasid needs GTK 3 with PyGObject: python3-gi (Debian/Ubuntu) or python3-gobject (Fedora).",
              file=sys.stderr)
        print(error, file=sys.stderr)
        return 1

    from .ui.widgets import load_css
    from .ui.window import run

    load_css(float(state.get("zoom", 1.0)))
    Gtk.Settings.get_default().set_property("gtk-xft-dpi", int(96 * 1024 * float(state.get("zoom", 1.0))))
    run()
    return 0
