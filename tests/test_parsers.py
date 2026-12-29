"""Parser tests: distro data, sockets and package listings (no GTK, no root)."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rasid import platform, scan_servers  # noqa: E402

FEDORA = """NAME="Fedora Linux"
VERSION_ID=41
ID=fedora
ID_LIKE="fedora"
PRETTY_NAME="Fedora Linux 41 (Workstation Edition)"
"""

UBUNTU = """NAME="Ubuntu"
ID=ubuntu
ID_LIKE=debian
PRETTY_NAME="Ubuntu 24.04.1 LTS"
"""

ARCH = """NAME="Arch Linux"
ID=arch
ID_LIKE=arch
"""

ALPINE = """NAME="Alpine Linux"
ID=alpine
"""


def test_read_os_release_parses_quotes(tmp_path):
    path = tmp_path / "os-release"
    path.write_text(FEDORA, encoding="utf-8")
    data = platform.read_os_release(str(path))
    assert data["ID"] == "fedora"
    assert data["PRETTY_NAME"] == "Fedora Linux 41 (Workstation Edition)"


def test_read_os_release_missing_file_is_empty(tmp_path):
    assert platform.read_os_release(str(tmp_path / "nope")) == {}


def test_family_detection():
    assert platform.family_of(platform.parse_os_release(FEDORA)) == "rpm"
    assert platform.family_of(platform.parse_os_release(UBUNTU)) == "deb"
    assert platform.family_of(platform.parse_os_release(ARCH)) == "arch"
    assert platform.family_of(platform.parse_os_release(ALPINE)) == "alpine"


def test_rpm_listing_parses_size_date_and_vendor():
    text = "bash\t5743287\t1730000000\t5.2.26\tFedora Project\nfirefox\t250000000\t1730000100\t132.0\tMozilla\n"
    rows = platform.parse_rpm_listing(text)
    assert [row["name"] for row in rows] == ["bash", "firefox"]
    assert rows[0]["size"] == 5743287
    assert rows[0]["date"] == 1730000000
    assert rows[1]["vendor"] == "Mozilla"


def test_dpkg_listing_keeps_only_installed_and_converts_kb():
    text = ("bash\t1720\t5.2.26\tinstall ok installed\n"
            "ghost\t100\t1.0\tdeinstall ok config-files\n")
    rows = platform.parse_dpkg_listing(text)
    assert len(rows) == 1
    assert rows[0]["name"] == "bash"
    assert rows[0]["size"] == 1720 * 1024


def test_pacman_listing():
    rows = platform.parse_pacman_listing("bash\t5743287\t5.2.026\nvim\t3000000\t9.1\n")
    assert rows[1]["name"] == "vim"
    assert rows[1]["size"] == 3000000


def test_apk_and_xbps_listing():
    apk = platform.parse_apk_listing("musl-1.2.5-r0\nbusybox-1.36.1-r7\n")
    assert apk[0]["name"] == "musl" and apk[0]["version"] == "1.2.5-r0"
    xbps = platform.parse_xbps_listing("ii bash-5.2.026_1 5743287\n")
    assert xbps[0]["name"] == "bash" and xbps[0]["version"] == "5.2.026_1"


def test_update_parsers():
    assert platform.parse_dnf_updates("bash.x86_64 5.2.26-1.fc41 updates\n")[0]["name"] == "bash"
    apt = ("Inst bash [5.2.21] (5.2.26 jammy-updates [amd64])\n"
           "bash/jammy-updates 5.2.26 amd64 [upgradable from: 5.2.21]\n")
    assert [row["version"] for row in platform.parse_apt_updates(apt)] == ["5.2.26", "5.2.26"]
    pacman = "bash 5.2.26-1 -> 5.2.37-1\n"
    assert platform.parse_pacman_updates(pacman)[0]["version"] == "5.2.37-1"
    zypper = ("S | Repository | Name | Current Version | Available Version | Arch\n"
              "v | repo-oss | bash | 5.2-1 | 5.3-1 | x86_64\n")
    assert platform.parse_zypper_updates(zypper)[0]["name"] == "bash"
    assert platform.parse_apk_updates("bash-5.2.26-r0 < 5.2.37-r0\n")[0]["name"] == "bash"
    assert platform.parse_xbps_updates("bash-5.2.026_1 update 5.2.037_1\n")[0]["name"] == "bash"


def test_parse_ss_marks_loopback_and_finds_process():
    text = ('tcp LISTEN 0 4096 127.0.0.1:631 0.0.0.0:* users:(("cupsd",pid=812,fd=7))\n'
            'tcp LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:* users:(("nginx",pid=900,fd=6))\n'
            'udp UNCONN 0 0 [::1]:5353 [::]:* users:(("avahi",pid=700,fd=12))\n')
    found = scan_servers.parse_ss(text)
    assert ("tcp", "631", True, "cupsd", 812) in found
    assert ("tcp", "8080", False, "nginx", 900) in found
    assert ("udp", "5353", True, "avahi", 700) in found


def test_parse_netstat():
    text = ("Proto Recv-Q Send-Q Local Address Foreign Address State PID/Program\n"
            "tcp 0 0 0.0.0.0:22 0.0.0.0:* LISTEN 845/sshd\n"
            "tcp6 0 0 :::80 :::* LISTEN 901/nginx\n")
    found = scan_servers.parse_netstat(text)
    assert ("tcp", "22", True, "sshd", 845) in found
    assert ("tcp6", "80", True, "nginx", 901) in found


def test_parse_proc_net_uses_inode_map(tmp_path):
    table = tmp_path / "tcp"
    table.write_text("  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
                     "   0: 0100007F:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000        0 4242 1\n",
                     encoding="utf-8")
    comm = tmp_path / "321" / "comm"
    comm.parent.mkdir()
    comm.write_text("nginx\n", encoding="utf-8")
    found = scan_servers.parse_proc_net([(str(table), "tcp")], {"4242": 321}, comm_root=str(tmp_path))
    assert found == [("tcp", "8080", True, "nginx", 321)]


# ------------------------------------------------------- desktop index and batching

def test_desktop_index_matches_exactly_and_by_prefix():
    from rasid import scan_apps

    index = scan_apps.DesktopIndex({
        "org.gnome.Nautilus": {"Name": "Files", "Icon": "system-file-manager"},
        "firefox": {"Name": "Firefox", "Icon": "firefox"},
        "gimp": {"Name": "GIMP", "Icon": "gimp"},
    })
    assert scan_apps._match_desktop(index, "firefox")["Name"] == "Firefox"
    assert scan_apps._match_desktop(index, "Firefox")["Name"] == "Firefox"
    assert scan_apps._match_desktop(index, "org.gnome.nautilus")["Name"] == "Files"
    # underscore spellings are aliases of the dash form
    dashed = scan_apps.DesktopIndex({"gnome-terminal": {"Name": "Terminal"}})
    assert scan_apps._match_desktop(dashed, "gnome_terminal")["Name"] == "Terminal"
    # a package name that only shares the first six characters still matches
    assert scan_apps._match_desktop(index, "firefox-esr")["Name"] == "Firefox"
    assert scan_apps._match_desktop(index, "nothing-here") == {}


def test_desktop_index_agrees_with_the_slow_path():
    from rasid import scan_apps

    entries = {f"app-{index}": {"Name": f"App {index}"} for index in range(40)}
    fast = scan_apps.DesktopIndex(entries)
    for name in list(entries) + ["app-7", "APP-9", "app_3", "missing", ""]:
        assert scan_apps._match_desktop(fast, name) == scan_apps._match_desktop(entries, name)


def test_package_owners_queries_each_path_once_and_runs_in_parallel():
    import threading

    from rasid.platform import PackageManager

    class Stub(PackageManager):
        def __init__(self):
            self.calls = []
            self.gate = threading.Barrier(4, timeout=10)

        def owner(self, path):
            self.calls.append(path)
            self.gate.wait()
            return "pkg-" + path.rsplit("/", 1)[-1]

    stub = Stub()
    paths = [f"/usr/share/applications/a{i}.desktop" for i in range(4)] * 2
    owned = stub.owners(paths)
    assert len(stub.calls) == 4, "duplicate paths must be queried once"
    assert owned["/usr/share/applications/a1.desktop"] == "pkg-a1.desktop"
    assert set(owned) == set(paths)
    assert stub.owners([]) == {}


SYSTEM_UNITS_OUTPUT = """\
sshd.service loaded active running OpenSSH server daemon
cups.service loaded failed failed CUPS Scheduler
user@1000.service loaded active running User Manager for UID 1000
getty@tty1.service loaded active running Getty on tty1
"""

UNIT_FILES_OUTPUT = """\
sshd.service enabled enabled
cups.service enabled enabled
user@.service static -
"""


def _systemd_stub(monkeypatch, units_output=SYSTEM_UNITS_OUTPUT, files_output=UNIT_FILES_OUTPUT):
    from rasid import platform as platform_module

    def fake_lines(*cmd, timeout=600):
        if "list-unit-files" in cmd:
            return files_output.splitlines() if cmd[1] == "--system" else []
        if "list-units" in cmd:
            return units_output.splitlines() if cmd[1] == "--system" else []
        return []

    monkeypatch.setattr(platform_module, "lines", fake_lines)
    return platform_module.Systemd()


def test_systemd_units_keep_state_and_instantiated_units(monkeypatch):
    units = {unit["name"]: unit for unit in _systemd_stub(monkeypatch).units()}
    assert units["sshd.service"]["active"] is True
    assert units["sshd.service"]["state"] == "active"
    assert units["cups.service"]["active"] is False
    assert units["cups.service"]["state"] == "failed"
    assert "user@1000.service" in units, "running instances must not be hidden by the template"
    assert "getty@tty1.service" in units
    assert "user@.service" not in units, "the template itself has no state to control"


def test_systemd_units_do_not_duplicate_units_across_sources(monkeypatch):
    names = [unit["name"] for unit in _systemd_stub(monkeypatch).units()]
    assert names.count("sshd.service") == 1


def test_systemd_failed_units_are_read_even_with_a_non_zero_exit(monkeypatch):
    from rasid import platform as platform_module

    def fake_run(*cmd, timeout=600):
        if "--failed" in cmd and cmd[1] == "--system":
            return 1, "cups.service loaded failed failed CUPS Scheduler\n"
        return 0, ""

    monkeypatch.setattr(platform_module, "run", fake_run)
    assert platform_module.Systemd().failed() == {"cups.service"}


def test_unit_state_key_names_the_real_state():
    from rasid import model

    assert model.unit_state_key({"unit_state": "failed", "running": False}) == "servers.state.failed"
    assert model.unit_state_key({"unit_state": "activating", "running": False}) == "servers.state.activating"
    assert model.unit_state_key({"unit_state": "active", "running": True}) == "servers.running"
    assert model.unit_state_key({"unit_state": "", "running": False}) == "servers.stopped"
