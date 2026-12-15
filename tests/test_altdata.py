"""Alt data tab: holiday comparator, comparison maths, desk pack parsing, desk health. No network."""
import datetime as dt
import importlib.util
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from altdata import core  # noqa: E402
from altdata.build import ordinal_pct, read  # noqa: E402
from altdata.holidays import comparator, easter  # noqa: E402

D = dt.date


def test_comparator_holidays_and_plain_days():
    assert comparator(D(2026, 12, 8)) == (D(2025, 12, 9), None)            # Tuesday vs Tuesday
    assert comparator(D(2026, 12, 24)) == (D(2025, 12, 24), "Christmas")   # Christmas Eve vs Christmas Eve
    assert comparator(D(2027, 1, 1)) == (D(2026, 1, 1), "Christmas")       # New Year sits in last year's window
    assert comparator(D(2026, 11, 29)) == (D(2025, 11, 30), "Thanksgiving")  # Sunday after vs Sunday after
    assert comparator(D(2026, 4, 5)) == (D(2025, 4, 20), "Easter")
    assert easter(2019) == D(2019, 4, 21) and easter(2026) == D(2026, 4, 5)
    c, _ = comparator(D(2026, 12, 8), 7)  # several years back: same weekday nearest the calendar date
    assert c.weekday() == D(2026, 12, 8).weekday() and abs((c - D(2019, 12, 8)).days) <= 3


def _synthetic(growth):
    """Weekly pattern x yearly growth, Christmas spike on the 25th: holiday-adjusted YoY must equal the growth."""
    days = pd.date_range("2018-01-01", "2026-12-31").date
    vals = {}
    for d in days:
        base = 2.0e6 * (1 + growth) ** (d.year - 2018) * (1.2 if d.weekday() in (4, 6) else 1.0)
        if d.month == 12 and 20 <= d.day <= 26:
            base *= 1.3
        vals[d] = base
    return pd.Series(vals)


def test_daily_holiday_adjusted_yoy_recovers_growth():
    s = _synthetic(0.03)
    res = core.daily(s[s.index <= D(2026, 12, 24)])
    L = res["latest"]
    assert abs(L["yoy7_adj"] - 0.03) < 1e-9          # holiday-adjusted: clean
    assert abs(L["yoy7"] - 0.03) > 1e-3              # day-aligned: distorted by the shifted Christmas spike
    assert abs(L["yoy91"] - 0.03) < 0.01
    assert L["holiday"] == "Christmas" and L["mtd"]["days"] == 24
    assert res["hist"]["d"][-1] == "2026-12-24"


def test_weekly_and_level():
    idx = [D(2010, 1, 1) + dt.timedelta(weeks=i) for i in range(900)]
    s = pd.Series([100.0 * 1.02 ** (i / 52) for i in range(900)], index=idx)
    w = core.weekly(s)["latest"]
    assert abs(w["yoy4"] - 0.02) < 1e-3 and w["seasonal_rank"] == 1
    lv = core.level(s, base=100.0)["latest"]
    assert lv["pct"] >= 99.9 and lv["vs_base"] > 0


def test_ordinal_and_read_never_bare_level():
    assert [ordinal_pct(x) for x in (1, 2, 3, 11, 12, 22, None)] == ["1st pct", "2nd pct", "3rd pct", "11th pct", "12th pct", "22nd pct", "pct n/a"]
    res = core.daily(_synthetic(0.01))
    txt = read(dict(kind="daily"), res)
    assert "YoY" in txt and "holiday-adjusted" in txt


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SUMMARY = ("ALT DATA 2026-12-15T04:30Z (built 2026-12-15 SGT) | header\n"
           "tsa | TSA checkpoint throughput (US) | as of 2026-12-13 | max lag 4d | current | 7-day YoY -6.4%\n"
           "jet | Jet fuel (US) | as of n/a | max lag 13d | UNAVAILABLE (HTTPError: 503)\n")


def test_deskpack_recomputes_state():
    dp = _load("scripts/deskpack/deskpack.py", "deskpack_alt")
    dp.get = lambda path, as_json=True, timeout=60: SUMMARY
    out, n, head = dp.alt_data(D(2026, 12, 15))
    assert head == "2026-12-15T04:30Z" and n == 0 and "(current): 7-day YoY -6.4%" in out[0] and "UNAVAILABLE" in out[1]
    out, n, _ = dp.alt_data(D(2026, 12, 19))
    assert n == 1 and "(STALE by 2 days)" in out[0]


def test_bundle_keeps_alt_section():
    import types
    bundle = _load("scripts/bundle/bundle.py", "bundle_alt")
    fake = types.SimpleNamespace(main=lambda: print("0 INDEX\n\nT TA SUMMARY\nta row\n\nA ALT DATA (x)\n- TSA row\n\nR DESK REFERENCE"))
    bundle.importlib.util.module_from_spec = lambda spec: fake
    bundle.importlib.util.spec_from_file_location = lambda *a: types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda m: None))
    out = "\n".join(bundle.deskpack())
    assert "- TSA row" in out and "ta row" not in out


def test_desk_health_alt_tab():
    from scripts import desk_health as h
    now = dt.datetime(2026, 12, 15, 1, 0, tzinfo=dt.timezone.utc)
    doc = dict(built_at="2026-12-14T22:20:00+00:00", errors=[], series=[
        dict(id="tsa", as_of="2026-12-13", max_lag=4), dict(id="jet", as_of="2026-11-20", max_lag=13),
        dict(id="wei", error="HTTPError")])
    t = h.alt_tab(doc, now)
    assert t["status"] == "warn" and t["repair"] is None and t["stale"] == ["jet 2026-11-20", "wei unavailable"]
    t = h.alt_tab(dict(doc, built_at="2026-12-13T08:00:00+00:00"), now)
    assert t["status"] == "fail" and t["repair"] == "alt.yml"
