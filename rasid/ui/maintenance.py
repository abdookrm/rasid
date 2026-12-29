"""Maintenance: updates, leftovers, caches, autostart, history and failed units."""

from gi.repository import Gtk

from .. import actions, state
from ..i18n import num, tr
from ..platform import platform
from ..runners import bidi, human
from . import dialogs
from .widgets import icon_button, label


class BaseTab(Gtk.Box):
    hint = ""

    def __init__(self, window, title):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.window = window
        self.set_border_width(14)
        head = Gtk.Box(spacing=8)
        head.pack_start(label(title, "title"), False, False, 0)
        self.summary = label("", "pill")
        self.summary.set_no_show_all(True)  # an empty pill is a stray blue blob
        self.summary.connect("notify::label", lambda w, _p: w.set_visible(bool(w.get_text())))
        head.pack_start(self.summary, False, False, 0)
        self.actions_row = Gtk.Box(spacing=6)
        head.pack_end(self.actions_row, False, False, 0)
        self.pack_start(head, False, False, 0)
        if self.hint:
            self.pack_start(label(tr(self.hint), "dim", wrap=True, max_width_chars=70), False, False, 0)
        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.get_style_context().add_class("card")
        self.listbox.connect("add", lambda *_: self._sync_empty())
        self.listbox.connect("remove", lambda *_: self._sync_empty())
        scroll = Gtk.ScrolledWindow()
        scroll.add(self.listbox)
        self.empty_label = label(tr(self.placeholder_key), "dim", wrap=True, max_width_chars=44)
        self.empty_label.set_halign(Gtk.Align.CENTER)
        self.empty_label.set_valign(Gtk.Align.CENTER)
        self.empty_label.set_no_show_all(True)
        self.overlay = Gtk.Overlay()
        self.overlay.add(scroll)
        self.overlay.add_overlay(self.empty_label)
        self.pack_start(self.overlay, True, True, 0)
        self._sync_empty()

    placeholder_key = "maint.not_checked"

    def _sync_empty(self):
        """A centred hint instead of a large blank card."""
        self.empty_label.set_text(tr(self.placeholder_key))
        self.empty_label.set_visible(not self.listbox.get_children())

    def set_summary(self, text):
        self.summary.set_text(text)
        self.summary.set_visible(bool(str(text).strip()))

    def clear(self):
        for child in self.listbox.get_children():
            self.listbox.remove(child)

    def row(self, text, button=None, tooltip=None):
        line = Gtk.Box(spacing=8)
        line.set_border_width(6)
        line.pack_start(label(text, wrap=True, max_width_chars=64), True, True, 0)
        if button:
            line.pack_end(button, False, False, 0)
        if tooltip:
            line.set_tooltip_text(tooltip)
        self.listbox.add(line)
        return line

    def empty(self):
        self.row(tr("common.nothing"), None)


class UpdatesTab(BaseTab):
    hint = "maint.uses_dnf"

    def __init__(self, window):
        super().__init__(window, tr("maint.updates"))
        self.items = []
        self.actions_row.pack_start(icon_button("view-refresh-symbolic", tr("maint.check"),
                                                self.check, text=tr("maint.check")), False, False, 0)
        self.actions_row.pack_start(icon_button("software-update-available-symbolic", tr("maint.apply"),
                                                self.apply, text=tr("maint.apply")), False, False, 0)

    def set_items(self, items):
        self.items = items or []
        self.set_summary(num(len(self.items)))
        self.clear()
        if not self.items:
            self.row(tr("maint.up_to_date"))
            return
        for item in self.items:
            version = item.get("version") or ""
            text = f"{item['name']}  {bidi(version)}" if version else item["name"]
            source = item.get("source", "")
            line = Gtk.Box(spacing=8)
            line.set_border_width(6)
            line.pack_start(label(f"{text} · {source}", wrap=True, max_width_chars=64), True, True, 0)
            line.pack_end(icon_button("text-x-generic-symbolic", tr("maint.changelog"),
                                      lambda _b=None, name=item["name"]: self.changelog(name),
                                      text=tr("maint.changelog")), False, False, 0)
            self.listbox.add(line)
        self.listbox.show_all()

    def check(self):
        def work():
            return actions.pending_updates()
        def done(items):
            self.set_items(items)
            self.window.dashboard.updates_count = len(items or [])
            self.window.dashboard.mark_dirty()
            if not items:
                self.window.toast(tr("maint.up_to_date"))
        self.window.bg(work, done)

    def changelog(self, name):
        def done(text):
            dialogs.message(self.window, text.strip()[-4000:] if text and text.strip() else tr("maint.no_changelog"))
        self.window.bg(lambda: actions.changelog(name), done)

    def apply(self):
        if not self.items:
            self.window.toast(tr("maint.up_to_date"))
            return
        items = [(f"{item['name']} {item.get('version', '')}".strip(), item) for item in self.items]
        chosen = dialogs.pick(self.window, tr("maint.apply"), items, tr("maint.apply"))
        if not chosen:
            return
        packages = [item["name"] for item in chosen if item.get("source") != "flatpak"]
        flatpaks = [item["name"] for item in chosen if item.get("source") == "flatpak"]
        commands = actions.plan_updates(packages) + actions.flatpak_updates(flatpaks)
        if not commands:
            return dialogs.message(self.window, tr("dialogs.installed_nothing"))
        if not dialogs.message(self.window, tr("dialogs.preview") + "\n" + "\n".join(
                " ".join(entry["cmd"]) for entry in commands), ask=True):
            return
        def work():
            return actions.execute(commands)
        def done(results):
            bad = [item["out"][-300:] for item in actions.failures(results)]
            if bad:
                dialogs.message(self.window, tr("dialogs.failed") + "\n" + "\n".join(bad))
            else:
                self.window.toast(tr("maint.updated", count=len(chosen)))
            self.check()
            self.window.apps.refresh(force=True)
        self.window.bg(work, done)


