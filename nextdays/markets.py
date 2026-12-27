"""Daily closes of the markets the study names, and what is unusual in each one now. Standard library only.

Currencies close at 17:00 New York, as everywhere on the desk (attention.stays_feed). Indices, futures and US yields
use that module's readers too. The other government yields come from the publishers themselves. The closes stay inside
the job: what is published are moves, places in the year and dates, never a price or a yield level.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from attention import stays_feed
from attention.feeds import last_close
from seasonality import moves

from .calendar import get, workday

INDEX = dict(JKSE="^JKSE", KOSDAQ="^KQ11", SMI="^SSMI", GOLD="GC=F", RTY="^RUT", DXY="DX-Y.NYB", COPPER="HG=F", WTI="CL=F",
             BRENT="BZ=F", SPX="^GSPC", NDX="^NDX", N225="^N225", HSI="^HSI", HSCEI="^HSCE", KOSPI="^KS11", TAIEX="^TWII",
             NIFTY="^NSEI", ASX200="^AXJO", SX5E="^STOXX50E", DAX="^GDAXI", FTSE="^FTSE", STI="^STI")
NAMES = dict(JKSE="Jakarta Composite", KOSDAQ="KOSDAQ", SMI="Swiss SMI", GOLD="Gold", RTY="Russell 2000",
             DXY="Dollar index (DXY)", COPPER="Copper", WTI="WTI", BRENT="Brent", SPX="S&P 500", NDX="Nasdaq 100",
             N225="Nikkei 225", HSI="Hang Seng", HSCEI="HSCEI", KOSPI="KOSPI", TAIEX="TAIEX", NIFTY="Nifty 50",
             ASX200="ASX 200", SX5E="Euro Stoxx 50", DAX="DAX", FTSE="FTSE 100", STI="Singapore STI",
             PSEI="Philippine PSEi")
PLACE = dict(US="US", EU="Euro area", UK="UK", JP="Japan", AU="Australia", CA="Canada", SE="Sweden", KR="Korea", SG="Singapore")
# The same market under the names of the other tabs.
ATTENTION = dict(GOLD=("GOLD_FUT", "XAUUSD", "GLD"), US2Y=("UST2Y",), US10Y=("UST10Y", "UST10"), WTI=("USO",), COPPER=("CPER",))
SEASON = dict(GOLD="GOLD_FUT", US2Y="CRV_US_GOV_2Y", US10Y="CRV_US_GOV_10Y", JP2Y="CRV_JP_GOV_2Y", JP10Y="CRV_JP_GOV_10Y",
              CA2Y="CRV_CA_GOV_2Y", UK2Y="CRV_UK_GOV_2Y", UK10Y="CRV_UK_GOV_10Y", AU2Y="CRV_AU_GOV_2Y", KR10Y="CRV_KR_GOV_10Y",
              KR3Y="CRV_KR_GOV_3Y")
IMPLIED = dict(GOLD="GLD", WTI="USO", USDCNH="USDCNY")
WINDOWS = (1, 2, 5, 10, 20)
YEAR = 250
SIGNAL = {"EXTREME LOW": "an extreme low", "EXTREME HIGH": "an extreme high", "FLIP": "a flip", "SURGE": "a surge",
          "DROP": "a drop", "CONFLUENCE": "several indicators stretched at once", "RARE EVENT": "a rare event"}
TAB = dict(cftc="futures positioning", technicals="technicals", trend="trend", vol="implied volatility",
           analogs="past look-alikes", scanner="the extremes scanner", hybrid="correlations", moves="the angle sweep",
           countries="economic data")


def is_yield(market):
    return bool(re.fullmatch(r"[A-Z]{2}\d+Y", market))


def name(market):
    return NAMES.get(market) or (f"{PLACE[market[:2]]} {market[2:]} yield" if is_yield(market) else market)


# ---- yields the desk's own reader does not have, in basis points ----------------------------------------------------
def _csv(url):
    return list(csv.reader(io.StringIO(get(url, 60).decode("utf-8-sig", "replace"))))


def _day(text, *forms):
    for form in forms:
        try:
            return datetime.strptime(text.strip(), form).date()
        except ValueError:
            pass


def _table(rows, day_at, value_at, *forms):
    out = {}
    for r in rows:
        try:
            day = _day(r[day_at], *forms)
            if day:
                out[day] = 100 * float(r[value_at])
        except (IndexError, ValueError):
            continue
    return out


def ecb(start):
    rows = _csv("https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?startPeriod="
                f"{start}&format=csvdata")
    head = rows[0]
    return dict(EU2Y=_table(rows[1:], head.index("TIME_PERIOD"), head.index("OBS_VALUE"), "%Y-%m-%d"))


def boe(start):
    rows = _csv("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom="
                f"{start:%d/%b/%Y}&Dateto=now&SeriesCodes=IUDSNPY&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
    return dict(UK2Y=_table(rows, 0, 1, "%d %b %Y"))


def riksbank(start):
    out = {}
    for market, series in (("SE2Y", "SEGVB2YC"), ("UK10Y", "GBGVB10Y")):
        rows = json.loads(get(f"https://api.riksbank.se/swea/v1/Observations/{series}/{start}"))
        out[market] = {date.fromisoformat(r["date"]): 100 * r["value"] for r in rows}
    return out


def mof(start):
    out = {}
    for path in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        rows = _csv("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/" + path)
        head = next(r for r in rows if r and r[0] == "Date")
        for market, tenor in (("JP2Y", "2Y"), ("JP10Y", "10Y")):
            out.setdefault(market, {}).update(_table(rows, 0, head.index(tenor), "%Y/%m/%d"))
    return out


def rba(start):
    rows = _csv("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv")
    head = next(r for r in rows if r and r[0] == "Series ID")
    return dict(AU2Y=_table(rows, 0, head.index("FCMYGBAG2D"), "%d-%b-%Y", "%d/%m/%Y"))


def boc(start):
    key = "BD.CDN.2YR.DQ.YLD"
    rows = json.loads(get(f"https://www.bankofcanada.ca/valet/observations/{key}/json?start_date={start}"))["observations"]
    return dict(CA2Y={date.fromisoformat(r["d"]): 100 * float(r[key]["v"]) for r in rows if r.get(key, {}).get("v")})


def bok(start):
    """Ten rows a call without a key, so a window of two weeks at a time, four at once."""
    calls, day = [], start
    while day <= date.today():
        end = day + timedelta(days=13)
        calls += [(m, code, day, end) for m, code in (("KR3Y", "010200000"), ("KR10Y", "010210000"))]
        day = end + timedelta(days=1)

    def read(call):
        market, code, a, b = call
        doc = json.loads(get(f"https://ecos.bok.or.kr/api/StatisticSearch/sample/json/en/1/10/817Y002/D/{a:%Y%m%d}/{b:%Y%m%d}/{code}"))
        rows = doc.get("StatisticSearch", {}).get("row", [])
        return market, {_day(r["TIME"], "%Y%m%d"): 100 * float(r["DATA_VALUE"]) for r in rows}
    out = {}
    with ThreadPoolExecutor(4) as pool:
        for market, found in pool.map(read, calls):
            out.setdefault(market, {}).update(found)
    return out


def mas(start):
    from seasonality.moves_feeds import singapore
    return {sid: dict(zip(days, values)) for sid, *_, days, values, _ in singapore(date.today()) if sid == "SG2Y"}


def pse(start):
    """Yahoo carries the Manila index by the hour but not by the day."""
    out = {}
    for t, *_, close in stays_feed._yahoo("PSEI.PS", "2y", "60m"):
        out[datetime.fromtimestamp(t, ZoneInfo("Asia/Manila")).date()] = close
    return dict(PSEI=out)


READERS = (("EU2Y",), ecb), (("UK2Y",), boe), (("SE2Y", "UK10Y"), riksbank), (("JP2Y", "JP10Y"), mof), (("AU2Y",), rba), \
          (("CA2Y",), boc), (("KR3Y", "KR10Y"), bok), (("SG2Y",), mas), (("PSEI",), pse)


def closes(markets, now):
    """{market: ([days], [values])}: prices, or yields in basis points, up to the last 17:00 New York close."""
    due, start = last_close(now), (now - timedelta(days=800)).date()
    stays_feed.YAHOO.update({k: v for k, v in INDEX.items() if k not in stays_feed.YAHOO})
    official = {m for names, _ in READERS for m in names}

    def one(market):
        b = stays_feed.bars(market, now)
        return {market: dict(zip(map(date.fromisoformat, b.days), b.close))}
    jobs = [(one, m, m) for m in sorted(set(markets) - official)]
    jobs += [(read, start, "/".join(names)) for names, read in READERS if set(names) & set(markets)]

    def run(job):
        read, what, label = job
        try:
            return read(what)
        except Exception as exc:  # noqa: BLE001  one lost publisher never costs the others
            print("No closes:", label, type(exc).__name__)
            return {}
    out = {}
    with ThreadPoolExecutor(8) as pool:
        for found in pool.map(run, jobs):
            for market, values in found.items():
                days = sorted(d for d in values if d <= due and math.isfinite(values[d]))
                if market in markets and len(days) >= YEAR:
                    out[market] = days, [values[d] for d in days]
    return out


# ---- what is unusual now ------------------------------------------------------------------------------------------
def _rsi(steps, n=14):
    up = down = 0.0
    for i, x in enumerate(steps):
        k = 1 / min(i + 1, n)
        up, down = up + k * (max(x, 0) - up), down + k * (max(-x, 0) - down)
    return 100 * up / (up + down) if up + down else 50.0


def _place(v, i):
    window = v[max(0, i - YEAR + 1):i + 1]
    low, high = min(window), max(window)
    return (v[i] - low) / (high - low) if high > low else .5


def _stay(v, high):
    """Sessions so far in the outer tenth of the year's range; one or two closes outside do not end the stay."""
    n = out = 0
    for i in range(len(v) - 1, YEAR - 2, -1):
        at = _place(v, i)
        if at >= .9 if high else at <= .1:
            n, out = n + 1 + out, 0
        else:
            out += 1
            if out > 2:
                break
    return n


