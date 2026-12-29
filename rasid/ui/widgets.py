"""Reusable GTK widgets: icons, cards, charts, tables and toasts."""

import math
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

from ..i18n import is_rtl, num, tr  # noqa: E402
from ..runners import bidi, human  # noqa: E402
from .layout import NAME_MIN_WIDTH, fitted_widths  # noqa: E402

COLORS = [(0.21, 0.52, 0.89), (0.18, 0.70, 0.49), (0.95, 0.61, 0.07),
          (0.55, 0.36, 0.75), (0.85, 0.20, 0.25), (0.05, 0.62, 0.66)]

CSS = """
window { background: @theme_bg_color; }
headerbar { border-bottom: 1px solid alpha(@theme_fg_color, .09); }
.sidebar { background: alpha(@theme_fg_color, .05); }
.sidebar row { padding: 11px 14px; border-radius: 10px; margin: 3px 8px; }
.sidebar row:selected { background: alpha(@theme_selected_bg_color, .18); color: @theme_fg_color; }
.sidebar row:selected image { color: @theme_selected_bg_color; }
.title { font-size: 16px; font-weight: 700; }
.headline { font-size: 21px; font-weight: 800; }
.dim { opacity: .62; }
.mono { font-family: monospace; font-size: 12px; }
.card { background: @theme_base_color; border: 1px solid alpha(@theme_fg_color, .16);
        border-radius: 14px; padding: 14px; }
.tile { background: alpha(@theme_selected_bg_color, .10);
        border: 1px solid alpha(@theme_selected_bg_color, .22);
        border-radius: 12px; padding: 10px 12px; }
.big { font-size: 22px; font-weight: 800; color: @theme_selected_bg_color; }
.value { font-size: 15px; font-weight: 700; }
.toolbar { padding: 6px 12px; }
.pill { background: alpha(@theme_selected_bg_color, .12); border-radius: 999px; padding: 2px 10px; font-size: 12px; }
notebook > header > tabs > tab { padding: 5px 9px; min-height: 16px; }
notebook > header > tabs > tab label { font-size: 0.92em; }
.toast { background: alpha(@theme_fg_color, .92); color: @theme_bg_color; border-radius: 999px; padding: 8px 18px; }
treeview.view { padding: 7px 6px; }
treeview.view:hover { background: alpha(@theme_fg_color, .05); }
"""


def load_css(zoom=1.0):
    provider = Gtk.CssProvider()
    css = CSS
    if abs(zoom - 1.0) > 0.01:
        css += f"\n* {{ font-size: {round(10.5 * zoom, 1)}pt; }}\n"
    try:
        provider.load_from_data(css.encode("utf-8"))
    except GLib.Error as error:
        print(f"rasid: stylesheet rejected: {error.message}", file=sys.stderr)
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return provider


_ICONS = {}


def icon_pixbuf(name, size=32):
    """Icon lookup with a cache: a table fill asks for the same few names."""
    key = (name, size)
    if key in _ICONS:
        return _ICONS[key]
    theme = Gtk.IconTheme.get_default()
    found = None
    for candidate in [name, "application-x-executable-symbolic", "application-x-executable",
                      "package-x-generic"]:
        if not candidate:
            continue
        try:
            if candidate.startswith("/"):
                found = GdkPixbuf.Pixbuf.new_from_file_at_size(candidate, size, size)
            else:
                found = theme.load_icon(candidate, size, Gtk.IconLookupFlags.FORCE_SIZE)
            break
        except GLib.Error:
            continue
    if len(_ICONS) > 512:
        _ICONS.clear()
    _ICONS[key] = found
    return found


def safe_image(name, size=Gtk.IconSize.BUTTON):
    """Image widget that degrades to a bullet instead of a broken icon."""
    if has_icon(name):
        return Gtk.Image.new_from_icon_name(name, size)
    widget = Gtk.Label(label="•")
    widget.get_style_context().add_class("dim")
    return widget


