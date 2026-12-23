"""Equity event analogs, computed from public closes every weekday.

Commentators publish counts such as "a 5% gain in three days, 29 cases, up 24 times a year later". This module keeps a
fixed list of such setups, finds every past case itself and reports what followed next to an ordinary day, so the
Takeaways do not depend on an author publishing. Descriptive only: no setup here is an out-of-sample edge.

    python -m analogs.event_rules --out out
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

UA = {"User-Agent": "Mozilla/5.0"}
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=-1500000000&period2=4102444800&interval=1d"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF"
MARKETS = {"SPX": ("^GSPC", "S&P 500", "16:30", "America/New_York", "XNYS"),
           "NASDAQ": ("^IXIC", "Nasdaq Composite", "16:30", "America/New_York", "XNYS"),
           "SOX": ("^SOX", "Philadelphia semis", "16:30", "America/New_York", "XNYS"),
           "NIKKEI": ("^N225", "Nikkei 225", "16:00", "Asia/Tokyo", "XTKS"),
           "KOSPI": ("^KS11", "KOSPI", "16:00", "Asia/Seoul", "XKRX"),
           "TAIEX": ("^TWII", "TAIEX", "14:30", "Asia/Taipei", "XTAI"),
           "HSI": ("^HSI", "Hang Seng", "16:45", "Asia/Hong_Kong", "XHKG"),
           "NIFTY": ("^NSEI", "Nifty 50", "16:15", "Asia/Kolkata", "XBOM")}
HORIZONS = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}
GAP = 63      # sessions without the setup before it counts as a new case
RECENT = 10   # sessions during which a setup is reported as live
MIN_COUNT = 5  # fewer completed cases is an anecdote
START = "1950-01-01"
QUOTE = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range={}&interval=5m"
LOOKBACK = 15    # sessions in which a blank close would shift the 3 and 5-session setups
MATCH = .005     # a previous close must sit this near the last 5-minute price of its own day


def fetch(url, tries=3, headers=None):
    # Yahoo wants a browser user agent; FRED drops the connection when it sees one.
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30).read()
        except Exception:
            if i == tries - 1:
                raise


def chart(symbol, span):
    return json.loads(fetch(QUOTE.format(urllib.parse.quote(symbol), span), headers=UA))["chart"]["result"][0]


def fill_blanks(s, blank, symbol, zone, code):
    """Closes for the sessions Yahoo's daily file leaves blank, from its quote; raises when one cannot be confirmed.

    Yahoo blanked 22 Dec 2026 for most indices. Dropping the blank made "five sessions" span six, which moved a semis
    rally to 23 Dec and hid that index's 5% three-session fall. The quote carries the last close and the one before it. The previous close is sometimes
    days old (TAIEX, Hang Seng and Nifty that day), so it must be near its own day's last 5-minute price and must not
    repeat an earlier close.
    """
    meta = chart(symbol, "1d")["meta"]
    stamp = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC")
    last = stamp.tz_convert(zone).tz_localize(None).normalize()
    s = s.copy()
    for day in sorted(blank, reverse=True):
        if day == last:
            # A feed that stopped before the close is a trade, not a close. Some indices stamp the final print early.
            end = xc.get_calendar(code, start=day - pd.Timedelta(days=10), end=day).session_close(day)
            if stamp < end - pd.Timedelta(minutes=35):
                raise ValueError(f"no confirmed close for {day:%Y-%m-%d}")
            s[day] = float(meta["regularMarketPrice"])
            continue
        price = meta.get("previousClose")
        r = chart(symbol, "1mo")
        times = pd.to_datetime(np.array(r["timestamp"], dtype="int64"), unit="s", utc=True).tz_convert(zone)
        bars = pd.Series(r["indicators"]["quote"][0]["close"], index=times.tz_localize(None), dtype=float).dropna()
        days = bars.index.normalize()
        earlier = days[days < last]
        own = bars[days == day]
        old = s[s.index < day].iloc[-LOOKBACK:]
        if (not price or not len(own) or day != earlier.max() or abs(price / own.iloc[-1] - 1) > MATCH
                or (abs(old / price - 1) < 1e-5).any()):
            raise ValueError(f"no confirmed close for {day:%Y-%m-%d}")
        s[day] = float(price)
    return s.sort_index()


def closes(symbol, shut, zone, now=None, code=None):
    """Completed daily closes. Drops today's bar until the local close has passed; fills or refuses blank sessions."""
    r = json.loads(fetch(YAHOO.format(urllib.parse.quote(symbol)), headers=UA))["chart"]["result"][0]
    now = (now or datetime.now(timezone.utc))
    dates = pd.to_datetime(np.array(r["timestamp"], dtype="int64"), unit="s", utc=True).tz_convert(zone)
    s = pd.Series(r["indicators"]["quote"][0]["close"], index=dates.tz_localize(None).normalize(), dtype=float)
    listed = s.index.unique()
    s = s[s > 0].dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    local = pd.Timestamp(now).tz_convert(zone)
    if local.strftime("%H:%M") < shut:
        s = s[s.index < local.tz_localize(None).normalize()]
    if code:
        due = expected_session(code, shut, zone, now)
        recent = sessions(code, due - pd.Timedelta(days=30), due)[-LOOKBACK:]
        blank = [d for d in recent if d in listed and d not in s.index]
        if blank:
            s = fill_blanks(s, blank, symbol, zone, code)
    return s


