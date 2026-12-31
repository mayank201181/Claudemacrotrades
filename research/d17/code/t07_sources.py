"""Public data receipts for the late December industrial metal study."""

import datetime as dt
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote
from urllib.request import Request, build_opener
from zipfile import ZipFile

import exchange_calendars
import holidays
import numpy as np
import pandas as pd
from common import AUDIT, END, NY, D, Direct, calendar
from holidays.calendars.chinese import _ChineseLunisolar
from scan_inputs import fx, source

CACHE = D / ".cache/t07_raw"
CASES = D / "cases"
CACHE.mkdir(parents=True, exist_ok=True)
META = {}
ROOT = "https://raw.githubusercontent.com/"


def get(key, url):
    dest = CACHE / key
    rec = CACHE / (key + ".receipt")
    if not dest.exists():
        req = Request(url, headers={"User-Agent": "D17-public-research/1.0", "Accept": "*/*"})
        try:
            with build_opener(Direct).open(req, timeout=40) as r:
                data = r.read()
        except Exception as e:
            print("ERR", key, url, str(e), flush=True)
            raise
        meta = {
            "input": key,
            "url": url,
            "retrieved_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        dest.write_bytes(data)
        rec.write_text(json.dumps(meta))
    meta = json.loads(rec.read_bytes())
    assert meta["url"] == url and hashlib.sha256(dest.read_bytes()).hexdigest() == meta["sha256"]
    META[key] = meta
    return dest


def yahoo(sym, hour=False):
    args = "interval=1h&range=729d" if hour else "interval=1d&period1=725846400&period2=1798675200"
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(sym, safe="") + "?" + args
    (q,) = json.loads(get("Y" + sym + ("_1h" if hour else "") + ".json", url).read_bytes())[
        "chart"
    ]["result"]
    t = pd.to_datetime(q["timestamp"], unit="s", utc=True)
    frame = pd.DataFrame(q["indicators"]["quote"][0], index=t)
    return q["meta"], frame


ARCHIVE = ROOT + "mutoucun/futures-analysis/e8f9cf16fada91763ffa69d8dfcf92c86257b8be/"
MAIN = ROOT + "liuyan122/cn-market-history/dd2011e7747b4fd0de07f896c3ef2e9843925839/"
CODES = {"AL": "Aluminium", "CU": "Copper", "NI": "Nickel", "ZN": "Zinc", "I": "Iron ore"}


def archive(k):
    name = "{}_{}.json".format(*k)
    return get("mu_" + name, ARCHIVE + "src/data/futures/" + name)


def contract_list():
    return [
        (sym, f"{n:02d}") for sym in CODES for n in range(1, 13) if sym != "I" or n in (1, 5, 9)
    ]


def download_serial():
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(archive, contract_list()))


def matrix(sym):
    cols = {}
    for pair in contract_list():
        if pair[0] != sym:
            continue
        j = json.loads(archive(pair).read_bytes())
        assert j["symbol"] == sym and j["unit"] == "元/吨"
        for c in j["contracts"]:
            ser = pd.Series({pd.Timestamp(p["date"]): p["close"] for p in c["series"]}, dtype=float)
            assert len(ser) == len(c["series"])
            col = pd.Period(f"{c['deliveryYear']}-{pair[1]}", freq="M")
            assert col not in cols
            cols[col] = ser
    return pd.DataFrame(cols).sort_index().sort_index(axis=1)


def dominant(sym):
    market = "DCE" if sym == "I" else "SHFE"
    k = f"KQ_m_{market}_{sym.lower()}.86400.csv"
    series = pd.read_csv(get(k, MAIN + "futures/" + k))
    x = series.loc[series.id >= 0].copy()
    assert (x.id.diff().dropna() == 1).all() and (x.duration == 86400).all()
    t = pd.DatetimeIndex(
        pd.to_datetime(x.datetime.astype("int64"), unit="ns", utc=True)
    ).tz_convert("Asia/Shanghai")
    assert (t.hour == 0).all()
    x.index = t.tz_localize(None).normalize()
    return x.close.where(x.volume > 0).loc[:END]


def save(df, name):
    df.to_csv(CASES / f"t07_{name}.csv", index=False, date_format="%Y-%m-%d", float_format="%.8g")


@dataclass
class Series:
    label: str
    close: pd.Series
    method: str
    zone: str
    opening: pd.Series = None
    # Return at t for the position held from the prior close, including roll days.
    ret: pd.Series = None
    active: pd.Series = None

    def __post_init__(self):
        x = self.close
        assert x.index.is_monotonic_increasing and x.index.is_unique and x.index[-1] <= END
        assert (x.dropna() > 0).all()
        if self.ret is None:
            self.ret = x.pct_change(fill_method=None)
        self.cum = np.cumsum(np.log1p(self.ret.fillna(0).to_numpy()))
        self.bad = np.cumsum(self.ret.isna().to_numpy())
        self.t = x.index

    def growth(self, i, j):
        if self.bad[j] != self.bad[i] or pd.isna(self.close.iat[i]):
            return np.nan
        return np.exp(self.cum[j] - self.cum[i])


