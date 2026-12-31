"""Synthetic ratios and clock checks. No market observations are stored."""
import json
import math
import time
from urllib.error import HTTPError

import numpy as np
import pandas as pd
import pytest

from scripts import desk_health
from technicals import moves_h4 as m


def test_completed_grid_holidays_and_dst():
    fx = m.schedule("FX", 2026)
    before = pd.Timestamp("2026-03-06 22:00Z")
    assert fx[fx.get_loc(before)+1] == pd.Timestamp("2026-03-09 01:00Z")
    assert m.latest(pd.Timestamp("2026-03-09 04:59Z")) == pd.Timestamp("2026-03-09 01:00Z")
    assert m.latest(pd.Timestamp("2026-03-08 17:00Z")) == before
    cash = m.schedule("XNYS", 2026)
    assert not any(m.session(cash) == pd.Timestamp("2026-12-25"))
    assert not any(m.session(fx) == pd.Timestamp("2026-12-25"))
    hour = pd.Timestamp("2026-12-28 14:30Z")
    assert m.grid(pd.DatetimeIndex([hour, hour + 3*m.HOUR])).hour.tolist() == [18, 22]


def test_missing_bar_does_not_shorten_windows_or_bridge_cross():
    ix = m.schedule("FX", 2026)[-500:]
    s = pd.Series(np.exp(.001 * np.arange(len(ix))), index=ix)
    s.iloc[-3] = np.nan
    w = m.windows(s, "%")
    assert np.isfinite(w[0][-1])
    assert all(np.isnan(v[-1]) for v in w[1:])
    cross = m.basket({"a": m.Tape(s, ix[-1]), "b": m.Tape(s.ffill(), ix[-1])}, {"a": 1, "b": -1})
    assert np.isnan(cross.values.iloc[-3])
    assert cross.values.iloc[-1] == pytest.approx(1)


def test_quiet_slot_is_a_closure_but_a_lost_bar_is_a_gap():
    ix = m.schedule("FX", 2026)[-500:]
    full = pd.Series(np.exp(.001 * np.arange(len(ix))), index=ix)
    hour = ix.tz_convert(m.NY).hour
    quiet = np.flatnonzero(hour == 21)
    s = full.copy()
    s.iloc[quiet[::4]] = np.nan          # prints on three nights in four
    s.iloc[quiet[-1]] = np.nan
    lost = np.flatnonzero(hour == 5)[-20]
    s.iloc[lost] = np.nan                # one bar lost in a slot that always prints
    kept = m.usual_slots(s)
    assert ix[quiet[-1]] not in kept.index and np.isnan(kept[ix[lost]])
    assert all(np.isfinite(v[-1]) for v in m.windows(kept, "%"))
    cross = m.basket({"a": m.Tape(full, ix[-1]), "b": m.Tape(kept, ix[-1])}, {"a": 1, "b": 1})
    assert all(np.isfinite(v[-1]) for v in m.windows(cross.values, "%"))
    pd.testing.assert_series_equal(m.usual_slots(full), full)


def test_copper_spike_and_pullback_survive_with_independent_peer():
    ix = m.schedule("CMES", 2026)
    ix = ix[ix <= pd.Timestamp("2026-12-31 10:00Z")][-700:]
    s = pd.Series(np.exp(np.sin(np.arange(len(ix))) * .002), index=ix)
    s.iloc[-2:] *= [1.145, 1.098]
    end = ix[-2]
    a = m.Measures(s, "%")
    confirmed = a.reading(end, m.Measures(s * 1.01, "%"))
    contradicted = a.reading(end, m.Measures(1/s, "%"))
    assert confirmed["sigma"][0] > 5 and confirmed["move"][0] > 10
    assert not confirmed["check"][0] and contradicted["check"][0]
    assert confirmed["move"] == contradicted["move"]
    assert a.reading(ix[-1])["move"][0] < 0
    for i, h in enumerate(m.HORIZONS):
        start = ix[-2-h]
        left = start.tz_convert(m.NY) - pd.DateOffset(months=1 if h <= 2 else 3)
        base = s.pct_change(h).abs().loc[lambda x: (x.index > left) & (x.index <= start)].mean()*100
        assert confirmed["avg"][i] == pytest.approx(base, abs=1e-6)
        move = (s.at[end] / s.at[start] - 1) * 100
        assert confirmed["sigma"][i] == round(move / (math.sqrt(math.pi/2)*base), 2)


