"""Distribution capability layer: package manager, init system, tools, privilege.

Every command is described here once so the rest of the app never guesses a
distribution. Parsers are plain functions so tests can feed them fixtures.
"""

from concurrent.futures import ThreadPoolExecutor
import glob
import os
import re

from .runners import bidi, clean, human, lines, run, which


# ---------------------------------------------------------------- os-release

def parse_os_release(text):
    data = {}
    for raw in text.splitlines():
        key, _, value = raw.strip().partition("=")
        if key and value:
            data[key] = value.strip().strip('"')
    return data


def read_os_release(path="/etc/os-release"):
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            return parse_os_release(handle.read())
    except OSError:
        return {}


FAMILIES = {
    "fedora": "rpm", "rhel": "rpm", "centos": "rpm", "rocky": "rpm",
    "almalinux": "rpm", "ol": "rpm", "amzn": "rpm", "opensuse-leap": "suse",
    "opensuse-tumbleweed": "suse", "sles": "suse", "debian": "deb", "ubuntu": "deb",
    "linuxmint": "deb", "pop": "deb", "elementary": "deb", "zorin": "deb",
    "kali": "deb", "raspbian": "deb", "arch": "arch", "manjaro": "arch",
    "endeavouros": "arch", "garuda": "arch", "alpine": "alpine", "void": "void",
}


def family_of(os_release):
    ident = (os_release.get("ID") or "").lower()
    like = (os_release.get("ID_LIKE") or "").lower().split()
    for candidate in [ident, *like]:
        if candidate in FAMILIES:
            return FAMILIES[candidate]
    return "other"


# ------------------------------------------------------------ package parsers

def _installed_at(name, folder, suffix):
    try:
        return int(os.stat(os.path.join(folder, name + suffix)).st_mtime)
    except OSError:
        return 0


def _pacman_dates():
    """Install time per package from the local pacman database."""
    stamps = {}
    for folder in glob.glob("/var/lib/pacman/local/*"):
        descriptor = os.path.join(folder, "desc")
        try:
            with open(descriptor, encoding="utf-8", errors="ignore") as handle:
                match = re.search(r"%NAME%\n([^\n]+)", handle.read())
            if match:
                stamps[match.group(1).strip()] = int(os.stat(descriptor).st_mtime)
        except OSError:
            continue
    return stamps


def parse_rpm_listing(text):
    rows = []
    for line in text.splitlines():
        name, size, stamp, version, vendor = (line.split("\t") + [""] * 5)[:5]
        if not name:
            continue
        rows.append({
            "name": name,
            "version": version,
            "size": int(size) if size.isdigit() else 0,
            "date": int(stamp) if stamp.isdigit() else 0,
            "vendor": vendor,
        })
    return rows


def parse_dpkg_listing(text):
    rows = []
    for line in text.splitlines():
        name, kb, version, status = (line.split("\t") + [""] * 4)[:4]
        if not name or "installed" not in status:
            continue
        rows.append({
            "name": name,
            "version": version,
            "size": (int(kb) if kb.isdigit() else 0) * 1024,
            "date": 0,
            "vendor": "",
        })
    return rows


def parse_pacman_listing(text):
    rows = []
    for line in text.splitlines():
        parts = line.split("\t")
        name = parts[0].strip() if parts else ""
        if not name:
            continue
        size = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        version = parts[2].strip() if len(parts) > 2 else ""
        rows.append({"name": name, "version": version, "size": size, "date": 0, "vendor": ""})
    return rows


def parse_apk_listing(text):
    rows = []
    for line in text.splitlines():
        name, _, version = line.strip().partition("-")
        if name:
            rows.append({"name": name, "version": version, "size": 0, "date": 0, "vendor": ""})
    return rows


def parse_xbps_listing(text):
    rows = []
    for line in text.splitlines():
        match = re.match(r"^[a-z]{2}\s+(\S+)-([0-9][^\s]*)", line)
        if match:
            rows.append({"name": match.group(1), "version": match.group(2),
                         "size": 0, "date": 0, "vendor": ""})
    return rows


# -------------------------------------------------------------- update lists

def parse_dnf_updates(text):
    out = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 3 and "." in parts[0]:
            out.append({"name": parts[0].split(".")[0], "version": parts[1], "source": "repo"})
    return out


