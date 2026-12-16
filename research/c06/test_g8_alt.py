"""Calendar-boundary and source-gap tests for the Alt data family."""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest
from pandas.tseries.holiday import USFederalHolidayCalendar

from altdata import build, core, holidays
from altdata.sources import dts, hkimmd


SEED = 20261216
TODAY = datetime.strptime(str(SEED), "%Y%m%d").date()


def series(end=TODAY, n=3100):
    return pd.Series([float(1+i%11) for i in range(n)],
                     index=[end-timedelta(days=i) for i in reversed(range(n))])


def test_daily_denominators_exclude_entire_pandemic_windows():
    days = series()
    latest = core.daily(days, holidays=holidays.PLAIN)["latest"]
    for n,field in [(7,"pct_n"),(28,"pct_n_28"),(91,"pct_n_91")]:
        # The prior period starts 364 + n-1 days before the date.
        assert latest[field] == (TODAY-core.COVID[1]).days - 364 - (n-1)
    # An Easter comparison uses a different prior date than t−364.
    date = core.COVID[1].replace(year=core.COVID[1].year+1) + timedelta(days=4)
    adjusted = core.daily(series(date), pct_start=date)["latest"]
    assert adjusted["pct_n"] == int(all(holidays.comparator(date-timedelta(days=i))[0]>core.COVID[1] for i in range(7)))


def test_overlay_excludes_pandemic_seasons_and_keeps_current_year():
    end = TODAY.replace(month=12,day=31)
    vals = series(end)
    vals.iloc[-7:] = 123.
    panel = core.daily(vals, holidays=holidays.PLAIN)
    label = str(end.year)
    assert not set(map(str,range(core.COVID[0].year,core.COVID[1].year+1))) & panel["overlay"]["series"].keys()
    assert panel["overlay"]["series"][label][-31] == 123.
    years = panel["latest"]["seasonal_years"]
    assert len(set(years))==len(years) and years[-1]==end.year


def test_zero_ship_counts_are_real_and_zero_base_does_not_break_panel():
    vals = series()
    vals.iloc[-7:] = 0.
    out = core.daily(vals, holidays=holidays.PLAIN)["latest"]
    assert out["yoy7_adj"] == -1 and out["vs2019_7"] == -1
    assert out["seasonal_rank"] == len(out["seasonal_years"])
    vals.iloc[-371:-364] = 0.
    out = core.daily(vals, holidays=holidays.PLAIN)["latest"]
    assert out["day_yoy"] is None and out["yoy7_adj"] is None
    assert out["yoy28_adj"] is not None


def test_missing_month_day_withholds_mtd_and_zero_is_not_a_sign_change():
    vals = series()
    vals[:] = 1.
    vals.iloc[-1] = 2.
    out = core.daily(vals.drop(TODAY-timedelta(days=12)), holidays=holidays.PLAIN)["latest"]
    assert out["mtd"] is None
    assert core.daily(vals, holidays=holidays.PLAIN)["latest"]["flip28"] is None


def test_weekly_dates_do_not_slide_across_gaps():
    vals = series()[::7]
    gap = vals.drop(vals.index[-10])
    now = core.weekly(gap)["latest"]
    expected = vals.iloc[-4:].mean()/vals.iloc[-56:-52].mean()-1
    assert now["yoy4"]==pytest.approx(expected, abs=5e-5)
    assert now["yoy13"] is None and now["pct_yoy13"] is None
    assert core.weekly(vals.drop(vals.index[-53]))["latest"]["wk_yoy"] is None
    vals.iloc[-4:] = 0.
    assert core.weekly(vals)["latest"]["yoy4"] == -1


def test_weekly_ranks_use_comparable_complete_calendar_windows():
    vals = series()[::7]
    start = vals.index[0]
    panel = core.weekly(vals, pct_start=start)["latest"]
    for n,key in [(4,"pct_n"),(13,"pct_n_13")]:
        ok = 0
        for i,day in enumerate(vals.index):
            if i < 52+n-1:
                continue
            base = day-timedelta(weeks=52)
            ok += all(t<core.COVID[0] or t-timedelta(days=n*7-1)>core.COVID[1] for t in (day,base))
        assert panel[key]==ok


def test_claims_four_week_level_cannot_bridge_a_missing_week():
    vals = series()[::7]
    def panel(s):
        return build.one(dict(id="claims", kind="weekly", fetch=lambda: s, max_lag=12), TODAY)

    result = panel(vals)
    expected = sum(t < core.COVID[0] or t-timedelta(days=27) > core.COVID[1] for t in vals.index[3:])
    assert result["level"]["latest"]["pct_n"] == expected
    gap = panel(vals.drop(vals.index[-2]))
    assert gap["latest"]["avg4"] is None and "level" not in gap
    assert "None" not in gap["read"] and "4-week level" not in gap["read"]


