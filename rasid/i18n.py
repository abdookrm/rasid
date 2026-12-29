"""Single translation catalogue with locale metadata and RTL helpers."""

import json
import os

DEFAULT = "en"
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")

# code, native name, text direction
LANGS = [
    ("ar", "العربية", "rtl"),
    ("en", "English", "ltr"),
    ("es", "Español", "ltr"),
    ("fr", "Français", "ltr"),
    ("de", "Deutsch", "ltr"),
    ("ru", "Русский", "ltr"),
    ("zh", "简体中文", "ltr"),
    ("pt", "Português", "ltr"),
]
CODES = [code for code, _name, _dir in LANGS]

_cache = {}
_current = DEFAULT
_digits = "latin"

ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def load(code):
    if code in _cache:
        return _cache[code]
    path = os.path.join(DIR, f"{code}.json")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    _cache[code] = data if isinstance(data, dict) else {}
    return _cache[code]


def set_language(code):
    global _current
    _current = code if code in CODES else DEFAULT
    return _current


def language():
    return _current


def direction(code=None):
    code = code or _current
    for known, _name, text_dir in LANGS:
        if known == code:
            return text_dir
    return "ltr"


def is_rtl(code=None):
    return direction(code) == "rtl"


def native_name(code):
    for known, name, _dir in LANGS:
        if known == code:
            return name
    return code


def set_digits(mode):
    global _digits
    _digits = "arabic" if mode == "arabic" else "latin"


def digits_mode():
    return _digits


def num(text):
    """Shape ASCII digits for locales that ask for Arabic-Indic digits."""
    if _digits != "arabic" or _current != "ar":
        return str(text)
    return str(text).translate(ARABIC_DIGITS)


def tr(key, **values):
    catalogue = load(_current)
    text = catalogue.get(key)
    if text is None:
        text = load(DEFAULT).get(key, key)
    if values:
        try:
            text = text.format(**values)
        except (KeyError, IndexError, ValueError):
            pass
    return text


def plural(key, count):
    text = tr(key)
    return text.format(count=count) if "{count}" in text else text


def missing_keys(code):
    """Return (missing, extra) compared with the English catalogue."""
    base = set(load(DEFAULT))
    other = set(load(code))
    return sorted(base - other), sorted(other - base)


def placeholders(text):
    found, depth, current = set(), 0, ""
    for char in text:
        if char == "{":
            depth += 1
            current = ""
        elif char == "}" and depth:
            depth -= 1
            found.add(current)
        elif depth:
            current += char
    return found
