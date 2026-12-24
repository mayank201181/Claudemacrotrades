"""Pre-sample. C12 early_fx minute clocks and QHS4 decoder, expanded to observed ranges."""
import re
import struct
import numpy as np
import pandas as pd
import zstandard as zstd

from inputs import CACHE, NY, WORK
from panel import h10

CAL = pd.bdate_range("1988-01-01", "2005-01-31")
CAL = CAL[~CAL.strftime("%m-%d").isin(["01-01", "12-25"])]
DAY = pd.Timedelta(days=1)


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


def early(p):
    stored = WORK / f"early_{p}.parquet"
    if stored.exists():
        return pd.read_parquet(stored)
    if p == "EURUSD":
        x = mt5(p).assign(feed="MT5 NY")
    else:
        x = qhs(p)
        if p == "USDJPY":
            x = pd.concat([x.loc[:"1998"], mt5(p).assign(feed="MT5 NY")])
    assert x.index.is_unique, p
    x = x.reindex(CAL)
    x["reason"] = np.where((x.high > x.low) & (x.low > 0) & x.close.between(x.low, x.high),
                           "", "missing, incomplete or invalid early range")
    x.to_parquet(stored)
    return x


def closes(p):
    # A separate whole-window clock. Never patch a hole in an intraday path with a fix.
    s = h10(p).loc[:"2005-01"].dropna()
    s = s[s.index.isin(CAL)]
    return pd.DataFrame({"high": s, "low": s, "close": s, "reason": "", "feed": "H.10 noon closes"})


if __name__ == "__main__":
    from inputs import OLD
    for pair in OLD:
        panel = early(pair)
        h = closes(pair)
        valid = panel.reason.eq("").groupby(panel.index.year).sum()
        print(pair, valid[valid > 0].to_dict(), h.index.min(), flush=True)
