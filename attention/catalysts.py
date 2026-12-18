"""Descriptive, date-bounded prompts for the desk. Standard library only.

A catalyst is evidence to check, never a direction to trade. Score and history
retain the native C11/C13 definitions. Price-based flags need an observed turn
or move in the relevant outcome quote, including both legs of a Hybrid row.
"""
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import re

from .calendar_events import events_for
from .calendar_markets import CCY, COUNTRY, banks_for
from .catalyst_history import lookup
from .catalyst_inputs import load, market
from .desk import DIGEST, NAMES, SGT, _short
from .forward import direction
from .score import big_change, write_report

KINDS = ("meeting", "data", "seasonality", "momentum", "leader", "change", "runup")
BUDGET = 3000
CURRENCIES = {bank: ccy for ccy, bank in CCY.items() if ccy != "CNH"}
INDEX = dict(US="SPX", EA="SX5E", JP="NKY", AU="AS51", GB="FTSE", CA="TSX", CH="SMI",
             CN="CSI300", IN="NIFTY", TW="TWSE", KR="KOSPI", SG="STI", TH="SET", BR="BOVESPA",
             MY="KLSE", MX="MXX", ZA="JSE40", PH="PSEI", ID="JKSE", NZ="NZX50")
COT = {"MSEM": "EEM", "MSEAFE": "EFA", **{f"UST{n}": f"UST{n}_FUT" for n in (2, 5, 10)}}
# C13 measures these positions on ETFs or futures. A live turn in the
# published instrument need not imply the same turn in its historical proxy.
COT_PROXIES = dict(SPX="SPY", NDX="QQQ", DJIA="DIA", RTY="IWM", VIX="VIXY",
                   NKY="Nikkei futures", NKY_JPY="Nikkei futures", SOFR3="Fed funds futures")


def _proxy(row):
    if row["tab"] == "cftc" and row["id"] in COT_PROXIES:
        return COT_PROXIES[row["id"]]
    if row["tab"] in ("analogs", "scanner", "moves", "cftc"):
        # The historical contract links the first two expiries around rolls.
        # A fresh front-future cross or large move is not comparable.
        for name, _ in _legs(row):
            if name in ("WTI", "NATGAS"):
                return name + " linked"


def _legs(row):
    """Return the relevant (market, extreme direction) tuples in C13 quote order."""
    tab, x = row["tab"], row["x"]
    if tab == "vol":
        return []  # A high IV or straddle/range reading has no signed spot leg.
    if tab == "hybrid":
        return [(market(x[k]), x[k + "dir"]) for k in ("a", "b")
                if isinstance(x.get(k), str) and x.get(k + "dir") in (-1, 1)]
    name = x["instrument"]
    if tab == "cftc":
        key = row["id"]
        name = key + "USD" if key in CCY else COT.get(key, name)
    elif tab == "countries":
        ccy = CURRENCIES.get(COUNTRY.get(x.get("country") or row["id"].partition("|")[0]))
        if x.get("indicator") == "fao_food_price_index":
            name = "DBA"
        elif ccy:
            name = "DXY" if ccy == "USD" else ccy + "USD"
    elif tab == "scanner" and x.get("study") == "PAIR_DIV":
        # The sorted ID loses the order of the original comparison.
        first = row["label"].partition(" vs ")[0]
        if first not in name.split("__"):
            return []
        name = first
    try:
        side = row["fwd"]["direction"] if row.get("fwd") else direction(row)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        side = 0  # calendar and seasonal shifts still apply
    return [(market(name), side)]


def _identity(row):
    x = row["x"]
    return row["tab"], row["id"], row["obs_date"], x.get("group"), x.get("frame")


def _change(row, cot):
    delta = row.get("chg_1w_sd")
    if row["tab"] == "cftc":
        # A change in decile alone need not change the sign of the net.
        match = cot.get(_identity(row))
        if match:
            return match["reason"]
        if row["x"].get("flip") in ("short to long", "long to short"):
            return "CFTC flip"
        # C11 rounds to three places. Only the chart calculation above
        # can distinguish 1.9998 from a genuine 2.0000.
        return f"CFTC 1w {delta:+.1f}σ" if abs(delta or 0) > 2 else None
    if not big_change(row):
        return None
    if row["signal"] == "FLIP":
        return "reading flip"
    if row["signal"] in ("SURGE", "DROP"):
        if row["tab"] == "moves":
            return "1d move " + row["signal"].lower()
        month = row.get("chg_1m_sd")
        if month is not None and abs(month) >= 2 and abs(month) > abs(delta or 0):
            return f"1m {month:+.1f}σ"
        if delta is None or abs(delta) < 2:
            return "reading " + row["signal"].lower()
    if delta is not None and abs(delta) >= 2:
        return f"1w {delta:+.1f}σ"
    return None


