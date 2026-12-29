"""Locale catalogue tests: completeness, placeholders, direction and digits."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rasid import i18n  # noqa: E402


def test_every_language_is_listed_and_loadable():
    assert i18n.CODES == ["ar", "en", "es", "fr", "de", "ru", "zh", "pt"]
    for code in i18n.CODES:
        data = i18n.load(code)
        assert len(data) > 150, code
        assert data, code


def test_catalogues_share_the_same_keys():
    english = set(i18n.load("en"))
    for code in i18n.CODES:
        keys = set(i18n.load(code))
        assert keys == english, f"{code}: missing={sorted(english - keys)} extra={sorted(keys - english)}"


def test_placeholders_match_english():
    for key, text in i18n.load("en").items():
        expected = i18n.placeholders(text)
        for code in i18n.CODES:
            if code == "en":
                continue
            assert i18n.placeholders(i18n.load(code)[key]) == expected, f"{code}:{key}"


def test_no_untranslated_arabic_leaks_into_other_catalogues():
    allowed = {"settings.digits_arabic"}
    for code in i18n.CODES:
        if code == "ar":
            continue
        for key, text in i18n.load(code).items():
            if key in allowed:
                continue
            assert not any("\u0600" <= char <= "\u06ff" for char in text), f"{code}:{key}={text}"


def test_direction_and_names():
    assert i18n.is_rtl("ar")
    assert not i18n.is_rtl("en")
    assert i18n.native_name("ar") == "العربية"
    assert i18n.direction("unknown") == "ltr"


def test_set_language_falls_back_to_english():
    assert i18n.set_language("de") == "de"
    assert i18n.set_language("xx") == "en"
    i18n.set_language("en")


def test_tr_substitutes_values_and_keeps_missing_keys_visible():
    i18n.set_language("en")
    assert i18n.tr("dialogs.kill", pid=42) == "Send SIGTERM to process 42?"
    assert i18n.tr("no.such.key") == "no.such.key"


def test_arabic_digits_switch():
    i18n.set_language("ar")
    i18n.set_digits("arabic")
    assert i18n.num("123") == "١٢٣"
    i18n.set_digits("latin")
    assert i18n.num("123") == "123"
    i18n.set_language("en")
    i18n.set_digits("arabic")
    assert i18n.num("123") == "123"
    i18n.set_digits("latin")


def test_missing_keys_report():
    missing, extra = i18n.missing_keys("en")
    assert missing == [] and extra == []
