"""Dated prices. No C18 paths, signals or fitted objects in this module."""
from datetime import datetime
from functools import lru_cache
from io import BytesIO
import json
import re
import struct
from zipfile import ZipFile

import numpy as np
import openpyxl
import pandas as pd
import zstandard as zstd

from acquire import (CACHE, TABLES, NY, END, G10, NY_FX, ASIA, INV, saved)

DAY = pd.Timedelta(days=1)
# D10 t06 calendar and weekend rule, extended for earlier history and future boundaries.
BROKER_CLOSED = pd.to_datetime(['2016-12-26', '2017-01-02', '2022-12-26'])


def calendar(start="1988-01-01", end="2027-02-28"):
    cal = pd.bdate_range(start, end)
    return cal[~cal.strftime('%m-%d').isin(['01-01', '12-25'])].difference(BROKER_CLOSED)


def clock(d):
    return d - pd.offsets.BDay() if d.weekday() >= 5 else d


# From d10b/early.py. Only decode numeric minute records.
def minute_sessions(t, a):
    # Minute stamps are opens. E.g. 16:59 belongs to today, 17:00 to tomorrow.
    frame = pd.DataFrame(a, index=t, columns=["high", "low", "close"])
    assert frame.index.is_monotonic_increasing and not frame.index.has_duplicates
    d = (t + pd.Timedelta(hours=7)).normalize()
    frame["at"] = t
    g = frame.groupby(d)
    out = g.agg(high=("high", "max"), low=("low", "min"), close=("close", "last"),
                last=("at", "max"), ticks=("at", "size"))
    out = out[out.index.weekday < 5]
    timely = (out["last"].dt.hour == 16) & (out["last"].dt.normalize() == out.index)
    out.loc[~timely, "close"] = np.nan
    return out[["high", "low", "close", "ticks"]]


def mt5(p):
    out = []
    for year in range(1999, 2006):
        frame = pd.read_csv(CACHE / f"{p}_PS_M1_{year}.csv.gz",
                            usecols=["ts", "high", "low", "close", "tick_volume"])
        assert frame.tick_volume.gt(0).all()
        # C12 verifies this MT5 wall clock against H.10 noon marks.
        t = pd.to_datetime(frame.ts, unit="s") - pd.Timedelta(hours=7)
        out.append(minute_sessions(pd.DatetimeIndex(t), frame[["high", "low", "close"]].values))
    return pd.concat(out).sort_index()


def qhs(p):
    # Read numeric storage only. C12 early_fx.mt4 layout.
    data = (CACHE / f"qhs_{p}.qhs4").read_bytes()
    header = (CACHE / "qhs_xquotes_dictionary_candles.hpp").read_text()
    dictionary = bytes(int(c, 16) for c in re.findall(r"0x([0-9A-Fa-f]{2})", header))
    assert len(dictionary) == 102400
    reader = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    offset, = struct.unpack_from("<I", data)
    n, = struct.unpack_from("<I", data, offset)
    assert offset + 8 + n * 10 == len(data)
    times, bars, daily = [], [], []
    lo = pd.Timestamp("1999-01-01" if p.startswith("EUR") else "1988-01-01").value // DAY.value
    hi = pd.Timestamp("1999-01-01" if p == "USDJPY" else "2005-02-01").value // DAY.value
    for day, size, start in struct.iter_unpack("<HII", data[offset + 4:-4]):
        if not lo <= day < hi:
            continue
        assert start >= 4 and start + size <= offset
        buf = reader.decompress(data[start:start + size])
        raw = np.frombuffer(buf, dtype="<u4").reshape(1440, 4)
        slots = np.flatnonzero(raw[:, 3] > 0)
        if not len(slots):
            continue
        a = raw[slots, 1:4]
        if len(a) == 1 and slots[0] in (1320, 1380):
            # Isolated historical daily OHLC, Sunday to Thursday starts. No verified NY cut.
            daily.append((day + 1, *a[0]))
        elif len(a) > 1:
            times.append(day * 1440 + slots)
            bars.append(a)
    out = pd.DataFrame(daily, columns=["day", "high", "low", "close"])
    out.index = pd.to_datetime(out.pop("day"), unit="D")
    out = out.astype(float) / 100000
    out["feed"] = "QHS daily proxy"
    if bars:
        t = pd.to_datetime(np.concatenate(times), unit="m", utc=True).tz_convert(NY).tz_localize(None)
        m = minute_sessions(t, np.concatenate(bars) / 100000)
        m["feed"] = "MT4 NY"
        out = pd.concat([out.loc[out.index < m.index.min()], m])
    return out.sort_index()


