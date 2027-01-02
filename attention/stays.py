"""How long a market has sat near its 52-week low or high, how rare that is, and what else it shows (owner's asks,
26 Dec 2026, study C23 in research/c23).

His counting rule: a stay starts at the first close in the bottom (top) tenth of the past 252 closes and ends only after
three closes in a row more than half an average daily range beyond that tenth. One or two such closes leave it running.
One stay is one case, however long it lasts. Past stays split in two at today's day count N: those that ended before
day N, and those that reached it. What followed the second group is measured from its first close in the tenth on or
after day N. It is shown only where at least four in five past stays ended sooner (his yes, 26 Dec 2026, 20:00 SGT).

Past stays come from stays_history.json.gz, a frozen export of C23 with changes only, no price levels. Closes since
then come from stays_feed. Runs last, on the written desk file: row["plain"] is one short paragraph for the page and
the writers, row["stay"] the opened details. It describes and never says which way a market goes. A fault leaves the
edition as it was. Standard library only.
"""
from base64 import b64decode
from bisect import bisect_right
from collections import Counter
from datetime import date, timedelta
import gzip
import json
from pathlib import Path
import re
from statistics import fmean, median, quantiles

from . import stays_feed
from .place import _fx, _key, _names
from .score import write_report

HISTORY = Path(__file__).with_name("stays_history.json.gz")
CFTC = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/cftc-data/cftc.json"
ANALOGS = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/analogs-data/assets/"
WINDOW, ZONE, MARGIN, ATR = 252, .10, .5, 14
SHARE = .8                  # his yes, 26 Dec 2026
SIGN = {"low": 1, "high": -1}
MONTH = 21                  # sessions: the study looked at positioning and season in stays at least this old
EPS = 1e-12
STALE = 4                   # calendar days a close may lag the edition
NAMES = {"SILVER_FUT": "Silver", "GOLD_FUT": "Gold", "XAGUSD": "Spot silver", "XAUUSD": "Spot gold", "COPPER": "Copper",
         "BRENT": "Brent", "NATGAS": "Natural gas", "DXY": "The dollar index (DXY)", "SPX": "The S&P 500",
         "NDX": "The Nasdaq 100", "RTY": "The Russell 2000", "N225": "The Nikkei 225"}
CCY = {"USD": "dollar", "EUR": "euro", "JPY": "yen", "GBP": "pound", "AUD": "Australian dollar",
       "NZD": "New Zealand dollar", "CAD": "Canadian dollar", "CHF": "Swiss franc", "NOK": "Norwegian krone",
       "SEK": "Swedish krona", "CNH": "offshore yuan", "SGD": "Singapore dollar", "KRW": "won", "INR": "rupee",
       "TWD": "Taiwan dollar", "THB": "baht", "MXN": "Mexican peso", "BRL": "real", "ZAR": "rand", "PHP": "Philippine peso"}
# Market: (CFTC row, 1 or -1 where the future is quoted the other way round, its name).
POSITIONS = {
    **{f"{c}USD": (c, 1, CCY[c]) for c in ("EUR", "GBP", "AUD", "NZD")},
    **{f"USD{c}": (c, -1, CCY[c]) for c in ("JPY", "CAD", "CHF", "MXN", "BRL", "ZAR")},
    "DXY": ("DXY", 1, "dollar index"), "WTI": ("WTI", 1, "WTI"), "USO": ("WTI", 1, "WTI"), "BRENT": ("BRENT", 1, "Brent"),
    "NATGAS": ("NATGAS", 1, "natural gas"), **{k: ("GOLD", 1, "gold") for k in ("GOLD_FUT", "XAUUSD", "GLD")},
    **{k: ("SILVER", 1, "silver") for k in ("SILVER_FUT", "XAGUSD")},
    **{k: ("COPPER", 1, "copper") for k in ("COPPER", "CPER")}, "SPX": ("SPX", 1, "S&P 500"), "NDX": ("NDX", 1, "Nasdaq 100"),
    **{k: ("RTY", 1, "Russell 2000") for k in ("RTY", "IWM")}, "N225": ("NKY", 1, "Nikkei"), "VIX": ("VIX", 1, "VIX"),
    "EEM": ("MSEM", 1, "MSCI EM"), "EFA": ("MSEAFE", 1, "MSCI EAFE"), "US2Y": ("UST2", -1, "2-year Treasury"),
    "US5Y": ("UST5", -1, "5-year Treasury"), "US10Y": ("UST10", -1, "10-year Treasury"),
    "US30Y": ("BOND", -1, "Treasury bond"), "TLT": ("BOND", 1, "Treasury bond")}
