"""D06 observed market series. Normalized panels stay in the external cache."""
from datetime import date
from hashlib import sha256
import json
import re
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, CODE, OUTPUT, WORK, C12, D05, END, NY, DAILY, SPOT, FOUR, verify

# Git-pinned public parsers, never a checkout of a data branch.
sys.path.insert(0, str(C12))
import early_fx
import fx
import tff
sys.path.insert(0, str(D05))
import prices as d05

d05.CACHE, d05.OUTPUT, d05.SRC = CACHE, OUTPUT, C12
early_fx.CACHE = tff.CACHE = CACHE
CONTRACTS = {"USDJPY": "097741", "EURUSD": "099741", "AUDUSD": "232741",
             "USDCAD": "090741", "GBPUSD": "096742", "USDMXN": "095741", "USDBRL": "102741",
             "US2Y": "042601", "US10Y": "043602", "DXY": "098662", "SPX": "13874A",
             "VIX": "1170E1", "Nikkei": "240743", "USDCNH": "082744"}
LAST = date(2026, 12, 16)


def positions():
    """C12 publication clock. A report not listing a market does not extend a stale quote."""
    c12 = tff.archives(True)
    tff.publication_dates(c12, True, False)
    tff.MARKETS.update(CONTRACTS)
    tff.LAST = LAST
    panel = {}
    for f in sorted(CACHE.glob("tff*.zip")):
        panel.update(tff.annual(f))
    panel.update({k: v for k, v in tff.annual(CACHE / "back.zip").items() if k[0] < tff.FIRST})
    assert all(panel[k] == v for k, v in c12.items())
    # The offshore RMB series appears only intermittently, including no December 2026 row.
    tff.MARKETS.pop("USDCNH")
    assert tff.weekly(CACHE / "financial_lf121626.htm", LAST, panel) == END.date()
    clock = pd.read_csv(C12 / "tff_calendar.csv", index_col=0)
    out = []
    for asset, code in CONTRACTS.items():
        tape = []
        for (d, contract), (long, short, _) in sorted(panel.items()):
            if contract != code:
                continue
            if d < tff.FIRST:
                released = tff.BACKFILL
            elif d == LAST:
                released = END.date()
            else:
                field = "usable_dxy_ny" if asset == "DXY" else "usable_ny"
                released = date.fromisoformat(clock.at[d.isoformat(), field])
            tape.append((pd.Timestamp(d), pd.Timestamp(released), long - short))
        # Use only previously released history for the rank and preceding weekly comparison.
        s = pd.DataFrame(tape, columns=["report", "released", "net"]).set_index("report")
        assert s.index.is_unique
        for release in sorted(s.released.unique()):
            public = s[s.released <= release]
            d = public.index[-1]
            if d.date() < tff.FIRST or public.released.iloc[-1] != release:
                continue
            pool = public[public.index > d - pd.DateOffset(years=3)]
            if d.date() == LAST:  # Wednesday replaces Monday within the same week for the rank.
                pool = pool[pool.index != pd.Timestamp("2026-12-14")]
            values = pool.net.tolist()
            prev = len(values) > 1 and 4 <= (d - pool.index[-2]).days <= 10
            out.append(dict(asset=asset, contract=code, report=d, released=release,
                            net=values[-1], pctile=tff.percentile(values),
                            change=values[-1] - values[-2] if prev else None))
    p = pd.DataFrame(out)
    assert (p.report < p.released).all() and p.released.max() == END
    p.to_csv(OUTPUT / "positions.csv", index=False)
    return p


def yahoo(name):
    obj, = json.loads((CACHE / f"{name}.json").read_text())["chart"]["result"]
    meta = obj["meta"]
    assert meta["symbol"] == (DAILY | SPOT)[name]
    tz = NY if name in SPOT else meta["exchangeTimezoneName"]
    t = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert(tz)
    x = pd.Series(obj["indicators"]["quote"][0]["close"], index=t).dropna()
    if name in SPOT:
        x = x[(x.index.hour == 16) & (x.index.minute == 0) & (x.index.weekday < 5)]
    x.index = x.index.tz_localize(None).normalize()
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x.loc[:END]


def h10(cc):
    xml = ZipFile(CACHE / "h10.zip").read("H10_data.xml").decode()
    tag = "RXI_N.B." + cc
    segment = xml.split(f'SERIES_NAME="{tag}"', 1)[1].split("</kf:Series>", 1)[0]
    raw = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', segment)
    x = pd.Series({pd.Timestamp(d): float(v) for v, d in raw}).sort_index().loc["1998":END]
    assert x.min() > 0 and x.index[-1] <= END
    return x