def has_icon(name):
    try:
        return Gtk.IconTheme.get_default().has_icon(name)
    except Exception:
        return False


def icon_button(icon_name, tooltip, callback, text=""):
    """Symbolic icon button with a text fallback when the theme lacks the icon."""
    if has_icon(icon_name):
        widget = Gtk.Button()
        widget.add(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON))
    else:
        widget = Gtk.Button(label=text or tooltip)
    widget.set_tooltip_text(tooltip)
    widget.set_relief(Gtk.ReliefStyle.NONE)
    widget.get_accessible().set_name(tooltip)
    widget.connect("clicked", lambda *_: callback())
    return widget


def text_button(icon_name, text, callback, tooltip=None):
    """Icon plus a visible label: settings cards need words, not only tooltips."""
    widget = Gtk.Button()
    box = Gtk.Box(spacing=6)
    if has_icon(icon_name):
        box.pack_start(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON), False, False, 0)
    box.pack_start(Gtk.Label(label=text), False, False, 0)
    widget.add(box)
    widget.set_tooltip_text(tooltip or text)
    widget.get_accessible().set_name(text)
    widget.connect("clicked", lambda *_: callback())
    return widget


def action_bar():
    """Labelled actions that wrap onto a second line in a narrow window."""
    bar = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12,
                      column_spacing=4, row_spacing=4)
    bar.get_style_context().add_class("toolbar")
    return bar


def label(text, css="", **kwargs):
    widget = Gtk.Label(label=text, xalign=0, **kwargs)
    if css:
        widget.get_style_context().add_class(css)
    return widget


def page_header(title, count, controls):
    """Title with its counter on one row, the page controls on the next.

    Keeping the two rows separate stops a long translated title from colliding
    with the search field when the window is narrow.
    """
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.get_style_context().add_class("toolbar")
    top = Gtk.Box(spacing=8)
    top.pack_start(label(title, "headline", ellipsize=3, max_width_chars=24), False, False, 0)
    top.pack_start(count, False, False, 0)
    box.pack_start(top, False, False, 0)
    row = Gtk.Box(spacing=8)
    for widget, expand in controls:
        row.pack_start(widget, expand, expand, 0)
    box.pack_start(row, False, False, 0)
    return box


def card(title, child, subtitle=None):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.get_style_context().add_class("card")
    head = Gtk.Box(spacing=6)
    head.pack_start(label(title, "title"), False, False, 0)
    box.pack_start(head, False, False, 0)
    if subtitle:
        box.pack_start(label(subtitle, "dim", wrap=True, max_width_chars=48), False, False, 0)
    box.pack_start(child, False, False, 0)
    return box


def tile(title, value, title_css="dim", value_css="big"):
    """One small card: the title wraps instead of being cut to a few letters."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    box.get_style_context().add_class("tile")
    box.set_hexpand(True)
    box.pack_start(label(title, title_css, wrap=True, max_width_chars=16), False, False, 0)
    box.pack_start(label(str(value), value_css, wrap=True, max_width_chars=16), False, False, 0)
    return box


def tiles(data, per_row=5):
    """Flow layout: five tiles on a wide window, two or three when it narrows."""
    flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                       max_children_per_line=per_row, min_children_per_line=1,
                       column_spacing=10, row_spacing=10, valign=Gtk.Align.START)
    flow.set_sort_func(lambda first, second: 0)
    for title, value in data:
        flow.add(tile(title, value))
    flow.show_all()
    return flow


def _rounded(cr, x, width, height):
    width = max(width, 4)
    radius = min(height / 2, 5)
    cr.new_sub_path()
    cr.arc(x + width - radius, height / 2, radius, -math.pi / 2, math.pi / 2)
    cr.arc(x + radius, height / 2, radius, math.pi / 2, 3 * math.pi / 2)
    cr.close_path()
    cr.fill()


def bars(data, unit=""):
    """Horizontal bars: (name, value, text)."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
    top = max([value for _name, value, _text in data] or [1]) or 1
    for index, (name, value, text) in enumerate(data):
        row = Gtk.Box(spacing=8)
        row.pack_start(label(name, ellipsize=3), True, True, 0)
        row.pack_end(label(bidi(text), "dim"), False, False, 0)
        area = Gtk.DrawingArea()
        area.set_size_request(-1, 8)
        area.connect("draw", _draw_bar, value / top, COLORS[index % len(COLORS)])
        box.pack_start(row, False, False, 0)
        box.pack_start(area, False, False, 0)
    return box


