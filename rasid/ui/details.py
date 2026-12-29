"""Right-hand details panel with overview, files, logs and ports tabs."""

import re

from gi.repository import Gdk, Gio, GLib, Gtk

from .. import actions, online, scan_servers
from ..i18n import num, tr
from ..runners import age_days, bidi, human
from . import dialogs
from .widgets import COLORS, icon_button, icon_pixbuf, label


class DetailsPanel(Gtk.Box):
    def __init__(self, window, on_close=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window = window
        self.row = None
        self.history = []
        self.chart = None
        self.live_label = None
        self._lookup_id = 0
        self._lookup_row = None
        self._lookup_busy = False
        self._tick_busy = False
        self.logs_page = 2
        self.on_close = on_close
        self.set_size_request(320, -1)

        header = Gtk.Box(spacing=10)
        header.get_style_context().add_class("toolbar")
        self.image = Gtk.Image()
        self.title = label("", "title", ellipsize=2, wrap=True, max_width_chars=24)
        self.subtitle = label("", "dim", ellipsize=3)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text.pack_start(self.title, False, False, 0)
        text.pack_start(self.subtitle, False, False, 0)
        header.pack_start(self.image, False, False, 0)
        header.pack_start(text, True, True, 0)
        header.pack_end(icon_button("window-close-symbolic", tr("action.close_panel"),
                                    lambda: self.on_close() if self.on_close else None,
                                    text="✕"), False, False, 0)
        self.pack_start(header, False, False, 0)

        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.notebook.connect("switch-page", self._on_tab)
        self.pack_start(self.notebook, True, True, 0)

        self.overview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.overview.set_border_width(12)
        self.overview_scroll = self._scroll(self.overview)
        self.notebook.append_page(self.overview_scroll, Gtk.Label(label=tr("details.overview")))

        self.files_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.files_box.set_border_width(12)
        self.path_label = label("", "mono", wrap=True, selectable=True, max_width_chars=30)
        self.files_box.pack_start(self.path_label, False, False, 0)
        buttons = Gtk.Box(spacing=6)
        buttons.pack_start(icon_button("folder-open-symbolic", tr("action.open_folder"),
                                       self._open_folder, text=tr("action.open_folder")), False, False, 0)
        buttons.pack_start(icon_button("edit-copy-symbolic", tr("action.copy"), self._copy_path,
                                       text=tr("action.copy")), False, False, 0)
        self.files_box.pack_start(buttons, False, False, 0)
        self.notebook.append_page(self._scroll(self.files_box), Gtk.Label(label=tr("details.files")))

        self.logs_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.logs_box.set_border_width(10)
        self.notebook.append_page(self.logs_box, Gtk.Label(label=tr("details.logs")))

        self.ports_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.ports_box.set_border_width(12)
        self.notebook.append_page(self._scroll(self.ports_box), Gtk.Label(label=tr("details.ports")))

        self.show(None)

    # ------------------------------------------------------------------ ui
    @staticmethod
    def _scroll(child):
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(child)
        return scroll

    def _clear(self, box):
        for child in box.get_children():
            box.remove(child)

    def show(self, row):
        self.row = row
        self.history = []
        self.chart = None
        self.live_label = None
        for box in (self.overview, self.files_box, self.ports_box):
            self._clear(box)
        self._clear(self.logs_box)
        self._build_logs()
        if row is None:
            self.image.set_from_pixbuf(icon_pixbuf("system-search-symbolic", 56))
            self.title.set_text(tr("details.pick"))
            self.subtitle.set_text("")
            self.path_label.set_text("")
            self.notebook.set_current_page(0)
            self.set_sensitive(False)
            return
        self.set_sensitive(True)
        self.image.set_from_pixbuf(icon_pixbuf(row.get("icon"), 56))
        self.title.set_text(row.get("name", ""))
        self.subtitle.set_text(row.get("source", ""))
        self.path_label.set_text(row.get("path") or tr("details.no_path"))
        self._build_overview(row)
        self._build_ports(row)
        if self.notebook.get_current_page() == self.logs_page:
            self.refresh_logs()
        else:
            self.logs_view.get_buffer().set_text("")
            self.logs_hint.set_text(tr("details.logs_only"))

    def _build_overview(self, row):
        if row.get("kind") == "app":
            sizes = [other.get("size", 0) for other in self.window.apps.rows]
            total = sum(sizes) or 1
            rank = 1 + sum(size > row.get("size", 0) for size in sizes)
            days = age_days(row.get("date"))
            data = [
                (tr("common.size"), human(row.get("size", 0))),
                (tr("details.size_rank"), bidi(f"{num(rank)} / {num(len(sizes))}")),
                (tr("details.share"), bidi(f"{num(round(row.get('size', 0) * 100 / total, 1))}%")),
                (tr("details.age"), tr("common.na") if days is None else bidi(f"{num(days)} {tr('common.days')}")),
            ]
            grid = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
            for index, (title, value) in enumerate(data):
                tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                tile.get_style_context().add_class("tile")
                tile.set_hexpand(True)
                tile.pack_start(label(title, "dim", ellipsize=3, max_width_chars=10), False, False, 0)
                tile.pack_start(label(value, "value", ellipsize=3, max_width_chars=10), False, False, 0)
                grid.attach(tile, index % 2, index // 2, 1, 1)
            self.overview.pack_start(grid, False, False, 0)
            info = row.get("info")
            if info:
                self.overview.pack_start(label(info, "dim", wrap=True, max_width_chars=30), False, False, 0)
            self._build_lookup(row)
            return

        data = [
            (tr("common.state"), tr("servers.running") if row.get("running") else tr("servers.stopped")),
            (tr("common.source"), row.get("source", "")),
            (tr("common.ports"), row.get("ports") or "—"),
            (tr("common.boot"), row.get("boot") or "—"),
        ]
        grid = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
        for index, (title, value) in enumerate(data):
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            tile.get_style_context().add_class("tile")
            tile.set_hexpand(True)
            tile.pack_start(label(title, "dim", ellipsize=3), False, False, 0)
            tile.pack_start(label(str(value), "value", ellipsize=3), False, False, 0)
            grid.attach(tile, index % 2, index // 2, 1, 1)
        self.overview.pack_start(grid, False, False, 0)

        self.live_label = label("…", "dim")
        self.chart = Gtk.DrawingArea()
        self.chart.set_size_request(-1, 64)
        self.chart.connect("draw", self._draw_chart)
        self.overview.pack_start(self.live_label, False, False, 0)
        self.overview.pack_start(self.chart, False, False, 0)
        self._build_lookup(row)

    def _build_lookup(self, row):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        button = icon_button("system-search-symbolic", tr("details.lookup"),
                             lambda: self.lookup(row), text=tr("details.lookup"))
        box.pack_start(button, False, False, 0)
        self.lookup_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.pack_start(self.lookup_box, False, False, 0)
        self.overview.pack_start(box, False, False, 0)
        if self.window.autoweb and not row.get("desktop", {}).get("Comment"):
            self._schedule_lookup(row)

    def _on_tab(self, _notebook, page, _index):
        """Load the journal only when the logs tab is actually opened."""
        if page is not None and self.notebook.page_num(page) == self.logs_page:
            self.refresh_logs()

    def _schedule_lookup(self, row):
        """One lookup at a time, 300 ms after the selection settles."""
        self._lookup_row = row
        if self._lookup_id:
            GLib.source_remove(self._lookup_id)
        self._lookup_id = GLib.timeout_add(300, self._lookup_due)

    def _lookup_due(self):
        self._lookup_id = 0
        row = self._lookup_row
        if row is None or row is not self.row or not self.get_mapped():
            return False
        if self._lookup_busy:
            self._lookup_id = GLib.timeout_add(300, self._lookup_due)
            return False
        self.lookup(row)
        return False

    def lookup(self, row):
        def done(found):
            if self.row is not row or not getattr(self, "lookup_box", None):
                return
            self._clear(self.lookup_box)
            if not found:
                self.lookup_box.pack_start(label(tr("details.no_info"), "dim", wrap=True,
                                                 max_width_chars=30), False, False, 0)
            for source, text, url in found:
                body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                body.pack_start(label(text, wrap=True, max_width_chars=30, selectable=True), False, False, 0)
                body.pack_start(Gtk.LinkButton(uri=url, label=tr("details.open_source")), False, False, 0)
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                card.get_style_context().add_class("tile")
                card.pack_start(label(source, "value"), False, False, 0)
                card.pack_start(body, False, False, 0)
                self.lookup_box.pack_start(card, False, False, 0)
            links = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=2)
            for title, url in actions.search_urls(row.get("name", "")):
                links.add(Gtk.LinkButton(uri=url, label=title))
            self.lookup_box.pack_start(label(tr("details.search_more"), "dim"), False, False, 0)
            self.lookup_box.pack_start(links, False, False, 0)
            self.lookup_box.show_all()

        def work():
            found = online.lookup(row)
            if not self.window.autoweb and not found:
                return []
            return found

        self._lookup_busy = True

        def finish(found):
            self._lookup_busy = False
            done(found)

        self.window.bg(work, finish, quiet=True)

    def _build_ports(self, row):
        ports = re.findall(r"(\d+)/(tcp|udp)", row.get("ports") or "")
        if not ports:
            self.ports_box.pack_start(label(tr("details.no_port"), "dim", wrap=True, max_width_chars=30),
                                      False, False, 0)
            return
        for port, proto in ports:
            line = Gtk.Box(spacing=8)
            line.pack_start(label(bidi(f"{port}/{proto}"), "value"), False, False, 0)
            line.pack_start(label(tr("servers.reachable") if "🌐" in (row.get("ports") or "")
                                  else tr("servers.local_only"), "dim"), True, True, 0)
            if proto == "tcp":
                line.pack_end(icon_button("web-browser-symbolic", tr("servers.reachable"),
                                          lambda _b=None, p=port: Gio.AppInfo.launch_default_for_uri(
                                              f"http://localhost:{p}", None), text="↗"), False, False, 0)
            self.ports_box.pack_start(line, False, False, 0)

    # ------------------------------------------------------------- actions
    def _build_logs(self):
        toolbar = Gtk.Box(spacing=6)
        toolbar.pack_start(icon_button("view-refresh-symbolic", tr("action.refresh"),
                                       self.refresh_logs, text=tr("action.refresh")), False, False, 0)
        self.logs_hint = label("", "dim", wrap=True, max_width_chars=30)
        toolbar.pack_start(self.logs_hint, True, True, 0)
        self.logs_box.pack_start(toolbar, False, False, 0)
        self.logs_view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.logs_view.set_left_margin(8)
        self.logs_view.set_top_margin(6)
        scroll = Gtk.ScrolledWindow()
        scroll.add(self.logs_view)
        self.logs_box.pack_start(scroll, True, True, 0)
        self.logs_box.show_all()

    def refresh_logs(self):
        row = self.row
        if not row:
            return
        if row.get("kind") != "server" or row["key"][0] not in ("unit", "box"):
            self.logs_hint.set_text(tr("details.logs_only"))
            self.logs_view.get_buffer().set_text("")
            return
        self.logs_hint.set_text(tr("common.loading"))

        def done(text):
            if self.row is row:
                self.logs_hint.set_text("")
                self.logs_view.get_buffer().set_text(text.strip() or tr("details.logs_empty"))

        self.window.bg(lambda: scan_servers.logs(row), done, quiet=True)

    def _open_folder(self):
        if self.row:
            error = actions.open_path(self.row.get("path") or "")
            if error:
                dialogs.message(self.window, error)

    def _copy_path(self):
        path = self.row.get("path") if self.row else ""
        if path:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(path, -1)
            self.window.toast(tr("toast.copied"))

    # --------------------------------------------------------------- live
    def tick(self):
        row = self.row
        if not row or not self.chart or row.get("kind") != "server" or not self.get_mapped():
            return
        if self._tick_busy:
            return
        self._tick_busy = True
        def done(values):
            self._tick_busy = False
            if self.row is not row or not self.chart:
                return
            memory, cpu = values
            delta = max(0.0, cpu - self.history[-1][1]) if self.history else 0.0
            self.history = (self.history + [(memory, cpu)])[-40:]
            self.live_label.set_text(f"{tr('common.memory')} {human(memory)} · {tr('common.cpu')} "
                                     f"{bidi(f'{num(round(delta / 3 * 100, 1))}%')}")
            self.chart.queue_draw()
        self.window.bg(lambda: scan_servers.usage(row), done, quiet=True)

    def _draw_chart(self, widget, cr):
        width = widget.get_allocated_width()
        top = max([memory for memory, _cpu in self.history] or [1]) or 1
        cr.set_source_rgb(*COLORS[0])
        cr.set_line_width(2)
        for index, (memory, _cpu) in enumerate(self.history):
            cr.line_to(index * width / 39, 62 - 58 * memory / top)
        cr.stroke()
        return False
