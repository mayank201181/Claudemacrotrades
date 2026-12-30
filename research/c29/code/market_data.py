"""C29 rebuild of daily inputs. Raw and normalised prices live outside the checkout.

Run only after the pre-analysis commit. Base unit for prices is log basis points,
except contract P&L relative to the absolute prior mark and yield changes in bp.
"""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from urllib.parse import quote
import json
import re
import struct

import numpy as np
import pandas as pd
import zstandard as zstd

import providers as p
from providers import OUT, WORK, ASOF, NY, G10, get
from commodity_events import contracts
from hybrid import duka_guard
from analogs import markets as old, rates

CACHE = WORK / "daily"
CACHE.mkdir(exist_ok=True)
FLOOR = pd.Timestamp("2000-01-01")
END = pd.Timestamp(ASOF)
DAY = pd.Timedelta(days=1)
FX = p.FX + "DKK CZK COP RON NGN VND PLN HKD HUF CLP ILS ARS".split()
DUKA = p.OANDA + "BRL DKK CZK RON PLN HKD HUF".split()
FUT = p.FUT + ["RBOB", "HO"]
TICK = p.TICK | {
    "BKX": "^BKX",
    "KOSDAQ": "^KQ11",
    "SENSEX": "^BSESN",
    "IXIC": "^IXIC",
    "RBOB": "RB=F",
    "HO": "HO=F",
    "US5Y_INDEX": "^FVX",
    "US10Y_INDEX": "^TNX",
    "US30Y_INDEX": "^TYX",
    "US13W_INDEX": "^IRX",
}
ADDITIONS = "BKX KOSDAQ SENSEX IXIC US5Y_INDEX US10Y_INDEX US30Y_INDEX US13W_INDEX".split()
OHLC = ["open", "high", "low", "close"]
GIT = "https://raw.githubusercontent.com/"
TOP = (
    GIT + "kohta-MGU/2026_DataVisualization/7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv"
)
TOP2 = GIT + (
    "kentayoshida/Japanese-Fear-and-Greed-Index/a944ccdbc28f913e66b05001283d13fc49d74380/"
    "web/public/data/history_components.topix.csv"
)
CSI = GIT + "KAKIQUANT/kkwebui/56750f0a57b429aa5e86a6af76e74a30063ec0ff/kkweb/data/quotes/000300.SH.csv"
CSI2 = GIT + "Jessica-Zhangyj/dlquant/6b245fa09cb628f3bcb812f0662bfef520e65fb4/data/market/000300.SH.csv"
BUND = (
    GIT
    + "NatP-dev/Case_06/22715f29005f96fecacc2f30afe8ce28cac5ebd6/daily-term-structure-spot-interest-rate-R{:02}XX.csv"
)
G8 = GIT + "sanderdayan1982/g8-macro-pipeline/41d0ca46ce57415426b8f4d3e06052cdcb05ff2b/data/"
CANADA = GIT + (
    "stephanie82203/Recession-Risk-Index/6e0d9ea6a5608a8e429e6620946f446377e501ff/"
    "raw_data/bond_yields_benchmark.csv"
)
EU_YC = (
    "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM."
    + "+".join(["SR_3M", "SR_6M"] + ["SR_" + str(n) + "Y" for n in [*range(1, 21), 25, 30]])
    + "?startPeriod=2000-01-01&endPeriod=2026-12-24&format=csvdata"
)
BIS_FX = (
    "https://www.bis.org/publications/forward-currency-markets-asia-lessons-australian-experience.pdf"
)
BIS_RATES = "https://www.bis.org/publications/bis-bulletin/bisbull92-annex.pdf"
BOE_COST = "https://www.bankofengland.co.uk/financial-stability-paper/2021/the-role-of-non-bank-financial-intermediaries-in-the-dash-for-cash-in-sterling-markets"
CFTC_COST = "https://www.cftc.gov/sites/default/files/idc/groups/public/@economicanalysis/documents/file/oce_liquidityfuturesmarkets.pdf"
TW_COST = "https://www.twse.com.tw/en/products/system/trading.html"
AQR = "https://www.aqr.com/Insights/Research/Working-Paper/Trading-Costs"
DUKA_SRC = "https://freeserv.dukascopy.com/2.0/index.php"
CNH_DIAG = "https://query1.finance.yahoo.com/v8/finance/chart/USDCNH%3DX?range=max&interval=1d"
META, ALIGN, JOINS, ROLLS, SPREADS = [], [], [], [], []
CLOSED = pd.to_datetime(["2016-12-26", "2017-01-02", "2022-12-26"])


def fx_calendar(start="2000-01-01", end=ASOF):
    days = pd.bdate_range(start, end)
    return days[~days.strftime("%m-%d").isin(["12-25", "01-01"])].difference(CLOSED)


def frame_empty():
    return pd.DataFrame(index=pd.DatetimeIndex([]), columns=OHLC, dtype=float)


def trim(x):
    out = x.loc[~x.index.duplicated(keep="last")].sort_index().loc[FLOOR:END].copy()
    assert out.index.tz is None and out.index.equals(out.index.normalize())
    return out


def candle(x):
    return (
        x.low.le(x[["open", "close"]].min(axis=1))
        & x.high.ge(x[["open", "close"]].max(axis=1))
        & x[OHLC].notna().all(axis=1)
    )


def usd_value(x, c):
    """Store FX prices in USD per local unit. A positive return is local appreciation."""
    out = x.copy()
    if p.pair(c).startswith("USD"):
        out[OHLC] = 1.0 / x[["open", "low", "high", "close"]].to_numpy(float)
    return out


def minutes(stamps, a):
    # C18 feeds.minute_sessions with the opening field preserved.
    t = pd.DatetimeIndex(stamps)
    assert t.is_monotonic_increasing and t.is_unique
    x = pd.DataFrame(a, index=t, columns=OHLC)
    x["at"] = t
    g = x.groupby((t + pd.Timedelta(hours=7)).normalize())
    d = g.agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        last=("at", "max"),
        n=("at", "size"),
    )
    d = d[(d.index.weekday < 5) & (d["last"].dt.hour == 16) & (d["last"].dt.normalize() == d.index)]
    d.loc[d.n.lt(1000), OHLC[:3]] = np.nan
    return d[OHLC]


