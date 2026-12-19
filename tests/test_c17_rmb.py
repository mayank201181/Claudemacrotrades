"""Generated quotes, public metadata contracts and a frozen clock. No live downloads."""
from datetime import UTC, date, datetime, time, timedelta
import json
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from countries import comparisons
from drivers_live import audit, build, rmb
from scripts.freshness import prior_close

SEED = 20261219
TODAY = datetime.strptime(str(SEED), "%Y%m%d").date()
END = prior_close(TODAY, "FX+CNY", "daily")
NOW = rmb.close(END) + timedelta(minutes=40)
DATES = [d for d in pd.date_range(build.FX_NATIVE_FROM, END).date if rmb.joint_day(d)]
NEXT = date.fromisoformat(rmb.expiry(END)[:10])


def hours(symbol, stamps, values):
    return {"meta": {"symbol": symbol, "currency": symbol[:3], "instrumentType": "CURRENCY", "dataGranularity": "1h"},
            "timestamp": [int(stamp.timestamp()) for stamp in stamps], "indicators": {"quote": [{"close": values}]}}


def sample():
    # Deliberately create ties, both signs and exact coincident levels within the scale guard.
    rng = np.random.default_rng(SEED)
    base = 5 + np.arange(len(DATES)) / 10000
    basis = rng.integers(-10, 10, len(DATES))
    return dict(USDCNH=pd.Series(base+basis/10000, index=DATES),
                USDCNY=pd.Series(base, index=DATES))


def relay(day=END, *, omit=(), revision=0):
    # Fixes are synthetic, including any revision to the fixing after the NY observation.
    latest = 5 + (day-END).days/10000 + revision/10000
    points = [(str(d), round(5+(d-END).days/10000, 4)) for d in DATES if d < day and d not in omit]
    points.append((str(day), round(latest, 4)))
    detail = dict(source_url=rmb.CFETS, unit="CNY per USD", state="ok", value=points[-1][1],
                  observation_date=str(day), indicator="fx_fix", country="China", frequency="daily")
    code = ("China", "fx_fix")
    series = {"/".join(code): detail}
    comparisons.capture(series, {code: points}, {code: {}}, {})
    row = dict(c="China", i="fx_fix", b="fx_detail", f="daily", v=detail["value"], u=detail["unit"],
               d=str(day), src=rmb.CFETS, ag="China Foreign Exchange Trade System / PBoC", st="ok",
               session_status="fresh", session="CNY")
    comparisons.attach([row], dict(series=series, as_of=str(day)), {})
    return dict(as_of=str(day), fetch_utc=datetime.combine(day, time(10), rmb.CN).astimezone(UTC).isoformat(), rows=[row])


def compare(levels=None, doc=None, now=NOW):
    def fetch(url, **kwargs):
        assert url == rmb.COUNTRIES
        return json.dumps(doc if doc is not None else relay())
    return rmb.compare(levels or sample(), build.FX_NATIVE_FROM, now, fetch)


def test_observed_only_identity_and_dst(monkeypatch):
    for d in (DATES[0], END):
        t = rmb.close(d)
        start = t - timedelta(hours=1)
        x = hours("CNH=X", [start-timedelta(hours=1), start, t], [4, 5, 6])
        assert build.observed_fx_series(x, t-timedelta(seconds=1), date.min, "CNH=X").empty
        assert build.observed_fx_series(x, t+timedelta(hours=2), date.min, "CNH=X").to_dict() == {d: 5}
        for key, wrong in (("currency", "CNY"), ("instrumentType", "INDEX"),
                           ("symbol", "CNY=X"), ("dataGranularity", "1d")):
            with pytest.raises(ValueError):
                build.observed_fx_series(dict(x, meta={**x["meta"], key: wrong}), t, date.min, "CNH=X")
        conflict = hours("CNH=X", [start, start], [4, 5])
        with pytest.raises(ValueError):
            build.observed_fx_series(conflict, t, date.min, "CNH=X")
        for bad in (None, 0, -1, float("nan"), float("inf"), 100):
            bad_hour = hours("CNH=X", [start], [bad])
            assert build.observed_fx_series(bad_hour, t, date.min, "CNH=X").empty

    def yahoo(sym, args, **kwargs):
        assert sym == "CNH=X" and "interval=60m" in args
        return x
    monkeypatch.setattr(build, "NOW", NOW)
    monkeypatch.setattr(build, "yahoo_chart", yahoo)
    assert build.yahoo("CNH=X").to_dict() == {END: 5}


