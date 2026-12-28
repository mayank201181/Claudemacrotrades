"""Private inputs for Movers history. Only fixed descriptions, dates and counts leave the job."""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

import numpy as np

from . import core, moves, moves_extremes as extremes, moves_feeds as feeds, moves_rolls


@dataclass
class Line:
    series: core.Series
    calendar: str
    loose: bool
    doubt: set[str]
    quarantine: set[str]
    rolls: set[str]
    source: list[str]
    chart: str | None
    chart_first: str | None = None
    chart_last: str | None = None
    # Private inputs for replaying joins before later overlap or volume was known.
    extensions: list = field(default_factory=list)
    front: tuple | None = None
    cuts: tuple = ()
    floor: str | None = None


# Never echo an upstream source note, URL, finding or exception in a public file.
_SOURCES = {
    "Dukascopy bid, NY 17:00": "Dukascopy, 17:00 New York",
    "Yahoo hourly, NY 17:00": "Yahoo hourly, 17:00 New York",
    "Fed H.10 · noon NY": "Fed H.10, noon New York",
    "DTCC SDR 5Y median": "DTCC swap trades", "DTCC public CFTC Part 43": "DTCC swap trades",
    "Same-date USD legs, NY 17:00": "Dollar pairs at 17:00 New York",
    "Bank Negara Malaysia · traded MGS": "Bank Negara Malaysia traded yields",
    **{name: name for name in (
        "ECB reference fixing", "Fed H.15 via FRED", "Cboe", "Stooq", "FRED", "ECB", "ECB AAA spot curve", "Japan MoF",
        "Bundesbank", "Bank of England", "RBA", "US Treasury", "Bank of Canada", "ChinaBond", "Sveriges Riksbank",
        "Norges Bank", "MNB BIRS fixing", "SNB", "Bank of Italy", "Bank Negara Malaysia", "MAS", "AsianBondsOnline",
        "Taipei Exchange (TPEx)", "China Securities Index", "HKGB Closing Reference Pricings", "Philippine Stock Exchange",
        "Yahoo Finance", "Yahoo Finance Japan", "Hang Seng Indexes", "DTCC + US Treasury")},
}
_LME = {"LME" + k.upper(): k for k in feeds.METALS}
_DECEMBER = dict(CLZ="NYM", BZZ="NYM", ZQZ="CBT")
_DATED = _DECEMBER | {k: venue for k, (venue, _, _) in moves.FUTURES.items()
                      if k not in extremes.FRONTS and k not in moves.SGX}
_CHARTS = {"US2s10s": "US2Y10Y", "US5s30s": "US5Y30Y"}
_SLOPES = {f"{cc}{a}s{b}s" for cc, pairs in moves.SLOPES.items() for a, b in pairs}


def _day(d):
    day = date.fromisoformat(str(d))
    return f"{day.day} {day:%b %Y}"


def _description(meta, start, stop):
    """Only describe the portion actually used in this line."""
    primary = _SOURCES.get(meta.get("source"), "History closes")
    first = meta.get("primary_first")
    if meta.get("prefix_last") and first and str(start) < first:
        before = _SOURCES.get(meta.get("prefix"), "Earlier History source")
        return before if str(stop) < first else f"{before} before {_day(first)}, then {primary}"
    return primary


def _issues(line, meta, through=None):
    bad = moves.doubts(meta)
    held = moves.quarantined(meta)
    line.doubt.update(d for d in bad if through is None or d <= through)
    line.quarantine.update(d for d in held if through is None or d <= through)


def _legs(line, ids, history, *, fx=False):
    """Include each leg's disputed dates and any source change within the shared period."""
    s = line.series
    changed = {}
    for k in ids:
        meta = history[k][0]
        _issues(line, meta)
        if meta.get("prefix_last") and str(s.d[0]) <= meta["prefix_last"]:
            name = f"{k[:3]}/{k[3:]}" if fx else k.split("_")[-1]
            changed.setdefault(_description(meta, s.d[0], s.d[-1]), []).append(name)
    for description, names in changed.items():
        line.source.append(f"{', '.join(names)} {'uses' if len(names) == 1 else 'use'} {description}.")