# C12 rates.uk_curve. Also read 1990-94 for the earlier study.
def uk_curve(prefix, files, cols):
    """Read only the designated short-end columns after checking their maturity in years."""
    data = {}
    for archive in files:
        with ZipFile(CACHE / archive) as outer:
            for fn in outer.namelist():
                if not fn.startswith(prefix) or not fn.endswith(".xlsx"):
                    continue
                if re.search("1979|1985", fn) or (prefix == "BLC" and "2016" in fn):
                    continue
                book = openpyxl.load_workbook(BytesIO(outer.read(fn)), read_only=True, data_only=True)
                try:
                    label = "spot curve" if prefix == "GLC Nominal" else "spot"
                    sheet = book[next(k for k in book.sheetnames if label in k.lower())]
                    verified = False
                    for row in sheet.iter_rows(max_col=max(cols) + 1, values_only=True):
                        if row[0] == "years:":
                            assert all(abs(row[idx] - yrs) < 1e-6 for idx, yrs in cols.items())
                            verified = True
                        if isinstance(row[0], datetime):
                            assert verified
                            data[row[0]] = [row[i] for i in cols]
                finally:
                    book.close()
    panel = pd.DataFrame.from_dict(data, orient="index", columns=cols)
    return panel.apply(pd.to_numeric, errors="coerce")


def table(name, rows, **kwargs):
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / (name + ".csv"), index=False, float_format="%.9g", **kwargs)
    return df


@lru_cache(None)
def xml(stem):
    with ZipFile(CACHE / (stem + ".zip")) as z:
        return z.read(stem.upper() + "_data.xml").decode()


def fed(stem, code):
    part = xml(stem).split('SERIES_NAME="' + code + '"', 1)[1].split("</kf:Series>", 1)[0]
    obs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', part)
    return pd.Series({pd.Timestamp(d): float(v) for v,d in obs}).sort_index().loc["1986":END]


def h10():
    tags = {"EURUSD": "EU", "GBPUSD": "UK", "AUDUSD": "AL", "NZDUSD": "NZ",
            "USDCAD": "CA", "USDCHF": "SZ", "USDNOK": "NO", "USDJPY": "JA",
            "USDSEK": "SD", "USDTWD": "TA", "USDTHB": "TH", "USDSGD": "SI",
            "USDKRW": "KO", "USDMYR": "MA", "USDINR": "IN"}
    return pd.DataFrame({p: fed("h10", "RXI" + ("$US" if p in INV else "") + "_N.B." + cc)
                         for p,cc in tags.items()})


def yahoo(name):
    obj, = json.loads((CACHE / (name+".json")).read_text())["chart"]["result"]
    p = name.split("_")[0]
    symbol = {"Gold":"GC=F", "Brent":"BZ=F", "Feb":"BZG27.NYM", "VIX":"^VIX",
              "SPX":"^GSPC", "MOVE":"^MOVE", "DXY":"DX-Y.NYB"}.get(p, p+"=X")
    assert obj["meta"]["symbol"] in (symbol, p[3:]+"=X"), (name, obj["meta"]["symbol"])
    t = pd.to_datetime(obj.get("timestamp", []), unit="s", utc=True).tz_convert(NY).tz_localize(None)
    q = obj["indicators"]["quote"][0]
    a = pd.DataFrame({k:q.get(k, []) for k in ["open","high","low","close"]}, index=t)
    return a[a.index < END + pd.Timedelta(hours=17)].sort_index()


def daily(name):
    a = yahoo(name)
    a.index = a.index.normalize()
    a = a[~a.index.duplicated(keep="last")]
    return a[a.index.weekday < 5]