METALS = ("GOLD_FUT", "XAUUSD", "SILVER_FUT", "XAGUSD", "COPPER")
VIX, DOLLAR = {"a": "above", "b": "below", "x": "cross", "n": "none"}, {"a": "above", "b": "below", "x": "cross", "n": "none"}
CURVE = {"i": "inv.", "f": "flat", "s": "steep", "n": "none"}


# ---- counting ----

def track(bars, ratio, seeds=None):
    """Every stay in a set of daily bars: {side: [stay]}, a stay as {start, last, ended, day, out, away} by index.

    ``seeds`` holds the study's own running stay at its cut, {"cut": its date, side: (start date, "1" or "0" per session)}. It
    replaces what these bars say up to that date, because a hair's difference between two sources can move a count.
    """
    days, close, high, low = bars
    n, inside, beyond = len(days), [None] * len(days), [None] * len(days)
    move = [0] + [abs(close[i] - close[i-1]) for i in range(1, n)]
    wide = [None] * n
    if high:
        for i in range(1, n):
            if low[i] < high[i] and low[i] <= close[i] <= high[i]:
                wide[i] = max(high[i], close[i-1]) - min(low[i], close[i-1])
    for i in range(WINDOW - 1, n):
        year = close[i-WINDOW+1:i+1]
        lo, width = min(year), max(year) - min(year)
        if width <= 0:
            continue
        spans = wide[i-ATR+1:i+1]
        atr = fmean(spans) if None not in spans else ratio * fmean(move[i-ATR+1:i+1])
        at = (close[i] - lo) / width
        gap = {"low": at, "high": 1 - at}
        inside[i] = {s: g <= ZONE + EPS for s, g in gap.items()}
        beyond[i] = {s: g > ZONE + MARGIN * atr / width + EPS for s, g in gap.items()}
    found = {}
    for side in SIGN:
        stays, now, away, first = [], None, 0, 0
        seed = (seeds or {}).get(side)
        if seeds:
            first = bisect_right(days, seeds["cut"])
        if seed:                # the study lists a market only when its last close was in the zone
            start, marks = seed
            now = dict(start=start, last=days[first-1], day=len(marks), out=marks.count("0"), z=marks)
        elif seeds:
            now = _open(side, inside, beyond, days, first)
            away = now.pop("away") if now else 0
        for i in range(max(first, WINDOW - 1), n):
            if inside[i] is None:
                now, away = None, 0
                continue
            hit = inside[i][side]
            if now is None:
                if not hit:
                    continue
                now = dict(start=days[i], last=days[i], day=0, out=0, z="")
            now["day"] += 1
            now["z"] += "1" if hit else "0"
            if hit:
                now["last"], away = days[i], 0
            else:
                now["out"] += 1
                away = away + 1 if beyond[i][side] else 0
                if away == 3:
                    z = now["z"].rstrip("0")
                    stays.append(dict(start=now["start"], last=now["last"], ended=days[i], day=len(z), out=z.count("0"), z=z))
                    now, away = None, 0
        found[side] = dict(finished=stays, now=dict(now, away=away) if now else None)
    return found


def _open(side, inside, beyond, days, end):
    """The stay these bars alone show as running before ``end``, for a market the study did not flag at its cut."""
    now, away = None, 0
    for i in range(WINDOW - 1, end):
        if inside[i] is None:
            now, away = None, 0
        elif inside[i][side]:
            now = now or dict(start=days[i], day=0, out=0, z="")
            now.update(last=days[i], day=now["day"] + 1, z=now["z"] + "1")
            away = 0
        elif now:
            now.update(day=now["day"] + 1, out=now["out"] + 1, z=now["z"] + "0")
            away = away + 1 if beyond[i][side] else 0
            if away == 3:
                now, away = None, 0
    return dict(now, away=away) if now else None


