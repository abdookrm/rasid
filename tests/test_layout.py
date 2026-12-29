"""Table column fitting: the name column must stay readable on narrow windows."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rasid.ui.layout import fitted_widths  # noqa: E402

APPS = [0, 120, 90, 100]
SERVERS = [0, 110, 80, 80, 220]


def test_wide_window_keeps_the_designed_widths():
    assert fitted_widths(APPS, 1000) == APPS
    assert fitted_widths(SERVERS, 1200) == SERVERS


def test_narrow_window_shrinks_the_trailing_columns_only():
    widths = fitted_widths(APPS, 520)
    assert widths[0] == 0
    assert sum(widths[1:]) <= 520 - 34 - 170 + 2
    assert all(width >= 56 for width in widths[1:])
    assert widths[1] > widths[2]


def test_name_column_always_gets_its_minimum():
    for available in (420, 520, 640, 760, 900):
        widths = fitted_widths(SERVERS, available)
        leftover = available - 34 - sum(widths[1:])
        assert leftover >= 170 or widths[1:] == [56, 56, 56, 56]


def test_tiny_window_falls_back_to_the_floor():
    assert fitted_widths(APPS, 200) == [0, 56, 56, 56]


def test_a_single_column_table_needs_no_fitting():
    assert fitted_widths([0], 400) == [0]
    assert fitted_widths([], 400) == [0]


def test_manual_widths_are_left_alone_when_they_fit():
    custom = [0, 60, 70, 80]
    assert fitted_widths(custom, 1000) == custom
