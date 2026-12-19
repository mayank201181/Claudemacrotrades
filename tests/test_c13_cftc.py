"""Synthetic release sequences. No raw observations or provider access."""
import datetime as dt
import json

import pandas as pd
import pytest

from cftc_live.attention import build
from cftc_live.build import stats
from cftc_live.schedule import SEMIWEEKLY_FROM, release_utc
from research.c13 import cftc
from research.c13.model import Replay


def _series():
    start = SEMIWEEKLY_FROM
    # Two weeks with Mon/Wed reports, preceded by ordinary Tuesday reports.
    days = [start + dt.timedelta(days=1, weeks=-i) for i in range(258, 0, -1)]
    days += [start + dt.timedelta(days=n) for n in (0, 2, 7, 9)]
    return {"d": [d.isoformat() for d in days],
            "lev": [(i*31) % 97 - 48 for i in range(258)] + [80, -38, -7, 25]}


@pytest.mark.parametrize("day,delta", [("2026-12-21", -87), ("2026-12-23", 63)])
def test_prefix_matches_tab_even_after_monday_is_replaced(day, delta):
    s = _series()
    i = s["d"].index(day)
    d, v = s["d"], s["lev"]
    # Independent tab input. Only last week's Wednesday and today's
    # observation enter the chart. Only the matching weekday informs the flip.
    dates = d[:258] + [d[259], day]
    values = v[:258] + [v[259], v[i]]
    table = dict(key="JPY", d=day, prev=d[i-1], wk_ago=d[i-2],
                 g={"lev": dict(net=v[i], chg=delta, chg_last=v[i]-v[i-1], **stats(values))})
    meta = dict(report_date=day, generated=release_utc(dt.date.fromisoformat(day)).isoformat())
    actual, = build(dict(meta=meta, rows=[table]), {"JPY": dict(d=dates, lev=values)})["rows"]
    replayed = cftc._winner("JPY", s, i, cftc.release_date(day))
    # Compare the native reading independently of optional live-table data.
    assert {k: v for k, v in replayed.items() if k != "fwd"} == {k: v for k, v in actual.items() if k != "fwd"}
    assert replayed["x"]["group"] == "lev"
    assert cftc.direction(replayed) == (1 if i == 261 else -1)
    s["lev"] = s["lev"][:i+1] + [100000]
    s["d"] = s["d"][:i+1] + ["2027-01-04"]
    assert cftc._winner("JPY", s, i, cftc.release_date(day)) == replayed


def test_c11_winner_tie_and_gap_rules():
    s = _series()
    s["am"] = s["lev"][:]
    release = cftc.release_date(s["d"][-1])
    assert cftc._winner("EUR", s, 261, release)["x"]["group"] == "am"
    s["am"][200] = None
    assert cftc._winner("EUR", s, 261, release)["x"]["group"] == "lev"
    for values in s.values():
        del values[180]
    assert cftc._winner("EUR", s, 260, release) is None


def test_shortlist_matches_exhaustive_group_ranking():
    s = _series()
    s["am"] = [(i * 7) % 21 for i in range(len(s["d"]))]
    s["am"][210] = 500
    shortlist = dict(cftc._shortlist(s))
    for i, day in enumerate(s["d"]):
        release = cftc.release_date(day)
        if i >= cftc.N-1 and release:
            row = cftc._winner("JPY", shortlist[i], i, release) if i in shortlist else None
            assert row == cftc._winner("JPY", s, i, release)


def test_price_sign_and_when_the_observation_is_known():
    assert set(cftc._TARGETS) == {m[0] for m in cftc.MARKETS}
    for k in ("JPY", "MXN", "BRL", "CAD", "EUR", "GBP", "NZD", "CHF", "ZAR", "AUD"):
        assert cftc._TARGETS[k] == k + "USD"
    assert cftc._TARGETS["UST10"] == "ZN=F"
    assert cftc._TARGETS["NKY"] != cftc._TARGETS["NKY_JPY"]
    for flip, side in (("bottom decile to middle", 1), ("top decile to middle", -1),
                       ("middle to bottom decile", -1)):
        assert cftc.direction(dict(tab="cftc", signal="FLIP", x=dict(flip=flip))) == side
    assert cftc.release_date("2010-05-11") is None
    assert cftc.release_date("2010-05-11", "disagg") == dt.date(2010, 5, 14)
    assert cftc.release_date("2023-01-31") is None  # ION delay
    assert cftc.release_date("2024-11-26") == dt.date(2024, 12, 2)
    assert cftc.release_date("2025-01-07") == dt.date(2025, 1, 13)
    assert cftc.release_date("2026-12-23") == dt.date(2026, 12, 30)
    friday = cftc.release_date("2026-12-08")
    assert cftc._available(friday, "JPYUSD", "FX") == "2026-12-11"
    assert cftc._available(friday, "JPYUSD", "FX", "noon fixing") == "2026-12-12"
    assert cftc._available(friday, "ZN=F", "Rates") == "2026-12-12"
    assert cftc._available(friday, "SPY", "Equities") == "2026-12-11"
    assert cftc._available(dt.date(2026, 11, 27), "SPY", "Equities") == "2026-11-28"


def test_dashboard_overlap_and_missing_legacy():
    days = ["2026-12-14", "2026-12-16"]

    def frame(report, dates):
        return pd.DataFrame({column: [3-k]*len(dates)
                             for source, long, short, _ in cftc.GROUPS.values() if source == report
                             for k, column in enumerate((long, short))}, index=dates)

    chart = {"d": days[1:], "lev": [1]}
    primary = frame("tff", days)
    legacy = frame("legacy", days[:1])
    history = cftc._merge(chart, primary, legacy, "tff")
    assert history["d"] == days and history["lev"] == [1, 1]
    assert history["cm"] == [1, None]
    chart["lev"] = [2]
    with pytest.raises(ValueError, match="disagree"):
        cftc._merge(chart, primary, legacy, "tff")


def test_missing_full_archive_never_invents_a_monday_delta(tmp_path, monkeypatch):
    ctx = Replay(tmp_path / "inputs", tmp_path / "cache", "2026-12-31")
    root = ctx.inputs / "cftc-data"
    root.mkdir(parents=True)
    (root / "hist.json").write_text(json.dumps({"JPY": _series()}))

    def blocked(*args):
        raise OSError

    monkeypatch.setattr(cftc, "_report", blocked)
    series = cftc.histories(ctx)["097741"]
    assert series["d"][-1] == "2026-12-08" and ctx.missing


def test_replay_does_not_drop_tab_seats_or_score_an_unreleased_report(tmp_path, monkeypatch):
    market = next(m for m in cftc.MARKETS if m[0] == "JPY")
    s = _series()
    # First Monday with a prior Monday. Last Wednesday is the opposite sign.
    s["lev"][258:261] = [-1, 10, 1]
    s = {k: v[:261] for k, v in s.items()}
    monkeypatch.setattr(cftc, "MARKETS", [market])
    monkeypatch.setattr(cftc, "histories", lambda ctx: {market[2]: s})
    for day in ("2026-12-22", "2026-12-23"):
        ctx = Replay(tmp_path / "inputs", tmp_path / "cache", day)
        cftc.replay(ctx)
        ctx.save("synthetic")
        rows = [r for r in ctx.load("synthetic") if r[4] == "2026-12-21"]
        if day == "2026-12-22":
            assert not rows
        else:
            row, = rows
            assert row[2] == "FLIP" and row[3] < 60
            assert row[6:10] == ["JPYUSD", day, None, 1]