def _candidates(desk_rows, peers, changes):
    """Keep the desk, then add big reading changes before asking about an event."""
    cot = {_identity(r): r for r in changes}
    rows = {_identity(r): r for r in desk_rows}
    for peer in peers:
        if peer["tab"] != "vol" and _change(peer, cot):
            rows.setdefault(_identity(peer), peer)
    for key, change in cot.items():
        winner = rows.get(key)
        if not winner or winner["score"] < 60:
            # A 2–3 week change may have no native C11 signal. Even a high
            # score on a runner-up group must use the separate change history.
            rows[key] = dict(change, floor=bool(winner and winner.get("floor")),
                             also_flagged_by=winner.get("also_flagged_by", []) if winner else [])
    return rows.values(), cot


def _seasonal(shifts, side):
    for h in (5, 10):
        before, after = shifts.get(h, (None, None))
        if after is None:
            continue
        if before is not None and after != before:
            kind = "flips" if before and after else "strengthens" if after else "weakens"
        elif after and after == -side:
            kind = "opposes"
        else:
            continue
        return f"seasonal {h}d {kind}" + (" ↑" if after == 1 else " ↓" if after == -1 else "")


def _equities(symbol):
    fx = len(symbol) == 6 and symbol[:3] in CCY and symbol[3:] in CCY
    if fx or re.fullmatch(r"[A-Z]{2,4}\d+(Y.*|_FUT)", symbol):
        return {INDEX[k] for k in banks_for({"instrument": symbol}) if k in INDEX}
    return set()


def _leader(row, legs, trend, peers, laggards):
    options = []
    if row["tab"] == "hybrid" and len(legs) != 2:
        return None, False
    for name, side in legs:
        own = trend.get(name, {})
        if (not side or own.get("tl1") or own.get("turn") in (None, -side)
                or own.get("recent") in (None, -side) or own.get("ma_side") != side):
            return None, False  # lack of a measurement cannot establish an unturned leg
        equities = _equities(name)
        for tab, symbol, other, proxy in peers:
            rho = own.get("peers", {}).get(symbol)
            if symbol == name or other != side or rho is None or rho < .5:
                continue
            if trend.get(symbol, {}).get("recent") != -side:
                continue
            comparable = tab == row["tab"] or symbol in equities
            if comparable or tab == "hybrid" or symbol == laggards.get(name):
                options.append((-rho, symbol, bool(proxy) or not comparable))
    if not options:
        return None, False
    _, symbol, extra = min(options)
    return symbol, not extra


def _watch(chips, run_event):
    by_kind = {c["kind"]: c for c in chips}
    if "leader" in by_kind:
        return f"a close across the 5d average following {by_kind['leader']['lead']}"
    if "momentum" in by_kind:
        return "the next close to confirm the turn"
    if run_event:
        return f"whether the run-up holds after {run_event['what']}"
    if chips[0]["when"]:
        return f"the first close after {chips[0]['what']} versus the 5d average"
    return "next week's closes to confirm the seasonal shift"


def tag(rows, calendar, seasonality, trend, peer_rows=(), *, now, drivers=None, changes=(), history=lookup):
    """Annotate all desk rows and supplemental changes, including rows without a catalyst.

    Calendar entries are dated public announcements. Seasonality contains
    {5: (prior, upcoming), 10: (...)} per market. Trend uses the published
    C14 fields turn, recent, ma_side, run5_sd and peers. A missing market is unknown.
    """
    if not now.tzinfo:
        raise ValueError("A zoned observation time is required")
    now = now.astimezone(SGT)
    ranks = {_identity(r): i for i, r in enumerate(rows, 1)}
    candidates, cot = _candidates(rows, peer_rows, changes)
    peers = {(p["tab"], symbol, side, _proxy(p)) for p in [*rows, *peer_rows] if p["score"] >= 60
             for symbol, side in _legs(p) if side}
    out = []
    for row in candidates:
        chips, stats = [], {}

        def add(kind, what, when=None, lead=None, *, comparable=True):
            price_match = not _proxy(row) or kind in ("meeting", "data", "change")
            if comparable and price_match and kind not in stats:
                stats[kind] = history(row, KINDS.index(kind) + 1, now.date()) if history else None
            chips.append(dict(kind=kind, what=what, when=when, lead=lead, hist=stats.get(kind)))

        # Preserve the calendar's intraday ordering on a shared Singapore date.
        events = [] if row["tab"] == "vol" else sorted(events_for(row, calendar, now), key=lambda e: e["when"])
        for event in events:
            add(**event)
        legs = _legs(row)
        paired = row["tab"] == "hybrid"
        for name, side in legs:
            seasonal = _seasonal(seasonality.get(name, {}), side)
            if seasonal:
                add("seasonality", (name + " " if paired else "") + seasonal)
                break
        for name, side in legs:
            current = trend.get(name, {})
            if side and current.get("turn") == -side:
                tl1 = current.get("tl1")
                add("momentum", (name + " " if paired else "") + ("momentum turned" if tl1 else "5d MA turned"),
                    comparable=not tl1)
                break
        else:
            leader, comparable = _leader(row, legs, trend, peers, drivers or {})
            if leader:
                add("leader", leader + " turned first", lead=leader, comparable=comparable)
        run_event = None
        if events:
            change = _change(row, cot)
            if change:
                add("change", change)
            for name, side in legs:
                move = trend.get(name, {}).get("run5_sd")
                if move is None or side * move < 1.5:
                    continue
                relevant = events_for(dict(role="leg_a", outcome=name), calendar, now) if paired else events
                if not relevant:
                    continue
                run_event = min(relevant, key=lambda e: e["when"])
                add("runup", (name + " " if paired else "") + f"run-up {abs(move):.1f}σ")
                break
        out.append(dict(row, desk_rank=ranks.get(_identity(row)), catalysts=chips,
                        catalyst_count=len({c["kind"] for c in chips}),
                        watch=_watch(chips, run_event) if chips else None))
    return out