LOOKBACKS = (6, 12, 126, 252)


def extrema(s, k):
    """Prior minimum, first session and window validity. Exclude the left edge
    for calendar months. Any missing close poisons the minimum until it exits.
    """
    if k in (126, 252):
        return s.shift().rolling(k - 1).min(), np.arange(len(s)) - k + 1
    assert k in (6, 12)
    cut = s.index - pd.DateOffset(months=k)
    first = s.index.searchsorted(cut, side="right")
    prices = s.to_numpy()
    lows = np.array(
        [
            np.min(prices[j:i]) if j < i and left >= s.index[0] else np.nan
            for i, (j, left) in enumerate(zip(first, cut))
        ]
    )
    return pd.Series(lows, index=s.index), first


def serial(sym, frame, grid):
    # A known roll at the first close of each month. Hold the OLD contract
    # through that close, and the NEW one from there. No roll gap in returns.
    frame = frame.reindex(grid[(grid >= frame.index.min()) & (grid <= frame.index.max())])
    t = frame.index
    front = t.to_period("M") + 2
    if sym == "I":
        front = front + ((1 - front.month) % 4).to_numpy()
    keys = pd.Series(front, index=t)

    def selected(contract):
        loc = frame.columns.get_indexer(contract)
        return pd.Series(frame.to_numpy()[np.arange(len(t)), loc], index=t).where(loc >= 0)

    close = selected(keys)
    last = selected(keys.shift())
    ret = (last / close.shift() - 1).where(close.notna())
    return Series(
        "serial_" + sym,
        close,
        "two months ahead" if sym != "I" else "Jan/May/Sep, 2–5 months ahead",
        "CN",
        ret=ret,
        active=keys.astype(str),
    )


def usd(sym):
    m, raw = yahoo(sym)
    assert m["currency"] == "USD"
    z = m["exchangeTimezoneName"]
    us = sym.endswith("=F")
    if us:
        raw = raw.loc[raw.index.tz_convert(NY).tz_localize(None) <= END + pd.Timedelta(hours=17)]
    raw.index = raw.index.tz_convert(z).tz_localize(None).normalize()
    cal = calendar("XNYS" if us else "XLON")
    grid = cal[cal >= raw.index.min()]
    if us:
        grid = grid.union(raw.close.dropna().index)
    s = raw.close.reindex(grid)
    method = "Yahoo futures, unadjusted" if us else "WisdomTree USD ETC"
    if sym == "TIO=F":
        # Empty hourly feed, do not infer the 30 December close.
        get(
            "YTIO=F_1h.json",
            "https://query1.finance.yahoo.com/v8/finance/chart/TIO%3DF?interval=1h&range=729d",
        )
    elif s.isna().iloc[-1] or not us:
        _, h = yahoo(sym, True)
        hour = h.tz_convert(z).close
        if us:
            # The 19:xx quote in the daily response belongs to 31 December.
            s.loc[END] = hour.loc[pd.Timestamp("2026-12-30 16:00", tz=z)]
        else:
            ts = pd.to_datetime(m["regularMarketTime"], unit="s", utc=True).tz_convert(z)
            last = hour.loc["2026-12-30"].dropna().iloc[-1]
            assert ts.date() == END.date() and np.isclose(last, m["regularMarketPrice"], rtol=2e-6)
            s.loc[END] = last
            # Use only a valid hour leading into the regular close.
            if pd.isna(s.loc["2026-12-18"]):
                s.loc["2026-12-18"] = hour.get(pd.Timestamp("2026-12-18 16:00", tz=z), np.nan)
    return Series(sym, s, method, "US" if us else "UK"), raw.close


def early_aud():
    """Public US noon marks for whole windows whose metal signal predates 1999."""
    from pandas.tseries.holiday import USFederalHolidayCalendar

    with ZipFile(source("h10.zip")) as z:
        xml = z.read("H10_data.xml").decode()
    body = xml.split('SERIES_NAME="RXI$US_N.B.AL"')[1].split("</kf:Series>")[0]
    obs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', body)
    ref = pd.Series({pd.Timestamp(d): float(v) for v, d in obs if 1995 <= int(d[:4]) <= 2000})
    days = pd.bdate_range(ref.index.min(), ref.index.max())
    closed = USFederalHolidayCalendar().holidays(days.min(), days.max())
    return ref.reindex(days.difference(closed).union(ref.index))