def test_delivery_selection_history_roll_and_edition_guard(tmp_path):
    ix = m.schedule("CMES", 2026)[-300:]
    s = pd.Series(np.exp(.001*np.arange(len(ix))), index=ix)
    v = s.copy()
    v.iloc[-4:] *= 2
    lines = [m.Tape(s, ix[-1], s*2, "A"), m.Tape(v, ix[-1], s, "B")]
    row = dict(id="HG", group="Commodities", name="Copper", unit="%")
    docs = m.build([row], ix[-1], {"HG": lines}, {})
    current = docs[None]["rows"][0]
    assert current["contract"] == "A" and current["move"][3] < 1
    assert len(docs) == 21
    for d, data in docs.items():
        if d:
            assert pd.Timestamp(data["rows"][0]["end"]) == max(t for t in ix if str(t.tz_convert(m.SG).date()) == d)
    m.publish(tmp_path, docs)
    assert not m.due(tmp_path, ix[-1])
    (tmp_path / "moves_h4.json").write_text(json.dumps({"rows":[],"bar_end":ix[-1].isoformat()}))
    assert m.due(tmp_path, ix[-1])
    with pytest.raises(ValueError):
        m.encode(dict(docs[None], hidden=[{"close":None}]))
    assert len(m.encode(docs[None])) < 400000
    assert m.front_sample("HG", s).isna().any()
    assert np.isnan(m.windows(m.front_sample("HG", s), "%")[0][m.front_sample("HG", s).isna()]).all()


def test_refusal_cancels_queue(monkeypatch):
    seen = []
    def denied(sym, **kwargs):
        seen.append(sym)
        raise HTTPError("",429,"",None,None)
    monkeypatch.setattr(m.h4, "hourly", denied)
    rows = [dict(id=s, contract="") for s in m.moves.USD_PAIRS]
    with pytest.raises(RuntimeError):
        m.fetch(rows, pd.Timestamp("2026-12-31 10:00Z"), time.monotonic()+30)
    assert len(seen) <= 6


def test_no_timestamps_is_an_error(monkeypatch):
    response = {"chart":{"result":[dict(meta=dict(dataGranularity="60m",symbol="Q"),
                                         indicators={"quote":[dict(open=[],high=[],low=[],close=[])]})]}}
    monkeypatch.setattr(m.h4,"get_json",lambda *a,**k: response)
    with pytest.raises(ValueError):
        m.h4.hourly("Q",volume=True)


def test_health_100_minutes_weekends_and_summer():
    now = pd.Timestamp("2026-12-31 11:39Z").to_pydatetime()
    doc = dict(bar_end="2026-12-31T06:00:00Z", built_at="2026-12-31T06:15:00Z", rows=[{}])
    assert desk_health.publication_tab("moves-h4", doc, now)["status"] == "ok"
    late = desk_health.publication_tab("moves-h4", doc, now + pd.Timedelta(minutes=1))
    assert late["status"] == "fail" and late["repair"] == "technicals_h4.yml"
    assert desk_health.moves_grid_due(pd.Timestamp("2026-12-19 12:00Z")) is None
    assert desk_health.moves_grid_due(pd.Timestamp("2026-06-15 10:40Z")) == pd.Timestamp("2026-06-15 09:00Z")