def earliest(symbol, folder):
    if symbol in ("EURUSD", "USDJPY"):
        chunks = []
        for yr in range(1999, 2006):
            s = pd.read_csv(folder / f"{symbol}_PS_M1_{yr}.csv.gz", usecols=["ts", *OHLC, "tick_volume"])
            assert s.tick_volume.gt(0).all()
            tf = pd.to_datetime(s.ts, unit="s") - pd.Timedelta(hours=7)
            chunks.append(minutes(tf, s[OHLC].values))
        return trim(pd.concat(chunks))
    data = (folder / f"qhs_{symbol}.qhs4").read_bytes()
    header = (folder / "qhs_xquotes_dictionary_candles.hpp").read_text()
    dictionary = bytes(int(c, 16) for c in re.findall(r"0x([0-9A-Fa-f]{2})", header))
    assert len(dictionary) == 102400
    reader = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    (offset,) = struct.unpack_from("<I", data)
    (n,) = struct.unpack_from("<I", data, offset)
    assert offset + 8 + n * 10 == len(data)
    times, bars = [], []
    for day, size, start in struct.iter_unpack("<HII", data[offset + 4 : -4]):
        if (
            not pd.Timestamp("1999-12-30").value // DAY.value
            <= day
            < pd.Timestamp("2005-02-01").value // DAY.value
        ):
            continue
        assert 4 <= start <= offset - size
        raw = np.frombuffer(reader.decompress(data[start : start + size]), dtype="<u4").reshape(1440, 4)
        slots = np.flatnonzero(raw[:, 3] > 0)
        if len(slots) > 1:  # no singleton daily proxies
            times.append(day * 1440 + slots)
            bars.append(raw[slots])
    if not times:
        return frame_empty()
    t = pd.to_datetime(np.concatenate(times), unit="m", utc=True).tz_convert(NY).tz_localize(None)
    return trim(minutes(t, np.concatenate(bars) / 100000))


def hour_session(hours):
    """Require an actual changing quote in the final 16–17 hour, including for thin currencies."""
    if hours.empty:
        return frame_empty()
    x = hours.loc[~hours.index.duplicated(keep="last")].sort_index().copy()
    x = x[(x.index == x.index.floor("h")) & x.low.gt(0) & x.low.lt(x.high) & candle(x)].copy()
    wall = x.index.tz_convert(NY).tz_localize(None)
    x["hour"] = wall.hour
    g = x.groupby((wall + pd.Timedelta(hours=7)).normalize())
    bar = g.agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        last=("hour", "last"),
        n=("hour", "size"),
    )
    # Clock independently agrees with C23. Reject isolated wicks for complete candles only.
    canonical = p.c23.session_bars(x, "FX")
    good = bar.index.intersection(canonical.index)
    assert bar.loc[good, "last"].eq(16).all()
    bar.loc[good, ["high", "low"]] = canonical.loc[good, ["high", "low"]]
    bar.loc[bar.n.lt(24) | bar.high.isna(), OHLC[:3]] = np.nan
    return trim(bar.loc[good, OHLC])


def duka(c):
    symbol = p.pair(c)
    rows = [row for page in p.fetch.dukascopy(symbol) for row in page]
    with duka_guard.capture():
        data = duka_guard.chart(symbol, rows)
    x = pd.DataFrame(data, columns=["stamp", *OHLC, "volume"])
    x.index = pd.to_datetime(x.pop("stamp"), unit="ms", utc=True)
    return x.sort_index()


def spread_check(c):
    pairs = []
    for side in ("BID", "ASK"):
        d = pd.DataFrame(p.spread_body(c, side), columns=["stamp", *OHLC, "volume"])
        d.index = pd.to_datetime(d.stamp, unit="ms", utc=True).dt.tz_convert(NY)
        pairs.append(
            d.loc[d.volume.gt(0) & d.index.hour.isin([13, 14, 15, 16]) & (d.index.year == 2018), "close"]
        )
    b, a = pd.concat(pairs, axis=1).dropna().to_numpy().T
    if len(a) and np.array_equal(a, b):
        raise ValueError(f"Identical bid and ask pages for {c}")
    spreads = (a / b - 1) * 10000
    s = spreads[(spreads > 0) & np.isfinite(spreads)]
    p95 = np.quantile(s, 0.95) if len(s) >= 50 else np.nan
    SPREADS.append(
        dict(
            market=c,
            n=len(s),
            period="2018",
            q95_full_spread_bp=p95,
            quote=p.spread_url(c),
            ask=p.spread_url(c, "ASK"),
        )
    )
    return p95


def alignment(c, yahoo, ref, source, label):
    """Shift Yahoo *labels*, then compare changes on the common unchanged reference grid."""
    out = []
    idx = fx_calendar()
    base = np.log(ref.reindex(idx)).diff() * 1e4
    for lag in range(-2, 3):
        y = np.log(yahoo.reindex(idx).shift(lag)).diff() * 1e4
        q = pd.concat([base.rename("ref"), y.rename("test")], axis=1).dropna()
        q = q.loc[q.test.ne(0) | q.ref.ne(0)]
        out.append(
            dict(
                market=c,
                comparison=label,
                benchmark=source,
                shift_sessions=lag,
                n=len(q),
                median_gap_bp=(q.test - q.ref).abs().median(),
                correlation=q.ref.corr(q.test) if len(q) >= 30 else np.nan,
            )
        )
    best = max(
        (r for r in out if pd.notna(r["correlation"])), key=lambda r: r["correlation"], default=None
    )
    for r in out:
        r["strongest_shift"] = best["shift_sessions"] if best else "insufficient"
        r["used_for_primary"] = "No" if "daily" in label else "clock diagnostic only"
    ALIGN.extend(out)


XRU = "https://data.bis.org/static/bulk/WS_XRU_csv_col.zip"


def bis_references():
    """National daily series. Different local clocks. Descriptive only."""
    import csv
    import zipfile
    from io import TextIOWrapper

    with zipfile.ZipFile(BytesIO(get(XRU, timeout=180))) as z, z.open("WS_XRU_csv_col.csv") as f:
        rows = csv.reader(TextIOWrapper(f, encoding="utf8"))
        header = next(rows)
        positions = [(i, c) for i, c in enumerate(header) if "2000-01-01" <= c <= ASOF and len(c) == 10]
        series = {}
        for row in rows:
            c = row[4]
            if row[0] == "D" and c in FX and row[8] == "0" and row[6] == "A":
                if c == "EUR" and row[2] not in ("XM", "U2"):
                    continue
                assert c not in series, c
                vals = pd.to_numeric([row[i] for i, t in positions], errors="coerce")
                series[c] = 1.0 / pd.Series(vals, index=pd.to_datetime([t for i, t in positions])).where(
                    lambda v: v > 0
                )
        panel = pd.DataFrame(series)
        panel.loc[panel.index.weekday < 5].dropna(how="all").to_parquet(CACHE / "bis.parquet")


