"""Descriptive CFTC tails against fresh changes in the quoted market.

Inputs travel inside the existing, independently dated C11 files. Neither
a row's score, a signed historical outcome nor a prior flag is an input.
The desk reader runs on the standard library only.
"""
from datetime import UTC, date, datetime, timedelta
import math
from statistics import mean, stdev

from cftc_live.schedule import NY, WIN, expected_report, release_utc, week

from .score import percentile

# Trend quotes first. The sign converts the futures position into the
# direction of a higher quote. A long Treasury future points to lower yields.
PHYSICAL = {"GOLD", "SILVER", "COPPER", "WTI", "BRENT", "NATGAS"}
QUOTES = {
    **{k + "USD": (k, 1) for k in ("EUR", "GBP", "AUD", "NZD")},
    **{"USD" + k: (k, -1) for k in ("JPY", "CAD", "CHF", "MXN", "BRL", "ZAR")},
    **{k: (k, 1) for k in PHYSICAL | {"DXY", "SPX", "NDX", "RTY", "NKY", "VIX"}},
    **{f"UST{n}Y": (f"UST{n}", -1) for n in (2, 5, 10)},
    "UST30Y": ("ULTRA", -1), "XAUUSD": ("GOLD", 1), "XAGUSD": ("SILVER", 1),
}
# On a named CFTC row keep its exact contract. Elsewhere follow the
# representative contracts in Trend's ta_sources.positioning.
CONTRACTS = {k: q for q, (k, _) in QUOTES.items() if q not in {"XAUUSD", "XAGUSD"}}
CONTRACTS.update(BOND="UST30Y", ULTRA10="UST10Y", NKY_JPY="NKY")
MODELS = ("ma20", "ma50", "ma100", "ma200", "ma5_35", "donchian20", "donchian55")
N = WIN["3y"]
BAD = (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError)


def _number(v):
    return type(v) in (int, float) and math.isfinite(v)


def _group(key):
    return "mm" if key in PHYSICAL else "lev"


def _position(row, chart, due):
    """Same 156 weekly observations as the CFTC tab, before display rounding."""
    group = _group(row["key"])
    g = row["g"][group]
    dates, values = chart["d"], chart[group]
    if (row["report"] != ("disagg" if group == "mm" else "tff")
            or len(dates) != len(values) or len(values) < N or dates[-1] != row["d"] or row["d"] != due
            or type(g["net"]) is not int or g["net"] != values[-1]
            or any(type(v) is not int for v in values[-N:])
            or any(week(b) != week(a) + 1 for a, b in zip(dates[-N:], dates[1-N:]))):
        return None
    sample = values[-N:]
    net = sample[-1]
    sd = stdev(sample)
    if not sd:
        return None
    z = (net - mean(sample)) / sd
    p = percentile(sample[:-1], net)
    if (not _number(g["p3y"]) or not _number(g["z3y"])
            or g["p3y"] != round(p, 1) or g["z3y"] != round(z, 2)):
        return None
    return dict(obs_date=due, group=group, net_side=(net > 0) - (net < 0), z=z, pctl=p)


def positioning(table, history):
    """One preselected speculative group, even if another group won a C11 seat."""
    meta = table["meta"]
    built = datetime.fromisoformat(meta["generated"])
    due, _ = expected_report(built)
    if not built.tzinfo or not due or meta["report_date"] != due or meta.get("expected_report", due) != due:
        return {}
    result, seen = {}, set()
    for row in table["rows"]:
        try:
            key = row["key"]
            if key not in CONTRACTS:
                continue
            if key in seen:
                result.pop(key, None)
                continue
            seen.add(key)
            if item := _position(row, history[key], due):
                result[key] = item
        except BAD:
            continue
    return result


def _markets(row):
    """Use only named price legs. A spread, implied vol or country is not its underlying."""
    from .desk import canonical

    x, tab = row["x"], row["tab"]
    if tab == "cftc":
        key = row["id"]
        if key in CONTRACTS:
            yield CONTRACTS[key], key
        return
    if tab in {"vol", "countries"}:
        return
    pair = tab == "hybrid" or (tab == "scanner" and x.get("study") == "PAIR_DIV")
    names = x["instrument"].split("__") if pair else [x["instrument"]]
    if len(names) != (2 if pair else 1):
        return
    for name in names:
        quote = canonical(name)
        quote = "RTY" if quote == "RUT" else quote
        if quote not in QUOTES:
            continue
        key = QUOTES[quote][0]
        if tab == "scanner" and x.get("study") == "CFTC":
            # scanner.CFTC deliberately uses these other two contracts.
            key = {"UST30Y": "BOND", "NKY": "NKY_JPY"}.get(quote, key)
        yield quote, key


def _time(s):
    t = datetime.fromisoformat(s)
    if not t.tzinfo:
        raise ValueError("Unzoned comparison")
    return t.astimezone(UTC)