def parse_apt_updates(text):
    """`apt-get --just-print upgrade` lines: Inst name [old] (new suite [arch])"""
    out = []
    for line in text.splitlines():
        match = re.match(r"^Inst\s+(\S+)\s+\[([^\]]+)\]\s+\(([^\s]+)", line)
        if match:
            out.append({"name": match.group(1), "version": match.group(3), "source": "repo"})
            continue
        match = re.match(r"^(\S+)/\S+\s+(\S+)\s+\S+\s+\[upgradable from:", line)
        if match:
            out.append({"name": match.group(1), "version": match.group(2), "source": "repo"})
    return out


def parse_pacman_updates(text):
    out = []
    for line in text.splitlines():
        match = re.match(r"^(\S+)\s+(\S+)\s+->\s+(\S+)", line)
        if match:
            out.append({"name": match.group(1), "version": match.group(3), "source": "repo"})
    return out


def parse_zypper_updates(text):
    out = []
    for line in text.splitlines():
        parts = line.split("|")
        if len(parts) < 5 or parts[0].strip() not in ("v", "V", "*"):
            continue
        version = parts[4].strip() if len(parts) > 5 else parts[3].strip()
        out.append({"name": parts[2].strip(), "version": version, "source": "repo"})
    return out


def parse_apk_updates(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        match = re.match(r"^\(\d+/\d+\)\s+Upgrading\s+(\S+)\s+\(\S+\s*->\s*(\S+)\)", line)
        if match:
            out.append({"name": match.group(1), "version": match.group(2), "source": "repo"})
            continue
        match = re.match(r"^(\S+?)-[0-9][^\s<]*\s*<\s*(\S+)", line)
        if match:
            out.append({"name": match.group(1), "version": match.group(2), "source": "repo"})
    return out


def parse_xbps_updates(text):
    out = []
    for line in text.splitlines():
        match = re.match(r"^(\S+)-([0-9][^\s]*)\s+(?:update|install)", line)
        if match:
            out.append({"name": match.group(1), "version": match.group(2), "source": "repo"})
    return out


# ------------------------------------------------------------ package managers

class PackageManager:
    key = "unknown"
    family = "other"
    tool = ""

    def available(self):
        return bool(self.tool and which(self.tool))

    def listing(self):
        return []

    def manual_names(self):
        return set()

    def owner(self, path):
        return ""

    def owners(self, paths):
        """Map every path to its package name with parallel queries.

        One query per path costs about 30 ms; a serial pass over the desktop
        entries of a full desktop system spent more than twenty seconds.
        """
        unique = [path for path in dict.fromkeys(paths) if path]
        if not unique:
            return {}
        if len(unique) == 1:
            return {unique[0]: self.owner(unique[0])}
        with ThreadPoolExecutor(max_workers=min(8, len(unique))) as pool:
            names = list(pool.map(self.owner, unique))
        return dict(zip(unique, names))

    def info(self, name):
        return ""

    def updates(self):
        return []

    def changelog(self, name):
        return ""

    def remove_preview(self, names):
        return ""

    def remove(self, names):
        return []

    def install(self, names):
        return []

    def upgrade(self, names):
        return []


class Dnf(PackageManager):
    key, family, tool = "dnf", "rpm", "rpm"

    def listing(self):
        return parse_rpm_listing("\n".join(lines(
            "rpm", "-qa", "--qf", r"%{NAME}\t%{SIZE}\t%{INSTALLTIME}\t%{VERSION}\t%{VENDOR}\n")))

    def manual_names(self):
        return {line.strip() for line in lines("dnf", "repoquery", "--userinstalled", "--qf", "%{name}\n")}

    def owner(self, path):
        code, out = run("rpm", "-qf", "--qf", r"%{NAME}", path)
        return out.strip().split()[0] if code == 0 and out.strip() else ""

    def info(self, name):
        return run("rpm", "-qi", name)[1]

    def updates(self):
        code, out = run("dnf", "check-update", "-q")
        return parse_dnf_updates(out) if code in (0, 100) else []

    def changelog(self, name):
        code, out = run("dnf", "repoquery", "--changelog", "--latest-limit", "1", name)
        return out if code == 0 else ""

    def remove_preview(self, names):
        return run("dnf", "remove", "--assumeno", *names, timeout=120)[1] if names else ""

    def remove(self, names):
        return [["dnf", "remove", "-y", *names]] if names else []

    def install(self, names):
        return [["dnf", "install", "-y", *names]] if names else []

    def upgrade(self, names):
        return [["dnf", "upgrade", "-y", *names]] if names else []


class Apt(PackageManager):
    key, family, tool = "apt", "deb", "dpkg-query"

    def listing(self):
        rows = parse_dpkg_listing("\n".join(lines(
            "dpkg-query", "-W", "-f=${Package}\t${Installed-Size}\t${Version}\t${Status}\n")))
        for row in rows:
            row["date"] = _installed_at(row["name"], "/var/lib/dpkg/info", ".list")
        return rows

    def manual_names(self):
        return {line.strip() for line in lines("apt-mark", "showmanual")}

    def owner(self, path):
        code, out = run("dpkg", "-S", path)
        if code == 0 and ":" in out:
            return out.split(":")[0].strip()
        return ""

    def info(self, name):
        return run("dpkg-query", "-s", name)[1]

    def updates(self):
        code, out = run("apt-get", "--just-print", "upgrade")
        return parse_apt_updates(out) if code == 0 else []

    def remove_preview(self, names):
        return run("apt-get", "--simulate", "remove", *names, timeout=120)[1] if names else ""

    def remove(self, names):
        return [["apt-get", "remove", "-y", *names]] if names else []

    def install(self, names):
        return [["apt-get", "install", "-y", *names]] if names else []

    def upgrade(self, names):
        return [["apt-get", "install", "--only-upgrade", "-y", *names]] if names else []


class Pacman(PackageManager):
    key, family, tool = "pacman", "arch", "pacman"

    def listing(self):
        if which("expac"):
            rows = parse_pacman_listing("\n".join(lines("expac", "%n\t%m\t%v")))
        else:
            rows = []
            for line in lines("pacman", "-Q"):
                name, _, version = line.partition(" ")
                rows.append({"name": name, "version": version, "size": 0, "date": 0, "vendor": ""})
        stamps = _pacman_dates()
        for row in rows:
            row["date"] = stamps.get(row["name"], 0)
        return rows

    def manual_names(self):
        return {line.partition(" ")[0] for line in lines("pacman", "-Qe")}

    def owner(self, path):
        code, out = run("pacman", "-Qo", path)
        if code == 0 and " is owned by " in out:
            return out.split(" is owned by ")[1].split()[0]
        return ""

    def info(self, name):
        return run("pacman", "-Qi", name)[1]

    def updates(self):
        return parse_pacman_updates("\n".join(lines("pacman", "-Qu")))

    def remove_preview(self, names):
        return run("pacman", "-Rns", "--print", *names, timeout=120)[1] if names else ""

    def remove(self, names):
        return [["pacman", "-Rns", "--noconfirm", *names]] if names else []

    def install(self, names):
        return [["pacman", "-S", "--needed", "--noconfirm", *names]] if names else []

    def upgrade(self, names):
        return [["pacman", "-S", "--needed", "--noconfirm", *names]] if names else []


class Zypper(PackageManager):
    key, family, tool = "zypper", "suse", "zypper"

    def listing(self):
        return Dnf().listing()

    def manual_names(self):
        names = set()
        for line in lines("zypper", "--quiet", "search", "--installed-only", "--type", "package"):
            parts = line.split("|")
            if len(parts) >= 3 and parts[2].strip():
                names.add(parts[2].strip())
        return names

    def owner(self, path):
        return Dnf().owner(path)

    def info(self, name):
        return run("zypper", "info", name)[1]

    def updates(self):
        return parse_zypper_updates("\n".join(lines("zypper", "--quiet", "list-updates")))

    def remove_preview(self, names):
        return run("zypper", "--non-interactive", "--dry-run", "remove", *names, timeout=120)[1] if names else ""

    def remove(self, names):
        return [["zypper", "--non-interactive", "remove", *names]] if names else []

    def install(self, names):
        return [["zypper", "--non-interactive", "install", *names]] if names else []

    def upgrade(self, names):
        return [["zypper", "--non-interactive", "update", *names]] if names else []


class Apk(PackageManager):
    key, family, tool = "apk", "alpine", "apk"

    def listing(self):
        return parse_apk_listing("\n".join(lines("apk", "info", "-v")))

    def manual_names(self):
        return {row["name"] for row in self.listing()}

    def owner(self, path):
        code, out = run("apk", "info", "-W", path)
        return out.split()[0].strip() if code == 0 and out.strip() else ""

    def info(self, name):
        return run("apk", "info", "-a", name)[1]

    def updates(self):
        code, out = run("apk", "version", "-l", "<")
        return parse_apk_updates(out) if code == 0 else []

    def remove_preview(self, names):
        return run("apk", "del", "--simulate", *names, timeout=120)[1] if names else ""

    def remove(self, names):
        return [["apk", "del", *names]] if names else []

    def install(self, names):
        return [["apk", "add", *names]] if names else []

    def upgrade(self, names):
        return [["apk", "add", *names]] if names else []


class Xbps(PackageManager):
    key, family, tool = "xbps", "void", "xbps-query"

    def listing(self):
        return parse_xbps_listing("\n".join(lines("xbps-query", "-l")))

    def manual_names(self):
        return {line.split()[1].rsplit("-", 1)[0] for line in lines("xbps-query", "-m") if len(line.split()) >= 2}

    def owner(self, path):
        code, out = run("xbps-query", "-o", path)
        return out.split(":")[0].strip() if code == 0 and ":" in out else ""

    def info(self, name):
        return run("xbps-query", "-R", name)[1]

    def updates(self):
        code, out = run("xbps-install", "-un")
        return parse_xbps_updates(out) if code == 0 else []

    def remove_preview(self, names):
        return run("xbps-remove", "-R", "-n", *names, timeout=120)[1] if names else ""

    def remove(self, names):
        return [["xbps-remove", "-R", *names]] if names else []

    def install(self, names):
        return [["xbps-install", "-y", *names]] if names else []

    def upgrade(self, names):
        return [["xbps-install", "-y", "-u", *names]] if names else []


PACKAGE_MANAGERS = {"rpm": Dnf, "deb": Apt, "arch": Pacman, "suse": Zypper,
                    "alpine": Apk, "void": Xbps}


# ------------------------------------------------------------- init systems

class ServiceManager:
    key = "none"
    label = "none"
    can_logs = False

    def units(self, scope_cache=None):
        return []

    def logs(self, name, scope="--system"):
        return ""

    def commands(self, verb, names, scope="--system"):
        return []

    def failed(self):
        return set()


class Systemd(ServiceManager):
    key, label, can_logs = "systemd", "systemd", True

    def units(self, scope_cache=None):
        out = []
        seen = set()
        for scope in ("system", "user"):
            flag = "--" + scope
            active = {}
            for line in lines("systemctl", flag, "list-units", "--type=service",
                              "--all", "--plain", "--no-legend"):
                parts = line.split()
                if len(parts) > 2:
                    active[parts[0]] = (parts[2], parts[3] if len(parts) > 3 else "")
            for line in lines("systemctl", flag, "list-unit-files", "--type=service", "--no-legend"):
                parts = line.split()
                if not parts or "@." in parts[0]:
                    continue
                name = parts[0]
                boot = parts[1] if len(parts) > 1 else ""
                state, sub = active.get(name, ("inactive", ""))
                seen.add((scope, name))
                out.append({"name": name, "scope": scope, "active": state == "active",
                            "state": state, "sub": sub, "boot": boot})
            # instantiated units (getty@tty1, user@1000) only exist in list-units
            for name, (state, sub) in active.items():
                if "@." in name or (scope, name) in seen:
                    continue
                seen.add((scope, name))
                out.append({"name": name, "scope": scope, "active": state == "active",
                            "state": state, "sub": sub, "boot": ""})
        return out

    def commands(self, verb, names, scope="--system"):
        return [["systemctl", scope, verb, *names]] if names else []

    def logs(self, name, scope="--system"):
        return run("journalctl", scope, "-u", name, "-n", "200", "--no-pager", timeout=30)[1]

    def failed(self):
        """Failed units, read from the output even when systemctl exits non-zero."""
        found = set()
        for scope in ("--system", "--user"):
            _code, out = run("systemctl", scope, "--failed", "--plain", "--no-legend")
            for line in out.splitlines():
                parts = line.split()
                if parts and "." in parts[0] and not parts[0].isdigit():
                    found.add(parts[0])
        return found


class OpenRC(ServiceManager):
    key, label, can_logs = "openrc", "OpenRC", True

    def units(self, scope_cache=None):
        out = []
        status = {}
        for line in lines("rc-status", "-a", "--nocolor"):
            match = re.match(r"^\s+(\S+)\s+\[(.+?)\]", line)
            if not match:
                continue
            service = match.group(1)
            status[service] = "started" in match.group(2)
        enabled = {line.split()[0] for line in lines("rc-update", "show") if line.split()}
        names = set(status) | enabled
        for name in sorted(names):
            out.append({"name": name, "scope": "system",
                        "active": status.get(name, False),
                        "boot": "enabled" if name in enabled else "disabled"})
        return out

    def commands(self, verb, names, scope="--system"):
        if not names:
            return []
        if verb == "enable":
            return [["rc-update", "add", name, "default"] for name in names]
        if verb == "disable":
            return [["rc-update", "del", name, "default"] for name in names]
        return [["rc-service", name, verb] for name in names]

    def logs(self, name, scope="--system"):
        path = "/var/log/messages"
        if os.path.exists(path):
            return "\n".join(lines("grep", name, path)[-200:])
        return run("rc-service", name, "status")[1]

    def failed(self):
        return set()


class Runit(ServiceManager):
    key, label, can_logs = "runit", "runit", True
    roots = ("/var/service", "/etc/service")

    def services_dir(self):
        for root in self.roots:
            if os.path.isdir(root):
                return root
        return ""

    def units(self, scope_cache=None):
        root = self.services_dir()
        if not root:
            return []
        out = []
        for name in sorted(os.listdir(root)):
            link = os.path.join(root, name)
            if not os.path.islink(link) and not os.path.isdir(link):
                continue
            state = run("sv", "status", name)[1].strip()
            out.append({"name": name, "scope": "system",
                        "active": state.startswith("run:"),
                        "boot": "enabled"})
        return out

    def commands(self, verb, names, scope="--system"):
        if not names:
            return []
        if verb == "enable":
            root = self.services_dir()
            return [["ln", "-s", f"/etc/sv/{name}", os.path.join(root, name)] for name in names] if root else []
        if verb == "disable":
            root = self.services_dir()
            return [["rm", "-f", os.path.join(root, name)] for name in names] if root else []
        return [["sv", verb, *names]]

    def logs(self, name, scope="--system"):
        for path in (f"/var/log/{name}/current", f"/var/log/sv/{name}/current"):
            if os.path.exists(path):
                return "\n".join(lines("tail", "-n", "200", path))
        return run("sv", "status", name)[1]

    def failed(self):
        return {row["name"] for row in self.units() if not row["active"]}


SERVICE_MANAGERS = {"systemd": Systemd, "openrc": OpenRC, "runit": Runit}


def detect_services():
    if os.path.isdir("/run/systemd/system") and which("systemctl"):
        return Systemd()
    if which("rc-service"):
        return OpenRC()
    if which("sv") and (os.path.isdir("/var/service") or os.path.isdir("/etc/service")):
        return Runit()
    return ServiceManager()


# ---------------------------------------------------------------- platform

class Platform:
    def __init__(self):
        self.os_release = read_os_release()
        self.id = (self.os_release.get("ID") or "linux").lower()
        self.name = self.os_release.get("PRETTY_NAME") or self.id
        self.family = family_of(self.os_release)
        manager = PACKAGE_MANAGERS.get(self.family)
        self.pkg = manager() if manager else PackageManager()
        self.services = detect_services()
        self.ports_tool = "ss" if which("ss") else "netstat" if which("netstat") else "proc"
        self.privilege = "pkexec" if which("pkexec") else "sudo" if which("sudo") else ""
        self._elevation_ok = None
        self.container = "docker" if which("docker") else "podman" if which("podman") else ""

    # A command list that runs with elevated rights when the tool exists.
    def elevate(self, *cmd):
        if self.privilege:
            return [self.privilege, *cmd]
        return list(cmd)

    def can_elevate(self):
        return bool(self.privilege)

    def elevation_works(self):
        """Whether a privileged command can run without an interactive terminal.

        pkexec asks through the desktop's polkit agent, so it always can; sudo
        needs a tty unless it is passwordless, which is the usual reason
        service and package actions silently fail on a desktop install.
        """
        if self._elevation_ok is None:
            if self.privilege == "pkexec":
                self._elevation_ok = True
            elif self.privilege == "sudo":
                self._elevation_ok = run("sudo", "-n", "true", timeout=15)[0] == 0
            else:
                self._elevation_ok = False
        return self._elevation_ok

    def summary(self):
        return {
            "distribution": self.name,
            "family": self.family,
            "package_manager": self.pkg.key if self.pkg.available() else "—",
            "service_manager": self.services.label,
            "ports_tool": self.ports_tool,
            "privilege": self.privilege or "—",
            "container": self.container or "—",
        }

    def describe(self):
        rows = [
            f"{self.name} ({self.family})",
            f"{bidi(self.pkg.key)} · {bidi(self.services.label)} · {bidi(self.ports_tool)} · {bidi(self.privilege or '—')}",
        ]
        return rows


PLATFORM = None


def platform():
    global PLATFORM
    if PLATFORM is None:
        PLATFORM = Platform()
    return PLATFORM


def human_size(value):
    return human(value)


def clean_line(value):
    return clean(value)