def independent():
    bis_references()
    fed = {k: 1 / trim(x) for k, x in p.c23.h10().items()}
    e = pd.read_csv(BytesIO(get(p.ECB, timeout=150)), usecols=["TIME_PERIOD", "OBS_VALUE", "CURRENCY"])
    e = e.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE").rename(index=pd.Timestamp)
    e["EUR"] = 1.0
    ecb = {k: (e.USD / e[k]).dropna().sort_index() for k in e}
    # Preserve separate reference clocks, no stitching and no CNY used for CNH.
    for source, table in [("fed", fed), ("ecb", ecb)]:
        grid = table["USD"].index
        df = pd.DataFrame({c: table[c] for c in [*FX, "USD", "CNY"] if c in table}, index=grid)
        df.to_parquet(CACHE / (source + ".parquet"))
    return fed, ecb


def combine_fx(c, inputs):
    idx = fx_calendar()
    out = pd.DataFrame(index=idx, columns=OHLC, dtype=float)
    providers = pd.Series(index=idx, dtype=object)
    for name, x in inputs:
        q = trim(x).reindex(idx)
        good = (q.close > 0) & (q.low.isna() | ((q.low > 0) & candle(q)))
        if name == "OANDA":
            good &= q.high.gt(q.low)
        used = good & out.close.isna()
        out.loc[used, OHLC] = q.loc[used, OHLC].values
        providers.loc[used] = name
    out = usd_value(out, c)
    # A gap cannot be crossed by a change or by the 21-session denominator.
    out["move"] = np.log(out.close).diff() * 1e4
    out["source"] = providers
    return out


def london_hours(c, h):
    """One observed hour ending at 16:00 London, then the following hour. No overlap."""
    z = h[(h.high > h.low) & h.close.gt(0) & h.open.gt(0)].copy()
    local = z.index.tz_convert("Europe/London").tz_localize(None)
    z["h"] = local.hour
    z["d"] = local.normalize()
    z["move"] = np.log(z.close / z.open) * 1e4 * (1 if p.pair(c).startswith(c) else -1)
    x = z[z.h.isin([15, 16])].pivot_table(index="d", columns="h", values="move", aggfunc="last")
    return x.reindex(index=fx_calendar(), columns=[15, 16]).rename(columns={15: "into", 16: "after"})


