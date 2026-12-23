"""Which side of its past year each row's market is on (owner's ask, 23 Dec 2026).

A row's percentile ranks its reading. An "Extreme count" or a strong trend sits near p100 with the market at its low as
well as at its high. So each finished row also gets the place of the last close of every market it names between the
lowest and the highest close of 52 weeks, 0 to 100.

First source that has the market wins: the Technicals edition (one number per market, whichever tab flags it), the row's
own tab (Trend's ratios), then Yahoo's daily closes for the funds and indices that neither carries. Never for a currency:
Yahoo's daily FX close is about a day old, so a pair is marked from Technicals' 17:00 New York closes or not at all. A
close that misses a session carries late=True, and the page prints its date. This runs last, on the written files, so it
cannot move a score, a seat, the digest text or a catalyst, and a fault leaves the edition as it was. Standard library
only. No price level is written.
"""
from datetime import UTC, date, datetime, timedelta
import json
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from .desk import canonical
from .feeds import last_close
from .score import place, session_age, write_report

FILES = ("desk_attention.json", "potential_trades.json")
MAX_AGE = 14        # calendar days: a market can be shut for a Lunar New Year or Golden Week
LATE = 2            # weekdays after the close: 1 is the last session. A holiday counts, so the date shows then too.
BATCH, LIMIT = 20, 100  # Yahoo takes 20 names a request
CCY = set("""USD EUR JPY GBP AUD NZD CAD CHF NOK SEK DKK CNH CNY HKD IDR INR KRW MYR PHP SGD THB TWD
             BRL CLP COP CZK HUF ILS MXN PLN TRY ZAR""".split())
# Yahoo names of what Analogs, CFTC, Vol, the scanner and the angle sweep flag and Technicals does not carry, by
# desk.canonical name. The Analogs ones repeat analogs.markets, which needs pandas.
YAHOO = {
    **{k: k for k in """ACWI ARGT ASHR AVGO AMZN BKLN CRWV ECH EEM EFA EIS EPHE EPOL EWH EWJ EWT EWW EWY FXI GDX GOOGL
                        HYG ICLN IGV IHF INDA ITA IWM IYR IYT KBE KBWB KRE KSA LQD MCHI META MSFT MU NVDA ORCL RSP SMH
                        SNDK SOXX THD VNQ VNQI XBI XHB XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY XME XOP XRT
                        XSW""".split()},
    **{k: "^" + k for k in """AEX ATX BANK BKX DJI DJT DJU GVZ HGX IBEX IXB JKSE KLSE KRX MID MXX NBI NYA OMXC25 OMXH25
                              OSX RLG RLV RUA RUI SKEW SOX SP600 SPXEW VIX3M VVIX XAU XOI""".split()},
    **dict(pair.split("|") for pair in """BEL20|^BFX BIST100|XU100.IS BTCUSD|BTC-USD CAC|^FCHI CHINEXTF|159915.SZ
        COMP|^IXIC ETF1306|1306.T ETF3033|3033.HK ETF510300|510300.SS EXV1|EXV1.DE FTSE250|^FTMC FTSEMIB|FTSEMIB.MI
        JSE40|^J200.JO KODEX200|069500.KS KOSDAQ|^KQ11 LQ45|^JKLQ45 NIFTYBANK|^NSEBANK NIFTYIT|^CNXIT NZX50|^NZ50
        OMX30|^OMX OSEBX|OSEBX.OL SENSEX|^BSESN SHCOMP|000001.SS SMI|^SSMI SPREIT|^SP500-60 SSE50F|510050.SS
        STOXX600|^STOXX SZCOMP|399001.SZ TDEX|TDEX.BK TSX|^GSPTSE SAMSUNG|005930.KS SKHYNIX|000660.KS TSMC|2330.TW
        PLAT|PL=F PALL|PA=F RBOB|RB=F ULSD|HO=F TTF|TTF=F MSEM|EEM MSEAFE|EFA""".split()),
    "JSE ALSI": "^J203.JO",
}
# The CFTC names whose market the row should be read against: the yield of the note, the fund of the index.
QUOTED = {"ULTRA10": "UST10Y"}
FUNDS = {"MSEM": "EEM", "MSEAFE": "EFA"}


def _names(row):
    """The one or two markets of a row, spelled and ordered as in its own label."""
    x = row["x"]
    if row["tab"] == "hybrid":
        return [x["a"], x["b"]]
    names = x["instrument"].split("__")
    return names if len(names) <= 2 else []


def _key(name):
    key = canonical(name)
    return QUOTED.get(key, key)