def idr():
    """Same ECB reference fixing for both legs of USDIDR."""
    def eur(file):
        d = pd.read_csv(CACHE / file, parse_dates=["TIME_PERIOD"])
        return d.set_index("TIME_PERIOD").OBS_VALUE.dropna().sort_index().loc[:END]
    a = eur("USDIDR")
    b = eur("ECB_USD.csv")
    x = (a / b).dropna()
    assert x.index[-1] == END
    return x


def inr():
    """Noon NY reference, then five observed hourly indications, no forward fills."""
    noon = h10("IN").loc[:"2026-12-11"]
    obj, = json.loads((CACHE / "USDINR.json").read_text())["chart"]["result"]
    assert obj["meta"]["symbol"] == SPOT["USDINR"]
    t = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert(NY)
    x = pd.Series(obj["indicators"]["quote"][0]["close"], index=t).dropna()
    x = x[(x.index.hour < 17) & (x.index.minute == 0) & (x.index.weekday < 5)]
    last = x.loc["2026-12-14":"2026-12-18"].groupby(lambda t: t.date()).tail(1)
    assert list(last.index.hour) == [14, 16, 14, 15, 16]
    last.index = last.index.tz_localize(None).normalize()
    assert last.index.equals(pd.bdate_range("2026-12-14", END))
    return pd.concat([noon, last])


def ohlc(name):
    """OANDA bar stamped at 17:00 NY OPEN, mapped to next civil day in NY."""
    files = sorted(CACHE.glob(f"OANDA_{name}_*.parquet"))
    assert len(files) == (2 if name == "USDCNH" else 3)
    bars = pd.concat([pd.read_parquet(f) for f in files]).sort_values("time")
    t = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    bars.index = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    bars = bars[bars.index.weekday < 5].loc[:END]
    assert bars.index.is_unique
    return bars


def early_prices(bank, clocks):
    # C12's daily overlap shows the pre-2005 winter snapshot is often closer
    # to 16:00 than 17:00 NY. Use the original, timed bars throughout those years.
    early_fx.TEST_YEARS = (2003, 2004)
    x = early_fx.minute_prices(bank, True)
    with ZipFile(CACHE / "h10.zip") as handle:
        xml = handle.read("H10_data.xml").decode()
    h = early_fx.noon(bank, xml, set(range(1999, 2005)))
    tests = early_fx.summary(bank, early_fx.FEEDS[bank], x, h, (11, 12, 13), 45)
    assert len(tests) == 12 and all(t["common_n"] >= 40 and t["closest_hour"] == "12"
                                    for t in tests), bank
    hour = x[x.index.hour == 16]
    last = hour.groupby(hour.index.normalize()).tail(1)
    for test in tests:
        sample = last[last.index.year == test["year"]]
        is_dst = np.array([bool(t.dst()) for t in sample.index.tz_localize(NY)])
        sample = sample[is_dst == (test["ny"] == "EDT")]
        test.update(pair=fx.BANKS[bank], marks=len(sample),
                    max_minutes_before_17=60 - sample.index.minute.min(),
                    ticks_in_final_minute=int((sample.index.minute == 59).sum()))
    clocks.extend(tests)
    last.index = last.index.normalize()
    return last


def fx_price(name, clocks):
    bank = {v: k for k, v in fx.BANKS.items()}.get(name)
    broker = ohlc(name).close.dropna()
    y = yahoo(name).loc["2026-12-02":]
    assert y.index.equals(pd.bdate_range("2026-12-02", END)), name
    overlap = (broker / y - 1).abs().dropna() * 10000
    assert len(overlap) >= 7 and overlap.max() < 50, name
    x = pd.concat([broker[broker.index < y.index[0]], y])
    note = ""
    if name in FOUR:
        ref = x.loc[:fx.END]
        d05.validate_c12(bank, 1 / ref if name.startswith("USD") else ref)
        prefix = early_prices(bank, clocks)
        x = pd.concat([prefix, x.loc["2005":]])
        note = "C12 minute archive through 2004 (last 16:xx NY bar), "
    if name == "USDSGD":
        x = pd.concat([h10("SI").loc[:"2004"], x.loc["2005":]])
        note = "H.10 noon through 2004, "
    if name in {"USDMXN", "GBPUSD", "USDSEK", "USDNOK", "USDDKK"}:
        note = "OANDA zero-range daily snapshots through 2004 (time uncertain), then "
    x = x[~x.index.strftime("%m-%d").isin(["12-25", "01-01"])]
    return x, note + "OANDA NY 17, Yahoo " + SPOT[name] + " 16–17 NY from 2 Dec 2026", len(overlap), overlap.max()


def jgb():
    parts = []
    for f in ("jgb.csv", "jgbcur.csv"):
        d = pd.read_csv(CACHE / f, skiprows=1, encoding="cp932", na_values="-", index_col="Date")
        d.index = pd.to_datetime(d.index, errors="coerce", format="%Y/%m/%d")
        parts.append(d[d.index.notna()][["2Y", "10Y"]].astype(float))
    return parts[1].combine_first(parts[0]).sort_index().loc["1998":END]


