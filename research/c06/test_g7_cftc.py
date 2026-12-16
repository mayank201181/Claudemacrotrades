"""C06 COT regressions. C06_CACHE can point to a local copy of public cftc-data."""
import datetime as dt
import json
import os
from pathlib import Path
import statistics

import pandas as pd
import pytest

from cftc_live import build as b


@pytest.mark.parametrize("pos, utc", [
    ("2026-12-14", "2026-12-16T20:30:00+00:00"),
    ("2027-03-15", "2027-03-17T19:30:00+00:00"),
    ("2027-06-16", "2027-06-21T19:30:00+00:00"),
    ("2027-11-10", "2027-11-15T20:30:00+00:00"),
    ("2027-11-24", "2027-11-29T20:30:00+00:00"),
    ("2027-12-22", "2027-12-27T20:30:00+00:00"),
])
def test_release_boundaries(pos, utc):
    moment = dt.datetime.fromisoformat(utc)
    assert b.release_utc(dt.date.fromisoformat(pos)) == moment
    assert b.expected_report(moment)[0] == pos
    assert b.expected_report(moment - dt.timedelta(seconds=1))[0] < pos


@pytest.fixture
def reports():
    dates = list(pd.date_range(end=b.SEMIWEEKLY_FROM, periods=275, freq="W-TUE").date)
    dates.extend([b.SEMIWEEKLY_FROM + dt.timedelta(days=d) for d in (0, 2, 7)])
    return [d.isoformat() for d in dates]


def build(monkeypatch, tmp_path, dates, *, legacy_gap=None, oi_gap=None):
    markets = [m for m in b.MARKETS if m[0] in ("EUR", "GOLD")]
    monkeypatch.setattr(b, "MARKETS", markets)

    def fetch(report, codes):
        rows = []
        for code in codes:
            for i, day in enumerate(dates):
                if report == "legacy" and day == legacy_gap:
                    continue
                row = {b.CODE: code, b.DATE: day, "open_interest_all": 100000 + i if day != oi_gap else None}
                for j, (rep, lng, sht, _) in enumerate(b.GROUPS.values()):
                    if rep == report:
                        row.update({lng: (j + 1) * 10 + i * i, sht: 50})
                rows.append(row)
        return pd.DataFrame(rows)

    monkeypatch.setattr(b, "fetch", fetch)
    b.build(tmp_path)
    doc = json.loads((tmp_path / "cftc.json").read_text())
    return doc["rows"], json.loads((tmp_path / "hist.json").read_text())


def test_latest_legacy_leg_unavailable(monkeypatch, tmp_path, reports):
    rows, hist = build(monkeypatch, tmp_path, reports, legacy_gap=reports[-1])
    for r in rows:
        for k in ("nc", "cm"):
            assert hist[r["key"]][k][-1] is None and hist[r["key"]][k][-2] is not None
            assert all(r["g"][k][name] is None for name in (
                "net", "chg", "chg_last", "poi", "poi_p3y", "fz", "z1y", "z3y", "z5y", "p1y", "p3y", "p5y"))
        assert r["g"]["lev" if r["report"] == "tff" else "mm"]["p1y"] == 100


def test_previous_legacy_gap_is_not_zero_or_carried(monkeypatch, tmp_path, reports):
    rows, hist = build(monkeypatch, tmp_path, reports, legacy_gap=reports[-2])
    for r in rows:
        g = r["g"]["nc"]
        assert g["chg_last"] is None and g["chg"] is not None and g["z3y"] is not None
        assert g["spans"]["3y"] == {"reports": 156, "weeks": 157}
        assert hist[r["key"]]["nc"][-2] is None
        assert r["spans"] == {}


def test_missing_open_interest(monkeypatch, tmp_path, reports):
    rows, hist = build(monkeypatch, tmp_path, reports, oi_gap=reports[-1])
    for r in rows:
        assert hist[r["key"]]["oi"][-1] is None
        assert all(r[k] is None for k in ("oi", "oi_chg", "oi_chg_last", "oi_p1y", "oi_p3y", "oi_p5y"))
        assert all(g["poi"] is None and g["poi_p3y"] is None and g["net"] is not None for g in r["g"].values())


def test_flow_uses_one_more_level_than_net_rank(monkeypatch, tmp_path, reports):
    missing = b.weekly_idx(reports)[-157]
    rows, _ = build(monkeypatch, tmp_path, reports[:missing] + reports[missing+1:])
    for row in rows:
        for g in row["g"].values():
            assert g["fz"] is not None and g["p3y"] is not None
            assert g["flow_span"] == {"reports": 157, "weeks": 158}
            assert "3y" not in g["spans"]


def test_prior_oi_gap_only_marks_oi_and_ratios(monkeypatch, tmp_path, reports):
    rows, _ = build(monkeypatch, tmp_path, reports, oi_gap=reports[-10])
    for row in rows:
        assert row["oi_spans"]["3y"] == {"reports": 156, "weeks": 157}
        assert row["oi_p3y"] is not None and not row["spans"]
        for g in row["g"].values():
            assert g["poi_p3y"] is not None and g["poi_span"] == row["oi_spans"]["3y"]
            assert "flow_span" not in g and not g["spans"]


def test_two_reports_only_one_observation_per_week(monkeypatch, tmp_path, reports):
    rows, hist = build(monkeypatch, tmp_path, reports)
    for r in rows:
        h = hist[r["key"]]
        assert len(h["d"]) == 260 and h["d"][-2:] == reports[-2:]
        assert r["wk_ago"] == reports[-3] and r["prev"] == reports[-2]
        i = len(reports) - 1
        for k, g in r["g"].items():
            assert g["net"] == g["long"] - g["short"] == h[k][-1]
            assert g["chg"] == i**2 - (i-2)**2
            assert g["chg_last"] == i**2 - (i-1)**2
            n = h[k][-156:]
            assert g["z3y"] == round((n[-1] - statistics.mean(n)) / statistics.stdev(n), 2)


@pytest.mark.skipif(not os.getenv("C06_CACHE"), reason="set C06_CACHE to replay the public snapshot")
def test_public_reports():
    root = Path(os.environ["C06_CACHE"]) / "cftc"
    data, hist = [json.loads((root / f"{f}.json").read_text()) for f in ("cftc", "hist")]
    for row in data["rows"]:
        h = hist[row["key"]]
        assert h["d"][-1] == row["d"]
        assert len(b.weekly_idx(h["d"])) == len(h["d"])
        for k, g in row["g"].items():
            if g["net"] is not None:
                assert g["net"] == g["long"] - g["short"] == h[k][-1]
                if g["p3y"] is not None:
                    assert b.pct_rank([x for x in h[k] if x is not None][-156:]) == g["p3y"]
        weeks = [dt.date.fromisoformat(d).isocalendar()[:2] for d in h["d"][-156:]]
        if len(weeks) == 156:
            t0, t1 = [dt.date.fromisocalendar(*w, 1) for w in (weeks[0], weeks[-1])]
            span = (t1 - t0).days // 7 + 1
            assert b.report_spans(h["d"]).get("3y", {}).get("weeks", 156) == span
