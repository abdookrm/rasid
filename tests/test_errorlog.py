"""Error log: writing, rotating, reporting and never raising."""

import os

import pytest

from rasid import VERSION, errorlog


@pytest.fixture(autouse=True)
def cache_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    errorlog._context["page"] = "startup"
    yield tmp_path
    errorlog._context["page"] = "startup"


def test_record_writes_page_level_and_detail(tmp_path):
    errorlog.set_page("apps")
    errorlog.record("error", "boom", "Traceback line")
    body = open(errorlog.path(), encoding="utf-8").read()
    assert "[error]" in body
    assert "[apps]" in body
    assert "boom" in body
    assert "Traceback line" in body


def test_record_survives_an_unwritable_directory(monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", "/proc/definitely/not/writable")
    assert errorlog.record("error", "still fine")
    assert errorlog.lines() == []


def test_log_rotates_when_it_grows(monkeypatch, tmp_path):
    monkeypatch.setattr(errorlog, "MAX_BYTES", 200)
    for index in range(60):
        errorlog.record("info", f"line {index} " + "x" * 40)
    assert os.path.exists(errorlog.path())
    assert os.path.exists(errorlog.path() + ".1")
    assert os.path.getsize(errorlog.path()) < 2000


def test_report_has_environment_and_tail():
    errorlog.record("warning", "a warning")
    report = errorlog.report()
    assert f"rasid: {VERSION}" in report
    assert "python:" in report
    assert "a warning" in report


def test_clear_removes_the_file():
    errorlog.record("error", "gone soon")
    errorlog.clear()
    body = open(errorlog.path(), encoding="utf-8").read()
    assert "gone soon" not in body
    assert "cleared" in body


def test_save_writes_a_readable_file(tmp_path):
    errorlog.record("error", "saved")
    target = tmp_path / "report.txt"
    assert errorlog.save(str(target)) == str(target)
    assert "saved" in target.read_text(encoding="utf-8")


def test_save_reports_a_bad_target():
    assert errorlog.save("/proc/nope/report.txt").startswith("error: ")


def test_hooks_capture_a_traceback():
    try:
        raise ValueError("hooked")
    except ValueError:
        errorlog._excepthook(*__import__("sys").exc_info())
    body = open(errorlog.path(), encoding="utf-8").read()
    assert "ValueError: hooked" in body
    assert "Traceback" in body
