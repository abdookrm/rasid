"""Removal planning and export tests with a stub platform (no root, no changes)."""

import csv
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rasid import actions, model  # noqa: E402


class StubPackage:
    key = "apt"

    def __init__(self):
        self.previewed = []

    def remove_preview(self, names):
        self.previewed.append(list(names))
        return "preview " + " ".join(names)

    def remove(self, names):
        return [["apt-get", "remove", "-y", *names]]

    def owner(self, path):
        return "openssh-server" if "ssh" in path else ""

    def install(self, names):
        return [["apt-get", "install", "-y", *names]]


class StubPlatform:
    name = "Test Linux"
    container = "docker"

    def __init__(self):
        self.pkg = StubPackage()

    def elevate(self, *cmd):
        return ["pkexec", *cmd]


@pytest.fixture
def stub(monkeypatch):
    plat = StubPlatform()
    monkeypatch.setattr(actions, "platform", lambda: plat)
    monkeypatch.setattr(actions, "run", lambda *cmd, **kw: (0, "/usr/lib/systemd/system/ssh.service"))
    return plat


def app(name, key, size=1024):
    return model.app_row(name=name, source="Test", size=size, date=0, info="1.0", key=key)


def server(name, key):
    return model.server_row(name=name, source="Unit", running=True, boot="enabled",
                            ports="", key=key)


def test_core_packages_are_skipped(stub):
    plan = actions.plan_removal([app("gimp", ("pkg", "gimp")), app("systemd", ("pkg", "systemd")),
                                 app("bash", ("pkg", "bash"))])
    assert plan["packages"] == ["gimp"]
    assert plan["skipped"] == ["systemd", "bash"]
    assert plan["preview"] == "preview gimp"
    assert plan["commands"][0]["cmd"][:2] == ["apt-get", "remove"]


def test_flatpak_snap_and_container_commands(stub):
    plan = actions.plan_removal([
        app("GIMP", ("flatpak", "org.gimp.GIMP", "system")),
        app("Hello", ("snap", "hello")),
        app("redis", ("box", "redis", "docker")),
    ])
    commands = [" ".join(entry["cmd"]) for entry in plan["commands"]]
    assert "flatpak uninstall -y --system org.gimp.GIMP" in commands
    assert "snap remove hello" in commands
    assert "docker rm -f redis" in commands
    assert all(entry["root"] for entry in plan["commands"] if "flatpak" in entry["cmd"][0])


def test_files_outside_home_are_not_trashed(stub, tmp_path, monkeypatch):
    monkeypatch.setattr(actions, "HOME", str(tmp_path))
    inside = tmp_path / "AppRun"
    inside.write_text("x", encoding="utf-8")
    plan = actions.plan_removal([app("AppRun", ("file", str(inside))),
                                 app("passwd", ("file", "/etc/passwd"))])
    assert plan["trash"] == [str(inside)]
    assert plan["skipped"] == ["passwd"]


def test_units_resolve_to_their_owning_package(stub):
    plan = actions.plan_removal([server("ssh.service", ("unit", "ssh.service"))])
    assert plan["packages"] == ["openssh-server"]


def test_export_rows_csv_json_and_html(stub, tmp_path, monkeypatch):
    target = tmp_path / "out"
    monkeypatch.setattr(actions, "export_path", lambda suffix: str(target.with_suffix("." + suffix)))
    rows = [app("bash", ("pkg", "bash"), size=2048), app("<script>", ("pkg", "evil"))]

    csv_path = actions.export_rows(rows, "csv")
    with open(csv_path, encoding="utf-8-sig", newline="") as handle:
        table = list(csv.reader(handle))
    assert table[0][0] == "Name"
    assert [row[0] for row in table[1:]] == ["bash", "<script>"]

    json_path = actions.export_rows(rows, "json")
    payload = json.loads(open(json_path, encoding="utf-8").read())
    assert payload[0]["name"] == "bash" and payload[0]["size"] == 2048

    html_path = actions.export_rows(rows, "html")
    page = open(html_path, encoding="utf-8").read()
    assert "&lt;script&gt;" in page and "<script>" not in page


