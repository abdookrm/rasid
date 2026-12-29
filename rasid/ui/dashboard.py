"""Dashboard: totals, space by source, largest apps, failed units and health."""

import time

from gi.repository import GLib, Gtk

from .. import actions
from ..i18n import num, tr
from ..runners import human
from . import dialogs
from .widgets import bars, donut, icon_button, label, safe_image, tiles


class DashboardPage(Gtk.Box):
    title = "nav.dashboard"

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window = window
        self.updates_count = 0
        self.dirty = True
        self._rebuild_id = 0
        self._failed = []
        self._failed_at = 0.0
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.box.set_border_width(16)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.box)
        head = Gtk.Box(spacing=10)
        head.get_style_context().add_class("toolbar")
        head.pack_start(label(tr("nav.dashboard"), "headline", ellipsize=3, max_width_chars=16), False, False, 0)
        head.pack_end(icon_button("view-refresh-symbolic", tr("action.refresh"), self.refresh_all,
                                  text=tr("action.refresh")), False, False, 0)
        head.pack_end(icon_button("dialog-information-symbolic", tr("dash.health_report"),
                                  self.health, text=tr("dash.health_report")), False, False, 0)
        head.pack_end(icon_button("software-update-available-symbolic", tr("maint.check"),
                                  self.check_updates, text=tr("maint.check")), False, False, 0)
        self.pack_start(head, False, False, 0)
        self.pack_start(scroll, True, True, 0)
        self.connect("map", lambda *_: self.mark_dirty() if self.dirty else None)

    def refresh_all(self):
        self.window.apps.refresh(force=True)
        self.window.servers.refresh()

    def _failed_units(self):
        """`systemctl` runs on the main loop, so its answer is reused briefly."""
        if self.window.platform.services.key == "none":
            return []
        now = time.time()
        if now - self._failed_at > 30:
            self._failed = sorted(self.window.platform.services.failed())
            self._failed_at = now
        return self._failed

    def mark_dirty(self):
        """Ask for a rebuild; the work happens only when the page is visible."""
        self.dirty = True
        if self.get_mapped() and not self._rebuild_id:
            self._rebuild_id = GLib.idle_add(self._rebuild_when_visible)

    def _rebuild_when_visible(self):
        self._rebuild_id = 0
        if self.dirty and self.get_mapped():
            self.refresh()
        return False

    def refresh(self):
        self.dirty = False
        for child in self.box.get_children():
            self.box.remove(child)
        apps = self.window.apps.rows
        servers = self.window.servers.rows
        running = sum(1 for row in servers if row.get("running"))
        public = sum(str(row.get("ports", "")).count("🌐") for row in servers
                     if not str(row.get("ports", "")).startswith(tr("servers.previous")))
        total_size = sum(row.get("size", 0) for row in apps)
        self.box.pack_start(tiles([
            (tr("dash.apps"), num(len(apps))),
            (tr("dash.installed"), human(total_size)),
            (tr("dash.running"), num(running)),
            (tr("dash.public_ports"), num(public)),
            (tr("dash.updates"), num(self.updates_count)),
        ], 5), False, False, 0)

        sources = {}
        for row in apps:
            sources[row.get("source", "")] = sources.get(row.get("source", ""), 0) + row.get("size", 0)
        chart_data = sorted(((name, size) for name, size in sources.items() if size > 0),
                            key=lambda item: -item[1])[:6]
        largest = sorted(apps, key=lambda row: -row.get("size", 0))[:8]

        row = Gtk.Box(spacing=14, homogeneous=True)
        charts = [
            (tr("dash.space"), donut(chart_data) if chart_data else label(tr("common.nothing"), "dim")),
            (tr("dash.largest"), bars([(item["name"], item.get("size", 0), human(item.get("size", 0)))
                                       for item in largest]) if largest else label(tr("common.nothing"), "dim")),
        ]
        for title, child in charts:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            card.get_style_context().add_class("card")
            card.pack_start(label(title, "title"), False, False, 0)
            card.pack_start(child, False, False, 0)
            card.set_valign(Gtk.Align.START)
            row.pack_start(card, True, True, 0)
        self.box.pack_start(row, False, False, 0)

        failed = self._failed_units()
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.get_style_context().add_class("card")
        card.pack_start(label(tr("dash.failed"), "title"), False, False, 0)
        if failed:
            for name in failed[:8]:
                line = Gtk.Box(spacing=8)
                line.pack_start(safe_image("dialog-warning-symbolic"), False, False, 0)
                line.pack_start(label(name, "mono"), False, False, 0)
                card.pack_start(line, False, False, 0)
        else:
            card.pack_start(label(tr("dash.no_failed"), "dim"), False, False, 0)
        self.box.pack_start(card, False, False, 0)
        self.box.show_all()

    def check_updates(self):
        def work():
            return actions.pending_updates()
        def done(items):
            self.updates_count = len(items or [])
            self.refresh()
            if not items:
                self.window.toast(tr("maint.up_to_date"))
            else:
                self.window.maintenance.updates_tab.set_items(items)
                self.window.go("maintenance")
                self.window.maintenance.notebook.set_current_page(0)
        self.window.bg(work, done)

    def health(self):
        def work():
            return actions.health_report(self.window.apps.rows, self.window.servers.rows, self.updates_count)
        self.window.bg(work, lambda text: dialogs.message(self.window, text or tr("dash.health_ok")))