def _read(edition, docs, source, now):
    """The ranked input and optional fields must be from the same eligible file."""
    if edition["sources"][source]["state"] != "ok":
        return {}, None
    doc = docs[source]
    stamp = _time(doc["built_at"])
    if stamp > now:
        return {}, None
    if source == "cftc":
        due = expected_report(now)[0]
        if due != expected_report(stamp)[0] or doc["report_date"] != due:
            return {}, None
        field = "positioning"
    else:
        field = "reversals"
    values = doc.get(field)
    return (values, stamp) if isinstance(values, dict) and values else ({}, None)


def tail(z, p):
    """Use the signed tail, not the sign of an absolute contract balance."""
    if not (_number(z) and _number(p) and 0 <= p <= 100 and abs(z) <= math.sqrt(N)):
        return 0
    upper, lower = z >= 1.8 or p >= 90, z <= -1.8 or p <= 10
    return int(upper) - int(lower)


def h4_grid(t):
    local = t.astimezone(NY)
    return local.hour % 4 == 1 and not (local.minute or local.second or local.microsecond)


def _confirmation(asset, event, frame, side, built, released, now, expiry):
    end, stale = _time(event["bar_end_utc"]), _time(event["stale_after"])
    if event["obs_date"] != str(end.date()) or not released < end <= built <= now < stale:
        return None
    models = []
    if frame == "H4":
        observed, prior = _time(event["observed_utc"]), _time(event["previous"])
        if (not h4_grid(end) or not h4_grid(prior) or not prior < end
                or not end - timedelta(hours=4) < observed <= end
                or observed <= released):
            return None
        weekend = now.weekday() == 5 or now.weekday() == 6 and now.hour < 23
        stale = min(stale, built + timedelta(hours=30 if weekend else 3))
    else:
        # The NY end-of-day label does not prove that a Treasury fixing
        # or a futures settlement occurred after a same-day COT release.
        if asset in PHYSICAL | {"DXY"} or asset.startswith("UST"):
            if end.date() <= released.date():
                return None
        if not date.fromisoformat(event["previous"]) < end.date():
            return None
        stale = min(stale, built + timedelta(hours=30))
        for flip in event["cta"]:
            model = flip["model"]
            if (model in MODELS and type(flip["side"]) is int and flip["side"] == side
                    and model not in models):
                models.append(model)
    expires = min(stale, expiry)
    turn = type(event["momentum"]) is int and event["momentum"] == side
    if expires <= now or not (turn or models):
        return None
    return dict(frame=frame, bar_end_utc=end.isoformat(), momentum=turn, cta=models, stale_after=expires.isoformat())


def _flag(asset, key, pos, feeds, release, now, expires):
    due, released = release
    z, p, net = pos["z"], pos["pctl"], pos["net_side"]
    direction = tail(z, p)
    if (not direction or pos["group"] != _group(key) or pos["obs_date"] != due
            or type(net) is not int or abs(net) > 1):
        return None
    quote_side = QUOTES[asset][1] * direction
    confirmations = []
    for name, frame in (("trend", "D"), ("technicals-h4", "H4")):
        values, built = feeds[name]
        try:
            check = _confirmation(asset, values[asset], frame, -quote_side, built, released, now, expires)
            if check:
                confirmations.append(check)
        except BAD:
            continue
    if confirmations:
        return dict(asset=asset, contract=key, group=pos["group"], obs_date=due,
                    release_utc=released.isoformat(), net_side=net, z=z, pctl=p, tail=direction,
                    quote_side=quote_side, confirmations=confirmations)


def enrich(edition, docs):
    """After ranking only. Keep the unmodified edition for C14 and the C11 text."""
    now = _time(edition["built_at"])
    feeds = {name: _read(edition, docs, name, now) for name in ("cftc", "trend", "technicals-h4")}
    sources = {k: bool(v[0]) for k, v in feeds.items()}
    due, released = expected_report(now)
    if not due or not sources["cftc"] or not (sources["trend"] or sources["technicals-h4"]):
        return dict(edition, squeeze_sources=sources)
    released = _time(released)
    # Schedule shifts can put two position dates on the same release.
    # expected_report selected the newest. Expire at the next later release.
    upcoming = (release_utc(date.fromisoformat(due) + timedelta(days=i)) for i in range(1, 16))
    next_report = min(t for t in upcoming if t and t > now)
    limit = min(now + timedelta(hours=20), next_report)
    result = []
    for row in edition["rows"]:
        flags = []
        x = row["x"]
        expires = min(limit, _time(x["stale_after"])) if x.get("stale_after") else limit
        for asset, key in _markets(row):
            try:
                pos = feeds["cftc"][0][key]
                if item := _flag(asset, key, pos, feeds, (due, released), now, expires):
                    flags.append(item)
            except BAD:
                continue
        result.append(dict(row, squeezes=flags) if flags else row)
    return dict(edition, rows=result, squeeze_sources=sources)
