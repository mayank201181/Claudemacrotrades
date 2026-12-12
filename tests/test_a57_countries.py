"""A57-018: 2s10s prefers the publisher's matched slope; a monthly-average 10y is set against the same month's mean 2y."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'countries'))
import derive


def _run(pts):
    return derive.derive(pts, ['Australia'], {})


def test_slope_wins():
    pts = {('Australia', 'yield_2y'): [('2026-12-10', 4.0), ('2026-12-11', 4.0)],
           ('Australia', 'yield_10y'): [('2026-11-01', 5.0)],
           ('Australia', 'slope_2s10s'): [('2026-12-10', 61.5), ('2026-12-11', 60.0)]}
    assert _run(pts)[('Australia', 'curve_2s10s')] == [('2026-12-10', 61.5), ('2026-12-11', 60.0)]


def test_monthly_10y_uses_month_mean_2y():
    y2 = [(f'2026-10-{d:02d}', 3.0) for d in range(1, 29)] + [(f'2026-11-{d:02d}', 4.0 if d < 15 else 3.0) for d in range(1, 29)]
    y10 = [(f'2026-{m:02d}-01', 5.0) for m in range(1, 12)]
    out = _run({('Australia', 'yield_2y'): y2, ('Australia', 'yield_10y'): y10})[('Australia', 'curve_2s10s')]
    assert out == [('2026-10-01', 200.0), ('2026-11-01', 150.0)]
