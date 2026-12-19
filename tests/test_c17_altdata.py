"""C17 B15–16. Synthetic trade releases, ISO weeks and the shared digest path."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

from altdata import build, core, holidays
from scripts.bundle import bundle
from scripts.deskpack import deskpack


TODAY = datetime.strptime("20261219", "%Y%m%d").date()


def test_trade_growth_reaches_both_packs_once_with_amount_change_and_dates(monkeypatch):
    months = pd.date_range(end=TODAY, periods=37, freq="ME").date
    releases = []
    for spec in build.SERIES:
        key = spec["id"]
        if key not in build.TRADE_VALUES:
            continue
        days = months if key == "tw_orders" else [d.replace(day=int(key[-2:])) for d in months]
        s = pd.Series(80., index=days)
        s.iloc[-1] = 70 if key.startswith("kr_imp") else 90
        releases.append(dict(spec, fetch=lambda s=s: s))
    assert len(releases) == 5
    monkeypatch.setattr(build, "SERIES", releases)
    doc, txt = build.build(TODAY)
    assert not doc["errors"]
    monkeypatch.setattr(deskpack, "get", lambda *a, **kw: txt)
    packed, _, _ = deskpack.alt_data(TODAY)
    fake = SimpleNamespace(main=lambda: print("T TA SUMMARY\nA ALT DATA\n" + "\n".join(packed)))
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: fake)
    lines = bundle.deskpack()
    for p in doc["series"]:
        row, = [ln for ln in lines if p["name"] in ln]
        latest = p["latest"]
        assert p["as_of"] in row and latest["yoy_date"] in row
        assert ("YoY -12.5%" if p["id"].startswith("kr_imp") else "YoY +12.5%") in row
        assert "10.00 US$ million over 91 days" in row and "level at the " in row
        assert latest["yoy_diff"] == latest["chg"]
    assert deskpack.alt_data(TODAY + timedelta(days=90))[1] == 5


def test_zero_prior_is_unavailable_not_a_dollar_difference():
    s = pd.Series([0., 1.], index=[TODAY.replace(year=TODAY.year-1), TODAY])
    result = core.level(s)
    assert "YoY n/a" in build.read(dict(id="tw_orders", kind="level"), result)


def test_ranks_use_ten_distinct_iso_years_across_two_long_years():
    end = date.fromisocalendar(TODAY.year + 1, 1, 5)
    weeks = pd.date_range(end=end, periods=545, freq="7D").date
    s = pd.Series(1., index=weeks)
    base = date.fromisocalendar(TODAY.year, 1, 5)
    s[base] = 2
    old = date.fromisocalendar(TODAY.year - 9, 1, 5)
    # Only the correctly aligned 4-week window includes this observation.
    s[old - timedelta(weeks=3)] = 2
    result = core.weekly(s)
    now = result["latest"]
    assert now["week_comp"] == str(base)
    assert now["wk_yoy"] == -.5 and now["yoy4"] == -.2 and now["yoy13"] == round(13/14-1, 4)
    assert result["hist"]["yoy4"][-1] == now["yoy4"]
    assert now["seasonal_rank"] == 3
    assert now["seasonal_years"] == [2017, 2018, 2019, 2020, 2023, 2024, 2025, 2026, 2027]
    assert str(base) in build.read(dict(kind="weekly"), result)
    missing = core.weekly(s.drop(base))["latest"]
    assert missing["wk_yoy"] is missing["yoy4"] is missing["yoy13"] is None
    assert TODAY.year not in missing["seasonal_years"] and missing["seasonal_rank"] == 2


@pytest.mark.parametrize("calendar", [None, holidays.PLAIN])
def test_january_in_w53_keeps_iso_label_and_uses_last_week_in_prior_year(calendar):
    end = date.fromisocalendar(TODAY.year, 53, 7)
    base = date.fromisocalendar(TODAY.year - 1, 52, 7)
    s = pd.Series(1., index=pd.date_range(end=end, periods=155, freq="W-SUN").date)
    s[base] = 2
    now = core.weekly(s, holidays=calendar)["latest"]
    assert now["week_comp"] == str(base) and now["wk_yoy"] == -.5
    assert now["seasonal_years"] == [TODAY.year - 2, TODAY.year - 1, TODAY.year]
    assert now["seasonal_rank"] == 2
    assert core.weekly(s.tail(12), holidays=calendar)["latest"]["seasonal_rank"] is None
