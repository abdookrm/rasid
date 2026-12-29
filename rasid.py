#!/usr/bin/env python3
"""Rasid: إدارة البرامج والسيرفرات في فيدورا. التشغيل: python3 rasid.py (بدون sudo)"""
import csv, glob, json, os, re, shutil, signal, subprocess, threading, time
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Gio

import sys
EN = {"تطبيق RPM": "RPM app", "حزمة ثبتّها": "Installed by you", "حزمة نظام": "System package", "اختصار يدوي (الحجم للاختصار فقط)": "Manual shortcut", "مجلد في /opt": "Folder in /opt", "برنامج يدوي": "Manual program", "غير معروف (اضغط كشف المنافذ)": "Unknown (press Detect ports)", "خدمة ": "Service: ", "النظام": "system", "المستخدم": "user", "يعمل": "Running", "متوقف": "Stopped", "سابقاً": "Previously", "حاوية ": "Container ", "عملية": "Process", "الذاكرة: ": "Memory: ", "رقم العملية: ": "PID: ", "يعمل منذ: ": "Running since: ", "بحث بالاسم أو النوع أو المنفذ…": "Search name, type or port…", "تحديد الظاهر": "Select shown", "الحجم": "Size", "التاريخ": "Date", "المعروض": "Shown", "المحدد": "Selected", "الاسم": "Name", "النوع": "Type", "إلغاء تثبيت المحدد": "Uninstall selected", "تصدير CSV": "Export CSV", "تحديث": "Refresh", "التطبيقات وما ثبتّه": "Apps and my packages", "كل شيء": "Everything", "الحالة": "State", "مع الإقلاع": "At boot", "المنافذ": "Ports", "▶ تشغيل": "▶ Start", "■ إيقاف": "■ Stop", "↻ إعادة تشغيل": "↻ Restart", "تفعيل مع الإقلاع": "Enable at boot", "تعطيل مع الإقلاع": "Disable at boot", "إلغاء التثبيت": "Uninstall", "كشف كل المنافذ": "Detect all ports", "كل الخدمات": "All services", "البرامج": "Apps", "السيرفرات": "Servers", "📂 فتح الموقع": "📂 Open location", "🚀 تشغيل التطبيق": "🚀 Launch app", "🌐 فتح في المتصفح": "🌐 Open in browser", "📜 عرض السجل": "📜 View log", "خطأ": "Error", "إلغاء": "Cancel", "موافق": "OK", "اختر عنصراً لعرض تفاصيله": "Select an item to see details", "جارٍ التحميل…": "Loading…", "المسار": "Path", "غير متوفر": "Not available", "لا يوجد مسار متاح.": "No path available.", "هذا العنصر ليس له مشغّل رسومي.": "This item has no graphical launcher.", "لا يوجد منفذ TCP معروف لهذا العنصر.": "No known TCP port.", "السجل متاح للخدمات والحاويات.": "Logs are for services and containers.", "السجل فارغ": "Log is empty", "حُفظ في:\n": "Saved to:\n", "جارٍ الفحص…": "Scanning…", "لم تنجح بعض العمليات:\n": "Some operations failed:\n", "تعذر تجهيز الحذف:\n": "Could not prepare removal:\n", "لا يمكن حذف المحدد تلقائياً (حزم أساسية أو تثبيت يدوي):\n": "Cannot remove automatically (core or manual install):\n", "سيُنفذ التالي:": "This will run:", "إلى المهملات: ": "To trash: ", "تم تخطي: ": "Skipped: ", "، ": ", ", "لا يوجد عنصر مناسب لهذا الأمر (الخدمات الأساسية محمية).": "No suitable item (core services are protected).", "تنفيذ": "Run", "على": "on", "لا توجد عناصر": "Nothing here", "حفظ": "Save", "⬆ التحديثات": "⬆ Updates", "🧹 بقايا التطبيقات": "🧹 Leftovers", "⏻ بدء التشغيل": "⏻ Startup apps", "🕘 سجل العمليات": "🕘 History", "➕ مجموعة من المحدد": "➕ Group from selection", "▶ تشغيل مجموعة": "▶ Start group", "■ إيقاف مجموعة": "■ Stop group", "لوحة التحكم": "Dashboard", "⭐ ملاحظة / مفضلة": "⭐ Note / favorite", "English / العربية": "English / العربية", "أكبر التطبيقات": "Largest apps", "المساحة حسب النوع": "Space by type", "حجم التطبيق": "App size", "بياناتك وذاكرته المؤقتة": "Your data and cache", "أكبر تطبيق": "Largest app", "الذاكرة": "Memory", "المعالج": "CPU", "توقف بخطأ: ": "Failed: ", "ملاحظة (اتركها فارغة للحذف)": "Note (empty to delete)", "سجل الحذف: حدد لإعادة التثبيت": "Removal history: select to reinstall", "إعادة التثبيت": "Reinstall", "التحديثات المتاحة": "Available updates", "تحديث المحدد": "Update selected", "قد يحدّث dnf اعتماديات أيضاً:\n": "dnf may also update dependencies:\n", "بقايا محتملة: تأكد قبل التحديد": "Possible leftovers: check before selecting", "نقل إلى المهملات": "Move to trash", "حدد لعكس الحالة (▶ مفعّل، ⏸ معطّل)": "Select to toggle (▶ on, ⏸ off)", "حدد خدمات من تبويب السيرفرات أولاً.": "Select services in the Servers tab first.", "اسم المجموعة": "Group name", "اختر المجموعات": "Choose groups"}
try:
    LANG = json.load(open(os.path.join(GLib.get_user_config_dir(), "appdeck.json"))).get("lang", "ar")
except Exception:
    LANG = "ar"
def tr(t):
    return EN.get(t, t) if LANG == "en" else t

HOME = os.path.expanduser("~")
CACHE = os.path.join(GLib.get_user_config_dir(), "appdeck-ports.json")
CRITICAL = re.compile(r"^(kernel.*|systemd.*|glibc.*|dnf.*|rpm.*|sudo|bash|grub2.*|shim.*|"
                      r"gnome-shell|gdm|plasma-desktop|plasma-workspace|sddm|NetworkManager|polkit|python3)$")
SERVERS = re.compile(r"httpd|nginx|maria|mysql|postgres|redis|valkey|mongo|docker|podman|sshd|php|"
                     r"tomcat|jenkins|ollama|smb|nfs|vsftpd|rabbit|elastic|grafana|prometheus|memcached|cockpit")

def run(*cmd):
    if not shutil.which(cmd[0]):
        return 127, ""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=600,
                           env={**os.environ, "LC_ALL": "C.UTF-8"})
        return p.returncode, p.stdout + (p.stderr if p.returncode else "")
    except Exception as e:
        return 1, str(e)

def lines(*cmd):
    code, out = run(*cmd)
    return out.splitlines() if code == 0 else []

def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.1f} {u}" if n else "—"
        n /= 1024

def day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t)) if t else "—"