def _caption(row, s):
    sid, title = row["id"], row["name"]
    if sid in moves.FUNDS or sid in moves.MORE_VOLS:
        return "Yahoo adjusted closes"
    if sid in moves.MORE_OAS:
        return "FRED credit spreads"
    if sid in _LME:
        return "LME three-month prices from Westmetall"
    if sid in _DECEMBER:
        return "Yahoo, this December contract only"
    if sid in {"IRZ", "BBZ"}:
        return "ASX, this December contract only"
    if sid in moves.FUTURES:
        return "SGX, one listed contract" if sid in moves.SGX else "Yahoo, one listed contract"
    if sid.split("-")[0] in feeds.EUREX:
        return "Eurex settlement changes"
    if sid in {"YT", "XT", "XT-YT"}:
        return "ASX settlement changes"
    if sid.startswith("KTB"):
        return "Bank of Korea"
    if sid == "CH10YS":
        return "Swiss National Bank"
    if sid == "V2TX":
        return "STOXX"
    if sid == "EU10YALL":
        return "ECB yield curves"
    if row.get("contract") == "late trades":
        return "DTCC trades less Treasury yields" if sid == "USD5YSPREAD" else "DTCC late trades"
    if sid in {"SG2Y", "SG5Y", "SG10Y", "SG30Y", "SG2s10s"}:
        return "MAS yields"
    if title.endswith("curve"):
        return "Asian Development Bank" if sid[:2] in feeds.SLOPES else "Same-day government yields"
    return _description(s.meta, s.d[0], s.d[-1])


def _prefixes(history, older):
    """Find the winning long History ids, including both legs of yield spreads and slopes."""
    paths, keys = dict(older), {}
    # Same tie order as moves.long_histories and extremes.longest. Only aliases need a date comparison.
    names = moves.universe() | {"CRV_AU_GOV_3Y": ("Bonds", "Australia 3Y yield")}
    for sid, (_, title) in names.items():
        if sid not in history or not len(history[sid][1]):
            continue
        try:
            if sid == "CRV_AU_GOV_3Y":
                paths[title] = extremes.line(core.Series(*history[sid]))
            if title not in paths or not len(paths[title][0]):
                continue
            if title in keys:
                incumbent = extremes.line(core.Series(*history[keys[title][0]]))
                if len(incumbent[0]) and incumbent[0][0] == paths[title][0][0]:
                    continue
            keys[title] = (sid,)
        except (KeyError, ValueError, TypeError, IndexError):
            continue
    # Some locally built curves do not appear in moves.slopes (e.g. Australian 3s10s).
    pairs = moves.SLOPES | {k: ((2, 10),) for k in (*feeds.SLOPES, "KR", "SG")}
    pairs["AU"] = (*pairs["AU"], (3, 10))
    for cc, tenors in pairs.items():
        for a, b in tenors:
            title = f"{moves.COUNTRY[cc]} {a}s{b}s curve"
            ids = (f"CRV_{cc}_GOV_{b}Y", f"CRV_{cc}_GOV_{a}Y")
            if not all(k in history for k in ids):
                continue
            if title not in paths:
                try:
                    long, short = (extremes.line(core.Series(*history[k])) for k in ids)
                except (KeyError, ValueError, TypeError, IndexError):
                    continue
                days, i, j = np.intersect1d(long[0], short[0], return_indices=True)
                if not len(days):
                    continue
                paths[title] = extremes.unbroken(days, long[1][i] - short[1][j])
            keys[title] = ids
    bund = keys.get("Germany 10Y yield", ())
    for country in ("France", "Italy", "Spain"):
        title = f"{country}-Germany 10Y spread"
        if title in paths:
            keys[title] = keys.get(f"{country} 10Y yield", ()) + bund
    return paths, keys


def _extend(line, earlier, unit):
    """Keep the row's exact tape and native units. Set older closes level on the overlap only."""
    s = line.series
    if earlier is None or not len(earlier[0]) or earlier[0][0] >= s.d[0]:
        return False
    line.extensions.append(earlier)
    scale = 100.0 if unit == "bp" and s.meta.get("unit") == "%" else 1.0
    own = s.d, s.c * scale
    joined = extremes.continued(own, earlier, unit == "%")
    if joined is own:
        line.source.append("The older source did not agree on enough shared dates.")
        return False
    # Do not let a negative historical price change the unit of the current row.
    days, prices = joined
    line.series = core.Series(s.meta, days, np.r_[prices[:-s.n] / scale, s.c])
    return True