def sessions(code, start, end):
    """Exchange sessions, or plain weekdays where the holidays are not published yet (Mumbai's 2027 list).

    A weekday that turns out to be a holiday only withholds that market for a day; it never passes an old close.
    """
    try:
        return xc.get_calendar(code, start=start, end=end).sessions
    except ValueError:
        return pd.bdate_range(start, end)


def expected_session(code, shut, zone, now=None):
    """Last session of the exchange whose close, plus the same buffer closes() uses, has passed."""
    local = pd.Timestamp(now or datetime.now(timezone.utc)).tz_convert(zone)
    day = local.tz_localize(None).normalize()
    if local.strftime("%H:%M") < shut:
        day -= pd.Timedelta(days=1)
    days = sessions(code, day - pd.Timedelta(days=30), day)
    return days[days <= day][-1]


def next_due(code, shut, zone, last):
    """UTC time at which the session after `last` is complete, so readers can tell when these closes expire."""
    days = sessions(code, last, last + pd.Timedelta(days=15))
    day = days[days > last][0]
    return pd.Timestamp(f"{day:%Y-%m-%d} {shut}", tz=zone).tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ")


def fed_direction(dff, index):
    """+1 if the last policy move of 0.15 points or more over 60 calendar days was up, -1 if down, known a day later."""
    d = dff.rolling(5).median()
    chg = d - d.shift(60)
    sign = pd.Series(np.where(chg >= .15, 1., np.where(chg <= -.15, -1., np.nan)), index=dff.index).ffill()
    sign.index = sign.index + pd.Timedelta(days=1)
    return sign.reindex(index, method="ffill")


def setups(s):
    """Boolean series per setup, each using only closes up to that day."""
    r = lambda k: s / s.shift(k) - 1
    high = s.rolling(252).max()
    draw = s / high - 1
    out = {"Up 5% or more in three sessions": r(3) >= .05,
           "Up 10% or more in five sessions": r(5) >= .10,
           "Down 5% or more in three sessions": r(3) <= -.05}
    # A fall of 10% from the 52-week high, then the first close that recovers half of it.
    half, peak, low = np.zeros(len(s), bool), np.nan, np.nan
    armed = False
    for i, (x, h) in enumerate(zip(s.to_numpy(), high.to_numpy())):
        if not np.isfinite(h):
            continue
        if not armed and x / h - 1 <= -.10:
            armed, peak, low = True, h, x
        elif armed:
            low = min(low, x)
            if x >= (peak + low) / 2:
                half[i], armed = True, False
    out["Fell 10% from the high, then won back half"] = pd.Series(half, s.index)
    out["Won back the 200-day average after 20 or more sessions below it"] = (
        (s > s.rolling(200).mean()) & ((s < s.rolling(200).mean()).shift(1).rolling(20).sum() == 20))
    out["First 52-week high in at least 60 sessions"] = (draw == 0) & ((draw < 0).shift(1).rolling(60).sum() == 60)
    # Calendar setups, dated on the last session of the month. The current month never counts as finished.
    ends = s.groupby(s.index.to_period("M")).tail(1)[:-1]
    m = ends.pct_change()
    red = (m < 0) & (m.shift(1) < 0) & (m.shift(2) < 0) & (m.index.month == 11)
    out["September, October and November all down"] = red.reindex(s.index, fill_value=False)
    return out


def first_cases(flag, gap=GAP):
    out, last = [], -10**9
    for i in np.flatnonzero(flag.fillna(False).to_numpy()):
        if i - last > gap:
            out.append(int(i))
        last = i
    return out


def outcome(x, i, n):
    return x[i + n] / x[i] - 1 if i + n < len(x) else None


def summarise(x, cases, start):
    res = {}
    for name, n in HORIZONS.items():
        v = [outcome(x, i, n) for i in cases]
        v = [a for a in v if a is not None]
        base = x[start + n:] / x[start:len(x) - n] - 1
        res[name] = {"n": len(v), "up": int(sum(a > 0 for a in v)),
                     "median": round(float(np.median(v)) * 100, 1) if v else None,
                     "usual_up": round(float((base > 0).mean()) * 100) if len(base) else None,
                     "usual_median": round(float(np.median(base)) * 100, 1) if len(base) else None}
    worst = [x[i:i + 64].min() / x[i] - 1 for i in cases if i + 63 < len(x)]
    res["worst_3m"] = {"median": round(float(np.median(worst)) * 100, 1) if worst else None,
                       "max": round(float(min(worst)) * 100, 1) if worst else None}
    return res


