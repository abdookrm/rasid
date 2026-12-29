"""Servers page: services, containers, ports and grouped control."""

from gi.repository import Gtk

from .. import actions, model, scan_servers
from ..i18n import tr
from . import dialogs
from .widgets import DataTable, icon_button, label, page_header

VERBS = ("start", "stop", "restart", "enable", "disable")


class ServersPage(Gtk.Box):
    title = "nav.servers"

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window = window
        self._rerun = False
        self.table = DataTable([tr("common.name"), tr("common.source"), tr("common.state"),
                                tr("common.boot"), tr("common.ports")], window.show_details,
                               widths=[0, 110, 80, 80, 220])

        self.count = label("", "pill")
        refresh = icon_button("view-refresh-symbolic", tr("action.refresh"), self.refresh,
                              text=tr("action.refresh"))
        self.all = Gtk.CheckButton(label=tr("servers.all"))
        self.all.set_tooltip_text(tr("servers.all"))
        self.all.connect("toggled", lambda *_: self._apply_filter())
        self.search = Gtk.SearchEntry(placeholder_text=tr("action.search_placeholder"))
        self.search.set_width_chars(12)
        self.search.connect("search-changed", lambda entry: self.table.set_search(entry.get_text()))
        self.pack_start(page_header(tr("servers.title"), self.count,
                                    [(self.search, True), (self.all, False), (refresh, False)]),
                        False, False, 0)

        self.empty_hint = label("", "dim", wrap=True, max_width_chars=70)
        self.empty_hint.set_margin_start(14)
        self.empty_hint.set_margin_end(14)
        self.pack_start(self.empty_hint, False, False, 0)
        self.pack_start(self.table, True, True, 0)

        bar = Gtk.Box(spacing=6)
        bar.get_style_context().add_class("toolbar")
        actions_row = (
            ("media-playback-start-symbolic", "servers.action.start", lambda: self.control("start")),
            ("media-playback-stop-symbolic", "servers.action.stop", lambda: self.control("stop")),
            ("view-refresh-symbolic", "servers.action.restart", lambda: self.control("restart")),
            ("media-playback-start-symbolic", "servers.action.enable", lambda: self.control("enable")),
            ("media-playback-pause-symbolic", "servers.action.disable", lambda: self.control("disable")),
            ("network-transmit-receive-symbolic", "servers.action.detect", self.detect),
            ("text-x-generic-symbolic", "servers.action.logs", self.logs),
            ("edit-delete-symbolic", "apps.action.uninstall", self.remove_selected),
        )
        for icon_name, key, callback in actions_row:
            bar.pack_start(icon_button(icon_name, tr(key), callback, text=tr(key)), False, False, 0)
        bar.pack_end(icon_button("edit-select-all-symbolic", tr("action.select_all"),
                                 lambda: self.table.check_all(True), text=tr("action.select_all")),
                     False, False, 0)
        self.pack_start(bar, False, False, 0)

    @property
    def rows(self):
        return self.table.rows

    # ------------------------------------------------------------------ data
    def refresh(self, root=False):
        if "servers" in self.window._jobs:
            self._rerun = self._rerun or root
            return
        self.table.status.set_text(tr("common.scanning"))
        def work():
            rows = scan_servers.scan(root)
            for row in rows:
                row["cells"] = [row["name"], row["source"], tr(model.unit_state_key(row)),
                                row["boot"] or "—", row["ports"] or "—"]
            return rows
        def done(rows):
            self.table.set_rows(rows, self._filter_fn())
            running = sum(1 for row in rows if row["running"])
            self.count.set_text(f"{running}/{len(rows)}")
            if rows:
                self.empty_hint.set_text("")
            elif self.window.platform.services.key == "none":
                self.empty_hint.set_text(tr("servers.unavailable"))
            else:
                self.empty_hint.set_text(tr("servers.empty"))
            self.window.dashboard.mark_dirty()
            if self._rerun:
                pending, self._rerun = self._rerun, False
                self.refresh(root=bool(pending))
        self.window.bg(work, done, key="servers")

    def _filter_fn(self):
        if self.all.get_active():
            return None
        return lambda row: row.get("main")

    def _apply_filter(self):
        self.table.base_filter = self._filter_fn()
        self.table.fill()

    # --------------------------------------------------------------- actions
    def control(self, verb):
        rows = self.table.targets()
        if not rows:
            return
        if verb in ("stop", "disable", "restart"):
            keep = [row for row in rows if not actions.PROTECTED_SERVICES.match(row["name"])]
            rows = keep
        commands, pids = actions.service_commands(verb, rows)
        if not (commands or pids):
            return dialogs.message(self.window, tr("dialogs.protected"))
        if any(entry.get("root") for entry in commands) and not self.window.platform.can_elevate():
            return dialogs.message(self.window, tr("dialogs.no_privilege"))
        names = "\n".join(row["name"] for row in rows)
        if len(rows) > 1 or pids:
            if not dialogs.message(self.window, tr("dialogs.confirm", verb=verb) + "\n" + names, ask=True):
                return
        def work():
            errors = [actions.kill(pid) for pid in pids if pid]
            results = actions.execute(commands) if commands else []
            return results, [error for error in errors if error]
        def done(outcome):
            results, errors = outcome
            bad = [f"{' '.join(item['entry']['cmd'])}: {item['out'][-200:]}" for item in actions.failures(results)]
            if errors or bad:
                dialogs.message(self.window, tr("dialogs.failed") + "\n" + "\n".join(errors + bad))
            else:
                self.window.toast(tr("toast.done"))
            self.refresh()
        self.window.bg(work, done)

    def detect(self):
        self.refresh(root=True)

    def logs(self):
        row = self.table.current()
        if row:
            self.window.show_details(row)
            self.window.details.notebook.set_current_page(2)

    def remove_selected(self):
        rows = self.table.targets()
        if not rows:
            return
        def plan():
            return actions.plan_removal(rows)
        def confirm(result):
            if not (result["commands"] or result["trash"]):
                return dialogs.message(self.window, tr("dialogs.cannot") + "\n" + "\n".join(result["skipped"]))
            text = [tr("dialogs.preview"), *[" ".join(entry["cmd"]) for entry in result["commands"]]]
            if result["preview"]:
                text.append(result["preview"].strip()[-1200:])
            if not dialogs.message(self.window, "\n".join(text), ask=True):
                return
            def work():
                return actions.remove(rows, result)
            def done(outcome):
                _plan, results, errors = outcome
                bad = [item["out"][-200:] for item in actions.failures(results)] + errors
                if bad:
                    dialogs.message(self.window, tr("dialogs.failed") + "\n" + "\n".join(bad))
                else:
                    self.window.toast(tr("toast.done"))
                self.refresh()
                self.window.apps.refresh()
            self.window.bg(work, done)
        self.window.bg(plan, confirm)