def test_search_urls_and_reinstall_list(stub, tmp_path, monkeypatch):
    targets = dict(actions.search_urls("ssh.service"))
    assert "flathub" in targets["Flathub"]
    assert "ssh.service" not in targets["Flathub"]
    assert all(" " not in url for url in targets.values())

    monkeypatch.setattr(actions, "export_path", lambda suffix: str(tmp_path / ("list." + suffix)))
    path = actions.reinstall_list([app("bash", ("pkg", "bash")),
                                   app("GIMP", ("flatpak", "org.gimp.GIMP"))])
    body = open(path, encoding="utf-8").read()
    assert "apt-get install -y bash" in body
    assert "flatpak install -y flathub org.gimp.GIMP" in body


def test_failures_filters_results(stub):
    results = [{"entry": {}, "code": 0, "out": ""}, {"entry": {}, "code": 1, "out": "boom"}]
    assert actions.failures(results) == [results[1]]


def test_removed_names_reads_a_legacy_log(tmp_path, monkeypatch):
    """A config written by AppDeck stores bare command lists; no crash, no loss."""
    from rasid import state

    config = tmp_path / "config.json"
    config.write_text(json.dumps({"log": [["dnf", "remove", "htop"],
                                          {"cmd": ["apt", "uninstall", "nano"]}]}), encoding="utf-8")
    monkeypatch.setattr(state, "CONFIG", str(config))
    monkeypatch.setattr(state, "_data", None)

    assert actions.removed_names() == {"htop", "nano"}


def test_leftovers_survive_a_legacy_log(tmp_path, monkeypatch):
    from rasid import state

    config = tmp_path / "config.json"
    config.write_text(json.dumps({"log": [["dnf", "remove", "htop"]]}), encoding="utf-8")
    monkeypatch.setattr(state, "CONFIG", str(config))
    monkeypatch.setattr(state, "_data", None)
    monkeypatch.setattr(actions, "HOME", str(tmp_path))
    monkeypatch.setattr(actions, "lines", lambda *a, **k: [])

    assert actions.leftovers([]) == []


class PrivilegeStub:
    def __init__(self, tool="sudo", works=False):
        self.privilege = tool
        self.works = works

    def can_elevate(self):
        return bool(self.privilege)

    def elevation_works(self):
        return self.works

    def elevate(self, *cmd):
        return [self.privilege, *cmd]


def test_privilege_hint_explains_a_password_prompt(monkeypatch):
    monkeypatch.setattr(actions, "platform", lambda: PrivilegeStub("sudo", works=False))
    assert actions.privilege_hint() == actions.tr("dialogs.privilege_locked")


def test_privilege_hint_reports_a_missing_tool(monkeypatch):
    monkeypatch.setattr(actions, "platform", lambda: PrivilegeStub("", works=False))
    assert actions.privilege_hint() == actions.tr("dialogs.no_privilege")


def test_execute_appends_the_hint_when_sudo_has_no_terminal(monkeypatch):
    monkeypatch.setattr(actions, "platform", lambda: PrivilegeStub("sudo", works=False))
    monkeypatch.setattr(actions, "run", lambda *cmd, timeout=0: (
        1, "sudo: a terminal is required to read the password; either use the -S option"))
    results = actions.execute([{"cmd": ["systemctl", "restart", "sshd"], "root": True}])
    assert results[0]["code"] == 1
    assert actions.tr("dialogs.privilege_locked") in results[0]["out"]


def test_execute_leaves_unrelated_failures_untouched(monkeypatch):
    monkeypatch.setattr(actions, "platform", lambda: PrivilegeStub("sudo", works=True))
    monkeypatch.setattr(actions, "run", lambda *cmd, timeout=0: (1, "Job for sshd.service failed"))
    results = actions.execute([{"cmd": ["systemctl", "restart", "sshd"], "root": True}])
    assert results[0]["out"] == "Job for sshd.service failed"


def test_execute_does_not_decorate_unprivileged_commands(monkeypatch):
    monkeypatch.setattr(actions, "platform", lambda: PrivilegeStub("sudo", works=False))
    monkeypatch.setattr(actions, "run", lambda *cmd, timeout=0: (1, "no tty present"))
    results = actions.execute([{"cmd": ["flatpak", "run", "x"], "root": False}])
    assert results[0]["out"] == "no tty present"
