"""Dated synthetic C16 tapes. No provider reads or published vendor observations."""
from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
import math

import numpy as np
import pandas as pd
import pytest

from attention.score import score
from scripts.freshness import is_session
from vol import attention, audit, cboe, daily, engine, publish, sources, views

SEED = 20261218
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(tzinfo=UTC)
DAY = NOW.date() - timedelta(days=1)
STAMP = DAY.isoformat()


def series(n=350, provider="DTCC CFTC FX cumulative", unit="%"):
    rng = np.random.default_rng(SEED)
    venue = "XNYS" if provider.startswith("Cboe ") else "FX"
    dates = pd.DatetimeIndex([d for d in pd.bdate_range(end=STAMP, periods=n+40)
                              if is_session(venue, d.date())][-n:])
    p = 100 + rng.normal(0, .1, n).cumsum()
    frame = pd.DataFrame(dict(close=p, high=p+.5, low=p-.5), index=dates)
    iv = rng.normal(10, .5, n)
    iv[-1] *= 10
    marks = [dict(date=str(d.date()), iv=float(v), provider=provider) for d, v in zip(dates, iv)]
    return frame, marks, dict(symbol="SAMPLE", unit=unit, stale=False, status="ok", as_of=STAMP)


def snapshot(f, marks, asset, tenor):
    cut = engine.day(STAMP)
    known = cut + 1
    book = engine._iv_book(marks, cut)
    o = engine.outcomes(f, asset, tenor)
    tapes = {}
    cur, p = engine._snapshot(o, o, book, tenor, cut, cut, 1., known, samples=tapes)
    detail = dict(current=cur, percentiles=p, iv_info=engine._iv_info(book, cut, known),
                  hits=engine._hits(o, cur["iv"], tenor, 1., cut))
    asset["tenors"] = {str(tenor): detail}
    return detail, tapes


def alerts(asset, tenor, tapes):
    return {(k, look): r for k, sample in tapes.items()
            for look, r in attention.rows(asset, tenor, k, sample, DAY)}


@pytest.mark.parametrize("tenor", engine.TENORS)
def test_exact_c11_and_snapshot_inputs_all_windows(tenor):
    f, marks, asset = series()
    # Today's late publication and a future mark must affect neither levels nor history.
    marks.insert(-1, dict(date=STAMP, iv=2.))
    marks.append(dict(date=str(NOW.date()), iv=3.))
    marks[20]["available_date"] = str(NOW.date() + timedelta(days=1))
    marks[-2]["available_date"] = str(NOW.date())
    d, tapes = snapshot(f, marks, asset, tenor)
    rows = alerts(asset, tenor, tapes)
    assert set(tapes) == ({"iv","ratio"} if tenor in (5, 21) else {"iv"})
    assert set(rows) == {(k, look) for k in tapes for look in engine.LOOKBACKS}
    for (metric, look), row in rows.items():
        x = row["x"]
        rank = d["percentiles"][metric][look]
        assert row["pctl"] == rank["p"]
        assert x["value"] == d["current"][metric] and x["first"] == rank["first"]
        assert x["n"] == rank["n"] and x["lookback"] == look
        assert row["signal"] == "EXTREME HIGH" and row["link"] == "?view=vol&sub=attention"
        assert not row["stale"] and row["age"] == 0 and row["obs_date"] == STAMP
        assert not any(word in row["reason"].lower() for word in ("buy","sell","cheap","rich"))
        if metric == "ratio":
            assert x["straddle"] == d["hits"]["breakeven"]
            assert x["range"] == d["current"]["range"] and x["range_start"] == d["current"]["start"]
            assert x["value"] == pytest.approx(x["straddle"] / x["range"])
            assert x["value"] != d["current"]["ratio_now"] and "~0.5 fair" in row["reason"]
    prior = {m["date"]:(None if i == 20 else m["iv"]) for i, m in enumerate(marks[:-3])}
    reference = score(marks[-2]["iv"], prior, tab="vol", item_id="test", label="test", obs_date=DAY, as_of=DAY)
    live = rows["iv", "full"]
    for field in ("pctl", "z", "score", "chg_1w_sd", "chg_1m_sd"):
        assert live[field] == reference[field]
    assert "sd in 1w" in live["reason"] and "sd in 1m" in live["reason"]
    assert live["x"]["n"] > rows["iv", "1Y"]["x"]["n"]


