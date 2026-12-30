"""Offline E4 checks on synthetic trading days. Seed also fixes the clock."""
from __future__ import annotations

from datetime import datetime, time, timedelta
import json

import numpy as np
import pandas as pd
import pytest

from scripts.trendlabels import ratio_rows as rr
from scripts.trendlabels import trendlabels as tl


SEED = 20261215
NOW = pd.Timestamp(str(SEED), tz="UTC").to_pydatetime()
DUE = rr._due(rr.SPECS["NDX_SPX"], NOW)
DATES = pd.bdate_range(end=DUE, periods=450)
JOINT = pd.DatetimeIndex([d for d in DATES if rr.is_session("XNYS", d.date())])


def _frame(series):
    return pd.DataFrame(dict(open=series, high=series * 1.25, low=series * .75, close=series), index=DATES)


def _private():
    x = np.linspace(1, 2, len(DATES))
    frames = {a: _frame(x) for a in ("VIX", "HSI", "KOSPI", "NDX", "COPPER")}
    frames.update(SPX=_frame(1.0), GOLD=_frame(2/x), SILVER=_frame(1))
    rows = []
    for asset, series in {"UST2Y": 2-x, "UST5Y": x, "UST10Y": x-1, "UST30Y": 1-x, "JGB10Y": 1-x}.items():
        name = f"US Treasury par curve {asset[3:-1]} Yr" if asset.startswith("UST") else "MOF JGB curve 10Y"
        frames[asset] = _frame(series * 100)
        rows.append(dict(asset=asset, source=name, last_date=DUE.isoformat(), level=series[-1],
                         close_only=True, stale=False, changes=[]))
    return dict(rows=rows, errors={}, n_assets=len(rows)), frames