def du(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    out = run("du", "-sb", path)[1].split()
    nums = [x for x in out if x.isdigit()]
    return int(nums[-1]) if nums else 0

def mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0

def owners():
    d = {}
    for l in lines("rpm", "-qa", "--qf", r"[%{FILENAMES}\t%{=NAME}\n]"):
        f, _, n = l.partition("\t")
        d[f] = n
    return d

def num(x):
    return int(x) if x.isdigit() else 0  # rpm قد يعيد (none)

def app(name, kind, size, date, info, key):
    return dict(name=name, kind=kind, size=size, date=date, info=info, key=key)

def scan_apps():
    global OWN
    OWN = own = owners()
    out = []
    gui = {n for f, n in own.items() if f.startswith("/usr/share/applications/") and f.endswith(".desktop")}
    user = {l.strip() for l in lines("dnf", "repoquery", "--userinstalled", "--qf", "%{name}\n")}
    for l in lines("rpm", "-qa", "--qf", r"%{NAME}\t%{SIZE}\t%{INSTALLTIME}\t%{VERSION}\t%{VENDOR}\n"):
        n, s, t, v, vendor = (l.split("\t") + [""] * 5)[:5]
        kind = tr("تطبيق RPM") if n in gui else tr("حزمة ثبتّها") if n in user else tr("حزمة نظام")
        out.append(app(n, kind, num(s), num(t), f"{v} · {vendor}", ("rpm", n)))
    for scope in ("system", "user"):
        base = "/var/lib/flatpak" if scope == "system" else HOME + "/.local/share/flatpak"
        for l in lines("flatpak", "list", "--app", f"--{scope}", "--columns=name,application,size,version"):
            n, i, s, v = (l.split("\t") + [""] * 4)[:4]
            m = re.match(r"([\d.,]+)\s*([kMG]?)B", s.replace("\xa0", " "))
            size = float(m[1].replace(",", ".")) * {"": 1, "k": 1e3, "M": 1e6, "G": 1e9}[m[2]] if m else 0
            out.append(app(n, "Flatpak", int(size), int(mtime(f"{base}/app/{i}")), f"{v} · {i}", ("flatpak", i, scope)))
    for l in lines("snap", "list")[1:]:
        n, v, rev = l.split()[:3]
        f = f"/var/lib/snapd/snaps/{n}_{rev}.snap"
        out.append(app(n, "Snap", du(f) if os.path.exists(f) else 0, int(mtime(f)), v, ("snap", n)))
    seen = set()
    def manual(path, kind, name=None):
        if path in seen or path in own or not os.path.exists(path):
            return
        seen.add(path)
        out.append(app(name or os.path.basename(path), kind, du(path), int(mtime(path)), path, ("file", path)))
    for d in (HOME + "/.local/share/applications", "/usr/local/share/applications", "/usr/share/applications"):
        for f in glob.glob(d + "/*.desktop"):
            try:
                text = open(f, errors="ignore").read()
            except OSError:
                continue
            m = re.search(r"^Name=(.*)$", text, re.M)
            if "X-Flatpak" not in text and "NoDisplay=true" not in text:
                manual(f, tr("اختصار يدوي (الحجم للاختصار فقط)"), m[1] if m else None)
    for d in ("", "/Applications", "/Downloads", "/Desktop", "/.local/bin"):
        for f in glob.glob(HOME + d + "/*"):
            if f.lower().endswith(".appimage"):
                manual(f, "AppImage")
    for f in glob.glob("/opt/*"):
        if not any(o.startswith(f + "/") for o in own):
            manual(f, tr("مجلد في /opt"))
    for f in glob.glob("/usr/local/bin/*"):
        manual(f, tr("برنامج يدوي"))
    return out

def scan_servers(root=False):
    try:
        cache = json.load(open(CACHE))
    except Exception:
        cache = {}
    ports, procs = {}, {}
    cmd = (["pkexec", shutil.which("ss") or "/usr/sbin/ss"] if root else ["ss"]) + ["-tulpnH"]
    for l in lines(*cmd):
        col = l.split()
        port = col[4].rsplit(":", 1)[-1] + "/" + col[0] + ("" if col[4].startswith(("127.", "[::1]")) else " 🌐")
        found = re.findall(r'\("([^"]+)",pid=(\d+)', l)
        for pname, pid in found:
            try:
                units = re.findall(r"([^/\n]+\.service)", open(f"/proc/{pid}/cgroup").read())
            except OSError:
                units = []
            if units and not units[-1].startswith("user@"):
                ports.setdefault(units[-1], set()).add(port)
            else:
                procs.setdefault((pname, int(pid)), set()).add(port)
        if not found:
            procs.setdefault((tr("غير معروف (اضغط كشف المنافذ)"), 0), set()).add(port)
    out = []
    for scope in ("system", "user"):
        flag = "--" + scope
        state = {c[0]: c[2] for c in (l.split() for l in lines("systemctl", flag, "list-units", "--type=service",
                 "--all", "--plain", "--no-legend")) if len(c) > 2}
        for l in lines("systemctl", flag, "list-unit-files", "--type=service", "--no-legend"):
            u, boot = l.split()[:2]
            if "@." in u:
                continue
            now = ", ".join(sorted(ports.get(u, ())))
            if now:
                cache[u] = now
            custom = os.path.isfile(f"/etc/systemd/system/{u}") or os.path.isfile(f"{HOME}/.config/systemd/user/{u}")
            out.append(dict(name=u, kind=tr("خدمة ") + (tr("النظام") if scope == "system" else tr("المستخدم")),
                state=tr("يعمل") if state.get(u) == "active" else tr("متوقف"), boot=boot,
                ports=now or (f"{tr('سابقاً')}: {cache[u]}" if u in cache else ""),
                main=bool(now or u in cache or custom or SERVERS.search(u)), key=("unit", u, flag)))
    for engine in ("docker", "podman"):
        for l in lines(engine, "ps", "-a", "--format", "{{.Names}}\t{{.State}}\t{{.Ports}}"):
            n, s, p = (l.split("\t") + ["", ""])[:3]
            out.append(dict(name=n, kind=tr("حاوية ") + engine, state=tr("يعمل") if s == "running" else tr("متوقف"),
                            boot="", ports=p, main=True, key=("box", n, engine)))
    for (n, pid), p in procs.items():
        out.append(dict(name=f"{n} (PID {pid})" if pid else n, kind=tr("عملية"), state=tr("يعمل"), boot="",
                        ports=", ".join(sorted(p)), main=True, key=("proc", pid)))
    try:
        json.dump(cache, open(CACHE, "w"))
    except OSError:
        pass
    return out

CSS = b"""
* { font-family: "Cairo", "Noto Sans Arabic", "Cantarell"; }
button { padding: 7px 14px; font-weight: 600; }
button:hover { box-shadow: 0 2px 8px alpha(@theme_selected_bg_color,.4); }
stackswitcher button:checked { background: @theme_selected_bg_color; color: white; }
.card { border-radius: 12px; padding: 14px; border: 1px solid alpha(@theme_fg_color,.12); background: @theme_base_color; }
.title { font-size: 17px; font-weight: bold; }
.dim { opacity: .65; }
treeview.view { padding: 7px 4px; }
button { border-radius: 8px; }
"""
DESKTOPS = ["/usr/share/applications", "/usr/local/share/applications", HOME + "/.local/share/applications",
            "/var/lib/flatpak/exports/share/applications", HOME + "/.local/share/flatpak/exports/share/applications",
            "/var/lib/snapd/desktop/applications"]

def desktop_info(f):
    try:
        t = open(f, errors="ignore").read().split("\n[Desktop Action")[0]
    except OSError:
        return {}
    return dict(re.findall(r"^(Name|Icon|Comment|Exec)=(.*)$", t, re.M), file=f)

def enrich_apps(rows):
    files, pk = [f for d in DESKTOPS for f in glob.glob(d + "/*.desktop")], {}
    for f, n in OWN.items():
        pk.setdefault(n, []).append(f)
    for r in rows:
        kind, key = r["key"][:2]
        mine = pk.get(key, []) if kind == "rpm" else []
        if kind == "rpm":
            found = [f for f in mine if f in files]
        elif kind == "flatpak":
            found = [f for f in files if f.endswith(f"/{key}.desktop")]
        elif kind == "snap":
            found = [f for f in files if os.path.basename(f).startswith(key + "_")]
        else:
            found = [key] if key.endswith(".desktop") else []
        d = desktop_info(found[0]) if found else {}
        r["desktop"] = d
        r["icon"] = d.get("Icon") or ("package-x-generic" if kind != "file" else "application-x-executable")
        if kind == "rpm":
            guess = [f"/usr/bin/{key}", f"/usr/sbin/{key}", f"/usr/share/{key}", f"/usr/lib64/{key}"]
            r["path"] = next((g for g in guess if g in mine), d.get("file") or (mine[0] if mine else ""))
        elif kind == "flatpak":
            base = "/var/lib/flatpak" if r["key"][2] == "system" else HOME + "/.local/share/flatpak"
            r["path"] = f"{base}/app/{key}"
        else:
            r["path"] = f"/snap/{key}" if kind == "snap" else key
    return rows

def details(r):
    kind, key = r["key"][:2]
    info, path = [], r.get("path", "")
    if kind == "rpm":
        info = [run("rpm", "-qi", key)[1]]
    elif kind == "flatpak":
        info = [run("flatpak", "info", key)[1]]
    elif kind == "snap":
        info = [run("snap", "info", key)[1]]
    elif kind == "unit":
        out = run("systemctl", r["key"][2], "show", key, "-p",
                  "Description,FragmentPath,MainPID,MemoryCurrent,ActiveEnterTimestamp,User")[1]
        v = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
        path = v.get("FragmentPath", "")
        mem = v.get("MemoryCurrent", "")
        info = [v.get("Description", ""), tr("الذاكرة: ") + human(int(mem) if mem.isdigit() else 0),
                tr("رقم العملية: ") + v.get("MainPID", ""), tr("يعمل منذ: ") + v.get("ActiveEnterTimestamp", "")]
    elif kind == "proc" and key:
        try:
            path = os.readlink(f"/proc/{key}/exe")
        except OSError:
            path = ""
        try:
            info = [open(f"/proc/{key}/cmdline").read().replace("\0", " "),
                    *[l for l in open(f"/proc/{key}/status") if l.startswith("VmRSS")]]
        except OSError:
            pass
    elif kind == "box":
        info = [run(r["key"][2], "inspect", "-f", tr("الصورة: {{.Config.Image}}\nأنشئت: {{.Created}}"), key)[1]]
    comment = r.get("desktop", {}).get("Comment", "")
    return path, "\n".join(x.strip() for x in [comment, *info] if x.strip())

def icon(name, size):
    theme = Gtk.IconTheme.get_default()
    try:
        if name.startswith("/"):
            return GdkPixbuf.Pixbuf.new_from_file_at_size(name, size, size)
        return theme.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
    except GLib.Error:
        return theme.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)

def server_icon(r):
    base = re.sub(r"(\.service| \(PID.*)$", "", r["name"])
    theme = Gtk.IconTheme.get_default()
    for n in (base, base.split("-")[0]):
        if theme.has_icon(n):
            return n
    return "network-server"

def button(label, fn, style=None):
    b = Gtk.Button(label=label)
    b.connect("clicked", lambda *_: fn())
    if style:
        b.get_style_context().add_class(style)
    return b