def _draw_bar(widget, cr, part, color):
    width = widget.get_allocated_width()
    cr.set_source_rgba(*color, 0.16)
    _rounded(cr, 0, width, 8)
    if part > 0:
        cr.set_source_rgb(*color)
        _rounded(cr, 0, width * part, 8)
    return False


def donut(data, legend=True):
    """Ring chart plus a legend that keeps numbers isolated from RTL text."""
    total = sum(value for _name, value in data) or 1
    area = Gtk.DrawingArea()
    area.set_size_request(190, 190)
    area.connect("draw", _draw_donut, data, total)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.pack_start(area, False, False, 0)
    if legend:
        for index, (name, value) in enumerate(data):
            row = Gtk.Box(spacing=8)
            dot = label("●")
            color = COLORS[index % len(COLORS)]
            hex_color = "#%02x%02x%02x" % tuple(int(channel * 255) for channel in color)
            dot.set_markup(f'<span foreground="{hex_color}">●</span>')
            row.pack_start(dot, False, False, 0)
            row.pack_start(label(name, ellipsize=3), True, True, 0)
            row.pack_end(label(bidi(f"{human(value)} · {num(round(value * 100 / total))}%"), "dim"),
                         False, False, 0)
            box.pack_start(row, False, False, 0)
    return box


def _draw_donut(widget, cr, data, total):
    width = widget.get_allocated_width()
    height = widget.get_allocated_height()
    center_x, center_y = width / 2, height / 2
    radius = max(10, min(width, height) / 2 - 18)
    cr.set_line_width(22)
    start = -math.pi / 2
    for index, (_name, value) in enumerate(data):
        end = start + 2 * math.pi * value / total
        cr.set_source_rgb(*COLORS[index % len(COLORS)])
        cr.arc(center_x, center_y, radius, start, end)
        cr.stroke()
        start = end
    return False