def close_of(bars, stay, unit, regimes):
    """A stay that ended after the study's cut, in the shape of the frozen file."""
    days, close = bars.days, bars.close
    last, end = days.index(stay["last"]), days.index(stay["ended"])
    a = last - stay["day"] + 1      # counted back: the study's sessions before the cut can differ by a holiday
    stop = min(len(days), last + 11)
    base, bp = close[a], unit == "bp"
    move = [c - base if bp else (c - base) / base for c in close[a:stop]]
    grow = None if bp else [c / base for c in close[a:stop]]

    def between(i, j):
        if j < len(close):
            return close[j] - close[i] if bp else 100 * (close[j] / close[i] - 1)
    return dict(s=stay["start"], e=stay["last"], c=stay["ended"], n=stay["day"], out=stay["out"], b5=between(last, last + 5),
                bc=between(last, end), a5=between(end, end + 5), z=stay["z"], d=days[a:stop], a=move, q=grow,
                r=[regimes(d) for d in days[a:last+1]])


def _paths(stay, bp):
    """The frozen file keeps whole numbers: 1e5 of the start close, or tenths of a basis point.

    A fund that pays out has ``f``: its changes are on closes with payouts added back, so returns divide by those."""
    if "a" not in stay or stay.get("live"):
        return stay
    scale = 10 if bp else 1e5
    base = None if bp else [stay["f"] + v for v in stay["a"]] if "f" in stay else stay["q"]
    return dict(stay, a=[v / scale for v in stay["a"]], q=None if bp else [abs(v) / scale for v in base])


def case(stay, day, side, bp):
    """What followed a past stay from its first close in the zone on or after ``day``."""
    z = stay["z"]
    at = z.find("1", day - 1)
    if at < 0:
        return None

    def move(j):
        a = stay["a"]
        if j >= len(a) or a[j] is None or a[at] is None:
            return None
        return a[j] - a[at] if bp else 100 * (a[j] - a[at]) / stay["q"][at]
    rest = [v for j in range(at, len(z)) if (v := move(j)) is not None]
    return dict(date=stay["d"][at], days=stay["n"], d5=move(at + 5), d10=move(at + 10),
                far=(min if side == "low" else max)(rest) if rest else None, r=stay["r"][at] if at < len(stay["r"]) else "nnn")


def tally(values):
    v = [x for x in values if x is not None]
    if not v:
        return None
    up, down = [x for x in v if x > EPS], [x for x in v if x < -EPS]
    return dict(n=len(v), up=len(up), down=len(down), flat=len(v) - len(up) - len(down), med=median(v), mean=fmean(v),
                upmed=median(up) if up else None, downmed=median(down) if down else None, low=min(v), high=max(v))


def split(past, day, side, bp):
    """The two groups at day N, and how the second one's 5-session count changes two days either side."""
    reached = [s for s in past if s["n"] >= day]
    shorter = [s for s in past if s["n"] < day]
    missing = [s for s in reached if "a" not in s]
    if missing:
        raise ValueError("A long stay has no path")
    cases = sorted((c for s in reached if (c := case(s, day, side, bp))), key=lambda c: c["date"], reverse=True)
    near = []
    for other in (day - 2, day + 2):
        group = [s for s in past if s["n"] >= other]
        if other >= 1 and all("a" in s for s in group):
            count = tally(c["d5"] for s in group if (c := case(s, other, side, bp)))
            if count:
                near.append((other, count))
    return dict(shorter=len(shorter), reached=len(reached), cases=cases, near=near,
                inside=tally(s["b5"] for s in shorter), exit=tally(s["bc"] for s in shorter),
                after=tally(s["a5"] for s in shorter), h5=tally(c["d5"] for c in cases), h10=tally(c["d10"] for c in cases))


# ---- the other studies ----

def regime(series):
    """A function date -> three letters: VIX and our dollar basket against 50-day averages, and the 2s10s level.

    Above or below needs the last five closes on that side, else it has just crossed. 0 to 50 bp is flat (his bands)."""
    state = {}
    for name in ("vix", "dollar"):
        rows, sides, letters = series.get(name) or [], [], []
        for i, (day, value) in enumerate(rows):
            sides.append(value > fmean(v for _, v in rows[i-49:i+1]) if i >= 49 else None)
            five = sides[-5:]
            letters.append((day, "n" if len(five) < 5 or None in five else "a" if all(five) else "x" if any(five) else "b"))
        state[name] = letters
    state["curve"] = [(d, "i" if v < 0 else "f" if v <= 50 else "s") for d, v in series.get("curve") or []]

    def at(day):
        out = ""
        for name in ("vix", "dollar", "curve"):
            past = [(d, x) for d, x in state[name] if d <= day]
            out += past[-1][1] if past and (date.fromisoformat(day) - date.fromisoformat(past[-1][0])).days <= 7 else "n"
        return out
    at.dates = lambda day: [max((d for d, _ in state[name] if d <= day), default=None) for name in ("vix", "dollar", "curve")]
    return at


