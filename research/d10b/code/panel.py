"""Re-use D10's source, calendar, state and path functions at pinned revisions."""
from datetime import date
from functools import lru_cache
import json
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from inputs import (ASIA6, CACHE, END, NY, OANDA, PROXY, REUSE, WORK, bootstrap, history)

bootstrap()
import sources  # noqa: E402  (pinned D10 modules in the cache)
sources.C12, sources.CACHE, sources.OUTPUT = WORK / "c12", CACHE, WORK / "prices"
sources.OUTPUT.mkdir(exist_ok=True)
import common
import fx
import markets
import t06
import tff

STATE = "level w m zw zm ma50 ma200 mean50 mean200 rv20 rv y5 y21 dxy5 report released net pctile change".split()
CONTRACT = {k: v for k, v in markets.CONTRACTS.items() if k in (
    "EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "NZDUSD", "USDCAD", "DXY")}
CONTRACT.update(EURGBP="299741", EURJPY="399741")
D10_EVENTS = history("t06_events")
D10_TARGETS = history("t06_targets").set_index("asset")
D10_COVER = history("t06_coverage").set_index(["asset", "year"])
for frame in (D10_EVENTS, D10_TARGETS):
    for key in ["pre", "report", "released"]:
        frame[key] = pd.to_datetime(frame[key])
D10_EVENTS = D10_EVENTS.set_index(["asset", "pre"])


def positions():
    """D10 markets.positions, limited to direct FX contracts. No synthetic crosses.

    The two isolated CNH publication runs (3 weeks in 2022 and 2 in 2024)
    have no turn coverage. Do not carry an inactive contract into December.
    """
    tff.MARKETS = CONTRACT
    tff.LAST = markets.LAST
    panel = {k: v for k, v in tff.annual(CACHE / "back.zip").items() if k[0] < tff.FIRST}
    for f in sorted(CACHE.glob("tff*.zip")):
        panel.update(tff.annual(f))
    clock = history("tff_calendar", "c12").set_index("position_date")
    for dt, day in [(date(2026, 12, 16), date(2026, 12, 18)), (markets.LAST, markets.PUBLISHED)]:
        tff.MARKETS = {a: c for a,c in CONTRACT.items() if (dt,c) in panel}
        stamp = tff.weekly(CACHE / f"financial_lf{dt:%m%d%y}.htm", dt, panel)
        assert stamp == day
        clock.loc[str(dt), ["usable_ny", "usable_dxy_ny"]] = str(day)
    out = []
    for asset, code in CONTRACT.items():
        col = "usable_dxy_ny" if asset == "DXY" else "usable_ny"
        tape = []
        for (d, c), (long, short, _) in sorted(panel.items()):
            if c == code:
                day = tff.BACKFILL if d < tff.FIRST else clock.at[str(d), col]
                tape.append((pd.Timestamp(d), pd.Timestamp(day), long - short))
        df = pd.DataFrame(tape, columns=["report", "released", "net"]).set_index("report")
        for day in sorted(df.released.unique()):
            public = df[df.released <= day]
            d = public.index[-1]
            if public.released.iat[-1] != day or d.date() < tff.FIRST:
                continue
            pool = public[public.index > d - pd.DateOffset(years=3)]
            if d.date() >= date(2026, 12, 16):
                pool = pool[pool.index != pd.Timestamp("2026-12-14")]
            values = pool.net.tolist()
            prev = len(values) > 1 and 4 <= (d - pool.index[-2]).days <= 10
            out.append(dict(asset=asset, contract=code, report=d, released=day,
                            net=values[-1], pctile=tff.percentile(values),
                            change=values[-1] - values[-2] if prev else None))
    frame = pd.DataFrame(out)
    assert (frame.report < frame.released).all() and frame.released.max() == END
    assert not frame.duplicated(["asset", "released"]).any()
    frame.to_csv(sources.OUTPUT / "positions.csv", index=False)


def save_control(px, name):
    path = sources.OUTPUT / f"{name}.csv"
    px.rename_axis("date").rename("value").to_csv(path, float_format="%.12g")
    old = history("market_coverage").set_index("asset").loc[name]
    assert np.isclose(px.iloc[-1], old["last"], rtol=1e-8)
    assert px.index.is_unique and px.index[-1] == END
    print(name, len(px), old.n, px.iloc[-1], flush=True)


def controls():
    # Treasury extension and DXY 16:00-17:00 marks are the same cuts as D10.
    positions()
    name, us = next(markets.cmt())
    assert name == "US2Y"
    save_control(us, name)
    raw, = json.loads((CACHE / "DXY.json").read_text())["chart"]["result"]
    assert raw["meta"]["symbol"] == "DX-Y.NYB"
    ix = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    x = pd.DataFrame(raw["indicators"]["quote"][0], index=ix)
    # Ignore any appended live quote, including one dated 23 Dec after the close.
    x = x[x.index <= END + pd.Timedelta(hours=17)].copy()
    x.index = x.index.normalize()
    assert x.index.is_unique
    _, hour = markets.quote("DXY_tail", NY)
    cut = hour[(hour.index.hour == 16) & (hour.index.minute == 0) & (hour.index.weekday < 5)].copy()
    cut.index = cut.index.normalize()
    assert cut.index.equals(pd.bdate_range("2026-12-16", END))
    _, minute = markets.quote("DXY_last", NY)
    minute = minute[(minute.index.normalize() == END) & (minute.index.hour == 16)].dropna()
    assert minute.index[-1].minute >= 58
    cut.at[END] = minute.iloc[-1]
    x.loc[cut.index, "close"] = cut.round(3)
    save_control(x.close.dropna(), "DXY")
    x = x.loc[(x.index.weekday < 5) & x.close.notna()].copy()
    x = x[~x.index.strftime("%m-%d").isin(["12-25", "01-01"])]
    x["reason"] = np.where((x.high > x.low) & (x.low > 0) & x.close.between(x.low, x.high),
                           "", "missing or invalid index range")
    return x


@lru_cache(None)
def fixes():
    fxref = pd.read_csv(CACHE / "t06_ECB.csv", usecols=["CURRENCY", "OBS_VALUE", "TIME_PERIOD"],
                        parse_dates=["TIME_PERIOD"]).pivot(index="TIME_PERIOD", columns="CURRENCY",
                                                           values="OBS_VALUE").sort_index()
    assert fxref.isna().nunique(axis=1).eq(1).all()
    return fxref


@lru_cache(None)
def h10(p):
    tags = {"EURUSD": "$US_N.B.EU", "GBPUSD": "$US_N.B.UK", "AUDUSD": "$US_N.B.AL",
            "NZDUSD": "$US_N.B.NZ", "USDCAD": "_N.B.CA", "USDCHF": "_N.B.SZ",
            "USDNOK": "_N.B.NO", "USDJPY": "_N.B.JA", "USDSEK": "_N.B.SD", "USDTWD": "_N.B.TA"}
    if p not in tags:
        # Same timestamp on both sides. Only used for pre-sample closes.
        def usd(cc):
            return h10(cc + "USD") if cc in ("AUD", "NZD", "GBP", "EUR") else 1 / h10("USD" + cc)
        return (usd(p[:3]) / usd(p[3:])).dropna()
    xml = ZipFile(CACHE / "h10.zip").read("H10_data.xml").decode()
    segment = xml.split(f'SERIES_NAME="RXI{tags[p]}"', 1)[1].split("</kf:Series>", 1)[0]
    obs = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', segment)
    px = pd.Series({pd.Timestamp(d): float(v) for v, d in obs}).sort_index().loc["1988":END]
    assert px.gt(0).all() and px.index.is_unique
    return px


def ny_tail(p):
    # D10 t06.yahoo handles six-letter symbols as well as three-letter USD bases.
    hours = t06.yahoo(p + ".json", p, NY).close
    tail = hours[(hours.index.hour == 16) & (hours.index.minute == 0)]
    tail.index = tail.index.normalize()
    tail = tail.reindex(pd.bdate_range("2026-12-01", END))
    minutes = t06.yahoo(p + "_last.json", p, NY).close
    last = minutes[(minutes.index.normalize() == END) & (minutes.index.hour == 16)].dropna()
    assert last.index[-1].minute >= 58
    tail.at[END] = last.iloc[-1]
    assert tail.notna().all()
    return tail, last.index[-1].strftime("%H:%M NY")


def oanda(p):
    frames = [pd.read_parquet(f) for f in sorted(CACHE.glob(f"OANDA_{p}_*.parquet"))]
    assert len(frames) == (2 if p == "USDCNH" else 3)
    bars = pd.concat(frames, ignore_index=True)
    dt = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert(NY)
    assert ((dt.dt.hour == 17) & (dt.dt.minute == 0)).all()
    bars.index = dt.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    assert bars.index.is_unique
    if p in REUSE:
        assert bars.index.intersection(t06.BROKER_CLOSED).empty
    x = bars.reindex(t06.calendar(True))
    ok = ((x.high > x.low) & (x.low > 0) & (x.volume > 0)
          & (x.high >= x[["open", "close"]].max(axis=1))
          & (x.low <= x[["open", "close"]].min(axis=1)) & x.close.notna() & x.open.notna())
    x["reason"] = np.where(ok, "", "missing or invalid range")
    if p in REUSE:
        stamp = D10_TARGETS.at[p, "clock"]
    else:
        tail, stamp = ny_tail(p)
        overlap = (x.close / tail - 1).abs().dropna()
        assert len(overlap) >= 7 and overlap.max() < .005, (p, overlap)
        x.loc[tail.index, "close"] = tail
    return x, x.close.dropna(), stamp


def bars_for(p, index):
    if p in OANDA:
        return oanda(p)
    if p == "DXY":
        return index, index.close, "16:59 NY"
    if p in ASIA6[:4]:
        return t06.proxies(p, fixes())[:3]
    assert p == "USDTWD"
    # Same t06 daily-range filter, with D10's H.10 noon anchor for TWD.
    tw = h10(p)
    tail, stamp = ny_tail(p)
    tw = pd.concat([tw[tw.index < tail.index[0]], tail])
    refs = pd.DataFrame({"TWD": tw, "USD": 1.})
    x, px, *_ = t06.proxies(p, refs)
    x["reason"] = x.reason.str.replace("ECB", "H.10")
    return x, px, stamp


def features(p, x, px, stamp):
    local = p in PROXY
    if p == "USDTWD":
        local = px.index < pd.Timestamp("2026-12-01")
    z = common.states(p, px=px, local=local)
    z["rv20"] = fx.state(px).rv_20_pct
    if p in {"EURGBP", "EURJPY"}:
        # Discontinuous contracts do not retain a stale reading through a delisting.
        stale = (z.index.to_series() - z.report).dt.days > 14
        z.loc[stale, ["report", "released"]] = pd.NaT
        z.loc[stale, ["net", "change", "pctile"]] = np.nan
    if p in OANDA:
        # Missing sessions cannot shorten an NY lookback.
        good = x.close.notna().astype(int)
        for n, cols in [(6, ["w"]), (22, ["m"]), (50, ["ma50", "mean50"]),
                        (200, ["ma200", "mean200"]), (258, ["zw"]), (274, ["zm"]),
                        (21, ["rv20"]), (273, ["rv"])]:
            valid = good.rolling(n).sum().eq(n)
            z.loc[~valid.reindex(z.index), cols] = np.nan
    if p in REUSE:
        saved = D10_EVENTS.loc[p]
        for k in ["level", "rv20", "rv", "m", "ma200", "net", "y21"]:
            assert np.allclose(z.loc[saved.index, k], saved[k], equal_nan=True, atol=1e-7), (p, k)
        z.loc[saved.index, STATE] = saved[STATE]
        target = D10_TARGETS.loc[p, STATE + ["pre"]].copy()
    else:
        target = z.loc[END, STATE + ["pre"]].copy()
    target["clock"] = stamp
    target["asset"] = p
    assert target.pre == END and target.rv20 > 0 and target.mean200 > 0
    # D10 uses the last public US control at the mark, never a future publication.
    if p in PROXY:
        bound = z.index - pd.Timedelta(days=1)
        target_bound = END if p == "USDTWD" else END - pd.Timedelta(days=1)
    else:
        bound, target_bound = z.index, END
    d = common.price("DXY")
    chg = d.pct_change(21, fill_method=None) * 100
    z["usd21"] = common._asof(chg, z.index, bound, maxlag=5)
    target["usd21"] = chg.asof(target_bound)
    target["usd21_asof"] = chg.loc[:target_bound].dropna().index[-1]
    assert pd.isna(target.released) or target.released <= target_bound
    return z, target


if __name__ == "__main__":
    from inputs import ALL
    idx = controls()
    for pair in ALL:
        x, px, stamp = bars_for(pair, idx)
        z, t = features(pair, x, px, stamp)
        print(pair, stamp, t.level, t.rv20, t.net, t.usd21, flush=True)