def build(edition, inputs, peers=(), states=None, *, history=lookup):
    now = datetime.fromisoformat(edition["built_at"])
    tagged = tag(edition["rows"], **inputs, peer_rows=peers, now=now, history=history)
    rows = [r for r in tagged if r["catalysts"]]
    # Multiple releases from the same bank do not create extra kinds of evidence.
    rows.sort(key=lambda r: (-r["catalyst_count"], r["catalysts"][0]["when"] or "9999-12-31",
                             -r["score"], r["tab"], r["id"], r["label"]))
    return dict(as_of=edition["as_of"], built_at=edition["built_at"], sources=edition["sources"],
                inputs=states or {}, desk_checked=len(edition["rows"]),
                additional_changes=len(tagged)-len(edition["rows"]), checked=len(tagged),
                count=len(rows), rows=rows)


def _comparison(row):
    def sample(h, arm=""):
        n = h.get(arm + "n")
        if not n:
            return "unavailable"
        if n < 20:
            return f"thin n {n}"
        # Match the browser's toFixed(1), including exact half-tenths.
        median = Decimal.from_float(h[arm + "median_sd"]).quantize(Decimal(".1"), rounding=ROUND_HALF_UP)
        value = f"{median:+.1f}" if median else "0.0"
        counts = "" if arm else f" {h['up']}↑ {h['down']}↓"
        return f"{value}σ{counts} n {n}"

    for chip in row["catalysts"]:
        h = chip["hist"]
        if not h or not h["n"]:
            continue
        quote = ""
        if row["tab"] == "hybrid":
            quote = " weaker signed leg"
        elif _proxy(row) or row["tab"] in ("cftc", "countries") or row["x"].get("study") == "PAIR_DIV":
            legs = _legs(row)
            if legs:
                quote = " " + (_proxy(row) or legs[0][0])
        return (f" · 5d{quote} med with {chip['kind']} {sample(h)}"
                f" vs without {sample(h, 'without_')} vs base {sample(h, 'base_')}")
    return ""


def render(doc):
    """Bounded B2 input. Keep only whole prompts, in the JSON ranking order."""
    missing = {k for k, v in doc["inputs"].items() if v != "ok"}
    short = {"technicals-h4": "h4", "technicals": "ta"}
    missing.update(short.get(k, k) for k, v in doc["sources"].items() if v["state"] != "ok")
    tail = (" | omitted " + ",".join(sorted(missing))) if missing else ""

    def heading(n):
        return f"POTENTIAL TRADES | {doc['built_at']} | {n} item{'s' if n != 1 else ''}{tail}\n"

    body = ""
    for i, r in enumerate(doc["rows"][:DIGEST], 1):
        brief = {}
        for chip in r["catalysts"]:
            label = chip["what"]
            if chip["when"]:
                label += date.fromisoformat(chip["when"]).strftime(" %a %d")
            brief.setdefault(chip["kind"], label)
        line = (f"{i}. {r['obs_date']} {NAMES[r['tab']]} · {_short(r['label'], 48)} · "
                f"{r['signal']} {r['score']:.1f}/100 · {', '.join(brief.values())}"
                f"{_comparison(r)} · Watch for {r['watch']}\n")
        if len(heading(i) + body + line) > BUDGET:
            break
        body += line
    return heading(body.count("\n")) + body


def publish(edition, peers, root, out):
    data, states = load(root, datetime.fromisoformat(edition["built_at"]))
    report = build(edition, data, peers, states)
    text = render(report)
    write_report(out / "potential_trades.json", report)
    (out / "potential_trades.txt").write_text(text, encoding="utf-8")
    print(text.splitlines()[0])
