"""Settings page: language, theme, digits, scale, privacy and about."""

import os
import sys

from gi.repository import Gtk

from .. import VERSION, i18n, state
from ..platform import platform
from ..runners import bidi
from .widgets import label, load_css


class SettingsPage(Gtk.Box):
    title = "nav.settings"

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window = window
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_border_width(16)
        scroll = Gtk.ScrolledWindow()
        scroll.add(box)
        head = Gtk.Box(spacing=10)
        head.get_style_context().add_class("toolbar")
        head.pack_start(label(tr_label("settings.title"), "headline", ellipsize=3, max_width_chars=16), False, False, 0)
        self.pack_start(head, False, False, 0)
        self.pack_start(scroll, True, True, 0)

        # appearance ------------------------------------------------------
        appearance = Gtk.Grid(column_spacing=14, row_spacing=10)
        row = 0
        appearance.attach(label(i18n.tr("settings.language")), 0, row, 1, 1)
        self.language = Gtk.ComboBoxText()
        for code, name, _direction in i18n.LANGS:
            self.language.append(code, name)
        self.language.set_active_id(state.get("lang", "ar"))
        self.language.connect("changed", lambda *_: self.change_language())
        appearance.attach(self.language, 1, row, 1, 1)

        row += 1
        appearance.attach(label(i18n.tr("settings.theme")), 0, row, 1, 1)
        self.theme = Gtk.ComboBoxText()
        for key in ("settings.theme_system", "settings.theme_light", "settings.theme_dark"):
            self.theme.append(key, i18n.tr(key))
        self.theme.set_active_id("settings.theme_" + state.get("theme", "system"))
        self.theme.connect("changed", lambda *_: self.change_theme())
        appearance.attach(self.theme, 1, row, 1, 1)

        row += 1
        appearance.attach(label(i18n.tr("settings.digits")), 0, row, 1, 1)
        self.digits = Gtk.ComboBoxText()
        self.digits.append("latin", i18n.tr("settings.digits_latin"))
        self.digits.append("arabic", i18n.tr("settings.digits_arabic"))
        self.digits.set_active_id(state.get("digits", "latin"))
        self.digits.connect("changed", lambda *_: self.change_digits())
        appearance.attach(self.digits, 1, row, 1, 1)

        row += 1
        appearance.attach(label(i18n.tr("settings.zoom")), 0, row, 1, 1)
        self.zoom = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.8, 1.6, 0.05)
        self.zoom.set_value(float(state.get("zoom", 1.0)))
        self.zoom.set_draw_value(True)
        self.zoom.connect("value-changed", lambda *_: self.change_zoom())
        appearance.attach(self.zoom, 1, row, 1, 1)

        row += 1
        appearance.attach(label(i18n.tr("settings.refresh_interval")), 0, row, 1, 1)
        self.refresh = Gtk.SpinButton.new_with_range(5, 300, 5)
        self.refresh.set_value(int(state.get("refresh", 20)))
        self.refresh.connect("value-changed", lambda *_: state.set("refresh", int(self.refresh.get_value())))
        appearance.attach(self.refresh, 1, row, 1, 1)

        row += 1
        self.autoweb = Gtk.Switch(active=bool(state.get("autoweb", True)))
        self.autoweb.connect("state-set", lambda _s, value: state.set("autoweb", bool(value)) or False)
        appearance.attach(label(i18n.tr("settings.autoweb")), 0, row, 1, 1)
        appearance.attach(self.autoweb, 1, row, 1, 1)
        row += 1
        appearance.attach(label(i18n.tr("settings.autoweb_hint"), "dim", wrap=True, max_width_chars=52),
                          0, row, 2, 1)

        box.pack_start(self._card(i18n.tr("settings.title"), appearance), False, False, 0)

        # platform --------------------------------------------------------
        summary = platform().summary()
        grid = Gtk.Grid(column_spacing=18, row_spacing=8)
        for index, (key, value) in enumerate(summary.items()):
            grid.attach(label(key.replace("_", " ").capitalize(), "dim"), 0, index, 1, 1)
            grid.attach(label(bidi(value), "mono"), 1, index, 1, 1)
        box.pack_start(self._card(i18n.tr("settings.platform"), grid), False, False, 0)

        # about -----------------------------------------------------------
        about = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        about.pack_start(label(f"{i18n.tr('settings.version')}: {bidi(VERSION)}"), False, False, 0)
        about.pack_start(label(i18n.tr("help.shortcuts"), "dim", wrap=True, max_width_chars=60), False, False, 0)
        buttons = Gtk.Box(spacing=8)
        buttons.pack_start(self._button("help-browser-symbolic", i18n.tr("help.title"), self.window.help), False, False, 0)
        buttons.pack_start(self._button("edit-copy-symbolic", i18n.tr("settings.copy_diag"),
                                        self.copy_diagnostics), False, False, 0)
        buttons.pack_start(self._button("view-refresh-symbolic", i18n.tr("action.refresh"),
                                        self.restart), False, False, 0)
        about.pack_start(buttons, False, False, 0)
        box.pack_start(self._card(i18n.tr("settings.about"), about), False, False, 0)

    @staticmethod
    def _card(title, child):
        holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        holder.get_style_context().add_class("card")
        holder.pack_start(label(title, "title"), False, False, 0)
        holder.pack_start(child, False, False, 0)
        return holder

    @staticmethod
    def _button(icon_name, text, callback):
        from .widgets import icon_button

        return icon_button(icon_name, text, callback, text=text)

    # ----------------------------------------------------------------- actions
    def change_language(self):
        code = self.language.get_active_id()
        if not code or code == state.get("lang"):
            return
        state.set("lang", code)
        i18n.set_language(code)
        self.window.toast(i18n.tr("settings.restart_hint"), 6)
        self.window.ask_restart()

    def change_theme(self):
        key = self.theme.get_active_id() or "settings.theme_system"
        value = key.replace("settings.theme_", "")
        state.set("theme", value)
        self.window.apply_theme(value)

    def change_digits(self):
        mode = self.digits.get_active_id() or "latin"
        state.set("digits", mode)
        i18n.set_digits(mode)
        self.window.apps.refresh(force=True)
        self.window.servers.refresh()

    def change_zoom(self):
        value = round(self.zoom.get_value(), 2)
        if abs(value - float(state.get("zoom", 1.0))) < 0.01:
            return
        state.set("zoom", value)
        self.window.apply_zoom(value)

    def copy_diagnostics(self):
        summary = platform().summary()
        text = "\n".join([f"{i18n.tr('app.title')} {VERSION}", *[f"{k}: {v}" for k, v in summary.items()]])
        Gtk.Clipboard.get_default(self.window.get_display()).set_text(text, -1)
        self.window.toast(i18n.tr("toast.copied"))

    def restart(self):
        self.window.ask_restart()

    def refresh_state(self):
        self.language.set_active_id(state.get("lang", "ar"))
        self.theme.set_active_id("settings.theme_" + state.get("theme", "system"))
        self.digits.set_active_id(state.get("digits", "latin"))
        self.zoom.set_value(float(state.get("zoom", 1.0)))
        self.refresh.set_value(int(state.get("refresh", 20)))
        self.autoweb.set_active(bool(state.get("autoweb", True)))


def tr_label(key):
    return i18n.tr(key)


def restart_app():
    """Re-exec Rasid so a language change reaches every widget."""
    load_css(float(state.get("zoom", 1.0)))
    script = sys.argv[0]
    if script.endswith(".py") and os.path.exists(script):
        os.execv(sys.executable, [sys.executable, os.path.abspath(script), *sys.argv[1:]])
    os.execv(sys.executable, [sys.executable, "-m", "rasid", *sys.argv[1:]])
