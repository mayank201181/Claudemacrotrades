"""Synthetic, offline C05 release invariants. Public replay lives in research/c05."""
import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.trendlabels import desk, ta_metrics as m, ta_sources as src, ta_summary as ta, trendlabels as tl
from technicals import comparisons, indicators, indicator_publish

SEED = 20261215


def test_pairing_of_late_publication_passes():
    # Compare the actual weekday slots with the upstream job's timeout.
    folder = Path(__file__).resolve().parents[1] / ".github/workflows"
    def slots(name):
        job = (folder / (name + ".yml")).read_text()
        return ({int(hour)*60 + int(minute) for minute, hour in
                 re.findall(r"cron: '(\d+) (\d+) \* \* 1-5'", job)},
                int(re.search(r"timeout-minutes: (\d+)", job).group(1)))
    source, timeout = slots("technicals")
    consumers, _ = slots("trendlabels")
    for hour in (1, 10):
        start = next(t for t in source if t // 60 == hour)
        assert any(timeout < t - start < 60 for t in consumers)


def test_treasury_band_order_respects_exact_translation_and_signed_distance():
    rng = np.random.default_rng(SEED)
    x = np.concatenate([rng.integers(-50, 50, 20) for _ in range(3)])
    x = np.r_[x, x[:20] + 300, -x[:20], x[:20] + 150].astype(float)
    frame = pd.DataFrame({"close": x + np.spacing(x)})
    frame.attrs["asset"] = "US2Y30Y"
    c = frame.close
    z = (c - c.rolling(20).mean()) / c.rolling(20).std(ddof=0)
    tape = .5 + z/4
    ordered = comparisons.band_order(frame, tape)
    assert ordered.iloc[19] == ordered.iloc[79] == -ordered.iloc[99] == ordered.iloc[119]
    assert ordered.isna().equals(tape.isna())
    assert np.allclose(ordered.dropna(), (z * z.abs()).dropna(), rtol=1e-10, atol=1e-12)
    frame.loc[119, "close"] += .25
    tape.iloc[-1] = .625
    assert comparisons.band_order(frame, tape).iloc[-1] == .25
    frame.attrs["asset"] = "SPX"
    pd.testing.assert_series_equal(comparisons.band_order(frame, tape), tape)


def frame(n=720):
    rng = np.random.default_rng(SEED)
    end = pd.Timestamp(str(SEED)) - pd.offsets.BDay(1)
    index = pd.bdate_range(end=end, periods=n, name="date")
    c = pd.Series(np.exp(rng.normal(0, .01, n).cumsum()), index=index)
    return pd.DataFrame(dict(open=c, high=c*1.01, low=c*.99, close=c))


def fixture(symbol="EURUSD"):
    f = frame()
    stamp = (f.index[-1] + pd.Timedelta(hours=23)).tz_localize("UTC").to_pydatetime()
    a = next(a for a in tl.ASSETS if a["id"] == symbol)
    bars = m.tl_bars(f)
    row = tl.make_row(a, bars, "synthetic", None, stamp)
    doc = dict(generated_utc=stamp.isoformat(), run_date=stamp.date().isoformat(), version=tl.VERSION,
               rows=[row], errors={}, n_rows=1, n_assets=1, n_stale=0, reversals=tl.reversals([row]))
    return f, doc, row, bars


def panel():
    f, doc, label, _ = fixture()
    last = label["last_date"]
    d = comparisons.study_comparison(f, "D")
    rec = dict(as_of=doc["generated_utc"], last_bar_date=last, status="fresh", D=d)
    inputs = dict(technical=dict(build_id="test", rows={"EURUSD": rec}))
    return ta.Panel(doc, {"EURUSD": f}, {"EURUSD": "g10_fx"}, {"EURUSD": "tl1"}, inputs)


def test_union_and_yield_scale():
    f, doc, _, bars = fixture("UST10Y")
    frames, groups, origins = src.canonical({"US10Y": f}, {"UST10Y": bars}, doc)
    trend_keys = src.feeds.assets().keys() - {"DFII10", "T10YIE", "USD5YSPREAD"}
    assert set(groups) == {m.ALIASES.get(k, k) for k in trend_keys} | {r["id"] for r in tl.ASSETS}
    assert "US10Y" not in frames and origins["UST10Y"] == "tl1"
    assert np.allclose(frames["UST10Y"].close, 100*f.close)
    assert groups["USDKRW"] == "asia_fx" and groups["USDMXN"] == "em_fx"
    p = ta.Panel.from_inputs(doc, {"UST10Y": bars}, {}, {})
    ta.row_for(p, "UST10Y", doc["rows"][0])
    assert p.states["UST10Y"][-1]["level"] == f.close.iloc[-1]
    assert groups["GLD"] == "other" and groups["USDJPY"] == "g10_fx"


def test_prior_ranks_and_state_survival():
    x = np.array([0, -1, 2, 0, np.nan, 0])
    assert m.rank([0]*1196 + [2]*63 + [1])[0] < 95  # do not round into a tail
    assert m.rank(x, 4, 3) == (50, 3)
    assert m.rank(x, 4, 4) == (None, 3)
    assert m.rank(x[:-1], 4, 3) == (None, 4)
    assert m.ages([None]*7) is None
    assert m.ages([1]*4)["left_censored"]
    # First and open spells are censored. Five finished positive spells have lengths 1..5.
    signs = [1] + sum(([-1] + [1]*k for k in range(1, 6)), []) + [-1] + [1]*3
    assert m.ages(signs) == dict(days=3, pct=50, n=5, left_censored=False)


def test_measurements_and_range():
    f = frame(1600)
    metrics = m.measurements(f)
    tr = [max(h-l, abs(h-p), abs(l-p)) for h, l, p in zip(f.high[-20:], f.low[-20:], f.close[-21:-1])]
    for period in (20, 100, 200):
        e = metrics["extension"][str(period)]
        assert e["atr"] == round((f.close.iloc[-1] - f.close.tail(period).mean())/np.mean(tr), 3)
        assert 0 <= e["pct"] <= 100 and e["n"] == 1260
        assert m.measurements(f.iloc[:-1])["extension"][str(period)]["pct"] == e["prior_pct"]
    assert 0 <= metrics["rsi14"]["pct"] <= 100
    for bp in (False, True):
        rv = (f.close.diff() if bp else f.close.pct_change()).rolling(20).std()
        assert m.measurements(f, bp)["rv20"]["pct"] == m.rank(rv)[0]
    f.loc[f.index[-1], "high"] = f.high.max()*2
    y = m.year_range(f)
    assert y["new_high"] and y["days_high"] == 0 and not y["new_low"] and 0 <= y["pct"] <= 100
    assert m.year_range(f.tail(10)) is None
    f.loc[f.index[-2], ["high", "low"]] = np.nan
    assert m.year_range(f)["basis"] == "close"
    f[:] = 1.0
    assert m.measurements(f)["extension"]["20"]["atr"] is None and m.year_range(f)["pct"] is None


def test_whole_bp_realized_volatility_preserves_equal_window_ranks():
    # Include ordinary percentage-point to bp round trips and permuted moves.
    bp = np.random.default_rng(SEED).integers(-4, 5, 390).cumsum() + 400
    f = frame(len(bp))
    f.loc[:, ["close", "high", "low"]] = np.tile((bp / 100 * 100)[:, None], (1, 3))
    moves = np.diff(bp)
    moments = [20 * sum(w*w) - sum(w)**2 for w in np.lib.stride_tricks.sliding_window_view(moves, 20)]
    for n in (300, 325, 350, 375, 390):
        result = m.measurements(f.iloc[:n], bp=True)["rv20"]
        pctile, count = m.rank(moments[:n-20])
        assert (result["pct"], result["n"]) == (pctile, count)


def test_whole_bp_extension_matches_rational_distances_and_companion():
    bp = np.random.default_rng(SEED).integers(-4, 5, 600).cumsum() + 400
    f = frame(len(bp))
    f["close"], f["high"], f["low"] = bp / 100 * 100, np.nan, np.nan
    f.attrs.update(asset="US2Y", asset_class="Rates")
    metrics = m.measurements(f, bp=True)
    for n in (20, 100, 200):
        expected = [(n * bp[i] - sum(bp[i-n+1:i+1])) * 20 / (n * sum(abs(np.diff(bp[i-20:i+1]))))
                    for i in range(max(20, n-1), len(bp))]
        np.testing.assert_array_equal(m.extension(f, n).dropna().to_numpy(), expected)
        assert m.rank(expected)[0] == metrics["extension"][str(n)]["pct"]
    assert comparisons.study_comparison(f, "D")["extension20"] == m.rank(m.extension(f))
    f.iloc[-1, f.columns.get_loc("close")] += .125
    assert m.extension(f).iloc[-1] == ((f.close - f.close.rolling(20).mean()) / m.tr20(f)).iloc[-1]


def test_dated_cash_print_with_no_history_is_partial():
    p = panel()
    p.frames["SPX"] = p.frames["EURUSD"].tail(1)
    p.classes["SPX"], p.origins["SPX"] = "equities", "technicals"
    r = ta.row_for(p, "SPX", None)
    assert r["last_bar_date"] == p.frames["SPX"].index[-1].date().isoformat()
    assert r["sessions_behind"] == 0 and r["status"] == "partial"
    assert r["short"] is None and "Insufficient" in r["line"]


def test_closed_periods():
    f = frame(1600)
    a = m.agreement("EURUSD", "g10_fx", f, 1)
    assert a["score"] == 1+a["weekly"]+a["monthly"]
    assert a["weekly_date"] < f.index[-1].date().isoformat()  # Monday cutoff excludes open week
    incomplete = f.drop(pd.Timestamp(a["weekly_date"]))
    b = m.agreement("EURUSD", "g10_fx", incomplete, 1)
    assert b["weekly"] is b["score"] is None and b["weekly_coverage"]["last_missing"] == a["weekly_date"]
    assert b["monthly"] == a["monthly"] and b["weekly_coverage"]["skipped"]


def test_five_family_votes_match_truncated_replays():
    f = frame()
    today = comparisons.study_comparison(f, "D")
    for n in (1, 5):
        cells = indicators.latest(f.iloc[:-n], "D")
        rows = {s["id"]: {"D": indicator_publish.pack_cell(s, cells[s["id"]])} for s in indicators.CATALOG}
        assert today["change_"+str(n)] == today["net"] - indicator_publish.confluence(rows, "D")["net"]
    assert set(today["new"]) == {k for k, v in indicators.latest(f, "D").items() if v["flags"]}
    assert today["prior_date"] == str(f.index[-2].date())
    assert today["ranks"]["rsi"][1] > 252 and "td" not in today["ranks"]
    assert comparisons.study_comparison(None, "W") is None
    assert comparisons.study_comparison(f.iloc[:1], "D")["change_1"] is None
    with pytest.raises(ValueError, match="differs"):
        comparisons.study_comparison(f, "D", {s["id"]: {"D": []} for s in indicators.CATALOG})


def test_stamp_and_quote_alignment():
    _, doc, label, _ = fixture()
    stamp = doc["generated_utc"]
    report = src.expected_report(dt.datetime.fromisoformat(stamp))[0]
    z = 1.75
    c = dict(meta=dict(generated=stamp, expected_report=report), rows=[
        dict(key=k, d=report, report="tff", g=dict(lev=dict(z3y=z, net=1))) for k in ("EUR", "JPY", "UST10")])
    assert src.positioning("EURUSD", c, stamp)["quote_z3y"] == z
    for asset in ("USDJPY", "UST10Y"):
        out = src.positioning(asset, c, stamp)
        assert out["net_z3y"] == z and out["quote_z3y"] == -z and not out["late"]
    assert src.positioning("EURJPY", c, stamp) is None
    c["rows"][0]["g"]["lev"]["net"] = None
    assert src.positioning("EURUSD", c, stamp) is None
    day = label["last_date"]
    item = dict(horizon="1w", obs_date=day, key="EURUSD", flag="laggard", overdue_sessions=0,
                h={"1w": dict(date=day, z=z, flag="laggard")}, trigger={"last": 1})
    lag = src.laggard("EURUSD", dict(built_at=stamp, fx=[item]), day)
    ta.guard(lag)
    assert lag["matched"] and lag["quote_z"] == -z and "trigger" not in lag
    later = (pd.Timestamp(stamp)+pd.Timedelta(days=1)).isoformat()
    assert not src.current_as_of({"built_at": later}, "built_at", stamp)
    with pytest.raises(ValueError, match="future"):
        src.stale("EURUSD", dt.date.fromisoformat(later[:10]), stamp)


def test_labels_and_text(tmp_path):
    p = panel()
    label = p.labels["rows"][0]
    desk.publish(tmp_path, p)
    data = json.loads((tmp_path/"ta_summary.json").read_text())
    row = next(r for r in data["rows"] if r["asset"] == "EURUSD")
    assert row["status"] == "fresh" and row["confluence"]["matched"] and "ATR" in row["line"]
    assert data["breadth"]["g10_fx"]["as_of"] == row["as_of"]
    assert data["strength"]["USD"]["windows"]["5"]["n"] == 1
    assert "proxy" in data["flip_note"] and row["flips"]["proxy"] == "price_only"
    for side in ("up", "down"):
        ladder = row["flips"][side]
        assert row["flips"]["nearest_"+side] == (ladder[0] if ladder else None)
        assert all(k["cumulative"] == sum(len(v["models"]) for v in ladder[:i+1])
                   for i, k in enumerate(ladder))
    assert row["ages"]["short"]["days"] == label["short_days"]
    for key in ("primary", "short", "momentum", "mom_state", "read"):
        assert row[key] == label[key] and row["ages"][key]["days"] > 0
    ta.guard(data)
    pub = json.loads((tmp_path/"labels.json").read_text())
    assert pub["rows"][0] == tl.public_view(p.labels)["rows"][0]
    assert "level" not in pub["rows"][0] and "c" not in pub["rows"][0]["history"][0]
    assert len((tmp_path/"ta_summary.txt").read_bytes()) < 12000
    assert str(p.frames["EURUSD"].close.iloc[-1]) not in json.dumps(data)


@pytest.mark.parametrize("field", [*tl.PRICE_FIELDS, "c", "open", "spot", "trigger", "next_price",
                                    "private_levels", "history", "reading", "candles"])
def test_price_guard_any_depth(field):
    with pytest.raises(ValueError, match="Private field"):
        ta.guard({"rows": [{"anything": [{field: 1}]}]})


def test_stale_nulls_duplicates_and_clock(tmp_path):
    p = panel()
    p.classes["USDCAD"] = "g10_fx"
    rec = p.inputs["technical"]["rows"]["EURUSD"]
    rec["last_bar_date"] = p.frames["EURUSD"].index[-2].date().isoformat()
    r = ta.row_for(p, "EURUSD", p.labels["rows"][0])
    assert not r["confluence"]["matched"] and "net" not in r["line"]
    assert ta.row_for(p, "USDCAD", None)["status"] == "unavailable"
    data = dict(rows=[r, r], n_rows=2)
    with pytest.raises(ValueError, match="Duplicate"):
        ta.write(tmp_path, p, data, "")
    data.update(rows=[r], n_rows=1, as_of=None)
    with pytest.raises(ValueError, match="Invalid as-of"):
        ta.write(tmp_path, p, data, "")
    r["confluence"]["matched"] = True
    data.update(rows=[dict(r, asset="S"+str(i)) for i in range(150)], as_of=r["as_of"])
    txt = ta.text(data, "events\n" * 300)
    assert len(txt.encode()) < ta.LIMIT and all("\nS"+str(i)+" " in txt for i in range(150))


def test_change_prefix_and_market_coverage_under_digest_pressure():
    from scripts.trendlabels.changes import changes_text
    p = panel()
    summary = ta.build(p)
    r, = summary["rows"]
    summary["rows"] = [dict(r, asset="S"+str(i)) for i in range(150)]
    summary["n_rows"] = len(summary["rows"])
    events = [dict(rank=i+1, as_of=r["as_of"], last_bar_date=r["last_bar_date"],
                   sessions_behind=0, asset=summary["rows"][i % 150]["asset"], cls=r["cls"],
                   kind="extension", measure="20", line=f"MA20 extension, test {i}") for i in range(300)]
    for n in (0, 5, len(events)):
        summary["changes"] = events[:n]
        txt = ta.text(summary)
        lines = txt.splitlines()
        assert len(txt.encode()) < ta.LIMIT
        table = next(i for i, s in enumerate(lines) if s.startswith("Asset YYMMDD"))
        assert [s.split()[0] for s in lines[table+1:]] == [r["asset"] for r in summary["rows"]]
        assert lines[2:table] == changes_text(events[:n], 10**6).splitlines()[1:table-1]
        assert lines[1].startswith("Changes " + (f"{table-2}/{n} " if n else "0"))
        if n > 5:
            assert 0 < table-2 < n
        else:
            assert table-2 == n
