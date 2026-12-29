"""Command line smoke tests: version, JSON inventory and argument validation."""

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args, **kwargs):
    env = dict(os.environ)
    env["HOME"] = str(kwargs["home"])
    env["XDG_CONFIG_HOME"] = str(kwargs["home"])
    env["XDG_CACHE_HOME"] = str(kwargs["home"])
    return subprocess.run([sys.executable, "-m", "rasid", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=180)


def test_version_flag(tmp_path):
    done = run("--version", home=tmp_path)
    assert done.returncode == 0
    assert done.stdout.strip().startswith("Rasid 7.")


def test_json_servers_inventory(tmp_path):
    done = run("--json", "--servers", home=tmp_path)
    assert done.returncode == 0, done.stderr
    payload = json.loads(done.stdout)
    assert payload["version"].startswith("7.")
    assert "servers" in payload and "apps" not in payload
    for row in payload["servers"]:
        assert set(row) == {"name", "source", "running", "state", "boot", "ports"}


def test_unknown_language_is_rejected(tmp_path):
    done = run("--lang", "klingon", home=tmp_path)
    assert done.returncode == 2
    assert "invalid choice" in done.stderr