def latest(p):
    """D10b NY last-hour rule. Ignore appended quotes after 16:59 NY."""
    s = yahoo(p+"_hour").close.dropna()
    s = s[(s.index.hour == 16) & (s.index.minute == 0) & (s.index.weekday < 5)]
    s.index = s.index.normalize()
    m = yahoo(p+"_minute").close.dropna()
    m = m[m.index.normalize() == END]
    stamp = "no minute"
    if len(m):
        stamp = m.index[-1].strftime("%H:%M NY")
        if m.index[-1].hour == 16 or p == "DXY":
            s.at[END] = m.iat[-1]
    return s.sort_index(), stamp


def broker(p):
    # D10 t06.oanda and D10b panel.oanda (start stamp, NOT end stamp).
    parts = sorted(CACHE.glob(f"OANDA_{p}_*.parquet"))
    assert len(parts) == (2 if p == "USDCNH" else 3)
    a = pd.concat([pd.read_parquet(f) for f in parts], ignore_index=True)
    ts = pd.to_datetime(a.time, unit="s", utc=True).dt.tz_convert(NY)
    assert ((ts.dt.hour == 17) & (ts.dt.minute == 0)).all()
    a.index = ts.dt.tz_localize(None).dt.normalize() + DAY
    assert a.index.is_unique
    ok = ((a.high > a.low) & (a.low > 0) & (a.volume > 0) &
          (a.high >= a[["open", "close"]].max(axis=1)) &
          (a.low <= a[["open", "close"]].min(axis=1)))
    a.loc[~ok, ["high", "low"]] = np.nan
    return a.loc[:"2026-11-30", ["high","low","close"]]


def early_ny(p):
    if p == "EURUSD":
        x = mt5(p)
    else:
        x = qhs(p)
        x = x[x.feed == "MT4 NY"]
        if p == "USDJPY":
            x = pd.concat([x.loc[:"1998"], mt5(p)])
    return x[["high","low","close"]].sort_index()


def rates():
    # D10 markets.cmt, C12 rates.jp_data and panels.
    tsy = pd.read_csv(CACHE/"tsy2026.csv", index_col="Date", parse_dates=["Date"],
                      date_format="%m/%d/%Y").sort_index().loc[:END]
    rates = {}
    for n in [2, 10]:
        f = fed("h15", f"RIFLGFCY{n:02d}_N.B")
        g = tsy[str(n)+" Yr"].dropna()
        same = f.index.intersection(g.index)
        assert len(same) >= 200 and np.allclose(f[same], g[same], atol=.01)
        rates[f"US{n}"] = g.combine_first(f)
    rates["UK2"] = uk_curve("GLC Nominal", ["ukglc.zip", "uknew.zip"], {4:2})[4].dropna()
    parts = []
    for key in ["jgb.csv", "jgbcur.csv"]:
        x = pd.read_csv(CACHE / key, skiprows=1, encoding="cp932", na_values="-", index_col="Date")
        parts.append(pd.Series(x["2Y"].to_numpy(),
                               index=pd.to_datetime(x.index, errors="coerce", format="%Y/%m/%d")))
    jp = pd.concat(parts)
    rates["JP2"] = jp[jp.index.notna() & ~jp.index.duplicated(keep="last")].dropna()
    rates["EU2"] = pd.read_csv(CACHE/"eu2.csv", index_col="TIME_PERIOD",
                              parse_dates=["TIME_PERIOD"]).OBS_VALUE.dropna()
    rates["DE2"] = pd.read_csv(CACHE/"wt3401.csv", skiprows=5, header=None, na_values=".",
                              index_col=0, parse_dates=[0])[1].dropna()
    return {k:v.sort_index().loc[:END].astype(float) for k,v in rates.items()}