def test_unrounded_tie_midrank_and_sparse_horizons():
    f, marks, asset = series(111)
    marks[-1]["iv"] = marks[-2]["iv"] = 37.123456789
    marks[-6]["iv"] = float("nan")
    marks[-22]["iv"] = float("inf")
    d, tapes = snapshot(f, marks, asset, 5)
    row = alerts(asset, 5, tapes)["iv", "full"]
    assert row["x"]["n"] == 108
    assert row["pctl"] == d["percentiles"]["iv"]["full"]["p"] == round(100 * 107.5 / 108, 8) < 100
    assert row["chg_1w_sd"] is row["chg_1m_sd"] is None
    assert d["current"]["iv"] != marks[-1]["iv"]  # presentation rounds only after ranking
    for mark in marks:
        mark["iv"] = 12.
    d, tapes = snapshot(f, marks, asset, 5)
    assert d["current"]["pct"]["iv"] == 50 and ("iv", "full") not in alerts(asset, 5, tapes)


def test_short_history_missing_and_flat_ranges_never_become_events():
    f, marks, asset = series(20)
    assert not alerts(asset, 5, snapshot(f, marks, asset, 5)[1])
    f, marks, asset = series(90)
    for v in (0., float("nan")):
        flat = f.copy()
        flat.iloc[-6:] = 100.
        flat.iloc[-1, 1] += v
        d, tapes = snapshot(flat, marks, asset, 5)
        assert d["current"]["ratio"] is None and set(tapes) == {"iv"}
        assert ("iv", "full") in alerts(asset, 5, tapes)
    assert not snapshot(f, [], asset, 5)[1]
    assert not snapshot(f, marks[:-10], asset, 5)[1]
    _, tapes = snapshot(f, marks, asset, 5)
    x, dates, values, cut = tapes["ratio"]
    assert not list(attention.rows(asset, 5, "ratio", (math.nan, dates, values, cut), DAY))


def test_short_window_finds_an_alert_missing_from_full_history():
    f, marks, asset = series()
    for i, mark in enumerate(marks):
        mark["iv"] = 18. if i < 75 else 10.
    marks[-1]["iv"] += .1
    _, samples = snapshot(f, marks, asset, 21)
    rows = alerts(asset, 21, samples)
    assert ("iv", "full") not in rows
    assert rows["iv", "1Y"]["signal"] == "EXTREME HIGH"


def test_all_tenors_and_five_top_fifties_fit_publication_budget(tmp_path):
    f, marks, template = series()
    common = dict(template, tenors={}, build_id="a"*20)
    tapes = {}
    for t in engine.TENORS:
        detail, tapes[t] = snapshot(f, marks, template, t)
        common["tenors"][str(t)] = detail
    universe = [dict(symbol=f"FX{i:03}", status="ok") for i in range(136)]
    index = dict(as_of=STAMP, build_id=common["build_id"], universe=universe)
    engine.dump(tmp_path / "vol.json", index)
    samples = {}
    for meta in universe:
        symbol = meta["symbol"]
        samples[symbol] = tapes
        engine.dump(tmp_path / "assets" / (symbol + ".json"), dict(common, symbol=symbol))
    daily.optional_attention(tmp_path, samples, None)
    path = tmp_path / "attention.json"
    doc = audit.attention_report(path, index)
    for part in (doc, *doc["lookbacks"].values()):
        assert part["count"] == len(universe) * (len(engine.TENORS) + 2)
        assert len(part["rows"]) == 50
        assert len({r["id"] for r in part["rows"]}) == 50
        assert [r["score"] for r in part["rows"]] == sorted((r["score"] for r in part["rows"]), reverse=True)
    assert path.stat().st_size < audit.ANCHOR_LIMIT


def test_stale_and_carried_quote_dates_and_basis_points():
    f, marks, asset = series(90, "Cboe TEST", unit="bp")
    marks[-2]["iv"] = marks[-1]["iv"]
    d, tapes = snapshot(f, marks[:-1], asset, 5)
    assert d["iv_info"]["status"] == "stale"
    for status in ("stale", "carried"):
        d["iv_info"]["status"] = status
        rows = alerts(asset, 5, tapes)
        for metric in ("iv","ratio"):
            row = rows[metric,"full"]
            assert row["age"] == 1 and row["stale"] and row["x"]["unit"] == "bp"
            assert status + " IV" in row["reason"] and row["x"]["iv_date"] == marks[-2]["date"]
            assert row["obs_date"] == (STAMP if metric == "ratio" else marks[-2]["date"])
            assert datetime.fromisoformat(row["x"]["stale_after"]) <= NOW
        assert marks[-2]["date"] in rows["ratio","full"]["reason"]
    asset["stale"] = True
    assert all(r["stale"] for r in alerts(asset, 5, snapshot(f, marks, asset, 5)[1]).values())