def test_actual_hour_bins_volume_cut_and_missing_slot():
    # Two synthetic deliveries trade through a news hour and retrace. A
    # sixth, older high-volume session cannot win the current five-day vote.
    now = pd.Timestamp("2026-12-31 10:00Z")
    starts = pd.date_range("2026-08-01", now.tz_localize(None), freq="h", tz="UTC")
    slots = m.grid(starts)
    starts = starts[slots.isin(m.schedule("CMES", 2026))]
    spike = pd.Timestamp("2026-12-31 02:00Z")
    move = np.exp(np.sin(np.arange(len(starts))) * .002)
    move[starts >= spike] *= 1.12
    move[starts >= spike + 4*m.HOUR] *= .96
    df = pd.DataFrame({k:move for k in ("open","high","low","close")},index=starts)
    df["volume"] = np.ones(len(df))
    df.loc[spike,"volume"] = 19991
    a = m.tape("HG","HGH27.CMX",now,(df,now,None))
    other = df.assign(volume=2)
    other.loc["2026-12-21","volume"] = 99999
    b = m.tape("HG","HGK27.CMX",now,(other,now,None))
    assert m.winners([b,a],None)[0] is a
    assert m.winners([b,a],"2026-12-22")[0] is b
    assert a.ends[-1] == now
    peak = m.Measures(a.values,"%").reading(spike + 4*m.HOUR,m.Measures(b.values,"%"))
    assert peak["move"][0] > 10 and peak["sigma"][0] > 5 and not peak["check"][0]
    truncated = df[m.grid(starts) != spike + 4*m.HOUR]
    broken = m.tape("HG","HGH27.CMX",now,(truncated,now,None))
    assert m.Measures(broken.values,"%").reading(now)["move"] == [None]*6


def test_currency_bar_without_its_last_hour_has_no_close():
    now = pd.Timestamp("2026-12-31 10:00Z")
    starts = pd.date_range("2026-08-03", "2026-12-31 09:00", freq="h", tz="UTC")
    local = starts.tz_convert(m.NY)
    starts = starts[(local.tz_localize(None) + 7*m.HOUR).weekday < 5]
    df = pd.DataFrame({k: np.exp(np.arange(len(starts))*1e-4) for k in ("open","high","low","close")}, index=starts)
    df["volume"] = 0
    whole = m.tape("EURUSD", "EURUSD=X", now, (df, now, None))
    assert whole.ends[-1] == now
    cut = m.tape("EURUSD", "EURUSD=X", now, (df.iloc[:-1], now, None))
    assert cut.ends[-1] == now - 4*m.HOUR            # shown as one bar behind
    middle = m.tape("EURUSD", "EURUSD=X", now, (df.drop(now - 5*m.HOUR), now, None))
    assert np.isnan(middle.values[now - 4*m.HOUR]) and middle.ends[-1] == now


def test_cash_over_holiday_and_short_close():
    # The half day on Christmas Eve and closed Christmas should contribute
    # no Friday gap on the way to Monday's first bar.
    ix = pd.DatetimeIndex(["2026-12-24 14:30","2026-12-24 15:30","2026-12-24 16:30",
                           "2026-12-24 17:30","2026-12-28 14:30","2026-12-28 15:30",
                           "2026-12-28 16:30"],tz="UTC")
    df = pd.DataFrame({k:np.exp(np.arange(len(ix))*.001) for k in ("open","high","low","close")},index=ix)
    now = pd.Timestamp("2026-12-28 18:00Z")
    line = m.tape("SPX","^GSPC",now,(df,now,None))
    assert len(line.ends) == 3
    assert np.isfinite(m.windows(line.values,"%")[0][-1])


def test_front_percentile_cannot_replace_a_missing_dated_base():
    ix = m.schedule("CMES",2026)[-340:]
    prime = pd.Series(np.exp(np.cos(np.arange(len(ix)))*.02), index=ix)
    dated = prime.copy()
    dated.iloc[:-30] = np.nan
    dated.iloc[-1] *= 1.15
    book = m.Measures(dated,"%")
    own = book.reading(ix[-1])
    result = book.reading(ix[-1], front=m.Measures(m.front_sample("HG",prime),"%"))
    assert result["move"] == own["move"] and result["move"][0] > 10
    assert result["sigma"] == own["sigma"] == [None]*6
    assert own["p"][0][-1] is None and result["p"][0][-1] == 100
    assert result["first"] < own["first"]


def test_local_overnight_and_extended_vol_hours():
    def slots(name):
        ix = m.schedule(name, 2026).tz_convert(m.NY)
        return ix[ix.strftime("%Y-%m-%d") == "2026-12-29"].hour.tolist()
    assert slots("USDCLP") == [9, 13, 17, 21]
    assert slots("VIX") == [5, 9, 13, 17]
    assert slots("FX") == [1, 5, 9, 13, 17, 21]