def brent():
    """D10 markets.brent, near leg and its two pre-2005 expired-contract corrections."""
    data = pd.read_csv(CACHE / "BRENT_W.csv", parse_dates=[0], index_col=0)
    data = data[(data.index.hour == 23) & (data.index.weekday < 5)].loc["1989":"2011"]
    data.index = data.index.normalize()
    y = data.CARRY.copy()
    for start, end, month in [("2002-12-17", "2002-12-27", 20030200),
                              ("2003-08-15", "2003-08-18", 20031000)]:
        assert data.loc[start:end, "PRICE_CONTRACT"].eq(month).all()
        y.loc[start:end] = data.loc[start:end, "PRICE"]
    bars = []
    for file, fmt in [("Brent05.csv", "%m/%d/%Y"), ("Brent16.csv", "%d/%m/%Y")]:
        bars.append(pd.read_csv(CACHE/file, index_col=0, parse_dates=[0], date_format=fmt).sort_index())
    alt = bars[0].combine_first(bars[1]).loc["2012":]
    alt = alt.Price[alt["Vol."].notna() & alt.High.gt(alt.Low)]
    x = daily("Brent").close.dropna().round(2).combine_first(y).combine_first(alt)
    # Keep the Feb leg through the cut, as in D10. 24 Dec is an early close.
    feb = yahoo("Feb_hour").close.dropna().loc["2026-12-23":]
    for d, s in feb.groupby(feb.index.normalize()):
        if d == END:
            x.loc[d] = s.iloc[-1]
    return x.sort_index().loc[:END]


def build():
    cal = calendar(end=END)
    noon = h10()
    fix = pd.read_csv(CACHE/"t06_ECB.csv", usecols=["TIME_PERIOD","CURRENCY","OBS_VALUE"],
                      parse_dates=["TIME_PERIOD"]).pivot(index="TIME_PERIOD",columns="CURRENCY",
                                                         values="OBS_VALUE").sort_index()
    px, hl, src, clocks, receipts = {}, {}, {}, {}, []
    for p in G10 + ASIA + ["DXY"]:
        tail, stamp = latest(p)
        clocks[p] = stamp
        if p in NY_FX:
            main = broker(p)
            if p in G10:
                early = early_ny(p)
                main = pd.concat([early[early.index < main.index[0]], main])
            x = main.close.combine_first(tail.loc["2026-12":])
            hl[p] = main[["high", "low"]].reindex(cal)
            src[p] = "OANDA NY, Yahoo NY from Dec 2026"
        elif p == "DXY":
            raw = daily(p)
            x = tail.loc["2026-12-16":].combine_first(raw.close)
            hl[p] = raw[["high", "low"]].reindex(cal)
            src[p] = "Yahoo DX-Y.NYB, early close at cut"
        else:
            if p == "USDTWD":
                x = noon[p].dropna()
                x = pd.concat([x.loc[:"2026-11"], tail.loc["2026-12":]])
                src[p] = "Fed H.10 noon, Yahoo NY from Dec 2026"
            else:
                x = (fix[p[3:]]/fix.USD).dropna()
                src[p] = "ECB reference crosses"
                if p in noon:
                    x = pd.concat([noon[p].dropna().loc[:x.index[0]-DAY], x])
                    src[p] += ", Fed H.10 before ECB"
                clocks[p] = "ECB reference"
        assert x.index.is_unique and x.dropna().gt(0).all(), p
        px[p] = x.reindex(cal)
    controls = rates()
    controls.update({p:daily(p).close.dropna() for p in ["SPX","Gold","MOVE","VIX"]})
    controls["Brent"] = brent()
    src.update(US2="Fed H.15 + Treasury 2 Yr", US10="Fed H.15 + Treasury 10 Yr",
               UK2="BoE GLC nominal spot 2y", JP2="Japan MoF JGB 2y", EU2="ECB AAA 2y spot",
               DE2="Bundesbank WT3401 archive to 2004 in model", SPX="Yahoo ^GSPC",
               Gold="Yahoo GC=F nearby", MOVE="Yahoo ^MOVE", VIX="Yahoo ^VIX",
               Brent="D10 chain + BZG27.NYM final early hour")
    for k,v in {**px, **controls}.items():
        s = v.dropna().sort_index().loc[:END]
        assert s.index.is_unique and len(s), k
        receipts.append(dict(series=k, source=src[k], first=s.index[0].date(), last=s.index[-1].date(),
                             n=len(s), latest=s.iloc[-1], days_old=(END-s.index[-1]).days,
                             cut=clocks.get(k,"domestic daily or exchange close")))
    table("coverage", receipts)
    return pd.DataFrame(px), hl, noon.reindex(cal), controls
