"""Process helpers and small pure functions shared by the whole app."""

import os
import re
import shutil
import subprocess
import time

ENV = {**os.environ, "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"}


def which(name):
    return shutil.which(name)


def run(*cmd, timeout=600):
    """Run a command without a shell and return (code, stdout+stderr)."""
    if not cmd or not cmd[0]:
        return 127, ""
    if not shutil.which(cmd[0]) and not os.path.exists(cmd[0]):
        return 127, ""
    try:
        done = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env=ENV,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)
    return done.returncode, done.stdout + (done.stderr if done.returncode else "")


def lines(*cmd, timeout=600):
    code, out = run(*cmd, timeout=timeout)
    return out.splitlines() if code == 0 else []


def human(size):
    """1024-based size with a single decimal, em dash for zero."""
    try:
        value = float(size or 0)
    except (TypeError, ValueError):
        return "—"
    if value <= 0:
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}"
        value /= 1024


def day(stamp):
    try:
        return time.strftime("%Y-%m-%d", time.localtime(float(stamp))) if stamp else "—"
    except (ValueError, OSError):
        return "—"


def age_days(stamp):
    try:
        return int((time.time() - float(stamp)) / 86400)
    except (TypeError, ValueError):
        return None


def mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0


def du(path):
    """Total bytes of a file or directory, cheaply when possible."""
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
    except OSError:
        return 0
    if shutil.which("du"):
        code, out = run("du", "-sb", path, timeout=60)
        if code == 0:
            for token in reversed(out.split()):
                if token.isdigit():
                    return int(token)
        return 0
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                continue
    return total


def to_int(value, default=0):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


BIDI_START = "\u2068"  # FIRST STRONG ISOLATE
BIDI_END = "\u2069"  # POP DIRECTIONAL ISOLATE


def bidi(value):
    """Isolate a mixed-direction value so RTL text cannot reorder it."""
    text = str(value if value is not None else "")
    if not text:
        return ""
    return f"{BIDI_START}{text}{BIDI_END}"


_EXTRA = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def clean(text):
    return _EXTRA.sub("", str(text or "")).strip()