def _yahoo(symbol, *, wrong_id=False, split=False, missing_div=False, partial=False):
    days = [datetime.combine(d.date(), time(16), tl.NY) for d in JOINT]
    times = [int(d.timestamp()) for d in days]
    n = len(times)
    is_etf = symbol == "UTEN"
    cap = np.linspace(2, 3, n)
    close = cap.copy()
    events = {}
    if is_etf:
        # A single distribution on an otherwise unchanged total return tape.
        close[:] = 1
        close[n//2:] = .99
        cap[:] = 1
        if not missing_div:
            events["dividends"] = {"x": dict(date=times[n//2], amount=.01)}
        if split:
            events["splits"] = {"x": dict(date=times[-1])}
    meta = dict(symbol="OTHER" if wrong_id else symbol, currency="USD", instrumentType="ETF" if is_etf else "INDEX",
                exchangeTimezoneName=tl.NY.key, regularMarketTime=times[-1] - int(partial))
    indicators = dict(quote=[dict(close=close.tolist(), volume=[1]*n)], adjclose=[dict(adjclose=cap.tolist())])
    return json.dumps(dict(chart=dict(result=[dict(meta=meta, timestamp=times, events=events,
                                                 indicators=indicators)]))).encode()


def _read(url):
    if "bundesbank" in url:
        key = rr.europe_benchmarks.route("DE10Y")["symbol"]
        header = f";{key};{key}_FLAGS\nEinheit;PROZENT;\n"
        return (header + "".join(f"{d.date()};-0,5;\n" for d in DATES)).encode()
    if "mof.go.jp" in url:
        return ("Interest Rate,,(Unit : %)\nDate,2Y,10Y\n"
                + "".join(f"{d:%Y/%m/%d},1,2\n" for d in DATES)).encode()
    if "query1.finance.yahoo.com" in url:
        return _yahoo("UTEN" if "/UTEN?" in url else "^SP500TR")
    raise AssertionError("Unexpected request")


def _synthetic(asset, doc, frames, *, now=NOW, read=_read):
    return rr._synthetic(asset, frames, {r["asset"]: r for r in doc["rows"]}, now, read)


def test_all_rows_publication_and_signs():
    doc, frames = _private()
    n = len(doc["rows"])
    classes = {}
    result = rr.add_ratios(doc, frames, classes, NOW, read=_read)
    assert doc["n_rows"] == doc["n_assets"] == len(rr.SPECS) + n
    assert doc["n_stale"] == len([r for r in doc["rows"] if r["stale"]])
    assert not doc["errors"]
    pub = tl.public_view(doc)
    assert set(result) == set(classes) == set(rr.SPECS)
    for row in pub["rows"][n:]:
        asset = row["asset"]
        meta = result[asset]
        assert row["cls"] == classes[asset] == "ratio"
        assert row["as_of"] == meta["as_of"]
        assert row["last_date"] == row["last_bar_date"] == meta["last_bar_date"]
        assert row["sessions_behind"] == meta["sessions_behind"]
        assert row["source"] == meta["source"] and row["up_means"] == meta["up_means"]
        assert row["stale"] == (meta["status"] == "stale")
        assert row["close_only"] == (asset != "VIX")
        assert row["band_atr"] == tl.BAND["rates"]
        rising = asset not in {"US5Y30Y", "US_JP_2Y", "GOLD_SILVER"}
        assert row["primary"] == ("Up" if rising else "Down")
        assert row["short"] == ("Trend up" if rising else "Trend down")
        assert row["history"][-1]["p"] == (1 if rising else -1)
        assert not set(row).intersection(tl.PRICE_FIELDS)
        assert all("c" not in h for h in row["history"])
        if asset == "VIX":
            assert row["close_pct_5y"] == meta["close_pct_5y"] == 100
            assert row["close_pct_n"] == meta["close_pct_n"] == len(JOINT) - 1
            assert row["spread_atr"] is row["er60"] is row["er60_median"] is None
        else:
            assert frames[asset][["open", "high", "low"]].isna().all().all()
    assert frames["US2Y10Y"].close.min() < 0 < frames["US2Y10Y"].close.max()
    assert frames["US_DE_10Y"].close.iloc[-1] == pytest.approx(frames["UST10Y"].close.iloc[-1] + 50)
    assert frames["US_JP_2Y"].close.iloc[-1] == pytest.approx(frames["UST2Y"].close.iloc[-1] - 100)
    with pytest.raises(ValueError, match="private base"):
        rr.add_ratios(doc, frames, classes, NOW, read=_read)


def test_shared_intersection_missing_session_and_joint_holiday():
    doc, frames = _private()
    cal = rr.SPECS["HSI_SPX"].calendar
    sessions = [d for d in DATES if rr.is_session(cal, d.date())]
    frames["HSI"] = frames["HSI"].drop(sessions[-2:])
    joined, expected = _synthetic("HSI_SPX", doc, frames)
    assert list(joined.index) == sessions[:-2]
    assert rr.lag(cal, joined.index[-1].date(), expected) == 2
    assert not joined.index.intersection(JOINT.difference(sessions)).size
    assert JOINT.difference(sessions).size  # HK has separate holidays
    np.testing.assert_allclose(joined.close, frames["HSI"].loc[joined.index, "close"])


def test_late_leg_is_stale_not_today():
    doc, frames = _private()
    frames["SPX"] = frames["SPX"].loc[:JOINT[-2]]
    m = rr.add_ratios(doc, frames, {}, NOW, read=_read)
    assert m["NDX_SPX"]["status"] == "stale" and m["NDX_SPX"]["sessions_behind"] == 1
    assert m["NDX_SPX"]["last_bar_date"] == JOINT[-2].date().isoformat()
    assert m["US2Y10Y"]["status"] == "fresh"


def test_japan_release_is_next_session_no_replay_lookahead():
    doc, frames = _private()
    release = NOW.astimezone(rr.TOKYO).replace(hour=8, minute=30, second=0)
    before = release - timedelta(seconds=1)
    early, expected = _synthetic("US_JP_2Y", doc, frames, now=before)
    on_time, _ = _synthetic("US_JP_2Y", doc, frames, now=release)
    assert early.index[-1].date() < expected == on_time.index[-1].date()
    assert early.equals(on_time.iloc[:-1])
    next_day, _ = _synthetic("US_JP_10Y", doc, frames, now=before)
    assert next_day.index[-1] == early.index[-1]


def test_no_forming_observation_even_if_source_has_future_values():
    doc, frames = _private()
    pre = datetime.combine(DUE, time(15, 59), tl.NY)
    x, due = _synthetic("KOSPI_SPX", doc, frames, now=pre)
    assert x.index[-1].date() == due < DUE
    frames["KOSPI"].loc[pd.Timestamp(DUE), "close"] *= 100
    assert x.equals(_synthetic("KOSPI_SPX", doc, frames, now=pre)[0])
    assert rr._due(rr.SPECS["US2Y10Y"], pre.replace(hour=16)) < DUE
    assert rr._due(rr.SPECS["US2Y10Y"], pre.replace(hour=17)) == DUE


def test_half_day_us_close():
    cal = rr.exchange_calendar("XNYS", DUE.year)
    d = next(d for d in cal.sessions if cal.session_close(d).tz_convert(tl.NY).hour < 16)
    close = cal.session_close(d)
    assert rr._due(rr.SPECS["NDX_SPX"], close.to_pydatetime()) == d.date()
    assert rr._due(rr.SPECS["NDX_SPX"], (close-timedelta(seconds=1)).to_pydatetime()) < d.date()


@pytest.mark.parametrize("bad", ["duplicates", "nonpositive", "nonfinite", "zoneddates"])
def test_wrong_ratio_inputs_rejected(bad):
    doc, frames = _private()
    x = frames["SPX"]
    if bad == "duplicates":
        frames["SPX"] = pd.concat([x, x.tail(1)])
    elif bad == "zoneddates":
        frames["SPX"] = x.tz_localize("UTC")
    else:
        x.loc[JOINT[-1], "close"] = np.inf if bad == "nonfinite" else 0
    with pytest.raises(ValueError):
        _synthetic("NDX_SPX", doc, frames)


def test_technical_par_slope_match_required_and_unique():
    doc, frames = _private()
    base = _synthetic("US2Y10Y", doc, frames)[0]
    frames["US2Y10Y"] = base.copy()
    assert _synthetic("US2Y10Y", doc, frames)[0].equals(base)
    frames["US2Y10Y"].iloc[-1, -1] += 1
    with pytest.raises(ValueError, match="Conflicting"):
        _synthetic("US2Y10Y", doc, frames)
    frames["US2Y10Y"] = base
    doc["rows"] = []
    assert _synthetic("US2Y10Y", doc, frames)[0].equals(base)


def test_basis_units_and_fallback_identity_rejected():
    doc, frames = _private()
    frames["UST10Y"] /= 100
    with pytest.raises(ValueError, match="unit"):
        _synthetic("US_JP_10Y", doc, frames)
    doc["rows"][-1]["source"] = "Alternate end-of-day benchmark"
    frames["UST10Y"] *= 100
    with pytest.raises(ValueError, match="Unofficial"):
        _synthetic("US_JP_10Y", doc, frames)


@pytest.mark.parametrize("flag", ["wrong_id", "split", "missing_div"])
def test_etf_corporate_actions_and_instrument_check(flag):
    with pytest.raises(ValueError):
        rr._yahoo_total(lambda url: _yahoo("UTEN", **{flag: True}), "UTEN", DUE)


@pytest.mark.parametrize("symbol", ["UTEN", "^SP500TR"])
def test_blank_latest_close_ends_a_session_earlier_and_an_inner_gap_rejects(symbol):
    def blank(at):
        raw = json.loads(_yahoo(symbol))
        raw["chart"]["result"][0]["indicators"]["quote"][0]["close"][at] = None
        return lambda url: json.dumps(raw).encode()

    assert rr._yahoo_total(blank(-1), symbol, DUE).index[-1] == JOINT[-2]
    with pytest.raises(rr.InvalidObservation, match="Incomplete"):
        rr._yahoo_total(blank(-2), symbol, DUE)


def test_reinvest_and_reject_cached_partial_bar():
    x = rr._yahoo_total(lambda url: _yahoo("UTEN", partial=True), "UTEN", DUE)
    assert x.index[-1] == JOINT[-2]
    np.testing.assert_allclose(x, 1.0)


@pytest.mark.parametrize("fault", ["maturity", "unit"])
def test_mof_fail_closed(fault):
    old, new = (b"2Y", b"3Y") if fault == "maturity" else (b"%", b"bp")
    with pytest.raises(ValueError):
        rr._mof2(lambda url: _read(url).replace(old, new))


def test_inaccessible_source_is_isolated_and_redacted():
    def refused(url):
        raise PermissionError("provider sent untrusted details")
    doc, frames = _private()
    m = rr.add_ratios(doc, frames, {}, NOW, read=refused)
    assert m["US_DE_10Y"]["status"] == m["US_JP_2Y"]["status"] == "source_blocked"
    assert set(doc["errors"]) == {"US_DE_10Y", "US_JP_2Y", "SPX_UTEN"}
    assert "untrusted" not in json.dumps([doc["errors"], m])
    assert m["NDX_SPX"]["status"] == "fresh"
    with pytest.raises(ValueError, match="zoned"):
        rr.add_ratios(doc, {}, {}, NOW.replace(tzinfo=None), read=refused)


def test_combined_summary_clocks_percentile_and_relative_units():
    from scripts.trendlabels import desk, ta_summary as ta

    base, frames = _private()
    base.update(generated_utc=NOW.isoformat(), run_date=NOW.date().isoformat())
    panel = ta.Panel(base, frames, {}, {}, {})
    desk.add_ratios(panel, read=_read)
    rows = {r["asset"]: r for r in panel.labels["rows"]}
    assert len(rows.keys() & rr.SPECS.keys()) == len(rr.SPECS)
    for asset, spec in rr.SPECS.items():
        r = ta.row_for(panel, asset, rows[asset])
        ta.guard(r)
        assert r["last_bar_date"] == panel.ratios[asset]["last_bar_date"]
        assert r["origin"] == ("technicals" if asset == "VIX" else "ratio")
        if spec.kind == "spread":
            assert r["rv20"]["basis"] == "bp"
            assert all(x["pct"] is None for side in ("up", "down") for x in r["flips"][side])
        if asset == "VIX":
            assert r["close_pct_5y"] == rows[asset]["close_pct_5y"]
            assert r["flips"] is None and all(x["atr"] is None for x in r["extension"].values())
            assert "VIXp" in ta._line(r, False)