def linked():
    # Pre-1999 ShanghaiTech data, dated fills on the 1999+ exchange grid.
    m, raw = yahoo("000001.SS")
    raw.index = raw.index.tz_convert("Asia/Shanghai").tz_localize(None).normalize()
    archive = get(
        "sse_sse.csv",
        ROOT + "KuangHaofei/SSE-Composite-Index-Case-Study/"
        "dd6eb7faca7a0c5ed2b6e59c84afbf8e46d948f1/dataset/sse.csv",
    )
    sh = pd.read_csv(archive, encoding="gb18030", parse_dates=[0], index_col=0)
    sh = (
        sh.rename(columns={"开盘价": "open", "收盘价": "close"})[["open", "close"]]
        .sort_index()
        .loc["1995":]
    )
    assert sh.index.is_unique and (sh.index.dayofweek < 5).all()
    diff = ((raw[["open", "close"]] / sh - 1) * 10000).abs().dropna()
    assert len(diff) > 5000 and (diff.quantile(0.99) < 1).all()
    cal = calendar("XSHG")
    history = sh.index[sh.index < cal.min()]
    c = raw.reindex(cal)
    fills = c[c.close.isna()].index.intersection(sh.index)
    c.loc[fills, ["open", "close"]] = sh.loc[fills, ["open", "close"]]
    c = pd.concat([sh.loc[history], c]).sort_index()
    save(
        pd.DataFrame(
            [
                dict(
                    field=f,
                    overlap=len(diff),
                    first=diff.index.min(),
                    last=diff.index.max(),
                    p99_abs_bp=diff[f].quantile(0.99),
                    max_abs_bp=diff[f].max(),
                    early_used=len(history),
                    fills=" ".join(fills.strftime("%Y-%m-%d")),
                )
                for f in ["open", "close"]
            ]
        ),
        "shanghai",
    )
    _, h = yahoo("000001.SS", True)
    close = h.tz_convert("Asia/Shanghai").close.loc["2026-12-30 15:00"]
    assert np.isclose(close, m["regularMarketPrice"], rtol=2e-6)
    assert (
        pd.to_datetime(m["regularMarketTime"], unit="s", utc=True)
        .tz_convert("Asia/Shanghai")
        .date()
        == END.date()
    )
    c.at[END, "close"] = close
    path = get("bisfx.zip", "https://data.bis.org/static/bulk/WS_XRU_csv_flat.zip")
    with ZipFile(path) as z:
        data = {
            pd.Timestamp(k.decode()): float(v)
            for line in z.open(z.namelist()[0])
            if b",D: Daily,CL: Chile,CLP:" in line
            for k, v in [line.split(b",", 9)[7:9]]
        }
    bis = pd.Series(data).sort_index().loc["1995":END]
    ch = calendar("XSGO")
    ch = ch[ch >= bis.index.min()]
    xp = bis.reindex(ch.union(bis.dropna().index))
    # Keep a separate intraday proxy throughout 2026. Never cross between feeds.
    _, hh = yahoo("USDCLP=X", True)
    hh = hh.tz_convert(NY)
    hr = hh.close.loc[(hh.index.hour == 12) & (hh.index.minute == 0) & (hh.index.second == 0)]
    hr.index = hr.index.tz_localize(None).normalize()
    clp = hr.reindex(ch[ch.year == 2026])
    aud = fx("AUDUSD")
    return {
        "SSE": Series("SSE", c.close, "ShanghaiTech + 000001.SS next open, CNY", "CN", c.open),
        "AUD_noon": Series("AUD_noon", early_aud(), "H.10 USD per AUD, pre-1999 triggers", "NY"),
        "AUDUSD": Series("AUDUSD", aud, "scan_inputs.fx, NY17", "NY"),
        "CLP_BIS": Series("CLP_BIS", xp, "BIS WS_XRU D.CL.CLP, lag one extra observation", "CL"),
        "CLP_13": Series("CLP_13", clp, "Yahoo USDCLP=X, 12–13 NY H1", "NY"),
    }, raw.close