def pace(v, h):
    """(move over h sessions, its sigma), as on Movers: against the mean absolute h-session move of the sessions up to
    the close it starts from, one month of them for 1 and 2, three months for 5 and 10, six months for 20."""
    base, end = moves.BASE[h], len(v) - h
    sizes = [abs(v[i] - v[i - h]) for i in range(max(h, end - base), end)]
    usual = sum(sizes) / len(sizes) if len(sizes) >= moves.MIN_BASE[base] else 0
    move = v[-1] - v[-1 - h]
    return move, move / (moves.TO_SD * usual) if usual else 0


def missed(last, now, trades=workday):
    """{"late": n}, the sessions completed since the day `last`, or {} when there are none."""
    n = sum(trades(last + timedelta(days=i + 1)) for i in range((last_close(now) - last).days))
    return dict(late=n) if n else {}


def describe(market, days, values, now, listed=(), trades=workday):
    """Facts in order of weight, a score for "how critical", and the ordinary day (the mean of the last 21 moves).

    `late` counts the sessions missed since the last close; `trades` says whether this market had one on a given day."""
    y = is_yield(market)
    v = list(values) if y else [100 * math.log(x) for x in values]
    steps = [b - a for a, b in zip(v, v[1:])]
    usual = sum(map(abs, steps[-21:])) / 21
    window = v[-YEAR:]
    place, rsi = _place(v, len(v) - 1), _rsi(steps[-YEAR:])
    facts, score = [], 0.0
    if usual and (place >= .9 or place <= .1):
        high = place >= .5
        gap = (max(window) - v[-1] if high else v[-1] - min(window)) / usual
        stay = _stay(v, high)
        side = "high" if high else "low"
        facts.append((f"At a new 52-week {side}" if gap <= .02 else f"{gap:.1f} ordinary days from its 52-week {side}")
                     + (f", and {stay} sessions in that end of the range" if stay >= 5 else ""))
        score += 3 if gap <= .5 else 2
    if rsi >= 70 or rsi <= 30:
        facts.append(f"14-day RSI is {rsi:.0f}, " + ("overbought" if rsi >= 70 else "oversold"))
        score += 2
    big = max(((abs(s), h, m) for h in WINDOWS for m, s in [pace(v, h)]), default=(0, 0, 0))
    if big[0] >= 1.8:
        move = f"{big[2]:+.1f}bp" if y else f"{100 * (math.exp(big[2] / 100) - 1):+.1f}%"
        facts.append(f"It moved {move} over {big[1]} session{'s' if big[1] > 1 else ''}, a {big[0]:.1f}σ move")
        score += 2 if big[0] >= 2.5 else 1
    if listed:
        rare = next((r["plain"] for r in listed if r.get("plain")), None)
        score += 2
        if rare:        # the Attention sentence counts the stay with its own rule, so ours goes
            facts = [re.sub(r", and \d+ sessions in that end of the range", "", f) for f in facts]
            facts.append("On the Attention list. " + rare)
        else:
            r = listed[0]
            facts.append(f"On the Attention list: {SIGNAL.get(r['signal'], r['signal'].lower())} in {TAB.get(r['tab'], r['tab'])}"
                         f" ({r['label'].split('·')[-1].strip()})")
    for n, weight in ((200, 1), (50, .5)):
        if len(v) >= n and usual and abs(v[-1] - sum(v[-n:]) / n) <= .5 * usual:
            facts.append(f"Sitting on its {n}-day average")
            score += weight
            break
    if not facts:
        facts.append(f"Nothing unusual: {100 * place:.0f}% of the way up its 52-week range, RSI {rsi:.0f}, "
                     + ("above" if v[-1] > sum(v[-200:]) / len(v[-200:]) else "below") + " its 200-day average")
    return dict(name=name(market), unit="bp" if y else "%", day=round(usual, 1 if y else 3), last=str(days[-1]),
                facts=facts, score=score, **missed(days[-1], now, trades))


