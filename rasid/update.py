"""Check GitHub for a newer Rasid release and point at the right package."""

import json
import os
import re
import urllib.request

from . import VERSION

REPO = os.environ.get("RASID_REPO") or "abdookrm/rasid"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"
TIMEOUT = 8
UA = {"User-Agent": f"Rasid/{VERSION}", "Accept": "application/vnd.github+json"}


def parse(text):
    """'v7.0.2' or '7.0.2-beta' -> (7, 0, 2). Missing parts count as zero."""
    numbers = re.findall(r"\d+", str(text or "").split("-")[0])
    return tuple(int(part) for part in numbers[:3]) + (0,) * (3 - len(numbers[:3]))


def is_newer(candidate, current=VERSION):
    return parse(candidate) > parse(current)


def fetch(url=API, timeout=TIMEOUT):
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def normalize(data):
    assets = [{"name": item.get("name", ""), "url": item.get("browser_download_url", ""),
               "size": item.get("size", 0)} for item in data.get("assets") or []]
    return {
        "version": str(data.get("tag_name") or "").lstrip("v") or data.get("name", ""),
        "tag": data.get("tag_name") or "",
        "name": data.get("name") or data.get("tag_name") or "",
        "notes": (data.get("body") or "").strip(),
        "url": data.get("html_url") or PAGE,
        "published": data.get("published_at") or "",
        "assets": assets,
    }


def plain_notes(text):
    """Release notes are Markdown; the dialog shows readable plain text."""
    lines = []
    for line in str(text or "").splitlines():
        line = re.sub(r"^\s{0,3}#{1,6}\s*", "", line)
        line = re.sub(r"^\s*[-*+]\s+", "• ", line)
        line = re.sub(r"!?\[([^\]]*)\]\(([^)]*)\)", r"\1", line)
        line = re.sub(r"(\*\*|__|`)", "", line)
        lines.append(line.rstrip())
    return "\n".join(lines).strip()


def latest(timeout=TIMEOUT):
    return normalize(fetch(API, timeout))


def asset_for(assets, family=""):
    """The package that fits this system, falling back to the AppImage."""
    wanted = {"rpm": (".rpm",), "deb": (".deb",), "arch": (".pkg.tar",)}.get(family, ())
    for suffix in wanted:
        for item in assets:
            if item["name"].endswith(suffix):
                return item
    for suffix in (".AppImage", ".tar.gz"):
        for item in assets:
            if item["name"].endswith(suffix):
                return item
    return None


def check(current=VERSION, timeout=TIMEOUT):
    """Never raises: returns {'status': 'newer'|'current'|'error', ...}."""
    try:
        found = latest(timeout)
    except Exception as error:  # offline, rate limit, proxy, DNS
        return {"status": "error", "error": str(error), "latest": None}
    if not found["version"]:
        return {"status": "error", "error": "empty release", "latest": None}
    return {"status": "newer" if is_newer(found["version"], current) else "current",
            "latest": found, "current": current}
