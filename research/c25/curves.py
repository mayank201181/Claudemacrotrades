"""Public yield and commodity session readers. Run from research/c25.

C25_CACHE must be outside the checkout. --fetch-only retrieves and checks
source identities and availability without computing study inputs or outcomes.
C23's data readers at b4c4555ac7683de6496729f564091696234231bc are the basis
for the paged spot metal reader, session clock, prehistory and strip links.
Main's analogs, hybrid and technicals readers are imported directly.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import argparse
import json
import os
from pathlib import Path
import sys
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote, urlencode, urlsplit

import exchange_calendars as xc
import holidays
import numpy as np
import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from analogs import markets, rates
from hybrid import duka_guard
from technicals.feeds import FUTURES, fx_closed

CACHE = Path(os.getenv("C25_CACHE", "/workspace/scratch/c25")).resolve() / "curves"
START, END = pd.Timestamp("2000-01-01"), pd.Timestamp("2026-12-25")
NY = "America/New_York"
EPOCH_START = int(START.tz_localize("UTC").timestamp())
EPOCH_END = int((END + pd.Timedelta(days=1)).tz_localize("UTC").timestamp())
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
DUKA = "https://freeserv.dukascopy.com/2.0/index.php?"
TICKERS = {"US5": "^FVX", "US10": "^TNX", "US30": "^TYX", "TTF": "TTF=F",
           "NG": FUTURES["NATGAS"], **{k: FUTURES[k] for k in ("WTI", "BRENT", "COPPER")}}
METALS = {"GOLD": "XAUUSD", "SILVER": "XAGUSD"}
RAW = "https://raw.githubusercontent.com/"
DE = RAW + "NicoWob/bund-curve/d504eb754b7e397a979a3757a0dcca940a11c5a4/data/bundesbank_curve/zero_{:02d}y.csv"
DE_UPDATE = RAW + "jackroyd7/gilt-monitor/5b17381f4ee228d8288a61e21db1e5de5a67996b/data/curves/de_bund.json"
LBMA = RAW + "unbalancedparentheses/forex-centuries/a6ba656e060e0b3a7fb3176d52de5a8bfe7b9c74/data/sources/lbma/lbma_{}_daily.csv"
LONDON = {
    "GOLD": ("gold_pm_usd", "86057834bd6fca539749f150a42255e28c4cf0fac2935b265b1c13e826fb24d9"),
    "SILVER": ("silver_usd", "1d961e11f3cb7b07cbf9e8331998683521d7a575f6b93d2e4e0a8de414d2c2ef"),
}
OHLC = ["open", "high", "low", "close"]
OBSERVED = ["open", "high", "low"]


class PublicCache:
    def __init__(self, root=CACHE, *, offline=False):
        self.offline = offline
        self.root = Path(root).resolve()
        if self.root.is_relative_to(REPO):
            raise ValueError("Keep quotes outside the checkout")
        self.receipts, self.next, self.lock, self.files = {}, {}, Lock(), {}

    def get(self, market, source, url, *, headers=None):
        with self.lock:
            lock = self.files.setdefault(url, Lock())
        with lock:
            return self._read(market, source, url, headers)

    def _read(self, market, source, url, headers):
        key = sha256(url.encode()).hexdigest()
        path = self.root / "raw" / key
        meta = path.with_suffix(".json")
        host = urlsplit(url).hostname
        if not meta.exists():
            if self.offline:
                raise FileNotFoundError(f"Missing public capture for {market}: {url}")
            path.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(3):
                with self.lock:
                    when = max(monotonic(), self.next.get(host, 0))
                    self.next[host] = when + (.9 if host.startswith(("query", "freeserv")) else .5)
                sleep(max(0, when - monotonic()))
                try:
                    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})},
                                            timeout=75, allow_redirects=False)
                    if response.status_code != 200:
                        if response.status_code < 500:
                            raise ValueError(f"{host} HTTP {response.status_code}")
                        response.raise_for_status()
                    body = response.content
                    if not body or body.lstrip().startswith(b"<"):
                        raise ValueError(f"Unexpected content from {host}")
                    break
                except requests.RequestException:
                    if attempt == 2:
                        raise
                    sleep(2 ** attempt)
            path.write_bytes(body)
            meta.write_text(json.dumps({"url": url, "sha256": sha256(body).hexdigest(),
                                        "fetched_utc": datetime.now(timezone.utc).isoformat()}))
        info = json.loads(meta.read_text())
        raw = path.read_bytes()
        if info["url"] != url or info["sha256"] != sha256(raw).hexdigest():
            raise ValueError("Source cache hash mismatch")
        self.receipts[market, url] = dict(market=market, source=source, **info)
        return raw


def chart(cache, market, ticker):
    url = YAHOO + quote(ticker, safe="") + "?" + urlencode(
        dict(interval="1d", period1=EPOCH_START, period2=EPOCH_END))
    raw = cache.get(market, "Yahoo " + ticker, url)
    data = json.loads(raw)["chart"]["result"][0]
    meta = data["meta"]
    idx = market.startswith("US")
    required = {"symbol": ticker, "dataGranularity": "1d",
                "currency": "EUR" if market == "TTF" else "USD",
                "exchangeTimezoneName": "America/Chicago" if idx else NY,
                "instrumentType": "INDEX" if idx else "FUTURE",
                "exchangeName": "CGI" if idx else "CMX" if market == "COPPER" else "NYM"}
    if any(meta.get(k) != v for k, v in required.items()):
        raise ValueError(f"Check Yahoo metadata for {market}")
    stamps = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    dates = stamps.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
    x = pd.DataFrame(data["indicators"]["quote"][0], index=dates).sort_index(kind="stable")
    x = x.loc[~x.index.duplicated(keep="last") & (x.index.weekday < 5), OHLC + ["volume"]]
    x = x.astype(float).dropna(subset=["close"]).loc[START:END]
    if not len(x) or (market != "WTI" and (x.close <= 0).any()):
        raise ValueError(f"Check price range for {market}")
    return x


def metal_hours(cache, market):
    """Backwards paging by the first timestamp, capped to avoid infinite repetition."""
    symbol = METALS[market]
    cursor, rows = EPOCH_END * 1000, []
    for _ in range(20):
        args = dict(path="chart/json3", instrument=symbol[:3] + "/" + symbol[3:],
                    offer_side="BID", interval="1HOUR", time_direction="P", last_update=cursor,
                    limit=30000, splits="true", stocks="true", jsonp="a45")
        raw = cache.get(market, "Dukascopy " + symbol, DUKA + urlencode(args),
                        headers={"Referer": "https://freeserv.dukascopy.com/"}).strip()
        if not (raw.startswith(b"a45(") and raw.endswith(b");")):
            raise ValueError("Dukascopy chart envelope")
        part = json.loads(raw[4:-2]) or []
        if not part:
            break
        earliest = min(r[0] for r in part)
        if earliest >= cursor:
            raise ValueError("Dukascopy page repeated")
        rows.extend(part)
        if earliest < EPOCH_START * 1000:
            break
        cursor = earliest - 1000
    else:
        raise ValueError("Dukascopy paging incomplete")
    with duka_guard.capture():
        data = duka_guard.chart(symbol, rows)
    h = pd.DataFrame(data, columns=["stamp", *OHLC, "volume"])
    h.index = pd.to_datetime(h.pop("stamp"), unit="ms", utc=True)
    return h.loc[~h.index.duplicated(keep="last")].sort_index()


def london_fix(cache, market):
    field, digest = LONDON[market]
    raw = cache.get(market, "LBMA " + field, LBMA.format(market.lower()))
    if sha256(raw).hexdigest() != digest:
        raise ValueError("LBMA archive changed")
    x = pd.read_csv(BytesIO(raw), index_col="date", parse_dates=["date"])[field].sort_index().dropna()
    return x.loc[x.index.weekday < 5].loc[START:END]


def bundesbank(cache, tenor):
    """C25 edition of the BBSIS parser in analogs.rates._de, limited to 2Y/10Y."""
    key = f"BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{tenor:02d}XX.R.A.A._Z._Z.A"
    raw = cache.get("DE" + str(tenor), key, DE.format(tenor))
    records = raw.decode("utf-8-sig").splitlines()
    if records[0].split(";")[1] != key or "Einheit;Prozent;" not in records:
        raise ValueError("Unexpected Bundesbank identity")
    x = pd.read_csv(BytesIO(raw), sep=";", skiprows=9, header=None, index_col=0, parse_dates=[0],
                    decimal=",", na_values=["."])[1].dropna().astype(float)
    obj = json.loads(cache.get("DE" + str(tenor), key + " update", DE_UPDATE))
    if (obj["source"] != "Deutsche Bundesbank (BBSIS Svensson)" or
            obj["basis"] != "zero_annual" or obj["tenors"] != list(range(1, 31))):
        raise ValueError("Unexpected Bundesbank update")
    ext = pd.DataFrame.from_dict(obj["rows"], orient="index", columns=obj["tenors"])[tenor].dropna()
    ext.index = pd.to_datetime(ext.index)
    common = x.index.intersection(ext.index)
    if len(common) < 750 or not np.array_equal(x.loc[common], ext.loc[common]):
        raise ValueError("Bundesbank observations disagree across mirrors")
    x = pd.concat([x, ext.loc[ext.index > x.index[-1]]], verify_integrity=True)
    return x.loc[START:END]


def curve(cache, market):
    class Store:
        def get(self, key, url):
            return cache.get(market, "EIA NYMEX " + key, url), url

    x = markets._curve(Store(), "NATGAS" if market == "NG" else market)
    return x.dropna(subset=["f1"]).loc[START:END]


def official(cache, market):
    get = lambda url: BytesIO(cache.get(market, rates.SOURCES[market[:2]], url))
    d = END.date()
    if market == "US2":
        return pd.DataFrame(rates._us(get, d)).loc[START:END]
    if market == "AU10":
        x = rates._au(get, d)[10]
    elif market == "UK10":
        x = rates._uk(get, d)["par"]
    elif market == "JP10":
        x = rates._jp(get, d)[10]
    else:
        raise ValueError(market)
    return x.loc[START:END]


def inputs(cache):
    """Collect independent source files. Raw counts here are coverage checks only."""
    jobs = {m: (chart, m, s) for m, s in TICKERS.items()}
    jobs.update({m: (metal_hours, m) for m in METALS})
    jobs.update({m + "_fix": (london_fix, m) for m in METALS})
    jobs.update({m: (official, m) for m in ("US2", "AU10", "UK10", "JP10")})
    jobs.update({f"DE{t}": (bundesbank, t) for t in (2, 10)})
    jobs.update({m + "_curve": (curve, m) for m in ("WTI", "NG")})
    jobs.update({m + "_leg": (chart, m, s) for m, s in CURRENT.items()})
    with ThreadPoolExecutor(5) as pool:
        order = {m: pool.submit(fn, cache, *args) for m, (fn, *args) in jobs.items()}
        frames = {}
        for key, future in order.items():
            x = frames[key] = future.result()
            if x.empty or x.index.has_duplicates or not x.index.is_monotonic_increasing:
                raise ValueError(f"Unexpected {key} dates")
            print(f"{key:12s} {x.index[0].date()} to {x.index[-1].date()} {len(x)}", flush=True)
    return frames


def utc(dates, zone, minute):
    """Apply local session clocks before conversion, including DST and short days."""
    if isinstance(minute, pd.Series):
        minute = minute.to_numpy()
    return (pd.DatetimeIndex(dates) + pd.to_timedelta(minute, unit="min")).tz_localize(zone).tz_convert("UTC")


def special(dates, venue, regular, short, *, noon_good_friday=False):
    half = holidays.financial_holidays(venue, years=range(START.year, END.year + 1), categories="half_day")
    times = np.full(len(dates), regular, dtype=int)
    for day, label in half.items():
        times[dates == pd.Timestamp(day)] = 720 if noon_good_friday and "Good Friday" in label else short
    return times


def published(market, days, cut):
    """Release allowance for cross-market use, distinct from own observation time."""
    if market == "US2":
        return utc(days, NY, 18 * 60)
    if market in ("DE2", "DE10"):
        return utc(days, "Europe/Berlin", 17 * 60 + 30)
    if market in ("AU10", "JP10", "UK10"):
        venue, zone, minute = {"AU10": ("XASX", "Australia/Sydney", 900),
                               "JP10": ("XJPX", "Asia/Tokyo", 600),
                               "UK10": ("XLON", "Europe/London", 780)}[market]
        closed = holidays.financial_holidays(venue, years=range(1999, 2028))
        cal = np.busdaycalendar(holidays=list(closed))
        dates = days.to_numpy(dtype="datetime64[D]")
        if market == "AU10":
            # First Friday at least two local business days after the quote.
            eligible = pd.DatetimeIndex(np.busday_offset(dates, 2, roll="forward", busdaycal=cal))
            due = eligible + pd.to_timedelta((4 - eligible.weekday) % 7, unit="D")
            due = np.busday_offset(due.to_numpy(dtype="datetime64[D]"), 0, roll="forward", busdaycal=cal)
        else:
            due = np.busday_offset(dates, 1, roll="forward", busdaycal=cal)
        return utc(due, zone, minute)
    return cut


def rates_close(market, data):
    if market in ("US5", "US10", "US30"):
        x = data[market][OHLC].copy()
        # Daily index levels are in percent. Flat holiday placeholders have
        # no quoted range. Never manufacture an intraday print on those dates.
        repeated = x.high.eq(x.low) & x.close.eq(x.close.shift())
        x = x.loc[~repeated].copy()
        clock = special(x.index, "XSIF", 900, 840, noon_good_friday=True)
        cut = utc(x.index, NY, clock)
        x["source"] = "Cboe " + TICKERS[market] + " via Yahoo"
    else:
        value = data[market][2].dropna() if market == "US2" else data[market]
        x = value.rename("close").to_frame().reindex(columns=OHLC)
        zone, minute, source = {
            "US2": (NY, 930, "US Treasury par"),
            "AU10": ("Australia/Sydney", 1020, "RBA F2 FCMYGBAG10D"),
            "JP10": ("Asia/Tokyo", 900, "Japan MoF"),
            "UK10": ("Europe/London", 990, "BoE par from nominal spot curve"),
            "DE2": ("Europe/Berlin", 660, "Bundesbank BBSIS 2Y zero"),
            "DE10": ("Europe/Berlin", 660, "Bundesbank BBSIS 10Y zero"),
        }[market]
        if market in ("US2", "UK10", "AU10"):
            cal, short = {"US2": ("XSIF", 840), "UK10": ("XLON", 750), "AU10": ("XASX", 840)}[market]
            minute = special(x.index, cal, minute, short, noon_good_friday=True)
        cut = utc(x.index, zone, minute)
        x["source"] = source
    x["close_utc"] = cut
    x["available_utc"] = published(market, x.index, cut)
    return x


def spot_sessions(hours):
    """C23 session aggregation with an additional test for an observed opening."""
    x = hours.sort_index().copy()
    local = x.index.tz_convert(NY).tz_localize(None)
    x["date"] = (local + pd.Timedelta(hours=7)).normalize()
    x["hour"] = local.hour
    x = x[x.date.dt.weekday.lt(5) & x.date.between(START, END)]
    day = x.groupby("date").agg(open=("open", "first"), high=("high", "max"),
                                low=("low", "min"), close=("close", "last"),
                                first=("hour", "first"), last=("hour", "last"), n=("hour", "size"))
    early = day["last"].between(12, 15) & day.n.ge(18)
    good = (day["last"].eq(16) | early) & ~fx_closed(day.index)
    complete = (day.n.ge(23) | early) & day["first"].isin([17, 18])
    day.loc[~complete, OBSERVED] = np.nan
    day["close_utc"] = utc(day.index, NY, (day["last"] + 1) * 60)
    return day.loc[good, OHLC + ["close_utc"]].copy()


def metal(market, data):
    ny = spot_sessions(data[market])
    ny["source"] = "Dukascopy " + METALS[market] + " hourly BID"
    london = data[market + "_fix"]
    fix = london[london.index < ny.index[0]].rename("close").to_frame().reindex(columns=OHLC)
    fix["close_utc"] = utc(fix.index, "Europe/London", 900 if market == "GOLD" else 720)
    fix["source"] = "LBMA " + ("PM gold" if market == "GOLD" else "noon silver")
    x = pd.concat([fix, ny], verify_integrity=True)
    x["break_before"] = x.source.ne(x.source.shift())
    x["available_utc"] = x.close_utc
    return x


def expiries(market, days):
    """Last session in the outgoing leg. No open gaps or future prices determine a switch."""
    if market in ("WTI", "NG"):
        return markets._rolls("NATGAS" if market == "NG" else market, days)
    if market not in ("BRENT", "COPPER", "TTF"):
        raise ValueError(market)
    months = pd.period_range(days[0], days[-1], freq="M")
    if market == "TTF":
        london = holidays.financial_holidays("XLON", years=range(START.year, END.year + 2))
        cal = np.busdaycalendar(holidays=list(london))
    else:
        closed = xc.get_calendar("XNYS").regular_holidays.holidays(months[0].start_time,
                                                                   months[-1].end_time)
        cal = np.busdaycalendar(holidays=closed.to_numpy(dtype="datetime64[D]"))

    def prior(day, n=1):
        return pd.Timestamp(np.busday_offset(day.to_datetime64().astype("datetime64[D]"),
                                             -n, roll="forward", busdaycal=cal))

    answer = []
    for first in (months + 1).start_time:
        if market == "TTF":
            expiry = prior(first, 2)
        elif market == "COPPER":
            expiry = prior(first, 3)
        elif first < pd.Timestamp("2016-02-01"):
            expiry = prior(prior(first - pd.Timedelta(days=14)))
        else:
            expiry = prior(first)
            if expiry.month == 12 and expiry.day == 31:
                expiry = prior(expiry)
        answer.append(expiry)
    return pd.DatetimeIndex(answer)


# Published, still-live delivery contracts used only on their own scheduled
# incoming session. A later delisting should fail an uncached rebuild visibly.
CURRENT = {"WTI": "CLG27.NYM", "NG": "NGF27.NYM", "COPPER": "HGZ26.CMX",
           "BRENT": "BZG27.NYM", "TTF": "TTFF27.NYM"}
CURRENT_FIRST = {"WTI": "2026-12-22", "NG": "2026-11-27", "COPPER": "2026-11-27",
                 "BRENT": "2026-12-01", "TTF": "2026-11-30"}


def prepare_front(market, raw, eia):
    x = raw.copy()
    x["source"] = "Yahoo " + TICKERS[market]
    if eia is not None:
        # The EIA close and Yahoo OHL must belong to the same contract.
        # If their settlement marks differ by more than half a tick, retain
        # only the official close. Source overlap checks are not signals.
        tol = .0051 if market == "WTI" else .00051
        gap = (x.close - eia.f1).abs().dropna()
        if len(gap) < 1250 or gap.tail(1250).le(tol).mean() < .90:
            raise ValueError("EIA and Yahoo front histories disagree")
        x = x.reindex(eia.index.union(x.index[x.index > eia.index[-1]]))
        bad = eia.index.difference(gap.index[gap <= tol])
        x.loc[bad, OBSERVED] = np.nan
        x.loc[eia.index, "close"] = eia.f1
        x.loc[eia.index, "source"] = "EIA F1 / Yahoo " + TICKERS[market]
    # Settlement-only flags are common for thin contracts. Omit unchanged,
    # untraded Yahoo duplicates. Always retain official settlement dates.
    flat = x.high.eq(x.low) & x.volume.fillna(0).eq(0)
    duplicate = flat & x.close.eq(x.close.shift()) & x.source.str.startswith("Yahoo")
    x.loc[x.volume.fillna(0).le(0) | ~x.open.between(x.low, x.high), OBSERVED] = np.nan
    return x.loc[~duplicate].copy()


def link_front(market, x, eia=None, listed=None):
    """Subtract only the accumulated switch bases known at each session.

    With two settlements use incoming(t)-incoming(t-1) on switch day.
    Without them, omit the entire prior-close-to-open gap and keep the
    incoming intraday move. If no opening is observable, reset the window.
    """
    x = x.copy()
    x["native_close"] = x.close
    x["roll"], x["break_before"] = 0, False
    offsets = pd.Series(0., index=x.index)
    audit = []
    for expiry in expiries(market, x.index):
        pos = x.index.searchsorted(expiry, side="right")
        if not 0 < pos < len(x):
            continue
        before, day = x.index[pos - 1:pos + 1]
        old = x.at[before, "close"]
        proof, paired_day = "", ""
        if eia is not None and before == expiry and before in eia.index and pd.notna(eia.at[before, "f2"]):
            reference = eia.at[before, "f2"]
            method, proof, paired_day = "same-day F2", "EIA", before.date()
        elif (listed is not None and day == pd.Timestamp(CURRENT_FIRST[market])
              and before in listed.index and day in listed.index
              and np.isfinite(listed.at[before, "close"])
              and np.allclose(listed.loc[day, OHLC].to_numpy(float), x.loc[day, OHLC].to_numpy(float),
                              rtol=0, atol=1e-8)):
            reference = listed.at[before, "close"]
            method, proof, paired_day = "dated leg", CURRENT[market], before.date()
        elif np.isfinite(x.at[day, "open"]) and x.at[day, "open"] != 0:
            reference = x.at[day, "open"]
            method = "omit switch gap"
        else:
            reference = old
            x.at[day, "break_before"] = True
            method = "reset, no open"
        x.at[day, "roll"] = 1
        offsets.at[day] = reference - old
        audit.append(dict(market=market, date=day.date(), expiry=expiry.date(), prior=before.date(),
                          method=method, source=proof or TICKERS[market], paired_date=paired_day))
    x[OHLC] = x[OHLC].sub(offsets.cumsum(), axis=0)
    return x, audit


def futures(market, data):
    eia = data.get(market + "_curve")
    x = prepare_front(market, data[market], eia)
    x, audit = link_front(market, x, eia, data[market + "_leg"])
    if sum(r["method"] == "dated leg" for r in audit) != 1:
        raise ValueError(f"Check end-of-sample listed contract for {market}")
    if market == "TTF":
        cut = special(x.index, "XLON", 960, 720)
        x["close_utc"] = utc(x.index, "Europe/London", cut)
    else:
        cut = special(x.index, "XCME", markets._SETTLE["NATGAS" if market == "NG" else market], 720)
        x["close_utc"] = utc(x.index, NY, cut)
    x["available_utc"] = utc(x.index, NY, 1020)
    return x, audit


def finish(market, x):
    """No artificial ranges or carry-forward closes, including cash yield fixings."""
    x = x.copy()
    complete = x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
    if "volume" in x:
        complete &= x.volume.gt(0)
    x.loc[~complete, OBSERVED] = np.nan
    x["quality"] = np.where(complete, "ohlc", "close")
    x["market"] = market
    x["native_close"] = x.get("native_close", x.close)
    x["roll"] = x.get("roll", 0)
    x["break_before"] = (x.get("break_before", False) | x.index.to_series().diff().gt("7D")).astype(int)
    x.iloc[0, x.columns.get_loc("break_before")] = 1
    x.index.name = "date"
    if (x.index.has_duplicates or not x.index.is_monotonic_increasing
            or (x.index.weekday >= 5).any() or not np.isfinite(x[["close", "native_close"]]).all().all()
            or x[["close_utc", "available_utc", "source"]].isna().any().any()
            or (x.available_utc < x.close_utc).any()):
        raise ValueError("Check market session integrity: " + market)
    return x.reset_index()[["market", "date", *OHLC, "close_utc", "source", "quality", "break_before",
                            "roll", "native_close", "available_utc"]]


def build(data):
    frames, switches = [], []
    for m in ("US2", "US5", "US10", "US30", "DE2", "DE10", "UK10", "JP10", "AU10"):
        x = rates_close(m, data)
        if m in ("US5", "US10", "US30"):
            diff = (x.close - data["US2"][int(m[2:])]).abs().dropna()
            if len(diff) < 5000 or diff.median() > .02:
                raise ValueError("Check Cboe Treasury index units: " + m)
        frames.append(finish(m, x))
    for m in METALS:
        frames.append(finish(m, metal(m, data)))
    for m in CURRENT:
        x, records = futures(m, data)
        switches.extend(records)
        frames.append(finish(m, x))
    panel = pd.concat(frames, ignore_index=True).sort_values(["market", "date"])
    for key in ["close_utc", "available_utc"]:
        panel[key] = panel[key].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    audit = pd.DataFrame(switches).sort_values(["market", "date"])
    seen = panel.loc[panel.roll.eq(1), ["market", "date"]].astype(str).reset_index(drop=True)
    expected = audit[["market", "date"]].astype(str).reset_index(drop=True)
    if not seen.equals(expected) or seen.duplicated().any():
        raise ValueError("Unreconciled switches")
    return panel, audit


def sources(cache, data):
    """Dates describe each source series or multi-file bundle, not HTTP request limits."""
    rows = []
    for (m, url), receipt in sorted(cache.receipts.items()):
        key = m
        if "lbma_" in url:
            key += "_fix"
        elif "eia.gov" in url:
            key += "_curve"
        elif m in CURRENT and CURRENT[m] in url:
            key += "_leg"
        ix = data[key].index
        if "par-yield-curve-rates-" in url:
            period = url.rsplit("rates-", 1)[1].removesuffix(".csv")
            years = list(map(int, period.split("-")))
            ix = ix[(ix.year >= min(years)) & (ix.year <= max(years))]
        if m in ("DE2", "DE10"):
            ix = ix[ix <= "2026-12-07"] if url != DE_UPDATE else ix[ix > "2026-12-07"]
        rows.append({**receipt, "first": ix[0].date(), "last": ix[-1].date()})
    return pd.DataFrame(rows)


def run(*, fetch_only=False, offline=False):
    cache = PublicCache(offline=offline)
    data = inputs(cache)
    sources(cache, data).to_csv(CACHE / "sources.csv", index=False)
    if fetch_only:
        return
    panel, audit = build(data)
    panel.to_csv(CACHE / "bars.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    audit.to_csv(Path(__file__).with_name("rolls.csv"), index=False)
    print(panel.groupby("market").agg(first=("date", "min"), last=("date", "max"),
                                      sessions=("close", "size"), candles=("high", "count"),
                                      rolls=("roll", "sum"), starts=("break_before", "sum")))
    print(audit.groupby(["market", "method"]).size())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch-only", action="store_true")
    cli.add_argument("--offline", action="store_true")
    run(**vars(cli.parse_args()))
