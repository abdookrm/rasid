"""Server scanning: init services, containers and the processes that hold ports."""

import os
import re

from . import model, state
from .i18n import tr
from .platform import platform
from .runners import lines, run

SYSTEM_UNITS = re.compile(r"^(systemd|dbus|gdm|sddm|lightdm|NetworkManager|polkit|user@|getty)")


# ------------------------------------------------------------------- parsers

def parse_ss(text):
    """Rows of `ss -tulpnH` into (proto, port, local, process, pid)."""
    found = []
    for line in text.splitlines():
        columns = line.split()
        if len(columns) < 5:
            continue
        proto = columns[0]
        address = columns[4]
        if ":" not in address:
            continue
        port = address.rsplit(":", 1)[-1]
        local = address.startswith(("127.", "[::1]", "::1"))
        peers = re.findall(r'\("([^"]+)",pid=(\d+)', line)
        if not peers:
            found.append((proto, port, local, "", 0))
        for name, pid in peers:
            found.append((proto, port, local, name, int(pid)))
    return found


def parse_netstat(text):
    found = []
    for line in text.splitlines():
        columns = line.split()
        if len(columns) < 4 or not columns[0].startswith(("tcp", "udp")):
            continue
        proto = columns[0]
        address = columns[3]
        if ":" not in address:
            continue
        port = address.rsplit(":", 1)[-1]
        local = address.startswith(("127.", "0.0.0.0", "::1", ":::"))
        pid, name = 0, ""
        match = re.search(r"(\d+)/(\S+)", " ".join(columns[6:]))
        if match:
            pid, name = int(match.group(1)), match.group(2)
        found.append((proto, port, local, name, pid))
    return found


def parse_proc_net(port_files, inode_map, comm_root="/proc"):
    """Fallback: read /proc/net/tcp{,6} and map inodes to process ids."""
    found = []
    for path, proto in port_files:
        try:
            with open(path, encoding="ascii", errors="ignore") as handle:
                rows = handle.read().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            parts = row.split()
            if len(parts) < 10:
                continue
            local = parts[1]
            port = str(int(local.rsplit(":", 1)[-1], 16))
            address = local.rsplit(":", 1)[0]
            loopback = address in ("0100007F", "00000000", "00000000000000000000000001000000")
            inode = parts[9]
            pid = inode_map.get(inode, 0)
            name = ""
            if pid:
                try:
                    comm = os.path.join(comm_root, str(pid), "comm")
                    with open(comm, encoding="utf-8", errors="ignore") as handle:
                        name = handle.read().strip()
                except OSError:
                    name = ""
            found.append((proto, port, loopback, name, pid))
    return found


def pid_inodes():
    mapping = {}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        folder = f"/proc/{pid}/fd"
        try:
            for fd in os.listdir(folder):
                try:
                    target = os.readlink(os.path.join(folder, fd))
                except OSError:
                    continue
                if target.startswith("socket:["):
                    mapping[target[8:-1]] = int(pid)
        except OSError:
            continue
    return mapping


def socket_rows(root=False):
    """Listening sockets, elevated when asked and possible."""
    plat = platform()
    if plat.ports_tool == "ss":
        argv = plat.elevate("ss", "-tulpnH") if root else ["ss", "-tulpnH"]
        code, out = run(*argv, timeout=60)
        if code == 0:
            return parse_ss(out)
    if plat.ports_tool == "netstat":
        argv = plat.elevate("netstat", "-tulpn") if root else ["netstat", "-tulpn"]
        code, out = run(*argv, timeout=60)
        if code == 0:
            return parse_netstat(out)
    return parse_proc_net([("/proc/net/tcp", "tcp"), ("/proc/net/tcp6", "tcp6"),
                           ("/proc/net/udp", "udp"), ("/proc/net/udp6", "udp6")], pid_inodes())


# -------------------------------------------------------------------- public

def unit_ports(sockets):
    """Map service units to their listening ports using /proc/<pid>/cgroup."""
    by_unit, by_proc = {}, {}
    for proto, port, local, name, pid in sockets:
        label = f"{port}/{proto}" + ("" if local else f" ({tr('servers.public')})")
        unit = ""
        if pid:
            try:
                with open(f"/proc/{pid}/cgroup", encoding="utf-8", errors="ignore") as handle:
                    units = re.findall(r"([^/\n]+\.service)", handle.read())
                unit = units[-1] if units and not units[-1].startswith("user@") else ""
            except OSError:
                unit = ""
        if unit:
            by_unit.setdefault(unit, set()).add(label)
        else:
            by_proc.setdefault((name or tr("common.unknown"), pid), set()).add(label)
    return by_unit, by_proc


def service_icon(name):
    base = re.sub(r"(\.service| \(PID.*)$", "", name)
    return base