def test_level_missing_prior_does_not_destroy_other_comparisons():
    for params in ({}, dict(base=100)):
        result = build.one(dict(kind="level", params=params, fetch=lambda: series(n=40), max_lag=5), TODAY)
        assert "n/a" in result["read"] and "pct" in result["read"]
        assert result["latest"]["chg"] is None and result["latest"]["yoy_diff"] is None


def test_level_deltas_preserve_economic_units():
    for key, unit, label in (("wei", "%", "pp"), ("tw_orders", "US$ million", "US$ million")):
        spec = dict(id=key, kind="level", unit=unit, fetch=lambda: series(n=500), max_lag=5)
        text = build.one(spec, TODAY)["read"]
        assert f" {label} over " in text
        if key != "wei":
            assert " pp" not in text


def test_indeed_trailing_mean_excludes_every_overlapping_date():
    specs = [s for s in build.SERIES if s["id"].startswith("indeed_")]
    assert specs
    vals = series()
    for spec in specs:
        params = spec["params"]
        # The publisher's trailing seven-day mean still contains March on 1–6 April.
        expected = sum(d >= params["pct_start"] and (d < core.COVID[0] or d > core.COVID[1]+timedelta(days=6))
                       for d in vals.index)
        assert build.one(dict(spec,fetch=lambda:vals), TODAY)["latest"]["pct_n"] == expected


def test_hk_empty_day_is_a_gap_and_zero_is_a_print(monkeypatch):
    rows = ["Date,Arrival / Departure,Mainland Visitors"]
    for i in range(800):
        day = TODAY - timedelta(days=i)
        for value in {0: ["0", ""], 1: ["", "n/a"], 2: ["3", "4"]}.get(i, ["1"]):
            rows.append(f"{day:%d-%m-%Y},Arrival,{value}")
    rows.append(f"{TODAY-timedelta(days=1):%d-%m-%Y},Departure,10")
    monkeypatch.setattr(hkimmd, "get", lambda *a, **kw: SimpleNamespace(content="\n".join(rows).encode()))
    data = hkimmd.fetch()
    assert data[TODAY] == 0 and TODAY - timedelta(days=1) not in data
    assert data[TODAY - timedelta(days=2)] == 7
    latest = core.daily(data)["latest"]
    assert latest["mtd"] is None and latest["yoy7_adj"] is None


@pytest.fixture
def deposits(monkeypatch):
    days = pd.bdate_range(end=TODAY, periods=5000)
    closed = set(USFederalHolidayCalendar().holidays(days[0], days[-1]).date)
    receipts = {d: 1. for d in days.date if d not in closed}
    monkeypatch.setattr(dts, "_pages", lambda table, *args: {} if table == "federal_tax_deposits" else receipts)
    return receipts, closed


def test_dts_missing_weekday_invalidates_only_affected_windows(deposits):
    data, _ = deposits
    friday = TODAY - timedelta(days=(TODAY.weekday() - 4) % 7)
    full = dts.withheld_weekly(TODAY)
    assert max(full.index) == friday and full[friday] == 5
    earlier = friday - timedelta(weeks=1)
    del data[earlier - timedelta(days=2)]
    weekly = dts.withheld_weekly(TODAY)
    assert earlier not in weekly and max(weekly.index) == friday
    latest = core.weekly(weekly)["latest"]
    assert latest["wk_yoy"] is not None and latest["yoy4"] is None and latest["yoy13"] is None


def test_dts_holiday_friday_and_unfinished_week(deposits):
    data, closed = deposits
    friday = max(d for d in closed if d.weekday() == 4 and d - timedelta(days=1) in data)
    for day in list(data):
        if day >= friday:
            del data[day]
    previous = friday - timedelta(weeks=1)
    assert max(dts.withheld_weekly(friday - timedelta(days=1)).index) == previous
    assert dts.withheld_weekly(friday)[friday] == 4
    data[friday] = 2.
    assert dts.withheld_weekly(friday)[friday] == 6


def test_dts_extra_holiday_print_cannot_replace_missing_weekday(deposits):
    data, closed = deposits
    holiday = max(d for d in closed if d.weekday() == 3 and d + timedelta(days=1) in data)
    friday = holiday + timedelta(days=1)
    assert dts.withheld_weekly(TODAY)[friday] == 4
    data[holiday] = 1.
    del data[holiday - timedelta(days=1)]
    assert friday not in dts.withheld_weekly(TODAY)