class Table(Gtk.Box):
    def __init__(self, win, heads, buttons):
        super().__init__(orientation=1, spacing=8, border_width=10)
        self.rows, self.checked, self.shown = [], set(), lambda r: True
        self.top = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry(placeholder_text=tr("بحث بالاسم أو النوع أو المنفذ…"))
        self.search.connect("search-changed", lambda *_: self.fill())
        self.top.pack_start(self.search, True, True, 0)
        self.top.pack_start(button(tr("تحديد الظاهر"), self.check_all), False, False, 0)
        # محدد، أيقونة، النصوص، ثم الحجم والتاريخ للترتيب ورقم الصف
        n = len(heads)
        self.store = Gtk.ListStore(bool, GdkPixbuf.Pixbuf, *([str] * n), float, float, int)
        self.view = Gtk.TreeView(model=self.store)
        tick = Gtk.CellRendererToggle()
        tick.connect("toggled", self.toggle)
        self.view.append_column(Gtk.TreeViewColumn("✓", tick, active=0))
        for i, h in enumerate(heads):
            c = Gtk.TreeViewColumn(h)
            if i == 0:
                pix = Gtk.CellRendererPixbuf(xpad=6)
                c.pack_start(pix, False)
                c.add_attribute(pix, "pixbuf", 1)
            text = Gtk.CellRendererText(ellipsize=3)
            c.pack_start(text, True)
            c.add_attribute(text, "text", i + 2)
            c.set_resizable(True)
            c.set_expand(i == 0)
            c.set_min_width(180 if i == 0 else 95)
            c.set_sort_column_id(n + 2 if h == tr("الحجم") else n + 3 if h == tr("التاريخ") else i + 2)
            self.view.append_column(c)
        self.view.get_selection().connect("changed", lambda s: win.show_details(self.current()))
        scroll = Gtk.ScrolledWindow()
        scroll.add(self.view)
        bar = Gtk.FlowBox(selection_mode=0, max_children_per_line=12)
        for b in buttons:
            bar.add(button(*b))
        self.status = Gtk.Label(xalign=0)
        for w, grow in ((self.top, False), (scroll, True), (bar, False), (self.status, False)):
            self.pack_start(w, grow, grow, 0)

    def fill(self):
        q = self.search.get_text().lower()
        self.store.clear()
        total = 0
        for i, r in enumerate(self.rows):
            if self.shown(r) and q in " ".join(r["cells"]).lower():
                self.store.append([r["key"] in self.checked, icon(r["icon"], 28), *r["cells"],
                                   r.get("size", 0), r.get("date", 0), i])
                total += r.get("size", 0)
        self.total = f"{tr('المعروض')}: {len(self.store)}" + (f" · {tr('الحجم')}: {human(total)}" if total else "")
        self.count()

    def count(self):
        self.status.set_text(f"{getattr(self, 'total', '')} · {tr('المحدد')}: {len(self.checked)}")

    def toggle(self, _, path):
        # المسار يخص النموذج المعروض بعد الترتيب
        row = self.store[path]
        row[0] = not row[0]
        (self.checked.add if row[0] else self.checked.discard)(self.rows[row[-1]]["key"])
        self.count()

    def check_all(self):
        on = not all(row[0] for row in self.store)
        for row in self.store:
            row[0] = on
            (self.checked.add if on else self.checked.discard)(self.rows[row[-1]]["key"])
        self.count()

    def current(self):
        model, it = self.view.get_selection().get_selected()
        return self.rows[model[it][-1]] if it else None

    def targets(self):
        # المؤشَّر عليها، وإلا الصف المختار
        picked = [r for r in self.rows if r["key"] in self.checked]
        return picked or ([self.current()] if self.current() else [])

