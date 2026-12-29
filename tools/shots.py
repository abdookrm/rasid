#!/usr/bin/env python3
"""Headless screenshots for visual checks: several widths, languages and pages.

Usage:
    xvfb-run -a python3 tools/shots.py --out shots --widths 900 1200 1500 --langs ar en
Each run starts its own process (GTK cannot be re-initialised in one process),
so the tool re-invokes itself with --single for every combination.
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

PAGES = ("dashboard", "apps", "servers", "maintenance", "settings")


def single(args):
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk

    from rasid import i18n, state
    from rasid.ui.widgets import load_css
    from rasid.ui.window import MainWindow

    state.load()
    state.set("lang", args.lang)
    state.set("theme", args.theme)
    state.set("digits", "arabic" if args.arabic_digits else "latin")
    state.apply_runtime()
    load_css(1.0)
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if i18n.is_rtl()
                                     else Gtk.TextDirection.LTR)
    window = MainWindow()
    window.set_default_size(args.width, args.height)
    window.show_all()
    window.go(args.page)

    def pick_detail():
        if args.detail and args.page in ("apps", "servers"):
            page = window.apps if args.page == "apps" else window.servers
            if page.rows:
                page.table.select_row(page.rows[0])
                window.show_details(page.rows[0])
                return False
            return True
        return False

    GLib.timeout_add_seconds(2, pick_detail)

    def park_pointer():
        """A resting pointer pops a tooltip window that reads back as a black box."""
        try:
            display = Gdk.Display.get_default()
            display.get_default_seat().get_pointer().warp(Gdk.Screen.get_default(), 2, 2)
        except Exception:
            pass

    def snapshot():
        surface = window.get_window()
        if surface is None:
            Gtk.main_quit()
            return False
        pixbuf = Gdk.pixbuf_get_from_window(surface, 0, 0, surface.get_width(), surface.get_height())
        target = os.path.join(args.out, f"rasid-{args.page}-{args.lang}-{args.width}.png")
        if pixbuf:
            pixbuf.savev(target, "png", [], [])
            print(target)
        Gtk.main_quit()
        return False

    GLib.timeout_add_seconds(args.delay, lambda: (park_pointer(), False)[1])
    GLib.timeout_add_seconds(args.delay + 1, snapshot)
    Gtk.main()
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="shots")
    parser.add_argument("--widths", nargs="*", type=int, default=[900, 1200, 1500])
    parser.add_argument("--langs", nargs="*", default=["ar", "en"])
    parser.add_argument("--pages", nargs="*", default=["dashboard"])
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--delay", type=int, default=12)
    parser.add_argument("--theme", default="light", choices=["light", "dark", "system"])
    parser.add_argument("--arabic-digits", action="store_true")
    parser.add_argument("--detail", action="store_true")
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--lang", default="ar")
    parser.add_argument("--width", type=int, default=1500)
    parser.add_argument("--page", default="dashboard")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.single:
        return single(args)
    failures = 0
    for lang in args.langs:
        for width in args.widths:
            for page in args.pages:
                command = [sys.executable, os.path.abspath(__file__), "--single",
                           "--lang", lang, "--width", str(width), "--height", str(args.height),
                           "--page", page, "--out", args.out, "--delay", str(args.delay),
                           "--theme", args.theme]
                if args.arabic_digits:
                    command.append("--arabic-digits")
                if args.detail:
                    command.append("--detail")
                result = subprocess.run(command)
                failures += result.returncode != 0
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