def scan(root=False):
    plat = platform()
    rows = []
    cache = state.read_cache()
    sockets = socket_rows(root)
    by_unit, by_proc = unit_ports(sockets)
    for socket_unit, ports in by_unit.items():
        cache[socket_unit] = ", ".join(sorted(ports))
    state.write_cache(cache)

    for unit in plat.services.units():
        name, scope = unit["name"], unit["scope"]
        ports = ", ".join(sorted(by_unit.get(name, ())))
        previous = "" if ports else (f"{tr('servers.previous')}: {cache[name]}" if name in cache else "")
        main = bool(ports or name in cache or not SYSTEM_UNITS.match(name))
        rows.append(model.server_row(
            name, tr("source.service") + ": " + tr("source.system" if scope == "system" else "source.user"),
            unit["active"], unit["boot"], ports or previous,
            ("unit", name, "--" + scope), service_icon(name), main, scope,
            state=unit.get("state") or ""))

    for engine in ("docker", "podman"):
        if not plat.container or engine != plat.container:
            continue
        for line in lines(engine, "ps", "-a", "--format", "{{.Names}}\t{{.State}}\t{{.Ports}}"):
            name, state_name, ports = (line.split("\t") + ["", ""])[:3]
            if name:
                rows.append(model.server_row(name, f"{tr('source.container')}: {engine}",
                                             state_name == "running", "", ports,
                                             ("box", name, engine), "application-x-executable", True))

    for (name, pid), ports in by_proc.items():
        label = f"{name} (PID {pid})" if pid else name
        rows.append(model.server_row(label, tr("source.process"), True, "", ", ".join(sorted(ports)),
                                     ("proc", pid, ""), "utilities-terminal", True))

    rows.sort(key=lambda row: (not row["main"], row["name"].lower()))
    return rows


def logs(row):
    kind, name, extra = row["key"]
    plat = platform()
    if kind == "unit":
        return plat.services.logs(name, extra)
    if kind == "box":
        return run(extra, "logs", "--tail", "200", name, timeout=60)[1]
    return ""


def usage(row):
    """(memory bytes, cpu seconds) for a unit or a process."""
    kind, key, extra = row["key"]
    if kind == "unit":
        out = run("systemctl", extra, "show", key, "-p", "MemoryCurrent,CPUUsageNSec")[1]
        values = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        memory = int(values["MemoryCurrent"]) if values.get("MemoryCurrent", "").isdigit() else 0
        cpu = int(values["CPUUsageNSec"]) if values.get("CPUUsageNSec", "").isdigit() else 0
        return memory, cpu / 1e9
    if kind == "proc" and key:
        try:
            with open(f"/proc/{key}/stat", encoding="ascii", errors="ignore") as handle:
                fields = handle.read().rsplit(")", 1)[1].split()
            memory = int(fields[21]) * os.sysconf("SC_PAGE_SIZE")
            cpu = (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
            return memory, cpu
        except (OSError, IndexError, ValueError):
            return 0, 0
    return 0, 0


def details(row):
    kind, key, extra = row["key"]
    path, info = "", []
    if kind == "unit":
        out = run("systemctl", extra, "show", key, "-p",
                  "Description,FragmentPath,MainPID,MemoryCurrent,ActiveEnterTimestamp,"
                  "ActiveState,SubState,Result,ExecMainStatus")[1]
        values = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        path = values.get("FragmentPath", "")
        memory = values.get("MemoryCurrent", "")
        info = [
            values.get("Description", ""),
            f"{tr('common.memory')}: {memory if memory.isdigit() else 0}",
            f"{tr('common.pid')}: {values.get('MainPID', '')}",
            f"{tr('common.since')}: {values.get('ActiveEnterTimestamp', '')}",
        ]
        active_state = values.get("ActiveState", "")
        if active_state and active_state != "active":
            detail = " / ".join(part for part in (active_state, values.get("SubState", "")) if part)
            info.append(f"{tr('common.state')}: {detail}")
        result = values.get("Result", "")
        if result and result != "success":
            info.append(f"{tr('servers.result')}: {result} ({values.get('ExecMainStatus', '')})")
    elif kind == "box":
        info = [run(extra, "inspect", "-f", "{{.Config.Image}} {{.Created}}", key, timeout=60)[1]]
    elif kind == "proc" and key:
        try:
            path = os.readlink(f"/proc/{key}/exe")
        except OSError:
            path = ""
        try:
            with open(f"/proc/{key}/cmdline", encoding="utf-8", errors="ignore") as handle:
                info = [handle.read().replace("\0", " ")]
        except OSError:
            info = []
    return path, "\n".join(part.strip() for part in info if part and part.strip())