class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title="Rasid")
        self.set_default_size(1250, 750)
        self.picked, self.path = None, ""
        self.apps = Table(self, [tr("الاسم"), tr("النوع"), tr("الحجم"), tr("التاريخ")], [
            (tr("إلغاء تثبيت المحدد"), self.remove, "destructive-action"), (tr("تصدير CSV"), self.export),
            (tr("تحديث"), self.load_apps)])
        self.kinds = Gtk.ComboBoxText()
        for k in (tr("التطبيقات وما ثبتّه"), tr("كل شيء"), tr("تطبيق RPM"), tr("حزمة ثبتّها"), "Flatpak", "Snap", "AppImage"):
            self.kinds.append_text(k)
        self.kinds.set_active(0)
        self.kinds.connect("changed", lambda *_: self.apps.fill())
        self.apps.top.pack_start(self.kinds, False, False, 0)
        def shown(r):
            k = self.kinds.get_active_text()
            return r["kind"] != tr("حزمة نظام") if self.kinds.get_active() == 0 else k in (tr("كل شيء"), r["kind"])
        self.apps.shown = shown
        self.srv = Table(self, [tr("الاسم"), tr("النوع"), tr("الحالة"), tr("مع الإقلاع"), tr("المنافذ")], [
            (tr("▶ تشغيل"), lambda: self.control("start"), "suggested-action"),
            (tr("■ إيقاف"), lambda: self.control("stop")), (tr("↻ إعادة تشغيل"), lambda: self.control("restart")),
            (tr("تفعيل مع الإقلاع"), lambda: self.control("enable")),
            (tr("تعطيل مع الإقلاع"), lambda: self.control("disable")),
            (tr("إلغاء التثبيت"), self.remove, "destructive-action"),
            (tr("كشف كل المنافذ"), lambda: self.load_servers(True)), (tr("تحديث"), self.load_servers)])
        self.all = Gtk.CheckButton(label=tr("كل الخدمات"))
        self.all.connect("toggled", lambda *_: self.srv.fill())
        self.srv.top.pack_start(self.all, False, False, 0)
        self.srv.shown = lambda r: self.all.get_active() or r["main"]

        self.tabs = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.tabs.add_titled(self.apps, "apps", tr("البرامج"))
        self.tabs.add_titled(self.srv, "srv", tr("السيرفرات"))
        self.tabs.connect("notify::visible-child", lambda *_: self.show_details(getattr(self.tabs.get_visible_child(), "current", lambda: None)()))
        head = Gtk.HeaderBar(show_close_button=True)
        head.set_custom_title(Gtk.StackSwitcher(stack=self.tabs))
        dark = Gtk.ToggleButton(label="🌙")
        dark.connect("toggled", lambda b: Gtk.Settings.get_default().set_property(
            "gtk-application-prefer-dark-theme", b.get_active()))
        head.pack_end(dark)
        self.set_titlebar(head)

        side = Gtk.Box(orientation=1, spacing=10, border_width=10)
        side.get_style_context().add_class("card")
        self.big = Gtk.Image()
        self.name = Gtk.Label(wrap=True, max_width_chars=26)
        self.name.get_style_context().add_class("title")
        self.text = Gtk.Label(wrap=True, selectable=True, xalign=0, yalign=0, max_width_chars=34)
        self.text.set_line_wrap_mode(2)
        scroll = Gtk.ScrolledWindow()
        scroll.add(self.text)
        side.pack_start(self.big, False, False, 6)
        side.pack_start(self.name, False, False, 0)
        side.pack_start(scroll, True, True, 0)
        for label, fn in ((tr("📂 فتح الموقع"), self.reveal), (tr("🚀 تشغيل التطبيق"), self.launch),
                          (tr("🌐 فتح في المتصفح"), self.browse), (tr("📜 عرض السجل"), self.logs)):
            side.pack_start(button(label, fn), False, False, 0)
        pane = Gtk.Paned()
        pane.pack1(self.tabs, True, False)
        pane.pack2(side, False, False)
        side.set_size_request(310, -1)
        self.add(pane)
        self.show_details(None)
        self.load_apps()
        self.load_servers()

    def bg(self, work, done):
        def job():
            try:
                res = work()
            except Exception as e:
                GLib.idle_add(self.message, f"{tr('خطأ')}: {e}")
            else:
                GLib.idle_add(lambda: done(res) and False)
        threading.Thread(target=job, daemon=True).start()

    def message(self, text, ask=False):
        d = Gtk.Dialog(title="Rasid", transient_for=self, modal=True)
        d.set_default_size(620, 300)
        if ask:
            d.add_button(tr("إلغاء"), Gtk.ResponseType.CANCEL)
        d.add_button(tr("موافق"), Gtk.ResponseType.OK)
        label = Gtk.Label(label=text, wrap=True, selectable=True, margin=12)
        sc = Gtk.ScrolledWindow()
        sc.add(label)
        d.get_content_area().pack_start(sc, True, True, 0)
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        return ok

    def show_details(self, r):
        self.picked, self.path = r, ""
        self.big.set_from_pixbuf(icon(r["icon"] if r else "system-search", 96))
        self.name.set_text(r["name"] if r else tr("اختر عنصراً لعرض تفاصيله"))
        self.text.set_text(tr("جارٍ التحميل…") if r else "")
        if not r:
            return
        def done(res):
            if self.picked is r:  # تجاهل نتيجة اختيار قديم
                self.path = res[0]
                self.text.set_text(f"{tr('المسار')}:\n{res[0] or tr('غير متوفر')}\n\n{res[1]}")
        self.bg(lambda: details(r), done)

    def reveal(self):
        if os.path.exists(self.path):
            d = self.path if os.path.isdir(self.path) else os.path.dirname(self.path)
            Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(d).get_uri(), None)
        else:
            self.message(tr("لا يوجد مسار متاح."))

    def launch(self):
        f = (self.picked or {}).get("desktop", {}).get("file")
        info = Gio.DesktopAppInfo.new_from_filename(f) if f else None
        if info:
            info.launch([], None)
        else:
            self.message(tr("هذا العنصر ليس له مشغّل رسومي."))

    def browse(self):
        m = re.search(r"(\d+)/tcp", (self.picked or {}).get("ports", ""))
        if m:
            Gio.AppInfo.launch_default_for_uri(f"http://localhost:{m[1]}", None)
        else:
            self.message(tr("لا يوجد منفذ TCP معروف لهذا العنصر."))

    def logs(self):
        r = self.picked
        if not r or r["key"][0] not in ("unit", "box"):
            return self.message(tr("السجل متاح للخدمات والحاويات."))
        kind, name, x = r["key"]
        cmd = ["journalctl", x, "-u", name, "-n", "150", "--no-pager"] if kind == "unit" else [x, "logs", "--tail", "150", name]
        def done(res):
            self.message(res or tr("السجل فارغ"))
        self.bg(lambda: subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout, done)

    def export(self):
        path = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or HOME,
                            f"rasid-{day(time.time())}.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow([tr("الاسم"), tr("النوع"), tr("الحجم"), tr("التاريخ"), tr("المسار")])
            w.writerows(r["cells"] + [r["path"]] for r in self.apps.rows if self.apps.shown(r))
        self.message(tr("حُفظ في:\n") + path)

    def load(self, table, work, cells):
        table.status.set_text(tr("جارٍ الفحص…"))
        def done(rows):
            table.rows = [{**r, "cells": cells(r)} for r in rows]
            table.checked &= {r["key"] for r in rows}
            table.fill()
        self.bg(work, done)

    def load_apps(self):
        self.load(self.apps, lambda: enrich_apps(scan_apps()),
                  lambda r: [r["name"], r["kind"], human(r["size"]), day(r["date"])])

    def load_servers(self, root=False):
        def work():
            rows = scan_servers(root)
            for r in rows:
                r["icon"] = server_icon(r)
            return rows
        self.load(self.srv, work, lambda r: [r["name"], r["kind"], r["state"], r["boot"], r["ports"]])

    def steps(self, cmds, after):
        def work():
            return [o[-600:] for c, o in (run(*cmd) for cmd in cmds) if c]
        def done(errors):
            if errors:
                self.message(tr("لم تنجح بعض العمليات:\n") + "\n".join(errors))
            after()
        self.bg(work, done)

    def remove(self):
        table = self.tabs.get_visible_child()
        after = self.load_apps if table is self.apps else self.load_servers
        rows = table.targets()
        if not rows:
            return
        def plan():
            rpms, cmds, trash, skipped = [], [], [], []
            for r in rows:
                kind, key, *x = r["key"]
                if kind == "unit":
                    path = run("systemctl", x[0], "show", "-p", "FragmentPath", "--value", key)[1].strip()
                    code, pkg = run("rpm", "-qf", "--qf", r"%{NAME}\n", path)
                    kind, key = ("rpm", pkg.split()[0]) if code == 0 and pkg else ("manual", key)
                if kind == "rpm" and not CRITICAL.match(key):
                    rpms.append(key)
                elif kind == "flatpak":
                    cmds.append(["flatpak", "uninstall", "-y", f"--{x[0]}", key])
                elif kind == "snap":
                    cmds.append(["pkexec", "snap", "remove", key])
                elif kind == "box":
                    cmds.append([x[0], "rm", "-f", key])
                elif kind == "file" and key.startswith(HOME + "/"):
                    trash.append(key)
                else:
                    skipped.append(r["name"])
            rpms = sorted(set(rpms))
            preview = run("pkexec", "dnf", "remove", "--assumeno", *rpms)[1] if rpms else ""
            return rpms, cmds, trash, skipped, preview
        def confirm(res):
            rpms, cmds, trash, skipped, preview = res
            if rpms and not ("Is this ok" in preview or "Operation aborted" in preview):
                return self.message(tr("تعذر تجهيز الحذف:\n") + preview)
            if not (rpms or cmds or trash):
                return self.message(tr("لا يمكن حذف المحدد تلقائياً (حزم أساسية أو تثبيت يدوي):\n") + "\n".join(skipped))
            text = "\n".join([tr("سيُنفذ التالي:"), *[" ".join(c) for c in cmds],
                              *[tr("إلى المهملات: ") + p for p in trash],
                              *([tr("تم تخطي: ") + tr("، ").join(skipped)] if skipped else []), preview])
            if not self.message(text, True):
                return
            for p in trash:
                try:
                    Gio.File.new_for_path(p).trash(None)
                except GLib.Error as e:
                    self.message(str(e))
            if rpms:
                cmds.append(["pkexec", "dnf", "remove", "-y", *rpms])
            table.checked.clear()
            self.steps(cmds, after)
        self.bg(plan, confirm)

    def control(self, verb):
        rows = self.srv.targets()
        if verb in ("stop", "disable", "restart"):
            rows = [r for r in rows if not re.match(r"(systemd|dbus|gdm|sddm|NetworkManager|polkit)", r["name"])]
        groups, cmds, pids = {}, [], []
        for r in rows:
            kind, name, *x = r["key"]
            if kind == "unit":
                groups.setdefault(x[0], []).append(name)
            elif kind == "box" and verb in ("start", "stop", "restart"):
                cmds.append([x[0], verb, name])
            elif kind == "proc" and verb == "stop" and name:
                pids.append(name)
        cmds += [["systemctl", scope, verb, *names] for scope, names in groups.items()]
        if not (cmds or pids):
            return self.message(tr("لا يوجد عنصر مناسب لهذا الأمر (الخدمات الأساسية محمية)."))
        names = "\n".join(r["name"] for r in rows)
        if len(rows) > 1 or pids:
            if not self.message(f"{tr('تنفيذ')} «{verb}» {tr('على')}:\n{names}", True):
                return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError as e:
                self.message(str(e))
        self.steps(cmds, self.load_servers)
STORE = os.path.join(GLib.get_user_config_dir(), "appdeck.json")
def stored():
    try:
        return json.load(open(STORE))
    except Exception:
        return {}
def keep(k, v):
    d = stored(); d[k] = v
    json.dump(d, open(STORE, "w"), ensure_ascii=False)

COLORS = [(.21,.52,.89), (.18,.76,.49), (.96,.62,.04), (.6,.35,.7), (.88,.11,.14), (.1,.7,.75)]
def bars(data):
    """أشرطة أفقية: (الاسم، القيمة، النص)"""
    box = Gtk.Box(orientation=1, spacing=4)
    top = max([v for _, v, _ in data] or [1]) or 1
    for i, (name, value, text) in enumerate(data):
        box.pack_start(Gtk.Label(label=f"{name} · {text}", xalign=0, ellipsize=3), False, False, 0)
        a = Gtk.DrawingArea(); a.set_size_request(-1, 10)
        def draw(w, cr, part=value / top, c=COLORS[i % 6]):
            width = w.get_allocated_width()
            cr.set_source_rgba(*c, .18); cr.rectangle(0, 0, width, 10); cr.fill()
            cr.set_source_rgb(*c); cr.rectangle(0, 0, width * part, 10); cr.fill()
        a.connect("draw", draw)
        box.pack_start(a, False, False, 0)
    box.show_all()
    return box

def pick(win, title, items, ok=tr("تنفيذ")):
    d = Gtk.Dialog(title=title, transient_for=win, modal=True)
    d.set_default_size(560, 460)
    d.add_button(tr("إلغاء"), 0); d.add_button(ok, 1)
    box = Gtk.Box(orientation=1, border_width=12, spacing=4)
    checks = [(Gtk.CheckButton(label=l), v) for l, v in items]
    for c, _ in checks:
        box.pack_start(c, False, False, 0)
    if not items:
        box.add(Gtk.Label(label=tr("لا توجد عناصر")))
    s = Gtk.ScrolledWindow(); s.add(box)
    d.get_content_area().pack_start(s, True, True, 0); d.show_all()
    res = [v for c, v in checks if c.get_active()] if d.run() == 1 else []
    d.destroy()
    return res

def ask_text(win, title, value=""):
    d = Gtk.Dialog(title=title, transient_for=win, modal=True)
    d.add_button(tr("إلغاء"), 0); d.add_button(tr("حفظ"), 1)
    e = Gtk.Entry(text=value, margin=12, width_chars=40)
    d.get_content_area().add(e); d.show_all()
    res = e.get_text() if d.run() == 1 else None
    d.destroy()
    return res

def user_data(r):
    names = {r["key"][1], r["name"], r["name"].lower()}
    paths = [f"{HOME}/{b}/{n}" for b in (".config", ".cache", ".local/share", ".var/app") for n in names]
    return sum(du(p) for p in set(paths) if os.path.isdir(p))