def _future(line, front, key, meta, root, *, known=None):
    """Join on one shared date: a commodity's calendar spread can change even within the overlap.

    history.sources._switch marks the FIRST day on the new delivery after two differing and at least
    three matching full bars. It checks only a still-listed contract, so older switches come from the
    exchange's expiry rule (moves_rolls). Neither infers a switch from a price jump.
    """
    own = line.series
    if front is None or not len(front[0]) or front[0][0] >= own.d[0]:
        return
    days, prices = front
    if known is None:
        known = moves_rolls.switches(root, days)
        line.front = front, key, meta, known
    _, i, j = np.intersect1d(days, own.d[:-1], return_indices=True)
    excluded = line.doubt | line.quarantine
    ok = (prices[i] > 0) & (own.c[j] > 0) & ~np.isin(days[i], np.array(sorted(excluded), "datetime64[D]"))
    if not np.any(ok):
        line.source.append("No shared close with the front month.")
        return
    # Start the single-contract tail at its latest run of matches. When today's most traded delivery
    # differs from the front, switch using a same-day ratio on the last shared close before today.
    i, j = i[ok], j[ok]
    at = len(i) - 1
    same = np.isclose(prices[i], own.c[j], rtol=1e-6, atol=0)
    while at and same[at] and same[at - 1] and i[at] - i[at - 1] == j[at] - j[at - 1] == 1:
        at -= 1
    a, b = int(i[at]), int(j[at])
    seam = str(days[a])
    line.series = core.Series(own.meta, np.r_[days[:a], own.d[b:]],
                              np.r_[prices[:a] * (own.c[b] / prices[a]), own.c[b:]])
    line.chart = key
    line.rolls = {d for d in known | set(meta.get("_rolls", ())) if str(days[0]) < d <= seam}
    line.source = [f"Front month through {_day(seam)}, then one contract. The chart uses the front month.",
                   "Each day the front month changed contract is left out." if known else
                   "Only confirmed rolls are removed. Unverified rolls may remain." if line.rolls else
                   "Rolls are not removed because the dates are unknown."]


def _line(row, captured, history, paths, keys):
    s, cal, loose, doubt = captured
    sid, title = row["id"], row["name"]
    key = _CHARTS.get(sid, sid)
    line = Line(s, cal, loose, set(doubt), set(), set(), [_caption(row, s) + "."], key if key in history else None)
    _issues(line, s.meta)
    if sid in moves.FUTURES:
        line.chart = None
        key = extremes.FRONTS.get(sid)
        if key in history:
            _issues(line, history[key][0])
            _future(line, paths.get(key), key, history[key][0], sid)
        return line
    if sid in _DECEMBER or sid in {"IRZ", "BBZ"}:
        line.chart = None
        return line
    if line.chart and (sid in moves.FUNDS or sid in moves.MORE_VOLS):
        # The chart must show the same fund or volatility index, never its underlying or a related contract.
        meta = history[line.chart][0]
        if meta.get("symbol", sid) not in (sid, "^" + sid):
            line.chart = None
            return line
    if sid in history:
        _issues(line, history[sid][0])
    powers = moves.DXY if sid == "DXY" else moves.dollar_legs(sid) if row["group"] == "FX crosses" else None
    if powers and powers.keys() <= history.keys():
        # moves.basket already made the longest synchronous tape. Never prepend a different index or direct cross.
        line.source = ["Built from the dollar pairs on shared dates."]
        _legs(line, powers, history, fx=True)
        if sid == "DXY" and line.chart:
            line.source.append("The chart uses the published dollar index.")
        return line
    if sid in moves.FUNDS:
        if line.chart:
            line.source.append("The chart shows prices before dividend adjustments.")
        return line
    if sid == "USD5YSPREAD":
        for k in ("USD5YSOFR", "CRV_US_GOV_5Y"):
            if k in history:
                _issues(line, history[k][0])
    ids = keys.get(title, ())
    if sid in _SLOPES:
        _legs(line, ids, history)
    if len(ids) == 1 and not line.chart:
        line.chart = ids[0]
        if sid.split("-")[0] in feeds.EUREX or sid in {"YT", "XT"}:
            line.source.append("The chart shows the cash yield.")
    if _extend(line, paths.get(title), row["unit"]):
        before = str(line.series.d[-s.n - 1])
        notes = set()
        for k in ids:
            meta = history[k][0]
            _issues(line, meta, before)
            notes.add(_description(meta, line.series.d[0], before))
        prior = " and ".join(sorted(notes)) or "History closes"
        line.source.insert(0, f"Before {_day(s.d[0])}, {prior}.")
    elif row.get("contract") == "late trades" and not ids:
        line.source.append("Only recent reports are available for this tenor.")
    elif sid == "SET" and sid in history and len(history[sid][1]):
        first = history[sid][1][0]
        if str(s.d[0]) < str(first):
            line.source.insert(0, f"Before {_day(first)}, Yahoo prices at 16:30 Bangkok.")
    return line