def season(table, day, side):
    row = (table or {}).get(day[5:])
    if not row or row[0] < 10:
        return None
    n, up10, med10, up20, med20 = row

    def way(up, med):
        return 1 if up >= .65 * n and med >= .25 else -1 if n - up >= .65 * n and med <= -.25 else 0
    total = way(up10, med10) + way(up20, med20)
    return dict(n=n, up10=up10, up20=up20, way=(total > 0) - (total < 0), turn=total * SIGN[side] > 0)


def crowd(market, side, doc):
    key, sign, name = POSITIONS.get(market, (None, 0, None))
    row = next((r for r in (doc or {}).get("rows", []) if r["key"] == key), None)
    group = (row or {}).get("g", {}).get("nc")
    if not group or group.get("p3y") is None:
        return None
    pct, net = group["p3y"], group["net"]
    own = pct if sign > 0 else 100 - pct
    turn = own <= 10 if side == "low" else own >= 90
    if 10 < pct < 90:
        words = f"are net {'long' if net > 0 else 'short'} {name} futures and options, more so than in {round(pct if net > 0 else 100 - pct)}% of weeks in three years"
    else:
        size = ("smallest net long" if net > 0 else "largest net short") if pct <= 10 else ("largest net long" if net > 0 else "smallest net short")
        words = f"are near their {size} in {name} futures and options in three years"
    return dict(words=words, turn=turn, date=row["d"])


def momentum(close, days):
    """Which side of its 5-day average the market closes on, since when, and its 14-day RSI."""
    above = [close[i] > fmean(close[i-4:i+1]) for i in range(len(close) - 60, len(close))]
    run = 1
    while run < len(above) and above[-run-1] == above[-1]:
        run += 1
    up = down = 0.0
    for i in range(1, len(close)):
        step, weight = close[i] - close[i-1], 1 / min(i, 14)
        up += weight * (max(step, 0) - up)
        down += weight * (max(-step, 0) - down)
    return above[-1], days[-run], run, 100 * up / (up + down) if up + down else 50.0


def last_date(spec):
    """The last close in an Analogs file: one gap in days per half byte, 15 = look it up in ``breaks``."""
    gaps = [g for byte in b64decode(spec["gaps"], validate=True) for g in (byte >> 4, byte & 15)][:spec["count"]-1]
    if len(gaps) + 1 != spec["count"] or gaps.count(15) != len(spec["breaks"]):
        raise ValueError("Analogs calendar")
    return str(date.fromisoformat(spec["start"]) + timedelta(days=sum(g for g in gaps if g < 15) + sum(spec["breaks"])))


def paths_ahead(market, fetch):
    """The Analogs tab's own default: five closest past 120-session paths, and their next 60 sessions."""
    doc = json.loads(fetch(ANALOGS + market + ".json"))
    data = doc["data"]
    refs = data["groups"]["120"]["vol"]["60"]["refs"][:5]
    moves = [data["traces"][str(r[0])]["legs"][0]["moves"]["60"] for r in refs]
    return (sum(m > 0 for m in moves), last_date(data["dates"])) if len(moves) == 5 and len(data["legs"]) == 1 else None


def company(market, side, running):
    """Who else is at the same end. For a currency pair, each of its two currencies against the others we track."""
    def same(currency, weak):
        out = []
        for other, sides in running.items():
            if _fx(other) and currency in (other[:3], other[3:]):
                end = "low" if (other[:3] == currency) == weak else "high"
                out.append((other[3:] if other[:3] == currency else other[:3], sides[end]))
        return [(c, s["day"]) for c, s in out if s], len(out)
    if _fx(market) and market not in METALS:
        weak = market[:3] if side == "low" else market[3:]
        strong = market[3:] if side == "low" else market[:3]
        return dict(weak=(weak, *same(weak, True)), strong=(strong, *same(strong, False)))
    if market in METALS:
        return dict(metals=[(m, running[m][side]["day"]) for m in METALS if m != market and running.get(m, {}).get(side)])
    return {}


# ---- words ----

def when(day, year=False):
    d = date.fromisoformat(day)
    return f"{d.day} {d:%B}" + (f" {d.year}" if year else "")