def usage(r):
    kind, key = r["key"][:2]
    if kind == "unit":
        out = run("systemctl", r["key"][2], "show", key, "-p", "MemoryCurrent,CPUUsageNSec")[1]
        v = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
        num_ = lambda k: int(v[k]) if v.get(k, "").isdigit() else 0
        return num_("MemoryCurrent"), num_("CPUUsageNSec") / 1e9
    try:
        f = open(f"/proc/{key}/stat").read().rsplit(")", 1)[1].split()
        return int(f[21]) * os.sysconf("SC_PAGE_SIZE"), (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError):
        return 0, 0

class Pro(Win):
    def __init__(self):
        self.failed, self.chart, self.hist = None, None, []
        super().__init__()
        dash = Gtk.Box(orientation=1, spacing=10, border_width=16)
        flow = Gtk.FlowBox(selection_mode=0, max_children_per_line=4)
        for label, fn in ((tr("⬆ التحديثات"), self.updates), (tr("🧹 بقايا التطبيقات"), self.leftovers),
                (tr("⏻ بدء التشغيل"), self.autostart), (tr("🕘 سجل العمليات"), self.history),
                (tr("➕ مجموعة من المحدد"), self.new_group), (tr("▶ تشغيل مجموعة"), lambda: self.group("start")),
                (tr("■ إيقاف مجموعة"), lambda: self.group("stop"))):
            flow.add(button(label, fn))
        self.graphs = Gtk.Box(orientation=1, spacing=18)
        s = Gtk.ScrolledWindow(); s.add(self.graphs)
        dash.pack_start(flow, False, False, 0); dash.pack_start(s, True, True, 0)
        self.tabs.add_titled(dash, "dash", tr("لوحة التحكم")); dash.show_all()
        side = self.big.get_parent()
        self.stats = Gtk.Box(orientation=1)
        side.pack_start(self.stats, False, False, 0)
        side.pack_start(button(tr("⭐ ملاحظة / مفضلة"), self.note), False, False, 0)
        side.pack_start(button(tr("English / العربية"), self.language), False, False, 0)
        GLib.timeout_add_seconds(3, self.tick)
        GLib.timeout_add_seconds(20, self.watch)

    def load(self, table, work, cells):
        notes = stored().get("notes", {})
        def marked(r):
            c = cells(r)
            if r["name"] in notes:
                c[0] = "★ " + c[0]
            return c
        def sorted_work():
            return sorted(work(), key=lambda r: (r["name"] not in notes, r["name"].lower()))
        table.status.set_text(tr("جارٍ الفحص…"))
        def done(rows):
            table.rows = [{**r, "cells": marked(r)} for r in rows]
            table.checked &= {r["key"] for r in rows}
            table.fill(); self.dashboard()
        self.bg(sorted_work, done)

    def dashboard(self):
        for w in self.graphs.get_children():
            w.destroy()
        rows = self.apps.rows
        big = sorted(rows, key=lambda r: -r["size"])[:8]
        kinds = {}
        for r in rows:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + r["size"]
        up = sum(r["state"] == tr("يعمل") for r in self.srv.rows)
        for title, data in (
                (tr("أكبر التطبيقات"), [(r["name"], r["size"], human(r["size"])) for r in big]),
                (tr("المساحة حسب النوع"), [(k, v, human(v)) for k, v in kinds.items() if v]),
                (tr("السيرفرات"), [(tr("يعمل"), up, str(up)), (tr("متوقف"), len(self.srv.rows) - up, str(len(self.srv.rows) - up))])):
            head = Gtk.Label(label=title, xalign=0); head.get_style_context().add_class("title")
            self.graphs.pack_start(head, False, False, 0)
            self.graphs.pack_start(bars(data), False, False, 0)
        self.graphs.show_all()

    def show_details(self, r):
        super().show_details(r)
        if not hasattr(self, "stats"):
            return
        self.hist, self.chart = [], None
        for w in self.stats.get_children():
            w.destroy()
        if not r:
            return
        note = stored().get("notes", {}).get(r["name"])
        if note:
            self.stats.add(Gtk.Label(label="★ " + note, wrap=True, max_width_chars=30))
        if "size" in r:
            def done(extra):
                if self.picked is r:
                    big = max((x["size"] for x in self.apps.rows), default=0)
                    self.stats.add(bars([(tr("حجم التطبيق"), r["size"], human(r["size"])),
                        (tr("بياناتك وذاكرته المؤقتة"), extra, human(extra)), (tr("أكبر تطبيق"), big, human(big))]))
            self.bg(lambda: user_data(r), done)
        elif r["key"][0] in ("unit", "proc"):
            self.chart = Gtk.DrawingArea(); self.chart.set_size_request(-1, 70)
            self.chart.connect("draw", self.draw_live)
            self.live = Gtk.Label(label="…")
            self.stats.add(self.live); self.stats.add(self.chart)
        self.stats.show_all()

    def draw_live(self, w, cr):
        width, top = w.get_allocated_width(), max([m for m, _ in self.hist] or [1]) or 1
        cr.set_source_rgb(*COLORS[0]); cr.set_line_width(2)
        for i, (m, _) in enumerate(self.hist):
            cr.line_to(i * width / 39, 66 - 60 * m / top)
        cr.stroke()

    def tick(self):
        r = self.picked
        if r and self.chart:
            def done(v):
                if self.picked is r and self.chart:
                    cpu = max(0, v[1] - self.hist[-1][1]) / 3 * 100 if self.hist else 0
                    self.hist = (self.hist + [v])[-40:]
                    self.live.set_text(f"{tr('الذاكرة')} {human(v[0])} · {tr('المعالج')} {cpu:.1f}%")
                    self.chart.queue_draw()
            self.bg(lambda: usage(r), done)
        return True

    def watch(self):
        def done(now):
            if self.failed is not None and now - self.failed:
                note = Gio.Notification.new("Rasid")
                note.set_body(tr("توقف بخطأ: ") + ", ".join(now - self.failed))
                run("notify-send", "Rasid", tr("توقف بخطأ: ") + ", ".join(now - self.failed))
            self.failed = now
        self.bg(lambda: {l.split()[0] for s in ("--system", "--user")
            for l in lines("systemctl", s, "--failed", "--plain", "--no-legend")}, done)
        return True

    def note(self):
        if self.picked:
            notes, n = stored().get("notes", {}), self.picked["name"]
            text = ask_text(self, tr("ملاحظة (اتركها فارغة للحذف)"), notes.get(n, ""))
            if text is not None:
                notes[n] = text
                if not text:
                    del notes[n]
                keep("notes", notes); self.load_apps(); self.load_servers()

    def language(self):
        keep("lang", "ar" if LANG == "en" else "en")
        os.execv(sys.executable, [sys.executable, os.path.abspath(sys.argv[0])])

    def steps(self, cmds, after):
        log = stored().get("log", [])
        log += [[day(time.time()), c] for c in cmds]
        keep("log", log[-100:])
        super().steps(cmds, after)

    def history(self):
        items = [(f"{d}  {' '.join(c)}", c) for d, c in reversed(stored().get("log", []))
                 if "remove" in c or "uninstall" in c]
        cmds = []
        for c in pick(self, tr("سجل الحذف: حدد لإعادة التثبيت"), items, tr("إعادة التثبيت")):
            if "dnf" in c:
                cmds.append(["pkexec", "dnf", "install", "-y", *c[4:]])
            elif c[0] == "flatpak":
                cmds.append(["flatpak", "install", "-y", c[3], "flathub", c[-1]])
        if cmds:
            self.steps(cmds, self.load_apps)

    def updates(self):
        def work():
            code, out = run("dnf", "check-update", "-q")
            rpm = [l.split()[0] for l in out.splitlines() if code == 100 and len(l.split()) == 3]
            return [(n, ("rpm", n)) for n in rpm] + [(n, ("flatpak", n)) for n in
                    lines("flatpak", "remote-ls", "--updates", "--columns=application")]
        def done(items):
            chosen = pick(self, tr("التحديثات المتاحة"), items, tr("تحديث المحدد"))
            rpm = [n for k, n in chosen if k == "rpm"]
            cmds = [["pkexec", "dnf", "upgrade", "-y", *rpm]] if rpm else []
            cmds += [["flatpak", "update", "-y", n] for k, n in chosen if k == "flatpak"]
            if cmds and self.message(tr("قد يحدّث dnf اعتماديات أيضاً:\n") + "\n".join(n for _, n in chosen), True):
                self.steps(cmds, self.load_apps)
        self.bg(work, done)

    def leftovers(self):
        known = " ".join(f"{r['name']} {r['key'][1]}" for r in self.apps.rows).lower()
        def work():
            found = []
            for base in (".var/app", ".config", ".cache"):
                for p in glob.glob(f"{HOME}/{base}/*"):
                    if os.path.isdir(p) and os.path.basename(p).lower() not in known:
                        found.append((du(p), p))
            return [(f"{human(s)}  {p}", p) for s, p in sorted(found, reverse=True)[:60]]
        def done(items):
            chosen = pick(self, tr("بقايا محتملة: تأكد قبل التحديد"), items, tr("نقل إلى المهملات"))
            for p in chosen:
                try:
                    Gio.File.new_for_path(p).trash(None)
                except GLib.Error as e:
                    self.message(str(e))
        self.bg(work, done)

    def autostart(self):
        user, files = GLib.get_user_config_dir() + "/autostart", {}
        for d in ("/etc/xdg/autostart", user):
            for f in glob.glob(d + "/*.desktop"):
                files[os.path.basename(f)] = f
        off = lambda f: "\nHidden=true" in open(f, errors="ignore").read()
        items = [(f"{'⏸' if off(f) else '▶'} {n}", (n, f)) for n, f in sorted(files.items())]
        for name, f in pick(self, tr("حدد لعكس الحالة (▶ مفعّل، ⏸ معطّل)"), items):
            text = open(f, errors="ignore").read()
            text = text.replace("\nHidden=true", "") if off(f) else text.replace("[Desktop Entry]", "[Desktop Entry]\nHidden=true", 1)
            os.makedirs(user, exist_ok=True)
            open(f"{user}/{name}", "w").write(text)

    def new_group(self):
        units = [r["key"] for r in self.srv.targets() if r["key"][0] == "unit"]
        if not units:
            return self.message(tr("حدد خدمات من تبويب السيرفرات أولاً."))
        name = ask_text(self, tr("اسم المجموعة"))
        if name:
            keep("groups", {**stored().get("groups", {}), name: units})

    def group(self, verb):
        groups = stored().get("groups", {})
        cmds = [["systemctl", scope, verb, u] for n in pick(self, tr("اختر المجموعات"), [(n, n) for n in groups])
                for _, u, scope in groups[n]]
        if cmds:
            self.steps(cmds, self.load_servers)

