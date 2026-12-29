"""Optional online lookup: sends the item name only, and only when asked."""

import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .i18n import language, tr

CACHE = {}
UA = {"User-Agent": "Rasid/6.1 (+https://github.com/abdookrm/rasid)"}


def fetch(url, headers=None, timeout=8):
    request = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def _flatpak(key):
    data = fetch("https://flathub.org/api/v2/appstream/" + urllib.parse.quote(key))
    text = re.sub("<[^>]+>", " ", data.get("description") or data.get("summary") or "")
    return "Flathub", " ".join(text.split()), "https://flathub.org/apps/" + key


def _snap(slug):
    data = fetch(f"https://api.snapcraft.io/v2/snaps/info/{slug}?fields=summary,description",
                 {"Snap-Device-Series": "16"})["snap"]
    return "Snap Store", f"{data.get('summary', '')}\n{data.get('description', '')}", "https://snapcraft.io/" + slug


def _fedora(slug):
    data = fetch("https://mdapi.fedoraproject.org/rawhide/pkg/" + slug)
    return "Fedora", f"{data.get('summary', '')}\n{data.get('description', '')}", \
        "https://packages.fedoraproject.org/pkgs/" + slug


def _github(slug):
    items = fetch(f"https://api.github.com/search/repositories?q={slug}+in:name&sort=stars&per_page=10")["items"]
    lookup = urllib.parse.unquote(slug).lower()
    match = next((item for item in items if item["name"].lower() == lookup), items[0] if items else None)
    if not match:
        raise ValueError("no repository")
    return "GitHub", f"{match['full_name']} · ★ {match['stargazers_count']}\n{match['description'] or ''}", match["html_url"]


def _docker(slug):
    data = fetch(f"https://hub.docker.com/v2/repositories/library/{slug}/")
    return "Docker Hub", data.get("description", ""), "https://hub.docker.com/_/" + slug


def _pypi(slug):
    data = fetch("https://pypi.org/pypi/{}/json".format(urllib.parse.quote(slug)))["info"]
    return "PyPI", data.get("summary", ""), data.get("package_url", "")


def _npm(slug):
    data = fetch("https://registry.npmjs.org/" + urllib.parse.quote(slug, safe=""))
    return "npm", data.get("description", ""), "https://www.npmjs.com/package/" + slug


def _wiki(name):
    langs = ("ar", "en") if language() == "ar" else ("en",)
    for code in langs:
        for title in (name + "_(software)", name):
            try:
                data = fetch(f"https://{code}.wikipedia.org/api/rest_v1/page/summary/"
                             + urllib.parse.quote(title.replace(" ", "_")))
            except Exception:
                continue
            about = (data.get("extract") or "")[:400].lower()
            if re.search(r"software|server|application|program|browser|database|برنامج|تطبيق|خادم", about):
                return tr("details.source"), data["extract"], data["content_urls"]["desktop"]["page"]
    return None


def _safe(function, *args):
    try:
        return function(*args)
    except Exception:
        return None


def lookup(row):
    """Return a list of (source, text, url) for the given row."""
    kind, key = row["key"][:2]
    name = re.sub(r"(\.service| \(PID.*)$", "", row["name"] if kind != "pkg" else key).strip()
    slug = urllib.parse.quote(name.lower().replace(" ", "-"))
    cache_key = (kind, name)
    if cache_key in CACHE:
        return CACHE[cache_key]

    sources = {"flatpak": [_flatpak], "snap": [_snap], "pkg": [_fedora, _snap],
               "unit": [_fedora, _docker], "box": [_docker], "proc": [_fedora, _docker, _npm]}.get(
        kind, [_snap, _npm, _pypi])
    jobs = [("wiki", lambda: _wiki(name))] + [(f.__name__, (lambda f=f: f(key if f is _flatpak else slug)))
                                             for f in sources]
    found = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for result in pool.map(lambda job: _safe(job[1]), jobs):
            if result:
                source, text, url = result
                found.append((source, " ".join(text.split())[:500], url))
    if found:
        CACHE[cache_key] = found
    return found