def study(name, s, dff):
    # Indicators use older closes; cases and the ordinary-day comparison both start in 1950.
    start = max(int(s.index.searchsorted(pd.Timestamp(START))), min(252, len(s) - 1))
    x, fed, rows = s.to_numpy(), fed_direction(dff, s.index).to_numpy(), []
    for rule, flag in setups(s).items():
        cases = [i for i in first_cases(flag) if i >= start]
        hit = np.flatnonzero(flag.fillna(False).to_numpy())
        live = bool(len(hit)) and len(s) - 1 - int(hit[-1]) < RECENT
        # "September to November" stays relevant through December.
        if rule.startswith("September") and len(hit):
            live = s.index[hit[-1]].year == s.index[-1].year and s.index[-1].month == 12
        done = [i for i in cases if not (live and cases and i == cases[-1])]
        hikes = [i for i in done if fed[i] == 1]
        rows.append({"market": name, "setup": rule, "live": live,
                     "last_trigger": str(s.index[hit[-1]].date()) if len(hit) else None,
                     "cases": [str(s.index[i].date()) for i in done], "all": summarise(x, done, start),
                     "fed_hiking": {"cases": [str(s.index[i].date()) for i in hikes],
                                    **summarise(x, hikes, start)}})
    return rows


def pct(v):
    return "n/a" if v is None else f"{v:+.1f}%"


def text(rows, meta):
    out = [f"EQUITY EVENT ANALOGS — built {meta['built_sgt']} SGT, computed by the desk from daily closes since 1950 or "
           "the start of each index",
           "Price change only, no dividends. A new case needs 63 sessions without the setup. Usual = every day in the "
           "same history. Under five finished cases is an anecdote. Descriptive, not tested out of sample; never moves p."]
    if meta["failed"]:
        out.append("NOT AVAILABLE: " + "; ".join(meta["failed"]))
    live = [r for r in rows if r["live"]]
    out.append(f"Live now: {len(live)} of {len(rows)} market and setup pairs")
    for r in live:
        a, h = r["all"], r["fed_hiking"]
        out.append(f"\n{r['market']} · {r['setup']} · last {r['last_trigger']} · closes to "
                   f"{meta['asof'][r['market']]} · next close due {meta['next_due'][r['market']]}")
        for label, d in (("All cases", a), ("Fed's last move was a hike", h)):
            bits = [f"{k} {d[k]['up']}/{d[k]['n']} up, median {pct(d[k]['median'])} (usual {d[k]['usual_up']}% up, "
                    f"{pct(d[k]['usual_median'])})" for k in HORIZONS if d[k]["n"]]
            tag = " [anecdote]" if max(d[k]["n"] for k in HORIZONS) < MIN_COUNT else ""
            out.append(f"  {label}{tag}: " + ("; ".join(bits) if bits else "no finished case"))
        if a["worst_3m"]["median"] is not None:
            out.append(f"  Worst close in the next 3m: median {pct(a['worst_3m']['median'])}, "
                       f"worst {pct(a['worst_3m']['max'])}")
        out.append("  Dates: " + ", ".join(r["cases"][-12:]) + (f" (last 12 of {len(r['cases'])})"
                                                                if len(r["cases"]) > 12 else ""))
    return "\n".join(out) + "\n"


def build():
    raw = fetch(FRED).decode().splitlines()[1:]
    pairs = [ln.split(",") for ln in raw if re.match(r"\d{4}-\d\d-\d\d,-?[\d.]+$", ln)]
    dff = pd.Series([float(b) for _, b in pairs], index=pd.to_datetime([a for a, _ in pairs]))
    rows, asof, due_next, failed = [], {}, {}, []
    for name, (symbol, _, shut, zone, code) in MARKETS.items():
        try:
            s = closes(symbol, shut, zone, code=code)
            if len(s) < 1000:
                raise ValueError("short history")
            due = expected_session(code, shut, zone)
            if s.index[-1] < due:  # An old history would keep an old setup "live".
                failed.append(f"{name} (stale: last close {s.index[-1]:%Y-%m-%d}, due {due:%Y-%m-%d})")
                continue
            found = study(name, s, dff)
            due_next[name] = next_due(code, shut, zone, s.index[-1])
            asof[name] = str(s.index[-1].date())
            rows += found
        except Exception as e:  # One market must not cost the others; it is named in the output.
            failed.append(f"{name} ({e if str(e).startswith('no confirmed close') else type(e).__name__})")
    if "SPX" not in asof:
        raise SystemExit("S&P 500 closes missing or stale; nothing published")
    now = datetime.now(timezone.utc)
    meta = {"built_utc": now.strftime("%Y-%m-%dT%H:%MZ"),
            "built_sgt": (now + timedelta(hours=8)).strftime("%a %d %b %Y %H:%M"),
            "asof": asof, "next_due": due_next, "fed_funds_to": str(dff.index[-1].date()), "failed": failed}
    return {"meta": meta, "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = Path(ap.parse_args().out)
    data = build()
    out.mkdir(parents=True, exist_ok=True)
    (out / "event_analogs.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    (out / "event_analogs.txt").write_text(text(data["rows"], data["meta"]), encoding="utf-8")
    print(text(data["rows"], data["meta"]))


if __name__ == "__main__":
    main()