import math, urllib.request, urllib.parse
def L(ar, en):
    return en if LANG == "en" else ar

CSS += b"""
.card { border-radius: 16px; padding: 16px; box-shadow: 0 2px 10px alpha(black,.08); }
.big { font-size: 24px; font-weight: 800; color: @theme_selected_bg_color; }
.tile { border-radius: 12px; padding: 10px; background: alpha(@theme_selected_bg_color,.09); }
.value { font-size: 15px; font-weight: 700; }
"""

def label(text, style=None, **kw):
    w = Gtk.Label(label=text, xalign=0, **kw)
    if style:
        w.get_style_context().add_class(style)
    return w

def card(title, child, style="card"):
    box = Gtk.Box(orientation=1, spacing=8)
    box.get_style_context().add_class(style)
    box.pack_start(label(title, "title" if style == "card" else "dim"), False, False, 0)
    box.pack_start(child, False, False, 0)
    return box

def tiles(data, per_row, style="tile", big="value"):
    g = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
    for i, (title, value) in enumerate(data):
        t = card(title, label(value, big, ellipsize=3), style)
        t.set_hexpand(True)
        g.attach(t, i % per_row, i // per_row, 1, 1)
    return g

def pill(cr, x, w):
    w = max(w, 8)
    cr.new_sub_path()
    cr.arc(x + w - 4, 4, 4, -math.pi / 2, math.pi / 2)
    cr.arc(x + 4, 4, 4, math.pi / 2, 3 * math.pi / 2)
    cr.close_path(); cr.fill()

def bars(data):
    box = Gtk.Box(orientation=1, spacing=6)
    top = max([v for _, v, _ in data] or [1]) or 1
    for i, (name, value, text) in enumerate(data):
        row = Gtk.Box(spacing=8)
        row.pack_start(label(name, ellipsize=3), True, True, 0)
        row.pack_end(label(text, "dim"), False, False, 0)
        a = Gtk.DrawingArea(); a.set_size_request(-1, 8)
        def draw(w, cr, part=value / top, c=COLORS[i % 6]):
            width = w.get_allocated_width()
            cr.set_source_rgba(*c, .15); pill(cr, 0, width)
            if part:
                cr.set_source_rgb(*c); pill(cr, 0, width * part)
        a.connect("draw", draw)
        box.pack_start(row, False, False, 0); box.pack_start(a, False, False, 0)
    return box

def donut(data):
    total = sum(v for _, v in data) or 1
    a = Gtk.DrawingArea(); a.set_size_request(180, 180)
    def draw(w, cr):
        x, start = w.get_allocated_width() / 2, -math.pi / 2
        cr.set_line_width(28)
        for i, (_, v) in enumerate(data):
            end = start + 2 * math.pi * v / total
            cr.set_source_rgb(*COLORS[i % 6]); cr.arc(x, 90, 70, start, end); cr.stroke()
            start = end
    a.connect("draw", draw)
    box = Gtk.Box(orientation=1, spacing=4)
    box.pack_start(a, False, False, 0)
    for i, (name, v) in enumerate(data):
        row = label("")
        c = "#%02x%02x%02x" % tuple(int(n * 255) for n in COLORS[i % 6])
        row.set_markup(f'<span foreground="{c}">●</span> {GLib.markup_escape_text(name)} · {human(v)} · {v * 100 / total:.0f}%')
        box.pack_start(row, False, False, 0)
    return box

WEB = {}
def online(r):
    """يرسل اسم التطبيق فقط إلى Flathub أو ويكيبيديا"""
    key = r["key"][1]
    if key in WEB:
        return WEB[key]
    def get(url):
        req = urllib.request.Request(url, headers={"User-Agent": "Rasid/4.0"})
        with urllib.request.urlopen(req, timeout=8) as f:
            return json.load(f)
    result = None
    if r["key"][0] == "flatpak":
        try:
            d = get("https://flathub.org/api/v2/appstream/" + urllib.parse.quote(key))
            text = re.sub("<[^>]+>", " ", d.get("description") or d.get("summary") or "")
            result = ("Flathub", " ".join(text.split())[:600], "https://flathub.org/apps/" + key)
        except Exception:
            pass
    name = urllib.parse.quote(r["name"].replace(" ", "_"))
    for lang in (() if result else ("ar", "en") if LANG == "ar" else ("en",)):
        for title in (name + "_(software)", name):
            try:
                d = get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}")
            except Exception:
                continue
            about = (d.get("description", "") + " " + d.get("extract", "")[:250]).lower()
            if d.get("type") == "standard" and re.search(r"software|application|program|browser|editor|برنامج|برمج|تطبيق|متصفح", about):
                result = (L("ويكيبيديا", "Wikipedia"), d["extract"][:600], d["content_urls"]["desktop"]["page"])
                break
        if result:
            break
    if result:
        WEB[key] = result
    return result

