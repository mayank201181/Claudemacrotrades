"""G8-17. All clocks below are synthetic observations of successive editions."""
import datetime as dt
import random

import pandas as pd
import pytest

from altdata import build, core, releases as r

SEED = 20261217
NOW = dt.datetime.strptime(str(SEED), "%Y%m%d").replace(tzinfo=dt.timezone.utc)
D = dt.timedelta(days=1)


def test_monthly_complete_calendar_and_yoy():
    first = NOW.date().replace(month=1, day=1)
    prior = first.replace(year=first.year-1)
    x = pd.Series({d: (2 if d >= first else 1) for d in pd.date_range(prior, first+30*D).date})
    january = str(first+30*D)
    assert r.monthly(x, "tsa", first+31*D)[january] == 1
    assert january not in r.monthly(x, "tsa", first+30*D)
    assert january not in r.monthly(x.drop(prior+D), "indeed_us", first+31*D)
    with pytest.raises(ValueError):
        r.monthly(x, "ENPLANED", first+31*D)


@pytest.mark.parametrize("key", ["claims", "jet", "gasoline", "dts_withheld"])
def test_weekly_conflict_never_becomes_a_release(monkeypatch, key):
    monkeypatch.setattr(r.fred, "fetch", lambda sid: pd.Series(dtype=float))
    spec = next(s for s in build.SERIES if s["id"] == key)
    end = NOW.date()-((NOW.weekday()-(5 if key == "claims" else 4)) % 7)*D
    days = [end-i*7*D for i in reversed(range(120))]
    def poll(extra):
        s = pd.Series([100]*119+extra, index=days+[end]*(len(extra)-1))
        panel = build.one(dict(spec, fetch=lambda: s), NOW.date(), {}, NOW)
        assert panel["latest"]["date"] == str(end) and panel["state"] == "current"
        return r.collect({}, [dict(id=key, as_of=str(end), max_lag=spec["max_lag"], **panel)], NOW.date())
    baseline = r.update({}, poll([100]), NOW)
    assert baseline["archive"][key]["points"]
    for order in ([90, 110], [110, 90]):
        state = r.update(baseline, poll(order), NOW+D)["archive"][key]
        assert state["unavailable"] and state["points"] == baseline["archive"][key]["points"]


def test_as_known_before_target_and_no_history_backfill():
    rng = random.Random(SEED)
    start = NOW.date().replace(year=NOW.year-2, month=1, day=31)
    a, b, state = {}, {}, {}
    def poll(when, missing=False):
        return r.update(state, {"tsa_month":(a, max(a), 4),
                                "ENPLANED":None if missing else (b, max(b), 125)}, when)
    for i in range(17):
        d = r.period(start, i)
        stamp = dt.datetime.combine(d, dt.time(), dt.timezone.utc)+D
        v = rng.random()
        a[str(d)] = v
        if i == 0:
            b[str(d)] = v
        state = poll(stamp)
        if not i:
            assert state["rows"][0]["matched"] == 0
            continue
        a[str(d)] = -v  # only first seen in the same poll as the target
        b[str(d)] = v
        state = poll(stamp+D)
    row = state["rows"][0]
    assert row["earlier"] == 16 and row["shifted"] == 14 and row["matched"] == 16
    assert row["as_observed"] == 1 and row["revised"] == -1
    assert row["latest"]["x"] == -row["latest"]["revised_x"] and row["latest"]["y"] == row["latest"]["x"]
    assert state == poll(stamp+D) == poll(stamp-D)
    state = poll(stamp+2*D, missing=True)
    assert state["rows"][0]["unavailable"]
    state = poll(stamp+3*D)
    assert state["rows"][0] == row
    del b[str(d)]
    assert poll(stamp+4*D)["rows"][0]["unavailable"]


def test_release_order_tie_gap_and_missing_period():
    first = NOW.date().replace(year=NOW.year-1,day=31)
    a, b, c, d, e = [str(r.period(first,i)) for i in range(5)]
    state = {}
    for i, (x, y) in enumerate([([a], [a]), ([a,b], [a,b,c]), ([a,b,c,d], None),
                                 ([a,b,c,d], [a,b,c,d]), ([a,b,c,d,e],[a,b,c,d])]):
        sample = lambda keys: (dict.fromkeys(keys,.01), max(keys), 10) if keys else None
        state = r.update(state, {"indeed_month":sample(x), "JTSJOL":sample(y)}, NOW+i*D)
    row = state["rows"][1]
    assert (row["earlier"], row["tied"], row["reversed"]) == (0, 2, 1)
    assert row["as_observed"] is None
    new = r.update(state, {"indeed_month":sample([a,c,d,e]), "JTSJOL":sample([a,b,c,d,e])}, NOW+6*D)
    assert new["rows"][1]["earlier"] == 1 and new["rows"][1]["matched"] == 3
    assert new["archive"]["indeed_month"]["missing"] == [b]


