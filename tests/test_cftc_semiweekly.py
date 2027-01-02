"""CFTC tab after the switch to twice-weekly COT (Monday and Wednesday positions from 14 Dec 2026).

Run: python -m pytest -q tests/test_cftc_semiweekly.py
"""
import datetime as dt
import json

import pandas as pd

from cftc_live import build as B

UTC = dt.timezone.utc


def test_expected_report_schedule():
    at = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=UTC)
    # weekly regime: Tuesday 8 Dec out Friday 11 Dec
    assert B.expected_report(at("2026-12-12T00:00"))[0] == "2026-12-08"
    # Wed 16 Dec before 20:30 UTC: still Tuesday 8 Dec; after it: Monday 14 Dec
    assert B.expected_report(at("2026-12-16T20:00"))[0] == "2026-12-08"
    assert B.expected_report(at("2026-12-16T21:00"))[0] == "2026-12-14"
    # Fri 18 Dec after release: Wednesday 16 Dec
    assert B.expected_report(at("2026-12-18T21:00"))[0] == "2026-12-16"
    # holiday shifts: Wed 23 Dec positions are not due on Fri 25 Dec, only on Wed 30 Dec
    assert B.expected_report(at("2026-12-26T00:00"))[0] == "2026-12-21"
    assert B.expected_report(at("2026-12-30T21:00"))[0] == "2026-12-28"
    assert B.expected_report(at("2027-01-02T00:00"))[0] == "2026-12-28"
    assert B.expected_report(at("2027-01-04T21:00"))[0] == "2026-12-30"


def test_weekly_series_and_week_ago():
    d = ["2026-11-24", "2026-12-01", "2026-12-08", "2026-12-14", "2026-12-16", "2026-12-21"]
    assert B.weekly_idx(d) == [0, 1, 2, 4, 5]          # Mon 14 Dec dropped once Wed 16 Dec is in
    assert B.weekly_idx(d[:4]) == [0, 1, 2, 3]         # newest Monday report is the last point
    assert d[B.week_ago(d)] == "2026-12-14"            # 21 Dec vs 14 Dec
    assert d[B.week_ago(d[:5])] == "2026-12-08"        # Wed 16 Dec vs Tue 8 Dec (8 days)
    assert d[B.week_ago(d[:4])] == "2026-12-08"        # Mon 14 Dec vs Tue 8 Dec (6 days)
    assert B.week_ago(["2026-01-06", "2026-12-08"]) is None


def _synthetic(dates):
    """Rows for every market on the given dates: lev/mm net rising by 100 a report, OI 10,000."""
    rows = {r: [] for r in ("tff", "legacy", "disagg")}
    for m in B.MARKETS:
        for i, d in enumerate(dates):
            base = {B.DATE: d, B.CODE: m[2], "open_interest_all": 10000 + i}
            for gk, (rep, lc, sc, _) in B.GROUPS.items():
                if rep in (m[5], "legacy"):
                    rows[rep].append({**base, lc: 1000 + 100 * i, sc: 500})
    out = {}
    for r, lst in rows.items():
        df = pd.DataFrame(lst)
        out[r] = df.groupby([B.DATE, B.CODE], as_index=False).first()
    return out


def test_build_semiweekly(tmp_path, monkeypatch):
    tues = pd.date_range("2021-01-05", "2026-12-08", freq="7D").strftime("%Y-%m-%d").tolist()
    dates = tues + ["2026-12-14"]
    data = _synthetic(dates)
    monkeypatch.setattr(B, "fetch", lambda report, codes, sets=None: data[report])
    B.build(str(tmp_path))
    doc = json.load(open(tmp_path / "cftc.json"))
    hist = json.load(open(tmp_path / "hist.json"))
    r = next(x for x in doc["rows"] if x["key"] == "EUR")
    assert doc["meta"]["cadence"] == "semiweekly" and r["d"] == "2026-12-14"
    assert r["prev"] == "2026-12-08" and r["wk_ago"] == "2026-12-08"
    assert r["g"]["lev"]["chg"] == 100 and r["g"]["lev"]["chg_last"] == 100
    assert hist["EUR"]["d"][-1] == "2026-12-14" and len(hist["EUR"]["d"]) == 260
    # Wednesday report arrives: the Monday one leaves the weekly series, one-week change spans Tue 8 -> Wed 16 Dec
    data = _synthetic(dates + ["2026-12-16"])
    monkeypatch.setattr(B, "fetch", lambda report, codes, sets=None: data[report])
    B.build(str(tmp_path))
    doc = json.load(open(tmp_path / "cftc.json"))
    hist = json.load(open(tmp_path / "hist.json"))
    r = next(x for x in doc["rows"] if x["key"] == "EUR")
    assert r["prev"] == "2026-12-14" and r["wk_ago"] == "2026-12-08"
    assert r["g"]["lev"]["chg"] == 200 and r["g"]["lev"]["chg_last"] == 100
    assert "2026-12-14" not in hist["EUR"]["d"] and hist["EUR"]["d"][-2:] == ["2026-12-08", "2026-12-16"]
    assert r["g"]["lev"]["p1y"] == 100.0