class Modern(Pro):
    def __init__(self):
        self.actions = None
        super().__init__()
        side = self.big.get_parent()
        buttons = [w for w in side.get_children() if isinstance(w, Gtk.Button)]
        self.actions, lang = buttons[:5], buttons[5]
        side.remove(lang); self.get_titlebar().pack_start(lang)
        view = self.text.get_parent()
        view.remove(self.text); side.remove(self.stats)
        body = Gtk.Box(orientation=1, spacing=12)
        self.web = Gtk.Box(orientation=1, spacing=6)
        for w in (self.stats, self.web, self.text):
            body.pack_start(w, False, False, 0)
        view.add(body); body.show_all()
        for b in self.actions:
            b.set_no_show_all(True); b.hide()
        side.set_size_request(350, -1)

    def show_details(self, r):
        super().show_details(r)
        if not self.actions:
            return
        for w in self.web.get_children():
            w.destroy()
        for b in self.actions:
            b.hide()
        if not r:
            return
        d, kind = r.get("desktop", {}), r["key"][0]
        show = [bool(r.get("path")) and os.path.exists(r["path"]) or kind == "unit",
                bool(d.get("Exec")) and "size" in r and "\nNoDisplay=true" not in open(d["file"], errors="ignore").read()
                and "\nTerminal=true" not in open(d["file"], errors="ignore").read(),
                bool(re.search(r"\d+/tcp", r.get("ports", ""))) and r["state"] == L("يعمل", "Running"),
                kind in ("unit", "box"), True]
        for b, ok in zip(self.actions, show):
            b.set_visible(ok)
        if "size" in r:
            sizes = [x["size"] for x in self.apps.rows]
            age = int((time.time() - r["date"]) / 86400) if r["date"] else None
            data = [(L("الحجم", "Size"), human(r["size"])),
                    (L("ترتيبه بالحجم", "Size rank"), f"{1 + sum(s > r['size'] for s in sizes)} / {len(sizes)}"),
                    (L("من مساحة التطبيقات", "Share of apps"), f"{r['size'] * 100 / (sum(sizes) or 1):.1f}%"),
                    (L("منذ التثبيت أو التحديث", "Since install/update"), "—" if age is None else f"{age} " + L("يوم", "days"))]
            if r["size"] == 0:
                data = data[3:]
            find = button(L("🔎 معلومات من الإنترنت", "🔎 Look up online"), lambda: self.lookup(r))
            self.web.pack_start(find, False, False, 0)
            if stored().get("auto_web", True) and not d.get("Comment") and kind != "rpm":
                self.lookup(r)
            auto = Gtk.CheckButton(label=L("البحث تلقائياً عند نقص المعلومات", "Look up automatically when info is missing"))
            auto.set_active(stored().get("auto_web", True))
            auto.connect("toggled", lambda b: keep("auto_web", b.get_active()))
            self.web.pack_end(auto, False, False, 0)
        else:
            data = [(L("الحالة", "State"), r["state"]), (L("النوع", "Type"), r["kind"]),
                    (L("المنافذ", "Ports"), r["ports"] or "—"), (L("مع الإقلاع", "At boot"), r["boot"] or "—")]
        grid = tiles(data, 2)
        self.stats.pack_start(grid, False, False, 0); self.stats.reorder_child(grid, 0)
        self.stats.set_spacing(10); self.stats.show_all(); self.web.show_all()

    def lookup(self, r):
        def done(res):
            if self.picked is not r:
                return
            if not res:
                self.web.add(label(L("لم أجد معلومات موثوقة.", "No reliable information found."), wrap=True, max_width_chars=30))
            else:
                source, text, url = res
                body = Gtk.Box(orientation=1, spacing=6)
                body.add(label(text, wrap=True, max_width_chars=32, selectable=True))
                body.add(Gtk.LinkButton(uri=url, label=L("فتح المصدر", "Open source page")))
                self.web.add(card(f"{source} · " + L("تحقق من المطابقة", "check it matches"), body))
            self.web.show_all()
        self.bg(lambda: online(r), done)

    def dashboard(self):
        for w in self.graphs.get_children():
            w.destroy()
        apps, srv = self.apps.rows, self.srv.rows
        own = [r for r in apps if r["kind"] != L("حزمة نظام", "System package")]
        up = sum(r["state"] == L("يعمل", "Running") for r in srv)
        kinds = {}
        for r in apps:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + r["size"]
        data = sorted(((k, v) for k, v in kinds.items() if v > 1e7), key=lambda x: -x[1])
        self.graphs.add(tiles([(L("تطبيقاتك", "Your apps"), str(len(own))),
            (L("المساحة المثبتة", "Installed size"), human(sum(r["size"] for r in apps))),
            (L("خدمات وعمليات تعمل", "Running now"), str(up)),
            (L("منافذ غير محلية", "Non-local ports"), str(sum(r.get("ports", "").count("🌐") for r in srv if not r["ports"].startswith(L("سابقاً", "Previously")))))], 4, "card", "big"))
        row = Gtk.Box(spacing=12, homogeneous=True)
        top = sorted(own, key=lambda r: -r["size"])[:8]
        for c in (card(L("توزيع المساحة", "Space by type"), donut(data)),
                  card(L("أكبر تطبيقاتك", "Your largest apps"), bars([(r["name"], r["size"], human(r["size"])) for r in top]))):
            c.set_valign(Gtk.Align.START)
            row.pack_start(c, True, True, 0)
        self.graphs.add(row)
        self.graphs.show_all()

    def leftovers(self):
        if not self.apps.rows:
            return self.message(L("انتظر حتى ينتهي الفحص.", "Wait for the scan to finish."))
        installed = {str(x).lower() for r in self.apps.rows for x in (r["name"], r["key"][1])}
        removed = set()
        for _, c in stored().get("log", []):
            if "remove" in c or "uninstall" in c:
                removed.update(x.lower() for x in (c[4:] if "dnf" in c else c[-1:]))
        removed -= installed
        def work():
            code, out = run("flatpak", "list", "--app", "--columns=application")
            flat = set(out.lower().split())
            found = [(du(p), p, L("مؤقت", "Cache")) for p in glob.glob(HOME + "/.cache/*") if os.path.isdir(p)]
            data = [p for p in glob.glob(HOME + "/.var/app/*") if code == 0 and os.path.basename(p).lower() not in flat]
            data += [p for b in (".config", ".local/share") for p in glob.glob(f"{HOME}/{b}/*")
                     if os.path.basename(p).lower() in removed]
            found += [(du(p), p, L("بيانات تطبيق محذوف", "Removed app data")) for p in data]
            return [(f"[{t}]  {human(s)}  {p}", p) for s, p, t in sorted(found, reverse=True) if s > 1e6]
        def done(items):
            chosen = pick(self, L("أغلق التطبيقات قبل تنظيف ملفاتها", "Close apps before cleaning their files"), items, "نقل إلى المهملات" if LANG == "ar" else "Move to trash")
            for p in chosen:
                try:
                    Gio.File.new_for_path(p).trash(None)
                except GLib.Error as e:
                    self.message(str(e))
        self.bg(work, done)

from concurrent.futures import ThreadPoolExecutor

def open_folder(path):
    d = path if os.path.isdir(path) else os.path.dirname(path)
    Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(d).get_uri(), None)

def pick(win, title, items, ok="تنفيذ"):
    d = Gtk.Dialog(title=title, transient_for=win, modal=True)
    d.set_default_size(720, 560)
    d.add_button(L("إلغاء", "Cancel"), 0); d.add_button(tr(ok), 1)
    box = Gtk.Box(orientation=1, border_width=12, spacing=6)
    checks = []
    for text, value in items:
        row, c = Gtk.Box(spacing=8), Gtk.CheckButton()
        lab = label(text, ellipsize=2, tooltip_text=text)
        c.add(lab)
        row.pack_start(c, True, True, 0)
        if isinstance(value, str) and value.startswith("/"):
            row.pack_end(button(L("📂 فتح المجلد", "📂 Open folder"), lambda p=value: open_folder(p)), False, False, 0)
        box.pack_start(row, False, False, 0); checks.append((c, value))
    if not items:
        box.add(label(L("لا توجد عناصر", "Nothing here")))
    s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(box)
    d.get_content_area().pack_start(s, True, True, 0); d.show_all()
    res = [v for c, v in checks if c.get_active()] if d.run() == 1 else []
    d.destroy()
    return res

def fetch(url, headers={}):
    req = urllib.request.Request(url, headers={"User-Agent": "Rasid/5.0", **headers})
    with urllib.request.urlopen(req, timeout=8) as f:
        return json.load(f)

def online(r):
    """نتائج من عدة مصادر: (المصدر، النص، الرابط). يُرسل الاسم فقط."""
    kind, key = r["key"][:2]
    name = re.sub(r"(\.service| \(PID.*)$", "", r["name"] if kind != "rpm" else key).strip()
    slug = urllib.parse.quote(name.lower().replace(" ", "-"))
    if (kind, name) in WEB:
        return WEB[kind, name]
    def flathub():
        d = fetch("https://flathub.org/api/v2/appstream/" + urllib.parse.quote(key))
        return "Flathub", d.get("summary", "") + "\n" + re.sub("<[^>]+>", " ", d.get("description", "")), "https://flathub.org/apps/" + key
    def snap():
        d = fetch(f"https://api.snapcraft.io/v2/snaps/info/{slug}?fields=summary,description", {"Snap-Device-Series": "16"})["snap"]
        return "Snap Store", d.get("summary", "") + "\n" + d.get("description", ""), "https://snapcraft.io/" + slug
    def fedora():
        d = fetch("https://mdapi.fedoraproject.org/rawhide/pkg/" + slug)
        return "Fedora", d.get("summary", "") + "\n" + d.get("description", ""), "https://packages.fedoraproject.org/pkgs/" + slug
    def github():
        items = fetch(f"https://api.github.com/search/repositories?q={slug}+in:name&sort=stars&per_page=10")["items"]
        d = next(i for i in items if i["name"].lower() == urllib.parse.unquote(slug))
        return "GitHub", f"{d['full_name']} · ★ {d['stargazers_count']}\n{d['description'] or ''}", d["html_url"]
    def docker():
        d = fetch(f"https://hub.docker.com/v2/repositories/library/{slug}/")
        return "Docker Hub", d.get("description", ""), "https://hub.docker.com/_/" + slug
    def pypi():
        d = fetch(f"https://pypi.org/pypi/{slug}/json")["info"]
        return "PyPI", d["summary"], d["package_url"]
    def npm():
        d = fetch("https://registry.npmjs.org/" + slug)
        return "npm", d["description"], "https://www.npmjs.com/package/" + slug
    def wiki():
        for lang in ("ar", "en") if LANG == "ar" else ("en",):
            for t in (name + "_(software)", name):
                try:
                    d = fetch(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(t.replace(" ", "_")))
                except Exception:
                    continue
                if re.search(r"software|server|application|program|browser|database|برنامج|برمج|تطبيق|خادم", d.get("extract", "")[:300].lower()):
                    return L("ويكيبيديا", "Wikipedia"), d["extract"], d["content_urls"]["desktop"]["page"]
    def safe(f):
        try:
            return f()
        except Exception:
            return None
    sources = [wiki, github] + {"flatpak": [flathub], "snap": [snap], "rpm": [fedora, snap],
               "unit": [fedora, docker], "box": [docker], "proc": [fedora, docker, npm, pypi]}.get(kind, [snap, npm, pypi])
    with ThreadPoolExecutor(6) as pool:
        found = [(s, " ".join(t.split())[:450], u) for s, t, u in filter(None, pool.map(safe, sources))]
    if found:
        WEB[kind, name] = found
    return found