def num(value, unit, plus=True):
    text = f"{abs(value):.0f}" if unit == "bp" else f"{abs(value):.1f}"
    sign = "" if float(text) == 0 else "−" if value < 0 else "+" if plus else ""
    return sign + text + (" bp" if unit == "bp" else "%")


def times(n):
    return {1: "once", 2: "twice"}.get(n, f"{n} times")


def listing(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def name_of(market, book):
    if market in NAMES or _fx(market):
        return NAMES.get(market, market)
    name = book.get("name") or market
    return name if market in name else f"{name} ({market})"


def sentence(f):
    where = "bottom" if f["side"] == "low" else "top"
    out = f["now"]["out"]
    breaks = "without one close outside it" if not out else f"with {out} close{'s' if out > 1 else ''} outside it"
    had = f"By its close of {when(f['asof'])}, {f['name'][0].lower() + f['name'][1:] if f['name'][:4] == 'The ' else f['name']} had" if f.get("late") else f"{f['name']} has"
    text = (f"{had} spent {f['now']['day']} sessions in the {where} tenth of its 52-week range, since "
            f"{when(f['now']['start'], f['now']['start'][:4] != f['asof'][:4])}, {breaks}. ")
    n, shorter = f["n"], f["split"]["shorter"]
    text += (f"None of the {n} earlier stays since {f['since']} lasted this long." if shorter == n
             else f"{shorter} of {n} such stays since {f['since']} ended sooner.")
    if f["now"]["away"]:
        k = f["now"]["away"]
        text += f" The last {'close was' if k == 1 else 'two closes were'} clear of the zone, and three in a row would end the stay."
    c, s, mix = f["crowd"], f["season"], f["mix"]
    if c and (date.fromisoformat(f["asof"]) - date.fromisoformat(c["date"])).days > 12:     # one weekly report missed
        c = dict(c, words=f"on {when(c['date'])}, the latest report, {c['words'].replace('are ', 'were ', 1)}")
    turn = "turns " + ("up" if f["side"] == "low" else "down")
    if c and c["turn"] and s and s["turn"]:
        text += f" Speculators {c['words']} and the season {turn}" + (f": {mix['words']}." if mix else ".")
    elif c and c["turn"]:
        text += f" Speculators {c['words']}" + (f": {mix['words']}." if mix else ".")
    elif f["company"].get("weak"):
        ends = [("weak", *f["company"]["weak"]), ("strong", *f["company"]["strong"])]
        end, currency, group, total = max(ends, key=lambda e: len(e[2]) / e[3])
        if len(group) >= 3 and 2 * len(group) >= total:
            text += f" It is not only this pair: the {CCY.get(currency, currency)} is at its {end} end against {'all' if len(group) == total else f'{len(group)} of the'} {total} currencies we track."
    if s and s["turn"] and not (c and c["turn"]):
        up = f["side"] == "low"
        text += f" The season {turn}: {'up' if up else 'down'} in {s['up20'] if up else s['n'] - s['up20']} of {s['n']} years over the next 20 sessions."
    return text


def mix_of(evidence, key, year):
    """Earlier stays of a month or more in which the same combination came up."""
    rows = evidence.get(key)
    since = (evidence.get("since") or {}).get(key)
    if rows is None or not since:
        return None
    what = "that mix" if key == "both" else "that"
    years = [r[0][:4] for r in rows]
    if year - since < 10:
        words = f"{what} can be checked only since {since}, and " + (f"came up in {listing(years)}" if rows else "has not come up before")
    elif not rows:
        words = f"{what} has not come up in an earlier stay of a month or more since {since}"
    else:
        words = f"{what} has come up {'only ' if len(rows) <= 3 else ''}{times(len(rows))} before since {since}"
        words += f", in {listing(years)}" if len(rows) <= 4 else ""
    return dict(words=words, rows=rows)


def details(f):
    """The opened card, as text and one table. The page only lays it out."""
    s, unit, side, day = f["split"], f["unit"], f["side"], f["now"]["day"]
    n, down = f["n"], side == "low"
    share = round(100 * s["shorter"] / n)
    left = dict(n=s["shorter"], label=f"ended before day {day} ({share}%)", text=[])
    if s["inside"] and s["after"] and s["exit"]:
        i, a, x = s["inside"], s["after"], s["exit"]
        toward = i["up"] if down else i["down"]
        left["text"] = [
            f"First 5 sessions after the last close in the zone: {num(i['med'], unit)}, {'up' if down else 'down'} in {toward} of {i['n']}. "
            "You only know that day afterwards.",
            f"Once the exit was confirmed (third close clear of the zone), a move of {num(x['med'], unit)} had already happened. "
            f"Next 5 sessions: {num(a['med'], unit)}, up in {a['up']} of {a['n']}."]
    right = dict(n=s["reached"], label=f"reached day {day} ({100 - share}%)", text=[])

    def way(t):
        parts = [f"{t[k]} {k}" + (f" ({num(t[k + 'med'], unit)})" if t[k] else "") for k in ("up", "down")]
        return ", ".join(parts + ([f"{t['flat']} flat"] if t["flat"] else []))
    if s["h5"]:
        worst = (lambda t: num(t["low"], unit)) if down else (lambda t: num(t["high"], unit))
        end = "lowest" if down else "highest"
        bad = "worst" if down else "highest"
        right["text"] = [f"Next 5 sessions from there: {way(s['h5'])}. Average {num(s['h5']['mean'], unit)}, {bad} {worst(s['h5'])}."]
        if s["h10"]:
            right["text"].append(f"Next 10: {way(s['h10'])}. Average {num(s['h10']['mean'], unit)}, {bad} {worst(s['h10'])}.")
        far = sorted(abs(c["far"]) for c in s["cases"] if c["far"] is not None)
        beyond = "below" if down else "above"
        if len(far) >= 8:
            quarter = quantiles(far, n=4)[2]
            right["text"].append(f"The {end} close still to come before the stay ended: within {num(median(far), unit, False)} {beyond} that day in half "
                                 f"of the cases, {num(quarter, unit, False)} or more {beyond} in the worst quarter, {num(far[-1], unit, False)} at worst.")
        elif len(far) == 1:
            right["text"].append(f"The {end} close still to come before the stay ended was {num(far[0], unit, False)} {beyond} that day.")
        elif far:
            right["text"].append(f"The {end} close still to come before the stay ended was between {num(far[0], unit, False)} and {num(far[-1], unit, False)} {beyond} that day.")
    elif not s["reached"]:
        right["text"] = [f"No earlier stay lasted this long. The longest was {f['longest']['n']} sessions, from {when(f['longest']['s'], True)}."]
    note = "Sizes in brackets are medians. " if s["h5"] else ""
    if s["near"] and s["h5"]:
        note += "The 5-session count depends on the day: " + ", ".join(f"from day {d} it was {t['up']} up and {t['down']} down" for d, t in s["near"]) + "."

    other = []
    if f["crowd"]:
        other.append(["Positioning", f"Speculators {f['crowd']['words']} (CFTC, {when(f['crowd']['date'])})."])
    if f["season"]:
        t = f["season"]
        other.append(["Season", f"From {when(f['asof'])} it rose in {t['up20']} of {t['n']} years over the next 20 sessions, {t['up10']} of {t['n']} over 10."])
    if f["ahead"]:
        rose, made = f["ahead"]
        other.append(["Analogs", f"{'All' if rose == 5 else f'{rose or 'None'} of the'} 5 closest past price paths rose over the next 60 sessions"
                      + (f" (matched on {when(made)})." if made < f["asof"] else ".")])
    above, since, run, rsi = f["momentum"]
    word = "above" if above else "below"
    other.append(["Momentum", (f"First close back {word} the 5-day average on {when(since)}." if run == 1 else
                               f"{'At least ' if run >= 60 else ''}{run} closes in a row {word} the 5-day average.")
                  + f" RSI {rsi:.0f}, " + ("oversold." if rsi <= 30 else "overbought." if rsi >= 70 else "not at an extreme.")])
    co = f["company"]
    if co.get("weak"):
        def group(end):
            currency, rows, total = co[end]
            rows = sorted(rows, key=lambda r: -r[1])
            listed = ", ".join(f"{c} day {d}" for c, d in rows[:6]) + (f" and {len(rows) - 6} more" if len(rows) > 6 else "")
            return f"{CCY.get(currency, currency).capitalize()} at its {end} end against {len(rows)} of {total} currencies" + (f": {listed}." if rows else ".")
        other.append(["Company", group("weak") + " " + group("strong")])
    elif co.get("metals"):
        other.append(["Company", f"Also in a stay near the 52-week {side}: " + listing([f"{NAMES[m].lower()}{' futures' if m.endswith('_FUT') else ''} (day {d})" for m, d in co["metals"]]) + "."])
    combo = None
    if f["mix"] and f["mix"]["rows"]:
        def later(row):
            a, b = row[1], row[2]
            parts = ([f"{num(a, unit)} after 10 sessions"] if a is not None else []) + ([f"{num(b, unit)} after 60"] if b is not None else [])
            return f"{when(row[0], True)}: " + (", ".join(parts) or "no later close") + "."
        title = "Same end, positioning and season together" if f["season"] and f["season"]["turn"] and f["crowd"]["turn"] else \
            "Same end and positioning together"
        combo = [title, " ".join(later(r) for r in f["mix"]["rows"][-6:]) + " Counted from day 21 of a stay."]

    now, cases, conditions = f["regime"], s["cases"], []
    for k, (label, names) in enumerate((("VIX {} its 50-day average", VIX), ("Our dollar basket {} its 50-day average", DOLLAR),
                                        ("2s10s {}", CURVE))):
        state = {"cross": "just crossing", "inv.": "inverted"}.get(names[now[k]], names[now[k]])
        if now[k] == "n" or not cases:
            continue
        match = tally(c["d10"] for c in cases if c["r"][k] == now[k])
        same = sum(c["r"][k] == now[k] for c in cases)
        old = f" on {when(f['readings'][k])}, its latest reading" if missed(f["readings"][k], f["asof"]) else ""
        conditions.append([label.format(state) + (f" ({f['curve']:.0f} bp)" if k == 2 and f["curve"] is not None else "") + old,
                           f"{same} of {len(cases)} {'case' if len(cases) == 1 else 'cases'}" + (f", {match['up']} up after 10 sessions" if match else "")])
    if cases and "n" not in now:
        score = [(sum(a == b for a, b in zip(c["r"], now)), c["date"]) for c in cases]
        full = [d for k, d in score if k == 3]
        two = [d for k, d in score if k == 2]

        def dates(xs):
            return listing([f"{date.fromisoformat(d):%b %Y}" for d in sorted(xs)[-4:]])
        conditions.append(["All three together", (f"{times(len(full)).capitalize()}: {dates(full)}." if full else "Never.")
                           + (f" Two of three: {dates(two)}." if two and not full else "")])
    if cases:
        table = [[c["date"], c["days"], *(None if c[k] is None else round(c[k], 1) for k in ("d5", "d10", "far")),
                  VIX[c["r"][0]], DOLLAR[c["r"][1]], CURVE[c["r"][2]]] for c in cases]
    else:
        table = [[p["s"], p["n"], None, None, None, "none", "none", "none"] for p in sorted(f["past"], key=lambda p: -p["n"])[:5]]
    foot = (f"Past stays counted on: {f['source']}. Closes to {when(f['asof'], True)}. A stay ends after three closes in a row more than half an average daily range "
            f"beyond the {'bottom' if down else 'top'} tenth. " + ("Some daily ranges are estimated from closes. " if f["proxy"] else "")
            + ("Moves start at the first close in the zone from that day. Shaded = same as now, cross = had just crossed, inv. = inverted." if cases else ""))
    return dict(market=f["market"], side=side, day=day, start=f["now"]["start"], asof=f["asof"], late=f.get("late", 0), unit=unit, left=left, right=right, note=note,
                other=other, combo=combo, regime=conditions, now=[VIX[now[0]], DOLLAR[now[1]], CURVE[now[2]]], reached=bool(cases), table=table, foot=foot)


# ---- one edition ----

def _seeds(book, cut):
    at = book.get("at_cut")
    return {"cut": cut, **({at["side"]: (at["s"], at["z"])} if at else {})}


def rare(market, side, now, past, book, bars, running, regimes, levels, cftc, fetch):
    """Everything one card says about a stay that at least four in five past ones did not reach."""
    asof, unit = bars.days[-1], book["unit"]
    ahead, c, s = None, crowd(market, side, cftc), season(book.get("season"), bars.days[-1], side)
    try:
        ahead = paths_ahead(market, fetch)
    except Exception as exc:  # noqa: BLE001 - the card stands without this line
        print("Stay analogs skipped:", market, type(exc).__name__)
    key = "both" if c and c["turn"] and s and s["turn"] else "crowd" if c and c["turn"] else None
    evidence = (book.get("evidence") or {}).get(side) or {}
    return dict(market=market, side=side, name=name_of(market, book), unit=unit, now=now, n=len(past), past=past, asof=asof,
                since=book["start_year"], source=re.sub(r"\d{4}-\d\d-\d\d", lambda m: when(m[0], True), book["source"]),
                split=split(past, now["day"], side, unit == "bp"), longest=max(past, key=lambda p: p["n"]),
                proxy=any(p.get("px") for p in past), crowd=c, season=s, momentum=momentum(bars.close, bars.days),
                company=company(market, side, running), regime=regimes(asof), readings=regimes.dates(asof), curve=next((v for d, v in reversed(levels) if d <= asof), None), ahead=ahead,
                mix=mix_of(evidence, key, int(asof[:4])) if key and now["day"] >= MONTH else None)


def study(history, feed, series, wanted, cftc, fetch):
    """{market: facts} for the wanted markets that are in a rare stay now."""
    regimes, running, tracks, out, cut = regime(series), {}, {}, {}, history["cut"]
    levels = series.get("curve") or []
    for market, bars in feed.items():
        book = history["markets"][market]
        tracks[market] = track(bars, book.get("atr_ratio") or 1.0, _seeds(book, cut))
        running[market] = {side: tracks[market][side]["now"] for side in SIGN}
    for market, side in ((m, s) for m in wanted if m in feed for s in SIGN):
        now, book, bars = running[market][side], history["markets"][market], feed[market]
        if not now:
            continue
        try:
            past = [_paths(s, book["unit"] == "bp") for s in book[side]]
            past += [dict(close_of(bars, s, book["unit"], regimes), live=True) for s in tracks[market][side]["finished"] if s["ended"] > cut]
            if past and sum(s["n"] < now["day"] for s in past) >= SHARE * len(past):
                # A companion whose last close is older is left out of both numbers in "x of y currencies".
                level = {m: r for m, r in running.items() if feed[m].days[-1] >= bars.days[-1]}
                out[market] = rare(market, side, now, past, book, bars, level, regimes, levels, cftc, fetch)
        except Exception as exc:  # noqa: BLE001 - one market's fault does not cost the others
            print("Stay skipped:", market, side, type(exc).__name__, exc)
    return out


def load(path=HISTORY):
    return json.loads(gzip.decompress(Path(path).read_bytes()))


def behind(row, asof, day):
    """Sessions the stay's last close is behind the card: its own last close if it prints one, else the last full session."""
    shown = [p["date"] for p in row.get("places") or [] if p.get("date")]
    return missed(asof, max(shown) if shown else str(date.fromisoformat(day) - timedelta(days=1)))


def missed(start, stop):
    """Weekdays after ``start`` up to ``stop``, without 25 December and 1 January."""
    at, end, late = date.fromisoformat(start), date.fromisoformat(stop), 0
    while at < end:
        at += timedelta(days=1)
        late += at.weekday() < 5 and str(at)[5:] not in stays_feed.SHUT
    return late


def mark(folder, now, *, history=None, collect=stays_feed.collect, macro=stays_feed.macro, fetch=stays_feed.get):
    """Add ``plain`` and ``stay`` to the rows of the finished desk file whose market is in a rare stay."""
    path = Path(folder) / "desk_attention.json"
    doc, history = json.loads(path.read_bytes()), history or load()
    known = {_key(m): m for m in history["markets"]}
    found = {i: known[_key(names[0])] for i, row in enumerate(doc["rows"])
             if len(names := _names(row)) == 1 and _key(names[0]) in known}
    # Every readable currency pair and metal counts towards "company", listed or not.
    feed = collect(set(found.values()) | {m for m in history["markets"] if _fx(m) or m in METALS}, now)
    try:
        cftc = json.loads(fetch(CFTC))
    except Exception as exc:  # noqa: BLE001
        print("Stay positioning skipped:", type(exc).__name__)
        cftc = None
    facts = study(history, feed, macro(now), sorted(set(found.values())), cftc, fetch)
    oldest = str(date.fromisoformat(doc["as_of"]) - timedelta(days=STALE))
    for i, market in found.items():
        f = facts.get(market)
        if f and f["asof"] >= oldest:
            f = dict(f, late=behind(doc["rows"][i], f["asof"], doc["as_of"]))
            doc["rows"][i].update(plain=sentence(f), stay=details(f))
    write_report(path, doc)
    print("Rare stays:", ", ".join(f"{m} {f['side']} day {f['now']['day']}" for m, f in facts.items()) or "none",
          "|", dict(Counter("read" if m in feed else "unread" for m in set(found.values()))))
    return facts
