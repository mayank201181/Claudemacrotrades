"""Synthetic controls for G7-17/18/20. No network."""
import datetime as dt

import pandas as pd
import pytest

from cftc_live import build as b
from scripts.deskpack import deskpack


def dates(n=164):
    last = dt.date(2026, 12, 8)
    return [(last - dt.timedelta(weeks=i)).isoformat() for i in reversed(range(n))]


def test_legs_reconcile_and_do_not_mix_wednesday_with_monday():
    d = dates() + ["2026-12-14", "2026-12-16"]
    v = [100] * (len(d)-2)
    a = b.decompose(d, b.weekly_idx(d), b.week_ago(d), [500]*len(v)+[600, 400],
                    v+[108,105], v+[99,95], v+[300,200])
    assert a["n"] == 156
    assert (a["week"]["long"], a["week"]["short"], a["week"]["spread"]) == (5,-5,100)
    # Tue→Wed and Mon→Wed amounts reconcile but neither is a weekly flow.
    assert a["week"]["long_p"] is None and a["week"]["short_p"] is None
    assert a["last"]["long_p"] is None and a["last"]["short_p"] is None
    full = d + ["2026-12-21", "2026-12-23"]
    weekly = b.decompose(full, b.weekly_idx(full), b.week_ago(full), [500]*len(full),
                         [100]*len(d)+[108,105], [100]*len(d)+[99,95], [])
    assert weekly["week"]["long_p"] == 100 and weekly["week"]["short_p"] == 0
    assert (a["last"]["long"], a["last"]["short"], a["last"]["spread"]) == (-3,-4,-100)
    assert a["last"]["from"] == d[-2] and a["week"]["from"] == d[-3]
    assert a["last"]["oi"] == -200 and a["last"]["net_pp"] == 1
    assert a["week"]["legs_pp"] == 2 and a["week"]["oi_pp"] == .5
    assert a["week"]["net_pp"] == 2.5


@pytest.mark.parametrize("column", [0, 1, 2])
def test_no_partial_attribution_or_made_up_week(column):
    d = dates()
    args = [[100]*len(d) for _ in range(3)]
    args[column][-2] = None
    assert "week" not in b.decompose(d, b.weekly_idx(d), -2, *args, [])
    args[column][-2] = 100
    args[column][-1] = None
    assert not b.decompose(d, b.weekly_idx(d), -2, *args, [])
    assert b.week_ago(d[:-2] + d[-1:]) is None


def synthetic():
    d = dates()
    return {k: {"dates": d.copy(), "oi": dict.fromkeys(d, 400+i*300),
                "lev": {s: j/1000 for j,s in enumerate(d)}, "am": dict.fromkeys(d, .2),
                "nc": {s: -j/1000 for j,s in enumerate(d)}}
            for i,k in enumerate(["NKY", "NKY_JPY"])}


def test_same_week_separate_reports_count_independently():
    h = synthetic()
    for key, d in zip(h, ["2026-12-14", "2026-12-16"]):
        h[key]["dates"].append(d)
        h[key]["lev"][d] = .25
    pair = b.compare_markets([],h,d)
    assert pair["n"] == 155
    assert all(c["n"] == c["reports"] == 156 and "oi_p" not in c
               for c in pair["contracts"].values())


def test_cannot_choose_between_revisions_or_round_oi_to_force_a_match():
    row = {b.CODE:"A", b.DATE:dates()[-1], "oi":100}
    assert len(b.checked(pd.DataFrame([row,row]))) == 1
    with pytest.raises(ValueError, match="conflicting"):
        b.checked(pd.DataFrame([row,dict(row,oi=101)]))
    assert b.eligible_oi(b.counts([100.1,100,100,100]), [100]*4,
                         [10,101,80,1], [10,2,2,80], [1,0,21,20]) == [None,None,None,100]


def test_coverage_uses_exact_dates_and_four_week_window():
    h = synthetic()
    d = dates()
    rows = [{"key": k, "report": "tff"} for k in h]
    h["NKY"]["nc"].pop(d[-157])
    pair = b.compare_markets(rows,h,d[-1])
    j = rows[0]["joint"]
    assert j["n"] == 156 and j["prev_n"] == 155 and "chg4" not in j
    assert j["p"] == {"lev":100, "am":50, "nc":0}
    assert rows[1]["joint"]["gap"] == 100 and rows[1]["joint"]["chg4"] == 0
    assert pair["n"] == 156
    assert [p["oi"] for p in pair["contracts"].values()] == [400,700]
    assert all(p["lev_p"] == 100 and p["oi_p"] == 50 for p in pair["contracts"].values())
    h["NKY"]["nc"].pop(d[-1])
    b.compare_markets(rows,h,d[-1])
    assert rows[0]["joint"]["missing"] == 1 and "gap" not in rows[0]["joint"]


@pytest.mark.parametrize("missing", [[-1], list(range(-33,-1))])
def test_paired_ranks_require_both_current_and_independently_covered(missing):
    d, h = dates(), synthetic()
    for i in missing:
        h["NKY"]["lev"].pop(d[i])
    pair = b.compare_markets([],h,d[-1])
    assert pair["n"] == 156-len(missing)
    assert pair["contracts"]["NKY_JPY"]["covered"] and not pair["contracts"]["NKY"]["covered"]
    assert all("lev_p" not in p and "oi_p" not in p for p in pair["contracts"].values())


def test_digest_expires_at_next_release_and_excludes_basis(monkeypatch, capsys):
    d = dates()
    rows = [{"key":k,"d":d[-1],"report":"tff","grp":"US"} for k in synthetic()]
    b.compare_markets(rows, synthetic(), d[-1])
    rows[0]["grp"] = "UST"
    rows[0]["key"] = "UST2"
    meta = dict(report_date=d[-1],expected_report=d[-1],expected_release_utc="2026-12-11T20:30:00+00:00",
                generated="2026-12-11T21:20:00Z",next_release_utc="2026-12-16T20:30:00+00:00")
    def get(path, **kwargs):
        if path != "cftc-data/cftc.json":
            raise OSError("offline")
        return {"meta":meta,"rows":rows}
    monkeypatch.setattr(deskpack, "get", get)
    boundary = dt.datetime.fromisoformat(meta["next_release_utc"])
    line = deskpack.cftc_line(boundary-dt.timedelta(seconds=1))
    assert "NKY_JPY" in line and "UST2" not in line and len(line) <= 240
    assert "withheld" in deskpack.cftc_line(boundary)
    deskpack.main(boundary - dt.timedelta(seconds=1))
    assert line in capsys.readouterr().out
    deskpack.main(boundary)
    assert "stale or unverified release, comparisons withheld" in capsys.readouterr().out