class TrashTab(BaseTab):
    """Shared list for leftovers and caches."""

    placeholder_key = "maint.not_scanned"

    def __init__(self, window, title, hint, provider):
        super().__init__(window, title)
        self.hint = hint
        self.provider = provider
        self.items = []
        self.actions_row.pack_start(icon_button("view-refresh-symbolic", tr("action.refresh"),
                                                self.scan, text=tr("action.refresh")), False, False, 0)
        self.actions_row.pack_start(icon_button("user-trash-symbolic", tr("maint.clean"),
                                                self.clean, text=tr("maint.clean")), False, False, 0)

    def scan(self):
        def work():
            return self.provider(self.window)
        def done(items):
            self.items = items or []
            self.set_summary(num(len(self.items)))
            self.clear()
            if not self.items:
                self.row(tr("maint.up_to_date"))
                return
            for size, path, *rest in self.items:
                self.row(f"[{human(size)}]  {path}")
            self.listbox.show_all()
        self.window.bg(work, done)

    def clean(self):
        if not self.items:
            self.window.toast(tr("common.nothing"))
            return
        items = [(f"[{human(size)}]  {path}  {rest[0] if rest else ''}", path)
                 for size, path, *rest in self.items]
        chosen = dialogs.pick(self.window, tr("maint.clean"), items, tr("maint.clean"))
        if not chosen:
            return
        def work():
            return actions.trash(chosen)
        def done(errors):
            if errors:
                dialogs.message(self.window, tr("dialogs.failed") + "\n" + "\n".join(errors))
            else:
                self.window.toast(tr("maint.cleanup_done", count=len(chosen)))
            self.scan()
        self.window.bg(work, done)


class AutostartTab(BaseTab):
    hint = "maint.autostart_hint"

    def __init__(self, window):
        super().__init__(window, tr("maint.autostart"))
        self.actions_row.pack_start(icon_button("view-refresh-symbolic", tr("action.refresh"),
                                                self.scan, text=tr("action.refresh")), False, False, 0)

    def scan(self):
        self.clear()
        entries = actions.autostart_entries()
        self.set_summary(num(len(entries)))
        if not entries:
            self.empty()
            return
        for name, path, enabled in entries:
            line = Gtk.Box(spacing=8)
            line.set_border_width(6)
            line.pack_start(label(name, wrap=True, max_width_chars=56), True, True, 0)
            switch = Gtk.Switch(active=enabled)
            switch.connect("state-set", lambda _s, value, n=name, p=path: self.toggle(n, p, value) or False)
            line.pack_end(switch, False, False, 0)
            self.listbox.add(line)
        self.listbox.show_all()

    def toggle(self, name, path, enabled):
        try:
            actions.toggle_autostart(name, path, enabled)
            self.window.toast(tr("toast.done"))
        except OSError as error:
            dialogs.message(self.window, str(error))
        return True


