"""G8-18. The existing headline never switches to the sensitivity."""
import datetime as dt

import holidays
import pandas as pd
import pytest

from altdata import core, build, holidays as h
from altdata.sources import portwatch as pw, tsa

YEAR = dt.date.fromisoformat(str(20261217)).year
D = dt.timedelta(days=1)


def test_lunar_reuse_and_anchor():
    end = h.LNY[YEAR] - 16*D
    series = pd.Series({end-i*D: 1 + (i % 17) for i in range(500)})
    latest = core.daily(series, holidays=h.ASIA)["latest"]
    w = latest["alignment"]["28d"]
    days = [end-k*D for k in range(28)]
    shifted = [d - h.LNY[YEAR] + h.LNY[YEAR-1] if d >= h.LNY[YEAR]-21*D else d-364*D for d in days]
    assert w["distinct"] == len(set(shifted)) < 28
    assert w["mapped"] == latest["yoy28_adj"] == round(series[days].sum()/series[shifted].sum()-1, 4)
    assert w["weekday"] == round(series[days].sum()/series[[d-364*D for d in days]].sum()-1, 4)
    assert w["aligned"] == round(series[days].sum()/series[[d+(h.LNY[YEAR-1]-h.LNY[YEAR]) for d in days]].sum()-1, 4)
    assert w["aligned"] != w["mapped"] and w["anchor"] == "Lunar New Year"
    panel = dict(id="test", name="test", state="current", max_lag=12, as_of=str(end), latest=latest)
    assert len(build.calendar_lines([panel]*5)) == 2 and not build.calendar_lines([dict(panel, state="stale")])
    assert core._alignment(series.to_dict(), end, 28, h.PLAIN)["aligned"] == w["weekday"]


@pytest.mark.parametrize("gap", [0, 364])
def test_missing_and_zero_bases(gap):
    last = dt.date.fromisoformat(str(20261217))
    rows = {last-i*D: float(i<300) for i in range(600)}
    assert core._alignment(rows, last, 28, h.PLAIN)["weekday"] is None
    rows = {k: 1 for k in rows if k != last-gap*D}
    w = core._alignment(rows, last, 28, h.PLAIN)
    assert w["weekday"] is w["mapped"] is w["aligned"] is None


def test_regional_calendar_and_missing_year():
    local = []
    for y, day in h.LNY.items():
        sg = holidays.country_holidays("SG", years=y, language="en")
        kr = holidays.country_holidays("KR", years=y, language="ko")
        assert day == min(d for d, n in sg.items() if "Chinese New Year" in n)
        if day != next(d for d, n in kr.items() if n == "설날"):
            local.append(y)
    assert local == [2027, 2028]
    spec = dict(kind="daily", country="KOR", params=dict(holidays=h.ASIA))
    final = h.LNY[max(h.LNY)]
    note = h.calendar_note(spec, final)
    assert "Singapore" in note and "Seollal" in note and str(final.year+1) in note
    future = final.replace(year=final.year+1)
    assert h.comparator(future, table=h.ASIA)[1] is None
    assert core._alignment({}, future, 7, h.ASIA)["anchor"] is None


@pytest.mark.parametrize("key,age", [("tsa",2), ("pw_cp_bab",1), ("pw_exp_wld",1)])
def test_publisher_day_complete_on_both_paths(key, age):
    now = dt.datetime.strptime(str(20261217), "%Y%m%d").replace(hour=2,tzinfo=dt.timezone.utc)
    end = now.date()-age*D
    values = pd.Series({end-i*D: 100 + i%11 for i in range(800)})
    spec = next(s for s in build.SERIES if s["id"] == key)
    inputs = {}
    yesterday = build.one(dict(spec, fetch=lambda:values), now.date(), now=now)
    values.loc[now.date()] = values.loc[now.date()+D] = 10_000
    if key == "tsa":
        values.loc[now.date()-D] = 10_000
    result = build.one(dict(spec, fetch=lambda:values), now.date(), inputs, now)
    assert result["latest"] == yesterday["latest"] and result["latest"]["date"] == str(end)
    if key == "tsa":
        assert inputs["tsa"].index.max() == end


@pytest.mark.parametrize("key", ["pw_exp_wld", "pw_cp_bab"])
@pytest.mark.parametrize("offset", [0, 2, 366])
def test_ambiguous_portwatch_day_is_a_gap(monkeypatch, key, offset):
    spec = next(s for s in build.SERIES if s["id"] == key)
    now = dt.datetime.strptime(str(20261217), "%Y%m%d").replace(tzinfo=dt.timezone.utc)
    days = [str(now.date()-i*D) for i in range(1,820)]
    days.append(days[offset])
    raw = pd.DataFrame(dict(date=days, export=range(len(days)), n_total=range(len(days))))
    monkeypatch.setattr(pw, "_query", lambda *a:raw)
    frame = pw._table("demo","",[])
    monkeypatch.setattr(pw, "_economy", lambda iso:frame)
    monkeypatch.setattr(pw, "_chokepoint", lambda name:frame)
    result = build.one(spec, now.date(), now=now)
    if offset == 0:
        assert "alignment" not in result["latest"] and "Duplicate" in result["read"]
    else:
        w = result["latest"]["alignment"]["28d"]
        assert w["mapped"] is w["weekday"] is w["aligned"] is None


def test_tsa_table_rejects_conflicting_date():
    row = "<td>12/15/2026</td><td>100</td>"
    with pytest.raises(ValueError):
        tsa.parse(row + row.replace("100", "101"))