class Toast(Gtk.Revealer):
    """Small transient message instead of a modal dialog."""

    def __init__(self, parent):
        super().__init__(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        self.label = Gtk.Label()
        self.label.get_style_context().add_class("toast")
        holder = Gtk.Box()
        holder.set_halign(Gtk.Align.CENTER)
        holder.pack_start(self.label, False, False, 0)
        holder.set_margin_bottom(18)
        self.add(holder)
        self.set_valign(Gtk.Align.END)
        self.set_halign(Gtk.Align.CENTER)
        parent.add_overlay(self)
        self.parent = parent

    def show(self, text, seconds=3):
        self.label.set_text(text)
        self.set_reveal_child(True)
        GLib.timeout_add_seconds(seconds, self._hide)

    def _hide(self):
        self.set_reveal_child(False)
        self.parent.queue_draw()
        return False


CHUNK = 250


class DataTable(Gtk.Box):
    """Checkbox table with search, sorting and a status line.

    Rows are appended in chunks from the main loop, so a few thousand entries
    never block a keystroke, and the search box is debounced for the same
    reason.
    """

    def __init__(self, columns, on_select, on_activate=None, size_column=False, widths=()):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.rows = []
        self.checked = set()
        self.query = ""
        self.base_filter = None
        self._generation = 0
        self._idle_id = 0
        self._search_id = 0
        self._pending = []
        self.columns = columns
        self.widths = list(widths)
        self._manual_widths = False
        self._fitting = False
        self.extra = 2 if size_column else 0
        self.store = Gtk.ListStore(bool, GdkPixbuf.Pixbuf, *([str] * len(columns)),
                                   float, float, int)
        self.view = Gtk.TreeView(model=self.store)
        self.view.set_enable_search(False)
        self.view.connect("row-activated", lambda *_a: on_activate(self.current()) if on_activate else None)
        tick = Gtk.CellRendererToggle()
        tick.set_property("activatable", True)
        tick.connect("toggled", self._toggled)
        column = Gtk.TreeViewColumn("", tick, active=0)
        column.set_fixed_width(34)
        self.view.append_column(column)
        for index, title in enumerate(columns):
            if index == 0:
                pix = Gtk.CellRendererPixbuf()
                pix.set_property("ypad", 4)
                pix.set_property("xalign", 0)
                pix.set_property("xpad", 4)
                text_cell = Gtk.CellRendererText(ellipsize=3)
                text_cell.set_property("ypad", 6)
                text_cell.set_property("xalign", 0)
                view_column = Gtk.TreeViewColumn(title)
                view_column.pack_start(pix, False)
                view_column.add_attribute(pix, "pixbuf", 1)
                view_column.pack_start(text_cell, True)
                view_column.add_attribute(text_cell, "text", index + 2)
                view_column.set_expand(True)
                view_column.set_min_width(NAME_MIN_WIDTH)
            else:
                cell = Gtk.CellRendererText(ellipsize=3)
                cell.set_property("ypad", 6)
                cell.set_property("xalign", 0)
                view_column = Gtk.TreeViewColumn(title, cell, text=index + 2)
                view_column.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
                view_column.set_fixed_width(self.widths[index] if index < len(self.widths) else 100)
                view_column.connect("notify::fixed-width", self._on_column_resized)
            view_column.set_resizable(True)
            if index == len(columns) - 1 and self.extra:
                view_column.set_sort_column_id(len(columns) + 3)
            elif index == len(columns) - 2 and self.extra:
                view_column.set_sort_column_id(len(columns) + 2)
            else:
                view_column.set_sort_column_id(index + 2)
            self.view.append_column(view_column)

        self.view.set_has_tooltip(True)
        self.view.connect("query-tooltip", self._tooltip)
        self.view.connect("size-allocate", self._fit_columns)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.add(self.view)
        self.pack_start(scroller, True, True, 0)
        self.status = label("", "dim")
        self.pack_start(self.status, False, False, 0)
        self.view.get_selection().connect("changed", lambda *_a: on_select(self.current()))

    def _on_column_resized(self, *_args):
        """A width the user dragged wins over the automatic fit."""
        if not self._fitting:
            self._manual_widths = True

    def _fit_columns(self, _view, allocation):
        if self._manual_widths or len(self.widths) < 2:
            return
        widths = fitted_widths(self.widths, allocation.width)
        self._fitting = True
        try:
            for index, width in enumerate(widths[1:], start=2):
                column = self.view.get_column(index)
                if column is not None and column.get_fixed_width() != width:
                    column.set_fixed_width(width)
        finally:
            self._fitting = False

    # -- data -------------------------------------------------------------
    def set_rows(self, rows, filter_fn=None):
        self.rows = rows
        self.base_filter = filter_fn
        self.checked &= {row["key"] for row in rows}
        self.fill()

    def visible(self):
        query = self.query
        for row in self.rows:
            if self.base_filter and not self.base_filter(row):
                continue
            if query and query not in " ".join(row.get("cells") or [""]).lower() \
                    and query not in str(row.get("name", "")).lower():
                continue
            yield row

    def fill(self):
        """Start a new chunked fill; any fill still running is dropped."""
        self._generation += 1
        if self._idle_id:
            GLib.source_remove(self._idle_id)
            self._idle_id = 0
        self.store.clear()
        self._pending = list(self.visible())
        self._index_of = {id(row): index for index, row in enumerate(self.rows)}
        self._shown = 0
        self._total = 0
        if not self._pending:
            self._status()
            return
        self._idle_id = GLib.idle_add(self._append_chunk, self._generation)

    def flush(self):
        """Finish the running fill now (used before selecting a row)."""
        if self._idle_id:
            GLib.source_remove(self._idle_id)
            self._idle_id = 0
            self._append_chunk(self._generation, budget=-1)

    def _append_chunk(self, generation, budget=CHUNK):
        if generation != self._generation:
            return False
        stop = len(self._pending) if budget < 0 else min(len(self._pending), budget)
        chunk = self._pending[:stop]
        del self._pending[:stop]
        for row in chunk:
            cells = row.get("cells") or [""] * len(self.columns)
            self.store.append([row["key"] in self.checked, icon_pixbuf(row.get("icon"), 26),
                               *cells, float(row.get("size", 0)), float(row.get("date", 0)),
                               self._index_of.get(id(row), 0)])
            self._total += row.get("size", 0) if row.get("kind") == "app" else 0
            self._shown += 1
        if self._pending:
            self._status(partial=True)
            return True
        self._idle_id = 0
        self._status()
        return False

    def _status(self, partial=False):
        parts = [f"{tr('common.shown')}: {num(self._shown)}", f"{tr('common.selected')}: {num(len(self.checked))}"]
        if self._total:
            parts.append(f"{tr('common.size')}: {human(self._total)}")
        if partial:
            parts.append(tr("common.loading"))
        self.status.set_text(" · ".join(parts))

    def _tooltip(self, view, x, y, keyboard, tooltip):
        info = view.get_path_at_pos(x, y)
        if not info:
            return False
        try:
            row = self.rows[self.store[info[0]][-1]]
        except (IndexError, KeyError):
            return False
        text = "\n".join(filter(None, [row.get("name", ""), row.get("source", ""),
                                        row.get("path", ""), row.get("info", "")]))
        tooltip.set_text(text or None)
        return bool(text)

    def set_search(self, text):
        self.query = (text or "").strip().lower()
        if self._search_id:
            GLib.source_remove(self._search_id)
        self._search_id = GLib.timeout_add(180, self._search_now)

    def _search_now(self):
        self._search_id = 0
        self.fill()
        return False

    # -- selection --------------------------------------------------------
    def _toggled(self, _cell, path):
        try:
            row = self.store[path]
            key = self.rows[row[-1]]["key"]
        except (IndexError, KeyError):
            return
        row[0] = not row[0]
        if row[0]:
            self.checked.add(key)
        else:
            self.checked.discard(key)
        self.fill()

    def current(self):
        model, tree_iter = self.view.get_selection().get_selected()
        return self.rows[model[tree_iter][-1]] if tree_iter else None

    def targets(self):
        picked = [row for row in self.rows if row["key"] in self.checked]
        if picked:
            return picked
        current = self.current()
        return [current] if current else []

    def check_all(self, value=True):
        for row in self.visible():
            if value:
                self.checked.add(row["key"])
            else:
                self.checked.discard(row["key"])
        self.fill()

    def clear(self):
        self.checked.clear()
        self.fill()

    def select_row(self, row):
        """Select a row programmatically (used by the quick search)."""
        try:
            index = self.rows.index(row)
        except ValueError:
            return
        self.flush()
        for position, stored in enumerate(self.store):
            if stored[-1] == index:
                self.view.get_selection().select_path(Gtk.TreePath.new_from_indices([position]))
                self.view.scroll_to_cell(Gtk.TreePath.new_from_indices([position]), None, False, 0, 0)
                return


def toolbar(*widgets):
    box = Gtk.Box(spacing=6)
    box.get_style_context().add_class("toolbar")
    for widget in widgets:
        box.pack_start(widget, False, False, 0)
    return box


def direction_of_widget(widget):
    return Gtk.TextDirection.RTL if is_rtl() else Gtk.TextDirection.LTR