class HistoryTab(BaseTab):
    hint = "maint.history_hint"

    def __init__(self, window):
        super().__init__(window, tr("maint.history"))
        self.actions_row.pack_start(icon_button("view-refresh-symbolic", tr("action.refresh"),
                                                self.scan, text=tr("action.refresh")), False, False, 0)

    def scan(self):
        self.clear()
        log = [item for item in state.action_log()
               if any(word in " ".join(item["cmd"]) for word in ("remove", "uninstall", "del"))]
        self.set_summary(num(len(log)))
        if not log:
            self.empty()
            return
        for item in reversed(log[-80:]):
            cmd = item["cmd"]
            line = Gtk.Box(spacing=8)
            line.set_border_width(6)
            line.pack_start(label(f"{item.get('t', '')}  {' '.join(cmd)}",
                                  "mono", wrap=True, max_width_chars=60), True, True, 0)
            line.pack_end(icon_button("view-refresh-symbolic", tr("maint.reinstall"),
                                      lambda _b=None, c=list(cmd): self.reinstall(c),
                                      text=tr("maint.reinstall")), False, False, 0)
            self.listbox.add(line)
        self.listbox.show_all()

    def reinstall(self, cmd):
        plat = platform()
        joined = " ".join(cmd)
        names = [token for token in cmd if not token.startswith("-") and token not in
                 ("remove", "uninstall", "del", "rm", "pkexec", plat.pkg.key, plat.privilege, "flatpak")]
        if not names:
            return dialogs.message(self.window, tr("dialogs.installed_nothing"))
        if "flatpak" in joined:
            commands = [actions.Entry(["flatpak", "install", "-y", "flathub", name], root="--system" in cmd,
                                      label=f"flatpak install {name}") for name in names]
        else:
            commands = [actions.Entry(c, root=True, label=" ".join(c)) for c in plat.pkg.install(names)]
        if not commands:
            return
        if not dialogs.message(self.window, tr("dialogs.preview") + "\n" +
                               "\n".join(" ".join(entry["cmd"]) for entry in commands), ask=True):
            return
        def work():
            return actions.execute(commands)
        def done(results):
            bad = [item["out"][-300:] for item in actions.failures(results)]
            if bad:
                dialogs.message(self.window, tr("dialogs.failed") + "\n" + "\n".join(bad))
            else:
                self.window.toast(tr("toast.done"))
                self.window.apps.refresh(force=True)
        self.window.bg(work, done)


class FailedTab(BaseTab):
    hint = "maint.units_hint"

    def __init__(self, window):
        super().__init__(window, tr("maint.failed_services"))
        self.actions_row.pack_start(icon_button("view-refresh-symbolic", tr("action.refresh"),
                                                self.scan, text=tr("action.refresh")), False, False, 0)

    def scan(self):
        self.clear()
        failed = sorted(platform().services.failed()) if platform().services.key != "none" else []
        self.set_summary(num(len(failed)))
        if not failed:
            self.row(tr("dash.no_failed"))
            return
        for name in failed:
            line = Gtk.Box(spacing=8)
            line.set_border_width(6)
            line.pack_start(label(name, "mono"), True, True, 0)
            line.pack_end(icon_button("media-playback-start-symbolic", tr("servers.action.restart"),
                                      lambda _b=None, n=name: self.restart(n), text=tr("servers.action.restart")),
                          False, False, 0)
            self.listbox.add(line)
        self.listbox.show_all()

    def restart(self, name):
        commands, _pids = actions.service_commands("restart", [
            {"key": ("unit", name, "--system"), "name": name, "kind": "server"}])
        def work():
            return actions.execute(commands) if commands else []
        self.window.bg(work, lambda _results: (self.scan(), self.window.servers.refresh()))


class MaintenancePage(Gtk.Box):
    title = "nav.maintenance"

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window = window
        head = Gtk.Box(spacing=10)
        head.get_style_context().add_class("toolbar")
        head.pack_start(label(tr("nav.maintenance"), "headline", ellipsize=3, max_width_chars=16), False, False, 0)
        self.pack_start(head, False, False, 0)
        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.pack_start(self.notebook, True, True, 0)

        self.updates_tab = UpdatesTab(window)
        self.leftovers_tab = TrashTab(window, tr("maint.leftovers"), "maint.leftovers_hint", self._leftovers)
        self.cache_tab = TrashTab(window, tr("maint.cache"), "maint.cache_hint", self._caches)
        self.autostart_tab = AutostartTab(window)
        self.history_tab = HistoryTab(window)
        self.failed_tab = FailedTab(window)
        for tab, key in ((self.updates_tab, "maint.updates"), (self.leftovers_tab, "maint.leftovers"),
                         (self.cache_tab, "maint.cache"), (self.autostart_tab, "maint.autostart"),
                         (self.history_tab, "maint.history"), (self.failed_tab, "maint.failed_services")):
            self.notebook.append_page(tab, Gtk.Label(label=tr(key)))

    def _leftovers(self, window):
        installed = [row["name"] for row in window.apps.rows] + \
                    [row["key"][1] for row in window.apps.rows]
        return actions.leftovers(installed)

    def _caches(self, _window):
        return [(size, path) for size, path in actions.caches() if size > 1024 * 1024][:60]

    def refresh(self):
        self.updates_tab.check()
        self.leftovers_tab.scan()
        self.cache_tab.scan()
        self.autostart_tab.scan()
        self.history_tab.scan()
        self.failed_tab.scan()
