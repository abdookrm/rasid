"""Main window: sidebar, responsive layout, header bar and quick search."""

import os
import subprocess
import sys
import threading
import time
import traceback

from gi.repository import Gdk, Gio, GLib, Gtk

from .. import VERSION, errorlog, state, update
from ..i18n import direction, tr
from ..platform import platform
from ..runners import bidi
from . import dialogs
from .apps_page import AppsPage
from .dashboard import DashboardPage
from .details import DetailsPanel
from .maintenance import MaintenancePage
from .servers_page import ServersPage
from .settings import SettingsPage, restart_app
from .widgets import Toast, has_icon, icon_button, label, safe_image, text_button

WIDE, MID = 1200, 1000


class MainWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title=tr("app.title"))
        self.platform = platform()
        self.autoweb = bool(state.get("autoweb", True))
        self.mode = ""
        self.detail_page = False
        self._jobs = set()
        self.details_visible = False
        window_state = state.get("window") or {}
        self.set_default_size(int(window_state.get("width", 1240)), int(window_state.get("height", 800)))
        self.set_size_request(620, 480)
        self.set_icon_name("rasid")
        icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))), "rasid.svg")
        if os.path.exists(icon_path):
            try:
                self.set_icon_from_file(icon_path)
            except GLib.Error:
                pass

        self.overlay = Gtk.Overlay()
        self.add(self.overlay)
        self.toast = Toast(self.overlay)

        self.apps = AppsPage(self)
        self.servers = ServersPage(self)
        self.dashboard = DashboardPage(self)
        self.maintenance = MaintenancePage(self)
        self.settings = SettingsPage(self)
        self.details = DetailsPanel(self, on_close=lambda: self.show_detail_page(False))

        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.pages.connect("notify::visible-child-name",
                           lambda *_a: errorlog.set_page(self.pages.get_visible_child_name()))
        self.pages.add_titled(self.dashboard, "dashboard", tr("nav.dashboard"))
        self.pages.add_titled(self.apps, "apps", tr("nav.apps"))
        self.pages.add_titled(self.servers, "servers", tr("nav.servers"))
        self.pages.add_titled(self.maintenance, "maintenance", tr("nav.maintenance"))
        self.pages.add_titled(self.settings, "settings", tr("nav.settings"))

        self.sidebar = self._sidebar()
        self.sidebar.set_no_show_all(True)
        self.sidebar.hide()
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.pack1(self.pages, True, True)

        self.body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.body.pack_start(self.sidebar, False, False, 0)
        self.body.pack_start(self.paned, True, True, 0)

        self.root = Gtk.Stack()
        self.root.add_named(self.body, "main")
        self.overlay.add(self.root)

        self.switcher = Gtk.StackSwitcher(stack=self.pages)
        self.title_label = label(tr("app.title"), "title")
        self.page_button = self._page_button()
        self.back_button = icon_button("go-previous-symbolic", tr("action.back"),
                                       lambda: self.show_detail_page(False), text="‹")
        self.back_button.set_no_show_all(True)
        self.back_button.hide()
        self._headerbar()

        self.connect("size-allocate", self._on_allocate)
        self.connect("destroy", lambda *_a: self._save_state())
        self.connect("key-press-event", self._on_key)
        GLib.timeout_add_seconds(3, self._tick)
        GLib.timeout_add_seconds(int(state.get("refresh", 20)), self._auto_refresh)

        self.apply_theme(state.get("theme", "system"))
        self._responsive()
        self.dashboard.refresh()
        self.apps.refresh()
        self.servers.refresh()
        GLib.timeout_add_seconds(8, self._update_on_start)

    # ---------------------------------------------------------------- chrome
    def _headerbar(self):
        bar = Gtk.HeaderBar(show_close_button=True)
        self.bar = bar
        bar.set_custom_title(self.title_label)
        self.set_titlebar(bar)
        menu_button = Gtk.MenuButton()
        menu_button.set_relief(Gtk.ReliefStyle.NONE)
        if has_icon("open-menu-symbolic"):
            menu_button.add(Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.BUTTON))
        else:
            menu_button.set_label("☰")
        menu_button.set_tooltip_text(tr("help.shortcuts"))
        menu = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, border_width=10)
        for page, key in (("dashboard", "nav.dashboard"), ("apps", "nav.apps"), ("servers", "nav.servers"),
                          ("maintenance", "nav.maintenance"), ("settings", "nav.settings")):
            box.pack_start(icon_button("go-next-symbolic", tr(key),
                                       lambda _b=None, target=page: (menu.popdown(), self.go(target)),
                                       text=tr(key)), False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 4)
        for icon_name, text, callback in (
            ("system-search-symbolic", tr("action.quick_search"), self.quick_search),
            ("view-refresh-symbolic", tr("action.refresh"), self.refresh_all),
            ("dialog-information-symbolic", tr("help.title"), self.help),
            ("application-exit-symbolic", tr("action.close"), self.close),
        ):
            box.pack_start(icon_button(icon_name, text, lambda _b=None, f=callback: (menu.popdown(), f()),
                                       text=text), False, False, 0)
        menu.add(box)
        box.show_all()
        menu_button.set_popover(menu)
        bar.pack_start(menu_button)
        bar.pack_start(self.back_button)
        self.theme_button = icon_button("weather-clear-night-symbolic", tr("settings.theme_dark"),
                                        self.toggle_theme, text="◐")
        bar.pack_end(self.theme_button)
        search = icon_button("system-search-symbolic", tr("action.search"), self.focus_search,
                             text=tr("action.search"))
        bar.pack_end(search)
        bar.pack_end(icon_button("help-about-symbolic", tr("help.title"), self.help, text="?"))
        self.update_button = icon_button("software-update-available-symbolic", tr("update.check"),
                                         self.check_updates, text=tr("update.check"))
        bar.pack_end(self.update_button)
        bar.show_all()

    def _page_button(self):
        """Compact page selector for narrow windows where the switcher cannot fit."""
        button = Gtk.Button()
        button.set_relief(Gtk.ReliefStyle.NONE)
        content = Gtk.Box(spacing=6)
        self.page_label = Gtk.Label(ellipsize=3, max_width_chars=12)
        content.pack_start(self.page_label, False, False, 0)
        content.pack_start(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.BUTTON),
                           False, False, 0)
        button.add(content)
        popover = Gtk.Popover.new(button)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, border_width=8)
        for name, key in (("dashboard", "nav.dashboard"), ("apps", "nav.apps"), ("servers", "nav.servers"),
                          ("maintenance", "nav.maintenance"), ("settings", "nav.settings")):
            item = Gtk.ModelButton(text=tr(key))
            item.connect("clicked", lambda _b, target=name: (popover.popdown(), self.go(target)))
            box.pack_start(item, False, False, 0)
        box.show_all()
        popover.add(box)
        button.connect("clicked", lambda _b: popover.popup() if not popover.get_visible() else popover.popdown())
        self._sync_page_label()
        self.pages.connect("notify::visible-child-name", self._sync_page_label)
        return button

    def _sync_page_label(self, *_args):
        name = self.pages.get_visible_child_name() or "dashboard"
        self.page_label.set_text(tr("nav." + name))

    def _sidebar(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.get_style_context().add_class("sidebar")
        box.set_size_request(212, -1)
        brand = Gtk.Box(spacing=10)
        brand.set_border_width(14)
        brand.pack_start(safe_image("system-run-symbolic", Gtk.IconSize.DND), False, False, 0)
        brand.pack_start(label(tr("app.title"), "title"), False, False, 0)
        box.pack_start(brand, False, False, 0)
        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        for name, icon_name, key in (("dashboard", "view-grid-symbolic", "nav.dashboard"),
                                     ("apps", "application-x-executable-symbolic", "nav.apps"),
                                     ("servers", "network-server-symbolic", "nav.servers"),
                                     ("maintenance", "applications-system-symbolic", "nav.maintenance"),
                                     ("settings", "preferences-system-symbolic", "nav.settings")):
            row = Gtk.ListBoxRow()
            content = Gtk.Box(spacing=12)
            content.pack_start(safe_image(icon_name), False, False, 0)
            content.pack_start(label(tr(key)), False, False, 0)
            row.add(content)
            row.page = name
            self.listbox.add(row)
        self.listbox.connect("row-selected", self._on_sidebar)
        self.listbox.select_row(self.listbox.get_row_at_index(0))
        box.pack_start(self.listbox, False, False, 0)
        box.pack_end(label(f"v{bidi(VERSION)}", "dim"), False, False, 0)
        box.set_margin_bottom(6)
        return box

    def _on_sidebar(self, _listbox, row):
        if row is not None:
            self.pages.set_visible_child_name(row.page)

    # ------------------------------------------------------------- responsive
    def _header_need(self):
        """Width the header needs for the switcher and its buttons at the current font scale.

        Fixed breakpoints clip the switcher to nothing on a large interface scale,
        so the thresholds follow the widgets' own preferred widths instead.
        """
        try:
            need = self.switcher.get_preferred_width()[1]
            for child in self.bar.get_children():
                if child in (self.switcher, self.title_label, self.page_button):
                    continue
                if child.get_visible():
                    need += child.get_preferred_width()[1]
        except (AttributeError, TypeError):
            return 0
        return need + 24 if need > 24 else 0

    def _responsive(self):
        width = self.get_allocated_width()
        need = self._header_need()
        mid = max(MID, need) if need else MID
        wide = max(WIDE, mid + 220) if need else WIDE
        mode = "wide" if width >= wide else "mid" if width >= mid else "narrow"
        if mode == self.mode:
            return
        self.mode = mode
        self.sidebar.set_visible(mode == "wide")
        self.sidebar.set_no_show_all(mode != "wide")
        if mode == "wide":
            # the first show_all() ran while the sidebar was hidden, so show its subtree now
            self.sidebar.show_all()
        titles = {"wide": self.title_label, "mid": self.switcher, "narrow": self.page_button}
        for widget in titles.values():
            widget.hide()
        titles[mode].show_all()
        self.bar.set_custom_title(titles[mode])
        self.back_button.set_visible(self.detail_page and mode == "narrow")
        if mode == "wide":
            self.detail_page = False
            self.root.set_visible_child_name("main")
            self._place_details("paned" if self.details_visible else "none")
        elif self.detail_page:
            self._place_details("stack")
        else:
            self._place_details("none")
        self.back_button.set_visible(self.detail_page and mode == "narrow")
        self.queue_resize()

    def _place_details(self, where):
        parent = self.details.get_parent()
        if parent is not None:
            parent.remove(self.details)
        if where == "paned":
            self.paned.pack2(self.details, False, False)
            self._paned_position()
            self.details.show_all()
        elif where == "stack":
            self.root.add_named(self.details, "detail")
            self.details.show_all()

    def _on_allocate(self, *_args):
        self._responsive()
        if self.details.get_parent() is self.paned:
            self._paned_position()

    def _paned_position(self):
        """A position wider than the paned draws a negative separator, so clamp it.

        A position the user dragged stays where it is; only invalid ones move.
        """
        width = self.get_allocated_width() or self.get_default_size()[0]
        limit = max(320, width - 260)
        current = self.paned.get_position()
        if current <= 0 or current > limit:
            self.paned.set_position(min(max(360, width - 330), limit))

    def show_details(self, row):
        self.details.show(row)
        self.details.notebook.set_current_page(0)
        self.details_visible = row is not None
        if row is None:
            if self.mode != "narrow":
                self._place_details("none")
            return
        if self.mode == "narrow":
            self.detail_page = True
            self._place_details("stack")
            self.root.set_visible_child_name("detail")
        else:
            self._place_details("paned")
        self.back_button.set_visible(self.detail_page and self.mode == "narrow")

    def show_detail_page(self, value):
        self.detail_page = bool(value)
        if value:
            self._place_details("stack")
            self.root.set_visible_child_name("detail")
        else:
            self.root.set_visible_child_name("main")
            if self.mode == "narrow":
                self.details.show(None)
                self.details_visible = False
                self._place_details("none")
            elif self.details_visible:
                self._place_details("paned")
            else:
                self._place_details("none")
        self.back_button.set_visible(self.detail_page and self.mode == "narrow")

    # ---------------------------------------------------------------- helpers
    def go(self, page):
        self.pages.set_visible_child_name(page)
        for index in range(5):
            row = self.listbox.get_row_at_index(index)
            if row and row.page == page:
                self.listbox.select_row(row)

    def bg(self, work, done=None, quiet=False, key=None):
        """Run work off the main loop and finish on it.

        A keyed job is single-flight: pressing refresh while a scan of the same
        page is running is ignored instead of stacking threads and results.
        """
        if key:
            if key in self._jobs:
                return False
            self._jobs.add(key)

        def finish(result, failed=False):
            if key:
                self._jobs.discard(key)
            if failed or not done:
                return False
            try:
                done(result)
            except Exception as error:  # a broken callback must not stop the loop
                print(f"rasid: {error}", file=sys.stderr)
            return False

        started = time.monotonic()

        def job():
            try:
                result = work()
            except Exception as error:  # surfaced as a toast, never as a traceback
                errorlog.record("error", f"background job {key or work.__name__} failed: {error}",
                                traceback.format_exc())
                if not quiet:
                    message = tr("toast.scan_failed", error=str(error))
                    GLib.idle_add(lambda text=message: self.toast.show(text) and False)
                GLib.idle_add(lambda: finish(None, True))
                return
            spent = time.monotonic() - started
            if spent > 3:
                errorlog.record("info", f"background job {key or work.__name__} took {spent:.1f}s")
            GLib.idle_add(lambda: finish(result))
        threading.Thread(target=job, daemon=True).start()
        return True

    def _tick(self):
        self.details.tick()
        return True

    def _auto_refresh(self):
        """Refresh what the visible page shows, and never while hidden."""
        if self.is_active() and not self._jobs:
            page = self.pages.get_visible_child_name()
            if page in ("servers", "dashboard") and self.platform.services.key != "none":
                self.servers.refresh()
            if page in ("apps", "dashboard"):
                self.apps.refresh(quiet=True)
        GLib.timeout_add_seconds(int(state.get("refresh", 20)), self._auto_refresh)
        return False

    def refresh_all(self):
        self.apps.refresh(force=True)
        self.servers.refresh()
        self.toast.show(tr("toast.refreshed"))

    def focus_search(self):
        page = self.pages.get_visible_child_name()
        for name, target in (("apps", self.apps), ("servers", self.servers)):
            if page == name and hasattr(target, "search"):
                target.search.grab_focus()
                return
        self.quick_search()

    def apply_theme(self, value):
        settings = Gtk.Settings.get_default()
        if value == "dark":
            settings.set_property("gtk-application-prefer-dark-theme", True)
        elif value == "light":
            settings.set_property("gtk-application-prefer-dark-theme", False)
        else:
            def done(out):
                settings.set_property("gtk-application-prefer-dark-theme", "prefer-dark" in out)
                self._theme_tooltip()
            self.bg(self._gnome_scheme, done, quiet=True)
        self._theme_tooltip()

    def _theme_tooltip(self):
        dark = Gtk.Settings.get_default().get_property("gtk-application-prefer-dark-theme")
        self.theme_button.set_tooltip_text(tr("settings.theme_light") if dark else tr("settings.theme_dark"))

    @staticmethod
    def _gnome_scheme():
        """Read the desktop colour scheme off the main loop: gsettings can stall."""
        try:
            return subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                                  capture_output=True, text=True, timeout=4).stdout
        except (OSError, subprocess.SubprocessError):
            return ""

    def toggle_theme(self):
        dark = Gtk.Settings.get_default().get_property("gtk-application-prefer-dark-theme")
        value = "light" if dark else "dark"
        state.set("theme", value)
        self.settings.theme.set_active_id("settings.theme_" + value)
        self.apply_theme(value)

    def apply_zoom(self, value):
        Gtk.Settings.get_default().set_property("gtk-xft-dpi", int(96 * 1024 * value))

    def ask_restart(self):
        if dialogs.message(self, tr("settings.restart_hint"), ask=True, ok=tr("action.ok")):
            restart_app()

    def _update_on_start(self):
        self.check_updates(silent=True)
        return False

    def check_updates(self, silent=False):
        """Ask GitHub for the latest release; never blocks and never raises."""
        if "update" in self._jobs:
            return
        self.update_button.set_sensitive(False)

        def work():
            return update.check(VERSION)

        def done(result):
            self.update_button.set_sensitive(True)
            status = result.get("status")
            if status == "error":
                errorlog.record("warning", f"update check failed: {result.get('error')}")
                self.settings.set_update_state(tr("update.failed"))
                if not silent:
                    self.toast.show(tr("update.failed"))
                return
            latest = result.get("latest") or {}
            if status == "current":
                self.settings.set_update_state(tr("update.current", version=VERSION))
                if not silent:
                    self.toast.show(tr("update.current", version=VERSION))
                return
            self.settings.set_update_state(tr("update.available", version=latest.get("version", ""),
                                              current=VERSION))
            self._offer_update(latest)

        self.bg(work, done, quiet=True, key="update")

    def _offer_update(self, latest):
        dialog = Gtk.Dialog(title=tr("update.title"), transient_for=self, modal=True)
        dialog.set_default_size(620, 460)
        dialog.add_button(tr("action.close"), Gtk.ResponseType.CLOSE)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, border_width=14)
        content.set_vexpand(True)
        content.pack_start(label(tr("update.available", version=latest.get("version", ""),
                                    current=VERSION), "title", wrap=True, max_width_chars=60), False, False, 0)
        notes = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, monospace=False)
        notes.set_left_margin(8)
        notes.set_top_margin(6)
        notes.get_buffer().set_text(update.plain_notes(latest.get("notes")) or tr("update.no_notes"))
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(notes)
        content.pack_start(scroll, True, True, 0)
        buttons = Gtk.Box(spacing=8)
        buttons.pack_start(text_button("web-browser-symbolic", tr("update.page"),
                                       lambda: self._open_uri(latest.get("url"))), False, False, 0)
        asset = update.asset_for(latest.get("assets") or [], self.platform.family)
        if asset:
            buttons.pack_start(text_button("document-save-symbolic",
                                           tr("update.download", name=asset["name"]),
                                           lambda: self._open_uri(asset["url"])), False, False, 0)
        content.pack_start(buttons, False, False, 0)
        dialog.get_content_area().add(content)
        dialog.show_all()
        dialog.run()
        dialog.destroy()

    @staticmethod
    def _open_uri(url):
        if url:
            try:
                Gio.AppInfo.launch_default_for_uri(url, None)
            except GLib.Error as error:
                errorlog.record("warning", f"cannot open {url}: {error.message}")

    def help(self):
        text = "\n\n".join([tr("help.intro"), tr("help.shortcuts"), tr("help.privacy")])
        dialogs.message(self, text)

    def _on_key(self, _widget, event):
        control = event.state & Gdk.ModifierType.CONTROL_MASK
        if control and event.keyval in (Gdk.KEY_q, Gdk.KEY_Q):
            self.close()
            return True
        if control and event.keyval in (Gdk.KEY_r, Gdk.KEY_R):
            self.refresh_all()
            return True
        if control and event.keyval in (Gdk.KEY_f, Gdk.KEY_F):
            self.focus_search()
            return True
        if control and event.keyval in (Gdk.KEY_k, Gdk.KEY_K):
            self.quick_search()
            return True
        if event.keyval == Gdk.KEY_F1:
            self.help()
            return True
        return False

    # ----------------------------------------------------------- quick search
    def quick_search(self):
        dialog = Gtk.Dialog(title=tr("action.quick_search"), transient_for=self, modal=True)
        dialog.set_default_size(560, 420)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
        entry = Gtk.SearchEntry(placeholder_text=tr("action.search_placeholder"))
        listbox = Gtk.ListBox()
        listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        scroll = Gtk.ScrolledWindow()
        scroll.add(listbox)
        content.pack_start(entry, False, False, 0)
        content.pack_start(scroll, True, True, 0)
        dialog.get_content_area().add(content)
        rows = []
        for row in self.apps.rows:
            rows.append((row, self.apps, "apps"))
        for row in self.servers.rows:
            rows.append((row, self.servers, "servers"))

        def fill(query):
            for child in listbox.get_children():
                listbox.remove(child)
            query = query.strip().lower()
            count = 0
            for row, _page, _name in rows:
                if query and query not in row["name"].lower():
                    continue
                item = Gtk.ListBoxRow()
                line = Gtk.Box(spacing=8)
                line.pack_start(label(row["name"]), True, True, 0)
                line.pack_end(label(row.get("source", ""), "dim"), False, False, 0)
                item.add(line)
                item.row = row
                listbox.add(item)
                count += 1
                if count >= 60:
                    break
            listbox.show_all()

        entry.connect("search-changed", lambda widget: fill(widget.get_text()))

        def chosen():
            selected = listbox.get_selected_row()
            if selected is None:
                return
            row = selected.row
            page, name = (self.apps, "apps") if row.get("kind") == "app" else (self.servers, "servers")
            dialog.destroy()
            self.go(name)
            page.table.select_row(row)
            self.show_details(row)

        listbox.connect("row-activated", lambda *_a: chosen())
        entry.connect("activate", lambda *_a: chosen())
        dialog.add_button(tr("action.cancel"), Gtk.ResponseType.CANCEL)
        fill("")
        dialog.show_all()
        entry.grab_focus()
        dialog.run()
        dialog.destroy()

    def _save_state(self):
        width, height = self.get_size()
        state.set("window", {"width": width, "height": height,
                             "maximized": bool(self.is_maximized())})


def run():
    """Create the window and enter the GTK loop."""
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if direction() == "rtl"
                                     else Gtk.TextDirection.LTR)
    GLib.set_prgname("rasid")
    Gtk.Window.set_default_icon_name("rasid")
    window = MainWindow()
    window.set_wmclass("rasid", "Rasid")
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    window.details.notebook.set_current_page(0)
    Gtk.main()