def season(market, day, upcoming, meta):
    """The five sessions from the event's own day: how they went in each of the last ten years.

    The Seasonality tab stores, for each coming weekday, the move from the close on or before that date to five sessions
    later, year by year. An event on Monday 4 January is measured from the close before it, so the entry is Friday 1."""
    before = day - timedelta(days=1)
    while before.weekday() >= 5:
        before -= timedelta(days=1)
    sid = next((s for s in (SEASON.get(market), market) if s in upcoming), None)
    if sid is None or str(before) not in meta["entries"]:
        return None
    info = next((s for s in meta["series"] if s["id"] == sid), None)
    if info is None:
        return None
    moves = [x for x in upcoming[sid][meta["entries"].index(str(before))][meta["horizons"].index(5)][:10] if x is not None]
    if len(moves) < 8:
        return None
    ranked, n = sorted(moves), len(moves)
    median = (ranked[(n - 1) // 2] + ranked[n // 2]) / 2 / info["scale"]
    end, left = before, 5
    while left:
        end += timedelta(days=1)
        left -= workday(end)
    up = sum(x > 0 for x in moves)
    first = day
    while not workday(first):
        first += timedelta(days=1)
    return dict(up=up, n=n, median=round(median, 2), unit="%" if info["unit"] == "%" else "bp", start=str(first), end=str(end),
                strong=up >= .8 * n or up <= .2 * n)