def generation(root, stage, *, previous=None, collect=True):
    f, marks, _ = series(120)
    folder = root / "ohlc"
    folder.mkdir(exist_ok=True)
    meta = [dict(sources.spec(s), status="missing" if previous else "ok", provider="test", stale=False)
            for s in ("EURUSD", "USDJPY")]
    for r in meta:
        f.to_csv(folder / (r["symbol"] + ".csv"), index_label="date")
    quotes = [dict(m, symbol=r["symbol"], tenor=t) for m in marks for r in meta for t in (5, 21, 63)]
    samples = {} if collect else None
    result = engine.build(root, meta, quotes, STAMP, stage, workers=2, previous=previous, now_utc=NOW,
                          known_on=str(NOW.date()), attention_samples=samples)
    universe, cov, brief = publish.brief_and_coverage(stage, meta, result, STAMP, previous=previous)
    index = dict(schema=1, as_of=STAMP, universe=universe, coverage=cov, brief=brief, dtcc={},
                 cboe=publish.public_cboe(cboe.fetch(root, STAMP, refresh=False)[1]),
                 **views.write_views(stage, meta, result))
    daily.generation(stage, index, brief)
    return samples


def test_private_samples_do_not_change_public_files_and_carried_alerts_age(tmp_path):
    base, stage, carried = [tmp_path / name for name in ("old", "new", "carried")]
    generation(tmp_path, base, collect=False)
    samples = generation(tmp_path, stage)
    for f in base.rglob("*.json"):
        assert (stage / f.relative_to(base)).read_bytes() == f.read_bytes()
    daily.optional_attention(stage, samples, None)
    report = json.loads((stage / "attention.json").read_bytes())
    assert audit.audit(stage)["files"] == audit.audit(base)["files"] + 1
    assert report["count"] == 10 and all(not r["stale"] for r in report["rows"])
    latest = generation(tmp_path, carried, previous=stage)
    assert latest == {}
    daily.optional_attention(carried, latest, stage)
    old = json.loads((carried / "attention.json").read_bytes())
    assert old["count"] == report["count"]
    assert all(r["stale"] and "carried IV" in r["reason"] for r in old["rows"])
    assert [r["score"] for r in old["rows"]] == [r["score"] for r in report["rows"]]
    audit.audit(carried)


def test_raw_nested_oversized_or_mixed_alerts_are_never_published(tmp_path, monkeypatch):
    stage = tmp_path / "out"
    samples = generation(tmp_path, stage)
    doc = attention.build(stage, samples, now=NOW)
    target = stage / "attention.json"
    for path, key, bad in (([], "build_id", "wrong"), (["rows", 0, "x"], "raw", [5, 10]),
                           (["lookbacks","1Y","rows",0,"x"], "value", [1, 2]),
                           (["lookbacks","2Y"], "rows", doc["rows"]*6)):
        poisoned = deepcopy(doc)
        part = poisoned
        for field in path:
            part = part[field]
        part[key] = bad
        engine.dump(target, poisoned)
        with pytest.raises(ValueError):
            audit.audit(stage)
        monkeypatch.setattr(attention, "build", lambda *a: poisoned)
        daily.optional_attention(stage, samples, None)
        assert not target.exists()
    def unavailable(*args):
        raise RuntimeError("optional source down")
    monkeypatch.setattr(attention, "build", unavailable)
    daily.optional_attention(stage, samples, None)
    assert not target.exists() and audit.audit(stage)["assets_in_universe"] == 2


def test_vega_term_structure_outlier_is_skipped():
    from vol.quality import term_outlier as _term_outlier
    def asset(ivs):
        return {"tenors": {str(t): {"current": {"iv": v, "iv_date": "2026-12-17"}} for t, v in ivs.items()}}
    a = asset({63: 7.6, 126: 10.0, 252: 4.86})
    assert _term_outlier(a, 252, 4.86)          # 1Y far below 6M: print artefact
    assert not _term_outlier(a, 126, 10.0)      # within range of its neighbours
    assert not _term_outlier(asset({5: 7.8}), 5, 7.8)  # no neighbour: keep
    b = asset({5: 14.0, 10: 9.5, 21: 8.0})      # event week 1W spike vs 2W
    assert not _term_outlier(b, 5, 14.0)