def build():
    verify()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rows = []

    def save(name, x, source, overlap=None, gap=None):
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.max() <= END
        assert x.index.equals(x.index.normalize()) and np.isfinite(x).all()
        if not name.startswith("JP"):
            assert (x > 0).all()
        f = OUTPUT / (name + ".csv")
        x.rename_axis("date").rename("value").to_csv(f, float_format="%.12g")
        rows.append(dict(asset=name, source=source, start=x.index[0].date(), end=x.index[-1].date(),
                         n=len(x), last=x.iloc[-1], stale_days=(END-x.index[-1]).days,
                         overlap_n=overlap, max_gap_bp=gap, sha256=sha256(f.read_bytes()).hexdigest()))
        print(name, len(x), x.index[0].date(), x.index[-1].date(), x.iloc[-1], flush=True)

    for name, x in d05.cmt():
        save(name, x, "US Treasury 2026 over Federal Reserve H.15 CMT, %")
    for col, x in jgb().items():
        save("JP" + col, x.dropna(), "Japan MoF constant maturity, %")
    for name in DAILY:
        x = yahoo(name)
        if name == "NIFTY":
            early = pd.read_csv(CACHE / "nifty.csv", index_col="Date", parse_dates=["Date"],
                                date_format="%d %b %Y").Close.sort_index().loc["1998":]
            delta = ((early / x - 1) * 1e4).abs().dropna()
            assert len(delta) >= 4184 and delta.max() < .001
            save(name, early.combine_first(x), "NIFTY 50 cash archive through 11 Oct 2024 then ^NSEI",
                 len(delta), delta.max())
        elif name == "KOSPI":
            k = pd.read_csv(CACHE / "kospi_long.csv", index_col="date", parse_dates=["date"]).kospi
            k = k.sort_index().loc["1999":END]
            delta = ((k / x - 1) * 1e4).abs().dropna()
            assert len(delta) > 6800 and (delta < .1).mean() > .998 and delta.loc["2022":].max() < .01
            save(name, k, "Naver KOSPI cash archive, ^KS11 overlap check", len(delta), delta.max())
        elif name == "Brent":
            save(name, d05.brent(x), "D05 nearby chain, BZ=F daily close + observed near-leg supplements")
        else:
            save(name, x, "Yahoo " + DAILY[name] + " unadjusted, venue date")
    quotes, clocks = {}, []
    for name in FOUR + ("USDSGD", "USDCNH", "USDMXN", "GBPUSD", "USDSEK", "USDNOK", "USDDKK"):
        result = fx_price(name, clocks)
        save(name, *result)
        quotes[name] = result[0]
    save("AUDJPY", (quotes["AUDUSD"] * quotes["USDJPY"]).dropna(), "Same-close AUDUSD × USDJPY")
    for name, cc in (("USDKRW", "KO"), ("USDTWD", "TA"), ("USDBRL", "BZ")):
        y = yahoo(name).loc["2026-12-01":]
        assert y.index.equals(pd.bdate_range("2026-12-01", END))
        x = pd.concat([h10(cc).loc[:"2026-11-30"], y])
        save(name, x, "H.10 noon NY then Yahoo " + SPOT[name] + " 16–17 NY from 1 Dec 2026")
    p = positions()
    print(p.groupby("asset").tail(1).to_string(index=False), flush=True)
    rupiah = idr()
    friday = yahoo("USDIDR")
    # Some intervening days have no hour ending at 17:00 NY. Only Friday's
    # snapshot replaces the reference fixing in the otherwise consistent history.
    ref = rupiah.at[END]
    rupiah.at[END] = friday.at[END]
    save("USDIDR", rupiah, "ECB 14:15 CET/CEST reference cross through 17 Dec, Friday 18 Dec "
         f"Yahoo IDR=X 16–17 NY (same day ECB {ref:.4f})")
    save("USDINR", inr(), "H.10 noon then Yahoo INR=X hourly marks ending 15/17/15/16/17 NY, 14–18 Dec 2026")
    coverage = pd.DataFrame(rows)
    coverage.to_csv(WORK / "market_coverage.csv", index=False, float_format="%.12g")
    # Hash the time-gated positions separately. Avoid committing full vendor panels.
    digest = sha256((OUTPUT / "positions.csv").read_bytes()).hexdigest()
    (WORK / "positions.sha256").write_text(digest + "  positions.csv\n")
    pd.DataFrame(clocks).to_csv(WORK / "market_clocks.csv", index=False, float_format="%.8g")
    for name in ("market_coverage.csv", "positions.sha256", "market_clocks.csv"):
        pin = CODE / name
        if pin.exists():
            assert pin.read_bytes() == (WORK / name).read_bytes(), f"Frozen market panel changed: {name}"


if __name__ == "__main__":
    build()