def yahoo_daily(c):
    # Deliberately thrown away after timing diagnosis.
    try:
        quote_data = (
            json.loads(get(CNH_DIAG))["chart"]["result"][0]
            if c == "CNH"
            else p.fetch.yahoo(p.pair(c) + "=X")
        )
        idx = pd.to_datetime(quote_data["timestamp"], unit="s", utc=True)
        dates = idx.tz_convert(quote_data["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
        q = trim(pd.Series(quote_data["indicators"]["quote"][0]["close"], index=dates, dtype=float))
        return q if p.pair(c).startswith(c) else 1 / q
    except (ValueError, KeyError, IndexError, TypeError):
        return pd.Series(index=pd.DatetimeIndex([]), dtype=float)


def fx():
    get(BIS_FX)
    folder = p.early_inputs()
    fed, ecb = independent()
    brokers, sources = defaultdict(list), defaultdict(list)
    for c, x, url in p.broker_rows():
        times = pd.to_datetime(x.time, unit="s", utc=True).dt.tz_convert(NY).dt.tz_localize(None)
        x.index = (times + DAY).dt.normalize()
        x = x.loc[(times.dt.hour.eq(17) & times.dt.minute.eq(0)).values & (x.volume > 0), OHLC]
        brokers[c].append(x)
        sources[c].append(url)
    for c in FX:
        print("FX", c, flush=True)
        hours = p.c13frame(p.pair(c) + "=X", "1h")
        yahoo = hour_session(hours)
        raw = duka(c) if c in DUKA else None
        bid = hour_session(raw) if raw is not None else frame_empty()
        if c in G10:
            london_hours(c, raw).to_parquet(CACHE / ("fix_" + c + ".parquet"))
        old = earliest(p.pair(c), folder) if c in G10 else frame_empty()
        broker = trim(pd.concat(brokers[c])) if brokers[c] else frame_empty()
        x = combine_fx(c, [("OANDA", broker), ("Dukascopy", bid), ("MT5/QHS", old), ("Yahoo 1h", yahoo)])
        ref, refname = (broker, "OANDA NY") if len(broker) else (bid, "Dukascopy NY")
        if len(ref) > 250:
            comparator = usd_value(ref, c).close
        else:
            comparator, refname = (
                (fed[c], "Fed noon") if c in fed else (ecb.get(c, pd.Series(dtype=float)), "ECB")
            )
        if c in p.FX:
            alignment(c, yahoo_daily(c), comparator, refname, "Yahoo daily labels")
            alignment(c, usd_value(yahoo, c).close, comparator, refname, "Yahoo hourly to NY")
        if len(bid) > 250 and len(broker) > 250:
            alignment(
                c,
                usd_value(bid, c).close,
                usd_value(broker, c).close,
                "OANDA NY",
                "Dukascopy hourly to NY",
            )
        p95 = spread_check(c) if c in DUKA else np.nan
        if c in G10:
            sources[c].append("C18 minute archive in receipts")
        if c in DUKA:
            sources[c].append(DUKA_SRC)
        sources[c].append(yahoo_link(p.pair(c) + "=X", "1h"))
        save_market(
            c,
            "fx",
            x,
            "17:00 America/New_York",
            "USD per local unit",
            "|".join(sources[c]),
            "Priority OANDA, Dukascopy, early minutes, then active hour. "
            "Unchanged final hourly bar is insufficient.",
            p95,
        )
    pd.DataFrame(ALIGN).to_csv(OUT / "clock_checks.csv", index=False, float_format="%.6g")
    pd.DataFrame(SPREADS).to_csv(OUT / "cost_checks.csv", index=False, float_format="%.6g")


# These are frozen conservative hurdles in the outcome unit, not claims of
# available executable spreads. The named sources motivate magnitudes.
FX_FLOORS = {
    "TWD": 10,
    "THB": 10,
    "MYR": 10,
    "IDR": 10,
    "PHP": 10,
    "INR": 10,
    "CNH": 10,
    "DKK": 5,
    "HKD": 5,
    "RON": 10,
    "NGN": 20,
    "ARS": 25,
    "VND": 10,
}
FX_COST = {
    "THB": 15,
    "SGD": 5,
    "CNH": 10,
    "KRW": 6,
    "INR": 12,
    "MYR": 25,
    "TWD": 10,
    "IDR": 40,
    "PHP": 20,
    "BRL": 20,
    "MXN": 10,
    "ZAR": 12,
    "DKK": 5,
    "CZK": 8,
    "RON": 20,
    "PLN": 8,
    "HUF": 10,
    "HKD": 5,
    "NGN": 100,
    "ARS": 100,
    "VND": 40,
    "COP": 30,
    "CLP": 25,
    "ILS": 12,
}
INDEX_CLOCK = {
    "SPX": "16:00 America/New_York",
    "NDX": "16:00 America/New_York",
    "RTY": "16:00 America/New_York",
    "SX5E": "17:30 Europe/Paris",
    "DAX": "17:30 Europe/Berlin",
    "FTSE": "16:30 Europe/London",
    "N225": "15:30 Asia/Tokyo",
    "TOPIX": "15:30 Asia/Tokyo",
    "KOSPI": "15:30 Asia/Seoul",
    "TAIEX": "13:30 Asia/Taipei",
    "HSI": "16:10 Asia/Hong_Kong",
    "HSCEI": "16:10 Asia/Hong_Kong",
    "CSI300": "15:00 Asia/Shanghai",
    "NIFTY": "15:30 Asia/Kolkata",
    "SENSEX": "15:30 Asia/Kolkata",
    "STI": "17:06 Asia/Singapore",
    "ASX200": "16:12 Australia/Sydney",
    "JCI": "16:15 Asia/Jakarta",
    "BOVESPA": "18:00 America/Sao_Paulo",
    "VIX": "16:15 America/New_York",
    "VXN": "16:15 America/New_York",
    "CAC": "17:30 Europe/Paris",
    "SMI": "17:30 Europe/Zurich",
    "TSX": "16:00 America/Toronto",
    "OMX": "17:30 Europe/Stockholm",
    "IBEX": "17:30 Europe/Madrid",
    "AEX": "17:30 Europe/Amsterdam",
    "MXX": "15:00 America/Mexico_City",
    "NZ50": "17:00 Pacific/Auckland",
    "BFX": "17:30 Europe/Brussels",
    "KLSE": "17:00 Asia/Kuala_Lumpur",
    "AORD": "16:12 Australia/Sydney",
    "KOSDAQ": "15:30 Asia/Seoul",
    "STOXX600": "17:30 Europe/Paris",
    "WTI": "14:30 America/New_York",
    "NATGAS": "14:30 America/New_York",
    "HO": "14:30 America/New_York",
    "RBOB": "14:30 America/New_York",
    "TTF": "17:00 Europe/London",
    "GOLD_FUT": "13:30 America/New_York",
    "SILVER_FUT": "13:25 America/New_York",
    "COPPER": "13:00 America/New_York",
    "BRENT": "19:30 Europe/London",
}
ISSUER_CLOCK = {
    "TW": "TAIEX",
    "TWO": "TAIEX",
    "HK": "HSI",
    "KS": "KOSPI",
    "KQ": "KOSDAQ",
    "JK": "JCI",
    "T": "TOPIX",
    "TO": "TSX",
    "PA": "CAC",
    "L": "FTSE",
}


def cost_and_floor(k, asset):
    if asset == "fx":
        return FX_COST.get(k, 3), FX_FLOORS.get(k, 5), (DUKA_SRC if k in DUKA else BIS_FX)
    if asset == "bond":
        k = k.removesuffix("_OHLC")
        short = k.endswith("W") or k.endswith("1Y")
        cost = (
            5
            if short
            else 2
            if k.endswith("_TIPS")
            or k.startswith(("JP", "AU"))
            or k.startswith(("NZ", "CA"))
            or k.endswith(("2Y", "3Y"))
            else 1.5
            if k.endswith(("5Y", "7Y"))
            else 1
        )
        return cost, 0.5, BIS_RATES + "|" + BOE_COST
    if asset == "commodity":
        return (
            (25 if k == "TTF" else 6 if k in ["COPPER", "GOLD_FUT", "SILVER_FUT"] else 12),
            10,
            CFTC_COST,
        )
    if asset == "share":
        return (
            (
                80
                if k.endswith((".TW", ".TWO", ".JK"))
                else 60
                if k.endswith((".KQ", ".KS", ".HK"))
                else 35
            ),
            10,
            AQR + "|" + TW_COST,
        )
    return (20 if k in ("VIX", "VXN") else 10 if k in ("SPX", "NDX", "RTY", "DJI") else 15), 10, AQR


def yahoo_link(ticker, interval="1d"):
    args = (
        "interval=1h&range=729d"
        if interval == "1h"
        else f"interval=1d&period1=946684800&period2={int(pd.Timestamp(ASOF, tz='UTC').timestamp()) + 86400}"
    )
    return "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe="") + "?" + args


def save_market(k, asset, x, clock, description, source, note, p95=np.nan):
    assert re.fullmatch(r"[A-Za-z0-9_.-]+", k)
    x = trim(x)
    for field in OHLC + ["move", "volume"]:
        if field not in x:
            x[field] = np.nan
    assert x.index.is_monotonic_increasing and x.index.is_unique
    assert not np.isinf(x[OHLC + ["move"]].to_numpy(dtype=float)).any()
    if not x.empty:
        assert (candle(x) | x[OHLC[:3]].isna().all(axis=1)).all(), k
    cost, floor, source_cost = cost_and_floor(k, asset)
    late_cost = max(cost, round(float(2 * p95), 3)) if np.isfinite(p95) else cost
    x["normal"] = (x.move.abs().shift().rolling(21, min_periods=21).mean() * 1.2533).clip(lower=floor)
    x["z"] = x.move / x.normal
    x["cost"] = np.where(x.index.year < 2019, cost, late_cost)
    x.to_parquet(CACHE / (k + ".parquet"))
    v = x.close.dropna()
    tt = x[OHLC].dropna().index
    when, zone = clock.split()

    def utc_clock(month):
        return pd.Timestamp(f"2026-{month:02}-15 {when}", tz=zone).tz_convert("UTC").strftime("%H:%M")

    META.append(
        dict(
            market=k,
            asset_class=asset,
            description=description,
            first=str(v.index[0].date()) if len(v) else "",
            last=str(v.index[-1].date()) if len(v) else "",
            closes=len(v),
            full_ohlc=len(tt),
            ohlc_first=str(tt[0].date()) if len(tt) else "",
            ohlc_last=str(tt[-1].date()) if len(tt) else "",
            n_z=x.z.count(),
            big_days=(x.z.abs() >= 2).sum(),
            mark_clock=clock,
            utc_jan=utc_clock(1),
            utc_jul=utc_clock(7),
            unit="yield bp (rally positive)" if asset == "bond" else "price bp",
            denominator_floor=floor,
            round_trip_pre2019=cost,
            round_trip_2019_plus=late_cost,
            cost_source=source_cost,
            source=source,
            notes=note,
            fields_sha256=sha256(
                pd.util.hash_pandas_object(x[OHLC + ["move", "volume"]]).values.tobytes()
            ).hexdigest(),
        )
    )
    return x


def curve_clock(k):
    for prefix, zone in [("CH", "Zurich"), ("ES", "Madrid"), ("EZ", "Berlin")]:
        if k.startswith(prefix):
            return "18:00 Europe/" + zone  # conservative local label
    if k.startswith("NZ"):
        return "17:00 Pacific/Auckland"
    if k.startswith("CA"):
        return "17:00 America/Toronto"  # conservative local label, no cross-market sequencing
    tz, number = rates.CLOSE[k[:2]]
    return f"{number // 60:02}:{number % 60:02} {tz}"


# Independent OHLC panels. Keep vendor yields distinct from official observations.
# France and Spain also have maturities for which no daily national curve was recovered.
VENDOR = {
    "US2Y_OHLC": "https://raw.githubusercontent.com/dinggaoliu/AMSCANet/e5a2fef00d1a3f72a2867019c6bfcd5ea8d7cbe9/Data/United%20States%202-Year%20Bond%20Yield%20Historical%20Data.csv",
    "US5Y_OHLC": "https://raw.githubusercontent.com/calboo/ComNet/7e1bb1bb4ee0eae442836ac63be2b38e021b1297/Data/Raw/Bond%20Yields/United%20States%205-Year%20Bond%20Yield%20Historical%20Data.csv",
    "US10Y_OHLC": "https://raw.githubusercontent.com/dinggaoliu/AMSCANet/e5a2fef00d1a3f72a2867019c6bfcd5ea8d7cbe9/Data/United%20States%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "US30Y_OHLC": "https://raw.githubusercontent.com/calboo/ComNet/7e1bb1bb4ee0eae442836ac63be2b38e021b1297/Data/Raw/Bond%20Yields/United%20States%2030-Year%20Bond%20Yield%20Historical%20Data.csv",
    "DE10Y_OHLC": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/Germany%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "UK10Y_OHLC": "https://raw.githubusercontent.com/maltamiranomontero/DSM-bocd/9d05117bc8c6e971c836ee1df0c49e2d2950862b/data/bond/United%20Kingdom%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "JP10Y_OHLC": "https://raw.githubusercontent.com/detsubh/tail-risk-intercon/837c4324202d56de2c185bc655ef9ac1747eeac7/Japan%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "AU10Y_OHLC": "https://raw.githubusercontent.com/conquerv0/PortfolioAgent/bd5433a6e403572a9f457c5306a1f809c5c7bfac/data/Government%20Bond%20Yield%20Data/Australia%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "FR1Y": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/France%201-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%201-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "FR10Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%2010-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%2010-Year%20Bond%20Yield%20Historical%20Data%20%282%29.csv",
    "FR15Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%2015-Year%20Bond%20Yield%20Historical%20Data%20%282%29.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%2015-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "FR4Y": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/France%204-Year%20Bond%20Yield%20Historical%20Data.csv",
    "FR5Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%205-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%205-Year%20Bond%20Yield%20Historical%20Data%20%282%29.csv",
    "ES1Y": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/Spain%201-Year%20Bond%20Yield%20Historical%20Data.csv",
    "ES15Y": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/Spain%2015-Year%20Bond%20Yield%20Historical%20Data.csv",
    "ES4Y": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/Spain%204-Year%20Bond%20Yield%20Historical%20Data.csv",
    "ES5Y": "https://raw.githubusercontent.com/TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov%20Bonds/Spain%205-Year%20Bond%20Yield%20Historical%20Data.csv",
    "FR2Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%202-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%202-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "FR3Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%203-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%203-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "FR30Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%2030-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/France%2030-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "IT1Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%201-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%201-Year%20Bond%20Yield%20Historical%20Data%20%282%29.csv|https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%201-Year%20Bond%20Yield%20Historical%20Data.csv",
    "IT2Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%202-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%202-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv|https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%202-Year%20Bond%20Yield%20Historical%20Data.csv",
    "IT3Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%203-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%203-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "IT5Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%205-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%205-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv|https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%205-Year%20Bond%20Yield%20Historical%20Data.csv",
    "IT10Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%2010-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%2010-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv|https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "IT15Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%2015-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%2015-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "IT30Y": "https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%2030-Year%20Bond%20Yield%20Historical%20Data.csv|https://raw.githubusercontent.com/JohanSebastianBach94/FRM-project/2dfdcc8eb46554f091abf54e2fb92cea99a4da1c/progetto%20frm/Investing/Italy%2030-Year%20Bond%20Yield%20Historical%20Data%20%281%29.csv",
    "IT20Y": "https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%2020-Year%20Bond%20Yield%20Historical%20Data.csv",
    "IT13W": "https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%203-Month%20Bond%20Yield%20Historical%20Data.csv",
    "IT26W": "https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%206-Month%20Bond%20Yield%20Historical%20Data.csv",
    "IT7Y": "https://raw.githubusercontent.com/matrimanuel/QRM_example/2fcb2bfa7dbe1d05b20a3ae92ba7939b4ac7dc71/Bond_Analysis/ItalyBondData/Italy%207-Year%20Bond%20Yield%20Historical%20Data.csv",
}


def vendor_yields():
    checks = []
    for name, url in VENDOR.items():
        nominal = name.removesuffix("_OHLC")
        parts = []
        for source in url.split("|"):
            df = pd.read_csv(BytesIO(get(source)))
            fmt = (
                "%b %d, %Y"
                if name == "UK10Y_OHLC"
                else "%Y-%m-%d"
                if "-" in df.Date.iloc[0]
                else "%m/%d/%Y"
            )
            df.index = pd.to_datetime(df.Date, format=fmt)
            assert df.index.is_unique and len(df) > 150
            item = df[["Open", "High", "Low", "Price"]].apply(pd.to_numeric, errors="coerce") * 100
            item.columns = OHLC
            item = trim(item.loc[(item.index.weekday < 5) & item.close.notna()])
            if parts:
                # Extend a series only outside the last part's coverage.
                previous = parts[-1]
                d = (item.close - previous.close).abs().dropna()
                if len(d) > 50 and d.median() > 10:
                    raise ValueError("Inconsistent yield units or maturity " + name)
                item = item[item.index > previous.index.max()]
            parts.append(item)
        x = pd.concat(parts, verify_integrity=True)
        x.loc[~candle(x) | x.high.le(x.low), OHLC[:3]] = np.nan
        x["move"] = -x.close.diff()
        x.loc[x.index.to_series().diff() > pd.Timedelta(days=7), "move"] = np.nan
        country = name[:2]
        zone = {"FR": "Europe/Paris", "ES": "Europe/Madrid", "IT": "Europe/Rome"}.get(country)
        if not zone:
            zone = rates.CLOSE[country][0]
        save_market(
            name,
            "bond",
            x,
            "23:59 " + zone,
            "Archived benchmark yield, vendor daily bars",
            url,
            "Local date. 23:59 is a conservative label. Exact cut unknown. Weekends removed. "
            "Exclude incomplete, flat or inverted ranges from OHLC coverage.",
        )
        if name != nominal:
            other = load(nominal)
            gap = (x.close - other.close).abs().dropna()
            checks.append(
                dict(
                    market=nominal,
                    source_market=name,
                    n_overlap=len(gap),
                    median_level_gap_bp=gap.median(),
                    p95_level_gap_bp=gap.quantile(0.95),
                    daily_change_corr=x.move.corr(other.move),
                    used_in_events="No",
                )
            )
    pd.DataFrame(checks).to_csv(OUT / "yield_checks.csv", index=False, float_format="%.7g")


def rates_data():
    def dl(url):
        return BytesIO(get(url, timeout=150))

    def store(k, s, src, what):
        x = trim((pd.to_numeric(s, errors="coerce").dropna() * 100).to_frame("close"))
        move = -x.close.diff()
        x["move"] = move.mask(x.index.to_series().diff() > pd.Timedelta(days=12))
        return save_market(
            k,
            "bond",
            x,
            curve_clock(k),
            what,
            src,
            "Daily yield observation only. Price direction is minus the change in yield. "
            "No simulated OHLC. Publication lags prevent use as a trading signal.",
        )

    for u in (BIS_RATES, BOE_COST):
        get(u)
    for key, loader, src in [
        ("US", rates._us, rates.TREASURY + "par-yield-curve-rates-2026.csv|" + rates.FED),
        ("JP", rates._jp, rates.MOF + "historical/jgbcme_all.csv|" + rates.MOF + "jgbcme.csv"),
        ("AU", rates._au, rates.AU_ARCHIVE + "|" + rates.RBA + "f2-data.csv"),
        ("UK", rates._uk, "|".join(rates.BOE_FILES)),
    ]:
        curves = loader(dl, END.date())
        for n, s in curves.items():
            if key == "UK" and n == 10:
                continue
            k = key + ("10" if n == "par" else str(n)) + "Y"
            text = "BoE published spot node" if key == "UK" and n != "par" else rates.SOURCES[key]
            store(k, s, src, text)
    for tenor, src in [
        ("2Y", "BD.CDN.2YR.DQ.YLD"),
        ("5Y", "BD.CDN.5YR.DQ.YLD"),
        ("10Y", "BD.CDN.10YR.DQ.YLD"),
        ("4W", "TB.CDN.30D.MID"),
        ("13W", "TB.CDN.90D.MID"),
        ("26W", "TB.CDN.180D.MID"),
        ("52W", "TB.CDN.1Y.MID"),
    ]:
        url = p.MESA + "history/cad/" + src + ".csv"
        data = pd.read_csv(dl(url), index_col="date", parse_dates=True)
        store(
            "CA" + tenor,
            data[src],
            url,
            "Canada government benchmark " + src + ". Local date, conservative cut.",
        )
    from rbnz import NODE
    import warnings

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Workbook contains no default style")
        nz = pd.read_excel(dl(NODE), sheet_name="Data", header=None)
    for col, n in enumerate([1, 2, 5, 10], 8):
        assert nz.iloc[1, col] == str(n) + " year" and "government" in nz.iloc[0, col]
        series = pd.Series(nz.iloc[5:, col].values, index=pd.to_datetime(nz.iloc[5:, 0]))
        store(
            f"NZ{n}Y",
            series,
            NODE,
            "RBNZ B2 secondary government bond closing yield. Conservative local label.",
        )
    uk = {}
    for url in rates.BOE_FILES:
        for tenor, points in rates._boe_archive(get(url), "GOV").items():
            uk.setdefault(tenor, {}).update(points)
    for tenor, points in uk.items():
        if tenor in rates.TENORS or (tenor != 0.5 and not float(tenor).is_integer()):
            continue
        s = pd.Series(points, dtype=float).rename(index=pd.Timestamp).sort_index()
        if len(s) >= 25:
            store(
                "UK" + ("26W" if tenor == 0.5 else f"{int(tenor)}Y"),
                s,
                "|".join(rates.BOE_FILES),
                "BoE nominal spot node",
            )
    for n in range(1, 31):
        raw = dl(BUND.format(n))
        assert f"R{n:02}XX" in raw.getvalue()[:220].decode()
        data = pd.read_csv(
            raw, skiprows=10, names=["date", "rate", "flag"], index_col="date", parse_dates=True
        )
        store(
            "DE" + str(n) + "Y" + ("_SPOT" if n == 10 else ""),
            data.rate,
            BUND.format(n),
            rates.SOURCES["DE"],
        )
    short_link = BUND.format(1).replace("R01XX", "R005X")
    data = pd.read_csv(
        dl(short_link), skiprows=10, names=["date", "rate", "flag"], index_col="date", parse_dates=True
    )
    store("DE26W", data.rate, short_link, rates.SOURCES["DE"])
    for market, name, tag, desc in [
        (
            "DE10Y",
            "DE_10Y_PAR_DAILY",
            "BBSIS.R10XX.ZAR",
            "Bundesbank ten-year par, public BBSIS archive",
        ),
        ("ES10Y", "ES_10Y_DAILY", "BdE.D_G0B1F0ZP", "Banco de España daily ten-year government yield"),
    ]:
        src = G8 + name + ".csv"
        series = pd.read_csv(dl(src), index_col="Date", parse_dates=True)
        assert series.Source.eq(tag).all()
        store(market, series.Value, src, desc)
    for n in [*range(1, 11), 20, 30]:
        src = G8 + f"CHF_SPOT_{n}Y"
        hist = pd.read_csv(dl(src + ".csv"), index_col="Date", parse_dates=True).Value
        new = pd.read_csv(dl(src + "_DAILY.csv"), index_col="Date", parse_dates=True).Value
        # The SNB1A release ends the archived curve. Prefer overlapping official history.
        joint = pd.concat([hist, new[new.index > hist.index.max()]])
        store(
            f"CH{n}Y",
            joint,
            src + ".csv|" + src + "_DAILY.csv",
            "Swiss Confederation SNB spot, public archive",
        )
    ca = pd.read_csv(dl(CANADA), skiprows=23, index_col="date")
    ca.index = pd.to_datetime(ca.index, format="%m/%d/%Y")
    for n in (3, 7):
        store(
            f"CA{n}Y", ca[f"BD.CDN.{n}YR.DQ.YLD"], CANADA, "Bank of Canada benchmark, archived release"
        )
    # Independent sensitivity for euro-area and supranational issues. Never call
    # this a national yield or substitute it for a missing government curve.
    curve = pd.read_csv(dl(EU_YC), usecols=["DATA_TYPE_FM", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"])
    curve = curve[curve.OBS_STATUS == "A"].pivot(
        index="TIME_PERIOD", columns="DATA_TYPE_FM", values="OBS_VALUE"
    )
    curve.index = pd.to_datetime(curve.index)
    for col in curve:
        maturity = col[3:]
        name = {"3M": "13W", "6M": "26W"}.get(maturity, maturity)
        store("EZ" + name, curve[col], EU_YC, "ECB euro AAA spot. Regional comparator only.")

    # Broader auction coverage. 13/26/52-week bills use their standard 3/6/12-month CMT buckets.
    def treasury_files(real=False):
        frames, links = [], []
        for suffix in ["2003-2023" if real else "1990-2023", 2024, 2025, 2026]:
            url = rates.TREASURY + ("par-real-" if real else "par-") + f"yield-curve-rates-{suffix}.csv"
            df = pd.read_csv(dl(url), na_values=["N/A", "NA"])
            df.columns = df.columns.str.lower()
            df.index = pd.to_datetime(df.pop("date"), format="%m/%d/%Y")
            frames.append(df)
            links.append(url)
        return pd.concat(frames, verify_integrity=True).sort_index(), "|".join(links)

    us, src = treasury_files()
    for label, key in {
        "1 mo": "4W",
        "1.5 month": "6W",
        "2 mo": "8W",
        "3 mo": "13W",
        "4 mo": "17W",
        "6 mo": "26W",
        "1 yr": "52W",
        "3 yr": "3Y",
        "7 yr": "7Y",
        "20 yr": "20Y",
    }.items():
        if label in us:
            store(
                "US" + key,
                us[label],
                src,
                "Treasury par " + label + " (nearest standard bill or coupon)",
            )
    tips, src = treasury_files(True)
    for n in [5, 7, 10, 20, 30]:
        if f"{n} yr" in tips:
            store(f"US{n}Y_TIPS", tips[f"{n} yr"], src, "Treasury real par yield")
    jp = []
    for name in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        d = pd.read_csv(dl(rates.MOF + name), encoding="cp932", skiprows=1, na_values=["-"])
        # MOF appends a download instruction in Date, with every tenor blank.
        d = d.dropna(how="all", subset=[col for col in d if col.endswith("Y")])
        d.index = pd.to_datetime(d.pop("Date"), format="%Y/%m/%d")
        jp.append(d)
    for n in (1, 3, 4, 6, 7, 8, 9, 15, 20, 25, 40):
        col = str(n) + "Y"
        series = pd.concat([q[col].dropna() for q in jp if col in q])
        store(
            "JP" + col,
            series,
            rates.MOF + "historical/jgbcme_all.csv|" + rates.MOF + "jgbcme.csv",
            "MOF JGB constant maturity",
        )

    vendor_yields()


def special_index(k):
    if k == "TOPIX":
        a = pd.read_csv(BytesIO(get(TOP)), parse_dates=["Date"], index_col="Date")
        a.columns = a.columns.str.lower()
        b = pd.read_csv(
            BytesIO(get(TOP2)), usecols=["date", "index"], parse_dates=["date"], index_col="date"
        )
        b = b.rename(columns={"index": "close"})
        src = TOP + "|" + TOP2
    else:
        a = pd.read_csv(BytesIO(get(CSI)), dtype={"date": str})
        b = pd.read_csv(BytesIO(get(CSI2)), dtype={"trade_date": str}).rename(columns={"vol": "volume"})
        a.index = pd.to_datetime(a.date, format="%Y%m%d")
        b.index = pd.to_datetime(b.trade_date, format="%Y%m%d")
        src = CSI + "|" + CSI2
    a, b = trim(a), trim(b)
    diff = (a.close / b.close - 1).abs().dropna() * 1e4
    if len(diff) < 200 or diff.median() > 5:
        raise ValueError("Mismatched index tapes " + k)
    JOINS.append(
        dict(
            market=k,
            n_overlap=len(diff),
            median_abs_gap_bp=diff.median(),
            p95_abs_gap_bp=diff.quantile(0.95),
            source=src,
        )
    )
    result = pd.concat([a, b[b.index > a.index.max()]]).reindex(columns=OHLC + ["volume"])
    if k == "CSI300":
        result = result.loc["2005-04-08":]
    return result, src


def daily_equities():
    for url in (TW_COST, AQR):
        get(url)
    for k in p.EQ + ["VIX"] + p.EXTRA + ADDITIONS:
        if k in ("TOPIX", "CSI300"):
            x, src = special_index(k)
        else:
            x, src = trim(p.c13frame(TICK[k], "1d")), yahoo_link(TICK[k])
        x = x[x.close > 0].copy()
        x.loc[~candle(x), OHLC[:3]] = np.nan
        rate_index = k.endswith("_INDEX")
        if rate_index:
            x[OHLC] *= 100
            x["move"] = -x.close.diff()
        else:
            x["move"] = np.log(x.close).diff() * 1e4
        x.loc[x.index.to_series().diff() > pd.Timedelta(days=12), "move"] = np.nan
        name = (
            "Listed yield index, separate from official series"
            if rate_index
            else ("Cash volatility index, diagnostic only" if k in ("VIX", "VXN") else "Cash index")
        )
        clock = INDEX_CLOCK.get(k, "16:00 America/New_York")
        save_market(
            k,
            "bond" if rate_index else "equity",
            x,
            clock,
            name,
            src,
            "Local exchange date. Scheduled clock, early closes differ. No same-day cross signal.",
        )
    pd.DataFrame(JOINS).to_csv(OUT / "overlap_checks.csv", index=False, float_format="%.7g")


def symbol_name(symbol):
    return symbol.removeprefix("stock_")


def constituents(symbols):
    # Local broad-market calendars retain absent, suspended and zero-turnover stock days as missing.
    grids = {}
    for k in sorted(set(ISSUER_CLOCK.values()) | {"SPX"}):
        grids[k] = load(k).index
    for symbol in sorted(symbols):
        ticker = symbol_name(symbol)
        if not re.fullmatch(r"[a-zA-Z0-9]+(?:[.-][a-zA-Z]{1,3})?", ticker):
            raise ValueError("Unrecognised ticker " + symbol)
        ref = ISSUER_CLOCK.get(symbol.split(".")[-1], "SPX")
        data = trim(p.c13frame(ticker, "1d"))
        if any("HTTP 403" in e or "HTTP 429" in e for e in p.CTX.missing):
            raise ValueError("Quote service is rate-limited")
        data = data[(data.close > 0) & (data.volume > 0)]
        g = grids[ref]
        if len(data) and len(g):
            data = data.reindex(g[(g >= data.index[0]) & (g <= data.index[-1])])
        else:
            data = frame_empty()
        data["move"] = np.log(data.close).diff() * 1e4
        data.loc[data.index.to_series().diff() > pd.Timedelta(days=12), "move"] = np.nan
        save_market(
            symbol,
            "share",
            data,
            INDEX_CLOCK[ref],
            "Issuer, benchmark " + ref,
            yahoo_link(ticker),
            "OHLC on active local sessions. Price return, no dividend reinvestment. "
            "Identifier changes, delistings and historical splits can affect coverage.",
        )


def load(symbol):
    return pd.read_parquet(CACHE / (symbol + ".parquet"))


def front_three(k):
    urls = []

    class Store:
        def get(self, key, url):
            urls.append(url)
            return get(url, timeout=120), url

    resource = "https://www.eia.gov/dnav/pet/xls/PET_PRI_FUT_S1_D.xls"
    if k == "NATGAS":
        data = old._curve(Store(), k)
        u = "https://www.eia.gov/dnav/ng/hist_xls/RNGC3d.xls"
        t = pd.read_excel(BytesIO(get(u)), sheet_name="Data 1", header=2, index_col=0)
        assert "Contract 3" in t.columns[0]
        data = data.join(t.iloc[:, 0].rename("f3"))
        urls.append(u)
    else:
        urls.append(resource)
        num = {"WTI": 1, "RBOB": 3, "HO": 4}[k]
        data = pd.read_excel(BytesIO(get(resource)), sheet_name=f"Data {num}", header=2, index_col=0)
        key = {"WTI": "Crude Oil", "RBOB": "RBOB", "HO": "Heating Oil"}[k]
        assert all(key in data.columns[n] and f"Contract {n + 1}" in data.columns[n] for n in range(3))
        data = data.iloc[:, :3].set_axis(["f1", "f2", "f3"], axis=1)
    return trim(data.dropna(subset="f1")), urls


def settlement_tolerance(k):
    # EIA PET_PRI_FUT_S1_D rounds both gasoline and heating oil to three
    # decimal places, irrespective of the finer tick in the vendor OHLC.
    decimals = {"WTI": 2, "NATGAS": 3, "RBOB": 3, "HO": 3}
    return 0.51 * 10 ** (-decimals[k])


def spread_change(spread, previous):
    # All EIA legs have at most three decimals here. Equivalent cent or
    # mill spreads must give exact ties even at different outright levels.
    return (spread - previous).round(8)


def futures():
    get(CFTC_COST)
    deadlines = pd.DataFrame(contracts())
    for k in FUT:
        raw = trim(p.c13frame(TICK[k], "1d"))
        x = raw.copy()
        dates = pd.DatetimeIndex(pd.to_datetime(deadlines.loc[deadlines.market == k, "date"]))
        urls = [yahoo_link(TICK[k])]
        pair = None
        if k in ("WTI", "NATGAS", "RBOB", "HO"):
            # C23 settlement check. A mismatched front never supplies OHL or volume.
            pair, links = front_three(k)
            if k == "RBOB":
                pair = pair.loc["2007":]
            urls += links
            difference = (pair.f1 - x.close).abs().dropna()
            tolerance = settlement_tolerance(k)
            same = difference.index[difference.le(tolerance)]
            if len(difference) < 500 or difference.tail(1250).le(tolerance).mean() < 0.90:
                raise ValueError("Not the same front-month contract " + k)
            x = x.reindex(pair.index.union(x.index[x.index > pair.index[-1]])).copy()
            bad = ~x.index.isin(same) & (x.index <= pair.index[-1])
            x.loc[bad, OHLC[:3] + ["volume"]] = np.nan
            x.loc[pair.index, "close"] = pair.f1
            x.loc[~candle(x), OHLC[:3] + ["volume"]] = np.nan
        elif k in ("GOLD_FUT", "SILVER_FUT", "COPPER"):
            # C23 distinguishes the liquid GC lead after May 2020 from serial expiry.
            dates = p.c23._expiry_days(k, x.index)
        x = x[x.close.notna()].copy()
        start = x.close.shift()
        x["roll"] = False
        if pair is not None:
            spread = pair.f1 - pair.f2
            prior_spread = spread.shift()
            scale = pair.f1.shift().abs()
        for expiry in dates:
            i = x.index.searchsorted(expiry, side="right")
            if not 0 < i < len(x):
                continue
            prior, d = x.index[i - 1], x.index[i]
            if not 0 <= (expiry - prior).days <= 7 or (d - expiry).days > 7:
                continue
            if pair is not None and prior in pair.index and np.isfinite(pair.at[prior, "f2"]):
                start.loc[d] = pair.at[prior, "f2"]
                if d in pair.index:
                    prior_spread.loc[d] = pair.at[prior, "f2"] - pair.at[prior, "f3"]
                    scale.loc[d] = abs(pair.at[prior, "f2"])
                method = "prior F2 settlement"
            else:
                start.loc[d] = x.at[d, "open"]
                method = "discard switch-night gap" if pd.notna(start.loc[d]) else "omit change"
                if pair is not None and d in pair.index:
                    prior_spread.loc[d] = np.nan
            x.loc[d, "roll"] = True
            ROLLS.append(
                dict(
                    market=k,
                    scheduled_cut=str(expiry.date()),
                    outgoing=str(prior.date()),
                    removed_at=str(d.date()),
                    method=method,
                )
            )
        # P&L of one front contract per unit of absolute notional. Includes negative WTI.
        x["move"] = (x.close - start) / start.abs().replace(0, np.nan) * 1e4
        x.loc[x.index.to_series().diff() > pd.Timedelta(days=7), "move"] = np.nan
        save_market(
            k,
            "commodity",
            x,
            INDEX_CLOCK[k],
            "Front future, change / abs(start)",
            "|".join(urls),
            "Estimated switches. F2 on the outgoing day where available, otherwise incoming open. "
            "Reported vendor cut can differ. See roll_days.csv.",
        )
        if pair is not None:
            curve = pd.DataFrame(
                {
                    "near_minus_second": spread,
                    "move": spread_change(spread, prior_spread) / scale.replace(0, np.nan) * 1e4,
                    "roll": x.roll.reindex(pair.index),
                }
            )
            curve.loc[curve.index.to_series().diff() > pd.Timedelta(days=7), "move"] = np.nan
            curve.to_parquet(CACHE / ("spread_" + k + ".parquet"))
    pd.DataFrame(ROLLS).to_csv(OUT / "roll_days.csv", index=False)


def finish(block):
    data = pd.DataFrame(META)
    if len(data):
        data.to_csv(CACHE / (block + "_manifest.csv"), index=False)
    p.receipts().to_csv(CACHE / (block + "_receipts.csv"), index=False)


def build(block):
    if block == "fx":
        fx()
    elif block == "rates":
        rates_data()
    elif block == "equity":
        daily_equities()
    elif block == "commodity":
        futures()
    elif block == "shares":
        df = pd.read_parquet(WORK / "ledger.parquet")
        symbols = df.loc[
            (df.asset_class == "equity") & ~df.market.isin(TICK) & df.market.ne(""), "market"
        ]
        constituents(symbols.unique())
    else:
        raise ValueError("Invalid market set")
    finish(block)


if __name__ == "__main__":
    import sys

    build(sys.argv[1])