def _fx(key):
    return len(key) == 6 and {key[:3], key[3:]} <= CCY


def _shown(row, name, key):
    """Name the market where the row's own label does not: a futures position, an implied vol, each leg of a pair."""
    if row["tab"] == "vol":
        return name.removesuffix("_FUT") + (" spot" if _fx(key) else " level")
    if row["tab"] == "hybrid" or "__" in row["x"]["instrument"]:
        return name.removesuffix("_FUT")
    position = row["tab"] == "cftc" or row["x"].get("study") == "CFTC"
    if key.startswith("UST") and (position or name.upper().endswith("FUT")):
        return key + " yield"  # The row is about the future. Its high is the yield's low.
    name = FUNDS.get(key, name)
    return None if row["label"].startswith(name) else name


def _valid(hit, day):
    try:
        stamp, pct = hit
        return 0 <= (day - date.fromisoformat(stamp)).days <= MAX_AGE and type(pct) in (int, float) and 0 <= pct <= 100
    except (TypeError, ValueError):
        return False


def _session(symbol, stamp):
    """The date of a daily bar's session. Wellington opens on the previous UTC day. A future's evening from 18:00 New
    York, which Yahoo appends under the old date, belongs to the next one."""
    if symbol.endswith("=F"):
        return (datetime.fromtimestamp(stamp, ZoneInfo("America/New_York")) + timedelta(hours=6)).date()
    return (datetime.fromtimestamp(stamp, UTC) + timedelta(hours=12 if symbol == "^NZ50" else 0)).date()


def yahoo(symbols, now):
    """{symbol: (date, percent)} from a year of completed daily closes. A symbol it cannot place is left out."""
    due, found = last_close(now), {}
    midnight = now.astimezone(UTC).date() - timedelta(days=1)  # Bitcoin's day ends at 00:00 UTC, weekends too.
    for i in range(0, min(len(symbols), LIMIT), BATCH):
        url = ("https://query1.finance.yahoo.com/v8/finance/spark?range=1y&interval=1d&symbols="
               + quote(",".join(symbols[i:i+BATCH]), safe=","))
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as f:
            data = json.loads(f.read(4_000_000))
        for symbol, s in data.items():
            try:
                last = midnight if symbol == "BTC-USD" else due
                closes = [(day, c) for t, c in zip(s["timestamp"], s["close"])
                          if c is not None and (day := _session(symbol, t)) <= last]
                pct = place(closes)
                if pct is not None:
                    found[symbol] = str(closes[-1][0]), pct
            except (KeyError, TypeError, ValueError, IndexError):
                continue
    return found


def _missing(editions, known):
    """Yahoo names of the markets on these rows that neither Technicals nor the row's own tab places."""
    out = {}
    for doc in editions:
        for row in doc["rows"]:
            for name in _names(row):
                key = _key(name)
                if key not in known and row["x"].get("place") is None and key in YAHOO:
                    out[key] = YAHOO[key]
    return out


def enrich(doc, known):
    """A copy with places=[{date, pct[, name, late]}] on each row whose market is known."""
    day, rows = date.fromisoformat(doc["as_of"]), []
    for row in doc["rows"]:
        marks, names = [], _names(row)
        for name in names:
            key = _key(name)
            own = (row["obs_date"], row["x"].get("place")) if len(names) == 1 else None
            hit = next((h for h in (known.get(key), own) if h and _valid(h, day)), None)
            if hit:
                shown, late = _shown(row, name, key), session_age(hit[0], day) >= LATE
                marks.append(dict(date=hit[0], pct=hit[1], **({"name": shown} if shown else {}),
                                  **({"late": True} if late else {})))
        rows.append({**row, "places": marks} if marks else row)
    return {**doc, "rows": rows}


def mark(folder, docs, now, *, fetch=yahoo):
    """Rewrite the finished files with their places. Pass fetch=None for an offline replay."""
    editions = {name: json.loads((folder / name).read_bytes()) for name in FILES if (folder / name).exists()}
    places = (docs.get("technicals") or {}).get("places")
    known = {_key(k): v for k, v in places.items()} if isinstance(places, dict) else {}
    wanted = _missing(editions.values(), known) if fetch else {}
    if wanted:
        try:
            found = fetch(sorted(set(wanted.values())), now)
            known.update({key: found[symbol] for key, symbol in wanted.items() if symbol in found})
        except Exception as exc:  # noqa: BLE001 - the other rows keep their marks
            print("Yahoo places skipped:", type(exc).__name__)
    for name, doc in editions.items():
        write_report(folder / name, enrich(doc, known))
