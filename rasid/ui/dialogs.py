"""Dialogs: message, confirmation, selection list and single-line text."""

from gi.repository import Gtk, Pango

from .. import actions
from ..i18n import tr
from .widgets import icon_button, label


def message(parent, text, ask=False, ok=None):
    dialog = Gtk.Dialog(title=tr("app.title"), transient_for=parent, modal=True)
    dialog.set_default_size(560, 300)
    dialog.add_button(tr("action.cancel") if ask else tr("action.close"),
                      Gtk.ResponseType.CANCEL if ask else Gtk.ResponseType.CLOSE)
    if ask:
        dialog.add_button(ok or tr("action.run"), Gtk.ResponseType.OK)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
    content.set_vexpand(True)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    body = label(text, wrap=True, selectable=True, max_width_chars=64)
    body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    body.set_valign(Gtk.Align.START)
    scroll.add(body)
    content.pack_start(scroll, True, True, 0)
    dialog.get_content_area().add(content)
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    return response == Gtk.ResponseType.OK


def ask_text(parent, title, value=""):
    dialog = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    dialog.add_button(tr("action.cancel"), Gtk.ResponseType.CANCEL)
    dialog.add_button(tr("action.save"), Gtk.ResponseType.OK)
    entry = Gtk.Entry(text=value, margin=14, width_chars=42)
    dialog.get_content_area().add(entry)
    dialog.show_all()
    response = dialog.run()
    text = entry.get_text()
    dialog.destroy()
    return text if response == Gtk.ResponseType.OK else None


def pick(parent, title, items, ok=None, subtitle=None):
    """Checkbox list; items are (label, value) pairs. Returns chosen values."""
    dialog = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    dialog.set_default_size(700, 540)
    dialog.add_button(tr("action.cancel"), Gtk.ResponseType.CANCEL)
    dialog.add_button(ok or tr("action.run"), Gtk.ResponseType.OK)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
    content.set_vexpand(True)
    if subtitle:
        content.pack_start(label(subtitle, "dim", wrap=True, max_width_chars=80), False, False, 0)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    checks = []
    for text, value in items:
        row = Gtk.Box(spacing=8)
        check = Gtk.CheckButton()
        check.set_tooltip_text(text)
        check.set_valign(Gtk.Align.START)
        row.pack_start(check, False, False, 0)
        row.pack_start(label(text, wrap=True, max_width_chars=56), True, True, 0)
        if isinstance(value, str) and value.startswith("/"):
            row.pack_end(icon_button("folder-open-symbolic", tr("action.open_folder"),
                                     lambda _b=None, path=value: actions.open_path(path),
                                     text=tr("action.open_folder")), False, False, 0)
        box.pack_start(row, False, False, 0)
        checks.append((check, value))
    if not items:
        box.add(label(tr("common.nothing"), "dim"))
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.add(box)
    content.pack_start(scroll, True, True, 0)
    dialog.get_content_area().add(content)
    dialog.show_all()
    response = dialog.run()
    chosen = [value for check, value in checks if check.get_active()] if response == Gtk.ResponseType.OK else []
    dialog.destroy()
    return chosen


def progress_dialog(parent, text):
    dialog = Gtk.Dialog(title=tr("app.title"), transient_for=parent, modal=True)
    dialog.set_default_size(420, 150)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
    content.set_vexpand(True)
    body = label(text, wrap=True, max_width_chars=50)
    body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    body.set_valign(Gtk.Align.START)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.add(body)
    content.pack_start(scroll, True, True, 0)
    dialog.get_content_area().add(content)
    dialog.show_all()
    return dialog