def test_pair_rank_excludes_proxy_weekends_next_mark_and_self():
    levels = sample()
    reference = compare(levels)
    assert reference["as_of"] == str(END) and reference["n"] == len(DATES)-1
    basis = ((levels["USDCNH"] - levels["USDCNY"])*10000).round().astype(int)
    current, prior = basis.iloc[-1], basis.iloc[:-1]
    assert reference["basis"] == current
    assert reference["pct"] == round(((prior < current).sum() + .5*(prior == current).sum()) / len(prior)*100, 1)
    # CNY-only holidays, pre-cutover proxy marks and an unfinished NY hour do not count.
    holiday = next(d for d in pd.date_range(DATES[0], END).date if rmb.is_session("FX", d) and d not in DATES)
    for key, value in zip(rmb.PAIR, (5, 6)):
        for day in (build.FX_NATIVE_FROM - timedelta(days=3), holiday, TODAY, NEXT):
            levels[key].loc[day] = value
    assert compare(levels, now=rmb.close(NEXT)-timedelta(seconds=1)) == reference
    assert compare({**levels, "USDCNY": levels["USDCNY"].drop(END)})["as_of"] == str(DATES[-2])
    assert compare({"USDCNY": levels["USDCNY"]}) is None
    assert compare({**levels, "USDCNH": pd.concat([levels["USDCNH"]]*2)}) is None
    assert compare({k: s.head(60) for k, s in levels.items()}).keys() == {"as_of", "n", "next_close"}


def test_sign_scale_zero_and_own_history_window():
    idx = [d for d in pd.date_range(END-timedelta(days=520), END).date if rmb.joint_day(d)]
    levels = {k: pd.Series(5., index=idx) for k in rmb.PAIR}
    for n, pct in [(0, 50), (1, 100), (-1, 0)]:
        levels["USDCNH"].loc[END] = 5 + n/10000
        row = rmb.compare(levels, idx[0], NOW, lambda *a, **k: json.dumps(relay()))
        assert row["n"] == 252 and row["first"] == str(idx[-253])
        assert (row["basis"], row["pct"]) == (n, pct)
        assert row["fix"]["cnh"] == n and row["fix"]["cny"] == 0
        assert row["fix"]["cnh_change"] == n-7 and row["fix"]["cny_change"] == -7
        assert row["w1"]["cny"] == row["w4"]["cny"] == 0


def test_matching_afternoon_relay_revision_and_holiday_reference():
    row = compare()
    fix = row["fix"]
    assert fix["d"] == str(END) and fix["base"] == str(END-timedelta(days=7))
    assert fix["cnh"]-fix["cny"] == row["basis"]
    assert compare(doc=relay(END, revision=3))["fix"]["cnh"] == fix["cnh"]-3
    # A change to Monday's parity must not affect Friday's gap.
    for revision in (-300, 0, 10):
        nxt = relay(NEXT, revision=revision)
        assert compare(doc=nxt, now=rmb.close(NEXT)-timedelta(hours=4)) == row
        assert compare(doc=nxt)["fix"] is None
    fallback = compare(doc=relay(omit=[END-timedelta(days=7)]))["fix"]
    assert fallback["base"] == str(END-timedelta(days=28))
    assert compare(doc=relay(omit=[END-timedelta(days=7), END-timedelta(days=28)]))["fix"] is None
    levels = sample()
    levels["USDCNH"] = levels["USDCNH"].drop(END-timedelta(days=7))
    result = compare(levels)
    assert result["fix"] is None and "w1" not in result and "w4" in result