class Final(Modern):
    def __init__(self):
        self.info = None
        super().__init__()
        side = self.big.get_parent()
        side.pack_start(button("✕ " + L("إغلاق اللوحة", "Close panel"),
            lambda: self.tabs.get_visible_child().view.get_selection().unselect_all()), False, False, 0)
        self.info = Gtk.Box(orientation=1, spacing=10)
        body = self.web.get_parent()
        body.pack_start(self.info, False, False, 0)
        body.reorder_child(self.info, 1); self.info.show()
        self.text.set_no_show_all(True); self.text.hide()
        self.text.connect("notify::label", lambda *_: self.format_info())
        side.show_all(); side.set_no_show_all(True); side.hide()
        for table in (self.apps, self.srv):
            for i, c in enumerate(table.view.get_columns()):
                for cell in c.get_cells():
                    if isinstance(cell, Gtk.CellRendererText):
                        cell.set_property("ellipsize", 0); cell.set_property("xpad", 10)
                c.set_min_width(-1); c.set_expand(False)
                c.set_sizing(Gtk.TreeViewColumnSizing.AUTOSIZE)
            table.view.get_columns()[-1].set_expand(True)
            table.view.set_grid_lines(Gtk.TreeViewGridLines.HORIZONTAL)

    def format_info(self):
        for w in self.info.get_children():
            w.destroy()
        parts = self.text.get_text().split("\n\n", 1)
        rest = parts[1] if self.path or len(parts) > 1 else parts[0]
        def para(text):
            w = label(text, wrap=True, max_width_chars=32, selectable=True)
            w.set_line_wrap_mode(2)
            return w
        if self.path:
            self.info.add(card(L("المسار", "Path"), para(self.path)))
        pieces = re.split(r"\n(?:Description|description)\s*:\s*\|?", rest, 1)
        grid, other, n = Gtk.Grid(column_spacing=12, row_spacing=6), [], 0
        for line in pieces[0].splitlines():
            m = re.match(r"\s*([^:\n/]{2,24}?)\s*:\s+(.+)", line)
            if m:
                grid.attach(label(m[1], "dim", yalign=0), 0, n, 1, 1)
                grid.attach(para(m[2].strip()), 1, n, 1, 1); n += 1
            elif line.strip():
                other.append(line.strip())
        if n:
            self.info.add(card(L("البيانات", "Details"), grid))
        about = "\n".join(other + pieces[1:]).strip()
        if about:
            self.info.add(card(L("الوصف", "About"), para(about)))
        self.info.show_all()

    def show_details(self, r):
        super().show_details(r)
        if self.info is None:
            return
        self.big.get_parent().set_visible(bool(r))
        if r and "size" not in r:
            self.web.pack_start(button(L("🔎 معلومات من الإنترنت", "🔎 Look up online"), lambda: self.lookup(r)), False, False, 0)
            self.web.show_all()

    def lookup(self, r):
        def done(found):
            if self.picked is not r:
                return
            for source, text, url in found:
                body = Gtk.Box(orientation=1, spacing=4)
                body.add(label(text, wrap=True, max_width_chars=32, selectable=True))
                body.add(Gtk.LinkButton(uri=url, label=L("فتح المصدر", "Open source page")))
                self.web.add(card(source, body))
            q = urllib.parse.quote(re.sub(r"(\.service| \(PID.*)$", "", r["name"]))
            links = Gtk.FlowBox(selection_mode=0, max_children_per_line=2)
            for title, url in (("Flathub", "https://flathub.org/apps/search?q="), ("Snap Store", "https://snapcraft.io/search?q="),
                    ("Fedora", "https://packages.fedoraproject.org/search?query="), ("GitHub", "https://github.com/search?q="),
                    ("Docker Hub", "https://hub.docker.com/search?q="), (L("بحث الويب", "Web search"), "https://duckduckgo.com/?q=")):
                links.add(Gtk.LinkButton(uri=url + q, label=title))
            note = L("تحقق من مطابقة النتائج لبرنامجك", "Check that results match your program") if found else L("لم أجد نتائج مطابقة", "No matching results")
            self.web.add(card(L("ابحث أكثر", "Search more"), links))
            self.web.add(label(note, "dim", wrap=True, max_width_chars=32))
            self.web.show_all()
        self.bg(lambda: online(r), done)

VERSION = "6.0"
HELP = [  # (جزء من اسم الزر، الشرح بالعربية، بالإنجليزية)
 (("إلغاء تثبيت","إلغاء التثبيت","Uninstall"), "يحذف المحدد بعد عرض معاينة وطلب موافقتك", "Removes the selection after a preview and your approval"),
 (("تصدير","Export"), "يحفظ قائمة البرامج في ملف CSV بمجلد التنزيلات", "Saves the app list as CSV in Downloads"),
 (("تحديد الظاهر","Select shown"), "يحدد كل الصفوف الظاهرة أو يلغي تحديدها", "Checks or unchecks all shown rows"),
 (("إعادة تشغيل","Restart"), "يعيد تشغيل الخدمة أو الحاوية", "Restarts the service or container"),
 (("▶ تشغيل","▶ Start"), "يشغل الخدمة أو المجموعة المحددة", "Starts the selected service or group"),
 (("■","■"), "يوقف الخدمة أو العملية أو المجموعة", "Stops the service, process or group"),
 (("تفعيل","Enable"), "يشغل الخدمة تلقائياً مع الإقلاع", "Starts the service at boot"),
 (("تعطيل","Disable"), "يمنع تشغيل الخدمة مع الإقلاع", "Stops the service from starting at boot"),
 (("كشف","Detect"), "يطلب كلمة المرور لمعرفة أصحاب كل المنافذ", "Asks for your password to find every port owner"),
 (("التحديثات","Updates"), "يعرض تحديثات RPM وFlatpak لتختار منها", "Lists RPM and Flatpak updates to choose from"),
 (("بقايا","Leftovers"), "ملفات مؤقتة وبيانات تطبيقات محذوفة، تُنقل إلى المهملات", "Caches and removed-app data, moved to trash"),
 (("بدء التشغيل","Startup"), "البرامج التي تعمل عند تسجيل الدخول", "Programs that run at login"),
 (("سجل العمليات","History"), "ما حذفته عبر راصد مع إعادة تثبيته", "What you removed with Rasid, with reinstall"),
 (("مجموعة من","Group from"), "يحفظ الخدمات المحددة كمجموعة", "Saves checked services as a group"),
 (("فتح الموقع","Open location"), "يفتح مجلد العنصر", "Opens the item’s folder"),
 (("المتصفح","browser"), "يفتح منفذ السيرفر في المتصفح", "Opens the server port in your browser"),
 (("السجل","log"), "آخر أسطر سجل الخدمة أو الحاوية", "Last log lines of the service or container"),
 (("الإنترنت","online"), "يرسل الاسم فقط إلى مصادر البرمجيات", "Sends only the name to software sources"),
 (("ملاحظة","Note"), "ملاحظة تجعل العنصر مفضلاً ★", "A note that marks the item as favourite ★"),
]

def add_tooltips(w):
    if isinstance(w, Gtk.Button) and w.get_label():
        for keys, ar, en in HELP:
            if any(k in w.get_label() for k in keys):
                w.set_tooltip_text(L(ar, en)); break
    if isinstance(w, Gtk.Container):
        for child in w.get_children():
            add_tooltips(child)

class Rasid(Final):
    def __init__(self):
        super().__init__()
        self.set_title(L("راصد", "Rasid")); self.set_icon_name("rasid")
        self.get_titlebar().pack_end(button("❓", self.help))
        add_tooltips(self)

    def help(self):
        intro = L("راصد يجمع برامجك وسيرفراتك ومنافذها في مكان واحد.\n\nالبرامج: ابحث ورتب بالضغط على عنوان العمود، وحدد عدة عناصر بالمربعات.\nالسيرفرات: تحكم بالخدمات والحاويات. العلامة 🌐 تعني منفذاً لا يقتصر على جهازك.\nلوحة التحكم: إحصائيات وأدوات الصيانة.",
                  "Rasid puts your apps, servers and ports in one place.\n\nApps: search, sort by column header, tick several items.\nServers: control services and containers. 🌐 marks a non-local port.\nDashboard: statistics and maintenance tools.")
        d = Gtk.Dialog(title=L("دليل راصد", "Rasid guide") + " " + VERSION, transient_for=self, modal=True)
        d.set_default_size(600, 520); d.add_button("OK", 1)
        box = Gtk.Box(orientation=1, spacing=10, border_width=16)
        box.add(label(intro, wrap=True, max_width_chars=60))
        for keys, ar, en in HELP:
            name = keys[-1] if LANG == "en" else keys[0]
            box.add(label(f"• {name}: {L(ar, en)}", wrap=True, max_width_chars=60))
        s = Gtk.ScrolledWindow(); s.add(box)
        d.get_content_area().pack_start(s, True, True, 0); d.show_all(); d.run(); d.destroy()

    def show_details(self, r):
        super().show_details(r)
        if r:
            add_tooltips(self.big.get_parent())

Gtk.Widget.set_default_direction(Gtk.TextDirection.LTR if LANG == "en" else Gtk.TextDirection.RTL)
css = Gtk.CssProvider()
css.load_from_data(CSS)
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 600)
GLib.set_prgname("rasid")
win = Rasid()
win.connect("destroy", Gtk.main_quit)
win.show_all()
Gtk.main()
