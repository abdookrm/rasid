"""Update check: version parsing, asset choice and offline behaviour."""

import json
import urllib.error

from rasid import update

RELEASE = {
    "tag_name": "v7.0.2",
    "name": "Rasid 7.0.2",
    "body": "notes here",
    "html_url": "https://github.com/o/r/releases/tag/v7.0.2",
    "published_at": "2026-01-01T00:00:00Z",
    "assets": [
        {"name": "rasid-7.0.2-1.noarch.rpm", "browser_download_url": "rpm", "size": 10},
        {"name": "rasid_7.0.2-1_all.deb", "browser_download_url": "deb", "size": 20},
        {"name": "Rasid-7.0.2-x86_64.AppImage", "browser_download_url": "appimage", "size": 30},
        {"name": "SHA256SUMS", "browser_download_url": "sums", "size": 1},
    ],
}


def test_parse_accepts_tags_and_suffixes():
    assert update.parse("v7.0.2") == (7, 0, 2)
    assert update.parse("7.1") == (7, 1, 0)
    assert update.parse("7.0.2-beta1") == (7, 0, 2)
    assert update.parse("") == (0, 0, 0)


def test_is_newer_compares_numbers_not_strings():
    assert update.is_newer("7.0.10", "7.0.9")
    assert not update.is_newer("7.0.9", "7.0.10")
    assert not update.is_newer("7.0.1", "7.0.1")


def test_normalize_keeps_notes_and_assets():
    found = update.normalize(RELEASE)
    assert found["version"] == "7.0.2"
    assert found["notes"] == "notes here"
    assert len(found["assets"]) == 4
    assert found["assets"][0]["url"] == "rpm"


def test_asset_for_picks_the_distribution_package():
    assets = update.normalize(RELEASE)["assets"]
    assert update.asset_for(assets, "rpm")["url"] == "rpm"
    assert update.asset_for(assets, "deb")["url"] == "deb"
    assert update.asset_for(assets, "arch")["url"] == "appimage"
    assert update.asset_for([], "rpm") is None


def test_check_reports_newer(monkeypatch):
    monkeypatch.setattr(update, "fetch", lambda *_a, **_k: RELEASE)
    result = update.check("7.0.1")
    assert result["status"] == "newer"
    assert result["latest"]["version"] == "7.0.2"


def test_check_reports_current(monkeypatch):
    monkeypatch.setattr(update, "fetch", lambda *_a, **_k: RELEASE)
    assert update.check("7.0.2")["status"] == "current"
    assert update.check("7.1.0")["status"] == "current"


def test_check_never_raises_offline(monkeypatch):
    def offline(*_a, **_k):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(update, "fetch", offline)
    result = update.check()
    assert result["status"] == "error"
    assert "no network" in result["error"]
    assert result["latest"] is None


def test_check_rejects_an_empty_release(monkeypatch):
    monkeypatch.setattr(update, "fetch", lambda *_a, **_k: {"tag_name": ""})
    assert update.check()["status"] == "error"


def test_fetch_parses_json(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps(RELEASE).encode()

    monkeypatch.setattr(update.urllib.request, "urlopen", lambda *_a, **_k: Response())
    assert update.fetch()["tag_name"] == "v7.0.2"


def test_plain_notes_removes_markdown():
    notes = "# راصد 7.1.0\n\n- **إشعارات** أذكى\n- [رابط](https://x) و`كود`\n"
    cleaned = update.plain_notes(notes)
    assert cleaned.startswith("راصد 7.1.0")
    assert "**" not in cleaned and "`" not in cleaned
    assert "• إشعارات أذكى" in cleaned
    assert "رابط" in cleaned and "https://x" not in cleaned


def test_plain_notes_handles_empty():
    assert update.plain_notes("") == ""
    assert update.plain_notes(None) == ""