def test_final_friday_monthly_and_nonfinite(monkeypatch):
    # Independent monthly payroll index in place of the overlapping WEI.
    monkeypatch.setattr(r.fred, "fetch", lambda sid: pd.Series(dtype=float))
    friday = NOW.date() - ((NOW.weekday()-4) % 7)*D
    weeks = [friday-i*7*D for i in range(20)]
    p = dict(id="dts_withheld",as_of=str(friday),max_lag=10,
             hist=dict(d=list(map(str,weeks)),yoy4=[.01]*len(weeks)))
    values = r.collect({},[p],NOW.date())["dts_withheld"][0]
    assert set(values) == {str(d) for d in weeks if d.month != (d+7*D).month}
    assert r.record({}, ({"x":float("nan")}, "x", 10), NOW, True) == {"unavailable":True}


@pytest.mark.parametrize("source_first", [True, False])
@pytest.mark.parametrize("restored", [-.02, .14])
def test_withdrawn_before_other_release_never_proves_precedence(source_first, restored):
    base, focus, next_ = [str(r.period(NOW.date(),-i)) for i in (4,3,2)]
    a, b = "tsa_month", "ENPLANED"
    if not source_first:
        a, b = b, a
    x, y, state = {base:.09}, {base:.12}, {}
    def check(i):
        return r.update(state, {a:(x,max(x),4), b:(y,max(y),125)}, NOW+i*D)
    state = check(0)
    x[focus] = .14
    state = check(1)
    del x[focus]
    x[next_] = .11
    state = check(2)
    assert state["archive"][a]["missing"] == [focus]
    y[focus] = .02
    state = check(3)
    x[focus] = restored
    state = check(4)
    row = state["rows"][0]
    assert row["earlier"] == row["reversed"] == 0 and row["tied"] == 1 and row["latest"] is None
    versions = state["archive"][a]["points"][focus]["versions"]
    assert versions == [[(NOW+i*D).isoformat(),v] for i,v in [(1,.14),(2,None),(4,restored)]]


def test_retracted_tail_and_missing_latest_month():
    first, last = [str(r.period(NOW.date(),-i)) for i in (2,1)]
    s = r.record({}, ({first:.01}, first, 4), NOW, True)
    s = r.record(s, ({first:.01,last:.03}, last, 4), NOW+D, True)
    s = r.record(s, ({first:.01}, first, 4), NOW+2*D, True)
    assert s["unavailable"] and s["points"][last]["versions"][-1][1] is None
    assert s["verified"] == (NOW+D).isoformat()
    y = r.record({}, ({first:.01}, str(NOW.date()-D), 4), NOW, True)
    assert y["unavailable"] and y["expected_period"] == last and y["complete_through"] == first
    assert y["missing"] == [last]
    assert r.expected_period(str(NOW.date()-D),True,"dts_withheld").weekday() == 4


def test_tsa_archive_has_full_weeks_independent_of_chart(monkeypatch):
    monkeypatch.setattr(r.fred,"fetch",lambda sid:pd.Series(dtype=float))
    end = NOW.date()-D
    x = pd.Series({end-i*D: 100+i%13 for i in range(1650)})
    spec = next(s for s in build.SERIES if s["id"]=="tsa")
    inputs = {}
    p = dict(id="tsa",max_lag=4,as_of=str(end),**build.one(dict(spec,fetch=lambda:x), NOW.date(), inputs, NOW))
    points = r.collect(inputs, [p], NOW.date())["tsa_week"][0]
    long = core.daily(x,chart_days=1120)["hist"]
    ref = {d:v for d,v in zip(long["d"],long["yoy28_adj"]) if dt.date.fromisoformat(d).weekday()==4}
    assert len(p["hist"]["d"]) == 801 and len(ref) >= 156 and all(points[d] == v for d,v in ref.items())


def test_archived_pair_retained_when_source_history_rolls_off():
    a, b, c = [str(r.period(NOW.date(),-i)) for i in (4,3,2)]
    data = {}
    for i,(x,y) in enumerate([([a],[a]), ([a,b],[a]), ([a,b],[a,b]), ([c],[a,b,c])]):
        data = r.update(data, {"tsa_month":(dict.fromkeys(x,.1),max(x),4),
                               "ENPLANED":(dict.fromkeys(y,.2),max(y),125)}, NOW+i*D)
    assert not data["archive"]["tsa_month"]["missing"]
    assert data["rows"][0]["earlier"] == 1 and data["rows"][0]["latest"]["period"] == b