def _yahoo(row, line, read):
    """An explicit period retains daily resolution. range=max can silently downsample to monthly."""
    sid = row["id"]
    adjusted = sid not in _DATED
    if adjusted:
        symbol = "^" + sid if sid in moves.MORE_VOLS else sid
    else:
        ticker = row["contract"].split(",")[0]
        month = "" if sid in _DECEMBER else f"[{moves.FUTURES[sid][1]}]"
        if not re.fullmatch(sid + month + r"\d{2}", ticker):
            raise ValueError("Unexpected delivery")
        symbol = ticker + "." + _DATED[sid]
    # The last session is always taken from the edition (including any late settlement).
    end = int(datetime.fromisoformat(row["last"]).replace(tzinfo=timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}"
           f"?period1=0&period2={end}&interval=1d&includeAdjustedClose=true")
    result = json.loads(read(url))["chart"]["result"][0]
    meta = result["meta"]
    if meta["symbol"] != symbol or meta["dataGranularity"] != "1d":
        raise ValueError("Unexpected Yahoo daily series")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    fields = result["indicators"]
    values = fields["adjclose"][0]["adjclose"] if adjusted else fields["quote"][0]["close"]
    prices = {}
    for stamp, close in zip(result["timestamp"], values, strict=True):
        day = datetime.fromtimestamp(stamp, zone)
        if (not adjusted and day.hour >= 18) or close is None or not np.isfinite(close):
            continue
        d = day.date().isoformat()
        if d < row["last"] and day.weekday() < 5:
            prices[d] = -100 * close if sid == "ZQZ" else close
    days = sorted(prices)
    if not days:
        raise ValueError("Empty daily history")
    earlier = np.array(days, dtype="datetime64[D]"), np.array([prices[d] for d in days])
    if _extend(line, earlier, row["unit"]) and not adjusted:
        line.source.append("Trading can be thin early in the contract.")


def _westmetall(row, line, read):
    """Start at the most recent missing year, retaining every successfully loaded year."""
    s = line.series
    prices = {}
    for year in range(s.d[0].astype(object).year - 1, 1979, -1):
        try:
            part = feeds.lme_year(_LME[row["id"]], year, read)
        except Exception:  # noqa: BLE001 - keep the available years
            line.source.append("Earlier Westmetall prices did not load.")
            break
        if not part:
            break
        prices.update(part)
    if prices:
        past = sorted(prices)
        line.series = core.Series(s.meta, np.r_[np.array(past, dtype="datetime64[D]"), s.d],
                                  np.r_[[prices[d] for d in past], s.c])


def _chart_dates(line, history):
    """A cross, yield or newly admitted market can have a shorter chart than the derived line."""
    if line.chart:
        _, days, closes = history[line.chart]
        valid = np.flatnonzero(np.isfinite(np.asarray(closes, dtype=float)))
        if len(valid):
            first, last = (date.fromisoformat(str(days[i])).isoformat() for i in (valid[0], valid[-1]))
            if first <= str(line.series.d[-1]):
                line.chart_first, line.chart_last = first, last
                return
        line.chart = None


def prepare(rows, captured, history, older, *, fetch=None, seconds=55):
    """Use the winning row's own tape. No third-party failure can remove another market's history."""
    paths, keys = _prefixes(history, older)
    lines = {}
    extra = []
    for row in rows:
        sid = row["id"]
        if id(row) not in captured:
            continue
        try:
            line = _line(row, captured[id(row)], history, paths, keys)
            _chart_dates(line, history)
        except Exception:  # noqa: BLE001 - a failure here must not cost the edition
            s, cal, loose, doubt = captured[id(row)]
            line = Line(s, cal, loose, set(doubt), set(), set(), ["Earlier history did not load."], None)
        lines[sid] = line
        if sid in _LME or sid in moves.FUNDS or sid in moves.MORE_VOLS or sid in _DATED:
            extra.append((row, line))

    until = time.monotonic() + seconds

    def read(url):
        left = until - time.monotonic()
        if left <= 0:
            raise TimeoutError
        return (fetch or feeds.fetch)(url, timeout=min(8, left), waits=(0,))

    def supplement(item):
        row, line = item
        try:
            (_westmetall if row["id"] in _LME else _yahoo)(row, line, read)
        except Exception:  # noqa: BLE001 - never log the response or private values
            line.source.append("Earlier daily prices did not load.")
        # Two of the six additional indices also have an earlier Cboe archive in History.
        sid = row["id"]
        if sid in moves.MORE_VOLS and line.chart and history[sid][0].get("source") == "Cboe":
            try:
                start = line.series.d[0]
                earlier = extremes.line(core.Series(*history[sid]))
                if _extend(line, earlier, row["unit"]):
                    line.source.insert(0, f"Before {_day(start)}, Cboe closes.")
            except (KeyError, ValueError, TypeError, IndexError):
                line.source.append("Earlier Cboe data did not load.")

    if extra:
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(supplement, extra))
    return lines