def pmi_calendar():
    f = get(
        "ff.csv",
        ROOT
        + "amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv",
    )
    df = pd.read_csv(f, header=None, names="t cur imp ev act fc prev".split(), dtype=str)
    df = df.loc[(df.cur == "CNY") & (df.ev == "Manufacturing PMI")].copy()
    df["release_utc"] = pd.to_datetime(df.t, utc=True)
    df["actual"] = pd.to_numeric(df.act, errors="raise")
    assert (
        df.release_utc.diff().max() < pd.Timedelta(days=36)
        and df.release_utc.is_monotonic_increasing
    )
    p = get(
        "tv.json",
        ROOT + "worrawoot-git/economic-calendar/b95ae7f6af105a5ecce1af15c0645e6f190304b9/data.json",
    )
    events = [
        e
        for e in json.loads(p.read_bytes())["events"]
        if e.get("country") == "CN" and e.get("title") == "NBS Manufacturing PMI"
    ]
    check = {pd.Timestamp(e["date"]): e["actual"] for e in events}
    merged = df.set_index("release_utc").actual
    agree = [d for d, v in check.items() if d in merged and v is not None and merged.at[d] == v]
    assert len(agree) >= 5 and check[pd.Timestamp("2026-12-31 01:30Z")] is None
    out = df[["t", "act", "fc", "prev"]].copy()
    out["calendar"] = "FF"
    for e in events:
        out.loc[len(out) + 100000] = [
            e["date"],
            e["actual"],
            e["forecast"],
            e["previous"],
            "NBS via TV",
        ]
    save(out, "pmi")
    return merged


def inputs():
    get("README.md", MAIN + "README.md")
    get("mu_build_symbol.py", ARCHIVE + "scripts/build_symbol.py")
    download_serial()
    frames = {k: matrix(k) for k in CODES}
    # A trading day in either long contract archive also belongs to the grid.
    grid = calendar("XSHG")
    for frame in frames.values():
        dates = frame.index[frame.index.dayofweek < 5]
        grid = grid.union(dates)
    grid = grid[grid >= pd.Timestamp("1994-01-01")]
    links, ssraw = linked()
    raw = {"SSE": ssraw}
    groups = {"serial": {}, "main": {}, "USD": {}}
    rows = []
    for sym in CODES:
        a = frames[sym]
        b = dominant(sym)
        assert b.index.equals(calendar("XSHG")[calendar("XSHG") >= b.index[0]])
        s = serial(sym, a, grid)
        groups["serial"][sym] = s
        groups["main"][sym] = Series("main_" + sym, b, "KQ.m dominant, unadjusted", "CN")
        common = b.dropna().index.intersection(a.index)
        same = a.reindex(common).eq(b.reindex(common), axis=0).any(axis=1)
        rows.append(
            dict(
                symbol=sym,
                first=common.min(),
                last=common.max(),
                same_close_any_month=same.sum(),
                n=len(same),
                mismatch_dates=" ".join(common[~same].strftime("%Y-%m-%d")),
            )
        )
        assert same.mean() > 0.99
    save(pd.DataFrame(rows), "overlap")
    for sym, ticker in dict(AL="ALI=F", CU="HG=F", NI="NICK.L", ZN="ZINC.L", I="TIO=F").items():
        q, r = usd(ticker)
        groups["USD"][sym] = q
        raw[q.label] = r
    hs = _ChineseLunisolar()
    lunar = pd.DatetimeIndex([hs.lunar_new_year_date(y)[0] for y in range(1995, 2028)])
    assert lunar[-1] == pd.Timestamp("2027-02-06")
    save(
        pd.DataFrame(
            dict(
                lny=lunar,
                holidays=holidays.__version__,
                exchange_calendars=exchange_calendars.__version__,
            )
        ),
        "lunar",
    )
    rates = pmi_calendar()
    summaries = []
    audit = []
    for s in [v for group in groups.values() for v in group.values()] + list(links.values()):
        x = s.close
        summaries.append(
            dict(
                symbol=s.label,
                method=s.method,
                first=x.first_valid_index(),
                grid_end=x.index[-1],
                last=x.last_valid_index(),
                valid=x.count(),
                blank=x.isna().sum(),
                blank_dates=" ".join(x.index[x.isna()].strftime("%Y-%m-%d")),
            )
        )
        for d in AUDIT:
            r = raw.get(s.label, x).get(d, np.nan)
            v = x.get(d, np.nan)
            state = (
                "archive ended"
                if d > x.index[-1]
                else "closed"
                if d not in x.index
                else "unknown"
                if pd.isna(v)
                else "hourly fill"
                if pd.isna(r)
                else "ok"
            )
            audit.append(dict(symbol=s.label, date=d, raw=r, used=v, status=state))
    for d in AUDIT:
        known = rates.loc[: d.tz_localize("UTC")].iloc[-1]
        audit.append(
            dict(
                symbol="official manufacturing PMI",
                date=d,
                raw=np.nan,
                used=known,
                status="no release, previous published observation",
            )
        )
    save(pd.DataFrame(summaries), "coverage")
    save(pd.DataFrame(audit), "audit")
    save(pd.DataFrame(META.values()).sort_values("input"), "sources")
    return groups, links, lunar, rates


if __name__ == "__main__":
    groups, links, lunar, rates = inputs()
    print("Sources", len(META), "PMI", len(rates), "LNY", lunar[-1])