def test_fix_gate_rejects_wrong_source_stale_and_malformed():
    base = compare()
    base["fix"] = None
    for key, value in (("src", "H10"), ("ag", "Fed"), ("c", "Other"), ("i", "fx_usd"), ("b", "unknown"),
                       ("st", "retained"), ("session_status", "stale"), ("u", "USD per CNY"),
                       ("f", "monthly"), ("v", 0), ("v", False), ("fix_changes", None)):
        doc = relay()
        doc["rows"][0][key] = value
        assert compare(doc=doc) == base
    for key, value in (("d", str(DATES[-2])), ("base", str(DATES[-2])), ("pips", False)):
        doc = relay()
        doc["rows"][0]["fix_changes"]["latest"][key] = value
        assert compare(doc=doc) == base
    for early in (datetime.combine(END, time(9, 14), rmb.CN), NOW + timedelta(seconds=1)):
        assert compare(doc=dict(relay(), fetch_utc=early.isoformat())) == base
    assert compare(doc=relay(DATES[-2])) == base
    assert compare(doc={"rows": relay()["rows"]*2}) == base

    def refused(*args, **kwargs):
        raise TimeoutError
    assert rmb.compare(sample(), build.FX_NATIVE_FROM, NOW, refused) == base


def test_drivers_publication(monkeypatch, tmp_path):
    symbols = dict(zip(("CNH=X", "CNY=X"), sample().values()))
    monkeypatch.setattr(build, "YAHOO", {k: build.YAHOO[k] for k in rmb.PAIR})
    monkeypatch.setattr(build, "yahoo", symbols.__getitem__)
    monkeypatch.setattr(build, "ust2y", lambda: pd.Series(dtype=float))
    monkeypatch.setattr(build, "cftc_usd", lambda _: {})
    monkeypatch.setattr(build, "get", lambda *a, **k: json.dumps(relay()))
    monkeypatch.setattr(build.time, "sleep", lambda _: None)
    monkeypatch.setattr(build, "NOW", NOW)
    doc = build.build(tmp_path)
    path = tmp_path/"drivers.json"
    assert audit.audit(path) == 2
    assert [row["key"] for row in doc["targets"]] == ["USDCNY", "USDCNH"]
    assert doc["rmb"] == compare()
    for key, value in (("price", []), ("basis", True), ("pct", 101), ("next_close", str(TODAY)),
                       ("n", 59), ("fix", {**doc["rmb"]["fix"], "cnh": 500}),
                       ("w1", {**doc["rmb"]["w1"], "base": str(END)})):
        bad = deepcopy(doc)
        bad["rmb"][key] = value
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            audit.audit(path)


@pytest.mark.parametrize(("last", "resume"), [
    ("2026-12-31", "2027-01-04"), ("2027-02-04", "2027-02-15"),
    ("2027-04-30", "2027-05-06"), ("2027-09-30", "2027-10-08")])
def test_cfets_closed_dates_and_adjusted_weekends_are_never_paired(last, resume):
    last, resume = map(date.fromisoformat, (last, resume))
    assert len(rmb.CFETS_2027) == 18
    assert rmb.previous_parity(resume) == last
    assert rmb.expiry(last) == rmb.close(resume).isoformat()
    days = pd.date_range(DATES[0], resume).date
    levels = {k: pd.Series(5., index=days) for k in rmb.PAIR}
    for d in pd.date_range(last+timedelta(days=1), resume-timedelta(days=1)).date:
        levels["USDCNH"].loc[d] += 1
    before = compare(levels, now=rmb.close(resume)-timedelta(seconds=1))
    assert before["as_of"] == str(last) and before["basis"] == 0 and before["pct"] == 50
    after = compare(levels, now=rmb.close(resume))
    assert after["as_of"] == str(resume) and after["last"] == str(last) and after["pct"] == 50


def test_both_rmb_hours_same_range_with_onshore_native_boundary(monkeypatch):
    # Older hours can extend the separate CNH target, never the shared sample.
    starts = [rmb.close(d)-timedelta(hours=1)
              for d in (build.FX_NATIVE_FROM-timedelta(days=7), END, NEXT)]
    calls = []

    def chart(symbol, query, **kw):
        if query == "range=10y&interval=1d":
            assert symbol == "CNY=X"
            return dict(meta={}, timestamp=[int(NOW.timestamp())],
                        indicators={"quote": [{"open": [6]}]})
        calls.append((symbol, query))
        return hours(symbol, starts, [5, 6, 7])

    monkeypatch.setattr(build, "NOW", NOW)
    monkeypatch.setattr(build, "yahoo_chart", chart)
    assert list(build.yahoo("CNH=X").values) == [5, 6]
    assert build.yahoo("CNY=X").to_dict() == {END: 6}
    assert calls == [(s, "range=2y&interval=60m") for s in ("CNH=X", "CNY=X")]
