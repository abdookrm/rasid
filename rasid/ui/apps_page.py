"""Apps page: filter, search, export and uninstall."""

from gi.repository import Gtk

from .. import actions, scan_apps
from ..i18n import tr
from ..runners import day, human
from . import dialogs
from .widgets import DataTable, icon_button, label, page_header


class AppsPage(Gtk.Box):
    title = "nav.apps"

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window = window
        self._rerun = False
        self.table = DataTable([tr("common.name"), tr("common.source"), tr("common.size"),
                                tr("common.date")], window.show_details, size_column=True,
                               widths=[0, 120, 90, 100])

        self.count = label("", "pill")
        refresh = icon_button("view-refresh-symbolic", tr("action.refresh"), self.refresh,
                              text=tr("action.refresh"))

        self.filter = Gtk.ComboBoxText()
        for key in ("apps.filter.all", "apps.filter.mine", "apps.filter.system",
                    "source.app", "source.flatpak", "source.snap", "source.appimage",
                    "source.manual", "source.shortcut", "source.opt"):
            self.filter.append_text(tr(key))
        self.filter.set_size_request(150, -1)
        self.filter.set_active(0)
        self.filter.connect("changed", lambda *_: self._apply_filter())

        self.search = Gtk.SearchEntry(placeholder_text=tr("action.search_placeholder"))
        self.search.set_width_chars(12)
        self.search.connect("search-changed", lambda entry: self.table.set_search(entry.get_text()))
        self.pack_start(page_header(tr("apps.title"), self.count,
                                    [(self.search, True), (self.filter, False), (refresh, False)]),
                        False, False, 0)

        self.pack_start(self.table, True, True, 0)

        bar = Gtk.Box(spacing=6)
        bar.get_style_context().add_class("toolbar")
        bar.pack_start(icon_button("edit-delete-symbolic", tr("apps.action.uninstall"),
                                   self.remove_selected, text=tr("apps.action.uninstall")), False, False, 0)
        bar.pack_start(icon_button("edit-select-all-symbolic", tr("action.select_all"),
                                   lambda: self.table.check_all(True), text=tr("action.select_all")),
                       False, False, 0)
        bar.pack_start(icon_button("edit-clear-symbolic", tr("action.clear_selection"),
                                   self.table.clear, text=tr("action.clear_selection")), False, False, 0)
        exports = Gtk.MenuButton()
        exports.set_relief(Gtk.ReliefStyle.NONE)
        exports.add(Gtk.Image.new_from_icon_name("document-save-symbolic", Gtk.IconSize.BUTTON))
        exports.set_tooltip_text(tr("apps.action.export_csv"))
        menu = Gtk.Menu()
        for key, kind in (("apps.action.export_csv", "csv"), ("apps.action.export_json", "json"),
                          ("apps.action.export_html", "html")):
            item = Gtk.MenuItem(label=tr(key))
            item.connect("activate", lambda _i, k=kind: self.export(k))
            menu.append(item)
        reinstall = Gtk.MenuItem(label=tr("apps.action.reinstall_list"))
        reinstall.connect("activate", lambda _i: self.export("txt"))
        menu.append(reinstall)
        menu.show_all()
        exports.set_popup(menu)
        bar.pack_end(exports, False, False, 0)
        self.pack_start(bar, False, False, 0)

    @property
    def rows(self):
        return self.table.rows

    # ------------------------------------------------------------------ data
    def refresh(self, force=False, quiet=False):
        """A quiet refresh keeps the status line still for the 20 s auto refresh."""
        if "apps" in self.window._jobs:
            self._rerun = self._rerun or force
            return
        if not quiet or not self.table.rows:
            self.table.status.set_text(tr("common.scanning"))
        def work():
            rows = scan_apps.scan(force=force)
            for row in rows:
                row["cells"] = [row["name"], row["source"], human(row["size"]), day(row["date"])]
            return rows
        def done(rows):
            self.table.set_rows(rows, self._filter_fn())
            self.count.set_text(str(len(rows)))
            self.window.dashboard.mark_dirty()
            if self._rerun:
                pending, self._rerun = self._rerun, False
                self.refresh(force=bool(pending))
        self.window.bg(work, done, key="apps")

    def _active_key(self):
        keys = ["apps.filter.all", "apps.filter.mine", "apps.filter.system",
                "source.app", "source.flatpak", "source.snap", "source.appimage",
                "source.manual", "source.shortcut", "source.opt"]
        index = self.filter.get_active()
        return keys[index] if 0 <= index < len(keys) else "apps.filter.all"

    def _filter_fn(self):
        key = self._active_key()
        if key == "apps.filter.all":
            return None
        if key == "apps.filter.mine":
            mine = {tr("source.user_pkg"), tr("source.app"), tr("source.appimage"),
                    tr("source.manual"), tr("source.shortcut"), tr("source.opt")}
            return lambda row: row["source"] in mine
        target = tr(key)
        return lambda row: row["source"] == target

    def _apply_filter(self):
        self.table.base_filter = self._filter_fn()
        self.table.fill()

    # --------------------------------------------------------------- actions
    def remove_selected(self):
        rows = self.table.targets()
        if not rows:
            return
        def plan():
            return actions.plan_removal(rows)
        def confirm(result):
            commands = result["commands"]
            trash = result["trash"]
            if not (commands or trash):
                dialogs.message(self.window, tr("dialogs.cannot") + "\n" + "\n".join(result["skipped"]))
                return
            text = [tr("dialogs.preview"), *[" ".join(entry["cmd"]) for entry in commands],
                    *[tr("dialogs.to_trash") + path for path in trash]]
            if result["skipped"]:
                text.append(tr("dialogs.skipped") + ", ".join(result["skipped"]))
            if result["preview"]:
                text.append(result["preview"].strip()[-1500:])
            if not dialogs.message(self.window, "\n".join(text), ask=True):
                return
            def work():
                return actions.remove(rows, result)
            def done(outcome):
                _plan, results, errors = outcome
                bad = [f"{' '.join(item['entry']['cmd'])}: {item['out'][-200:]}" for item in actions.failures(results)]
                if errors:
                    bad += errors
                if bad:
                    dialogs.message(self.window, tr("dialogs.failed") + "\n" + "\n".join(bad))
                else:
                    self.window.toast(tr("toast.done"))
                self.refresh(force=True)
                self.window.servers.refresh()
            self.window.bg(work, done)
        self.window.bg(plan, confirm)

    def export(self, kind):
        rows = list(self.table.visible())
        if kind == "txt":
            path = actions.reinstall_list(rows)
            self.window.toast(tr("dialogs.saved") + path)
            return
        def work():
            return actions.export_rows(rows, kind)
        def done(path):
            if isinstance(path, str):
                self.window.toast(tr("apps.exported", count=len(rows), path=path))
            else:
                dialogs.message(self.window, tr("errors.unknown"))
        self.window.bg(work, done)
