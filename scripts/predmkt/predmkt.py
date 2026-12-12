#!/usr/bin/env python3
"""Prediction-market odds for the Macro Takeaways digests (Polymarket + Kalshi).

Stdlib only, no keys. Pulls the macro-relevant open contracts from the public
Polymarket Gamma API and Kalshi trade API, and writes to --out:
  predmkt_latest.md    compact table the digests read (copied to Drive daily)
  predmkt_latest.json  same rows, machine-readable
  predmkt_daily.csv    one row per contract per run (history for our own changes)

Usage: python3 -I predmkt.py --out DIR
"""
import argparse, csv, gzip, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from math import isfinite

GAMMA = "https://gamma-api.polymarket.com/events"
KALSHI = "https://api.elections.kalshi.com/trade-api/v2/events"
# Polymarket /events serves limit>50 pages gzip-only (HTTP 406 without this header, from 13 Nov 2026).
UA = {"User-Agent": "macro-desk-predmkt/1.0", "Accept-Encoding": "gzip", "Accept": "application/json"}

# Polymarket tags to sweep, and the bucket each lands in (first match wins on title/tags below).
PM_TAGS = ["fed-rates", "Global-Rates", "economy", "inflation", "oil", "commodities", "japan",
           "china", "geopolitics", "tariffs", "middle-east", "ukraine", "taiwan", "europe"]
PM_DROP_TAGS = {"sports", "esports", "crypto", "crypto-prices", "pop-culture", "tweets-markets",
                "mention-markets", "ai", "tech", "big-tech", "ipo", "ipos", "games", "weather",
                "science", "aliens", "culture", "movies", "music", "awards"}
PM_DROP_TITLE = re.compile(r"mayor|governor|house election winner|senate election winner|"
                           r"# tweets|eggs|gas prices on|earthquake|ai model|ai company|nobel|"
                           r"\bpope\b|largest company|turnout|# of seats|place\b|next israeli minister|who will visit|"
                           r"secretary of|internet blackout", re.I)
PM_MIN_LIQ, PM_MIN_V24, PM_BIG_LIQ = 25_000, 10_000, 250_000
BUCKET_CAP = 20  # events per bucket in the markdown, by 24h volume

# Kalshi series kept (picked 28 Oct 2026 from 1,957 Economics/Financials series by open interest).
KALSHI_SERIES = ["KXFEDDECISION", "KXFED", "KXRATECUTCOUNT", "KXFEDFUNDSYEAR", "KXFEDCOMBO",
                 "KXCPI", "KXCPICORE", "KXCPIYOY", "KXCPICOREYOY", "KXU3", "KXPAYROLLS", "KXGDP",
                 "KXRECSSNBER", "KXCBDECISIONEU", "KXCBDECISIONJAPAN", "KXCBDECISIONCANADA",
                 "KXCBDECISIONAUSTRALIA", "KX10YRDIRHM", "KX10YRDIRLM", "KX2YRDIRLM", "KXUSDX",
                 "KXAAAGASM"]

BUCKETS = [
    ("Central banks & rates", re.compile(r"\bfed\b|fomc|rate (cut|hike)|bank of|central bank|ecb|boj|"
                                         r"rba|boc|treasury|yield|interest rate|dissent|funds rate", re.I)),
    ("Data & inflation", re.compile(r"\b(cpi|pce|ppi|inflation|gdp|unemployment|payrolls?|jobs|recession)\b", re.I)),
    ("Energy & commodities", re.compile(r"oil|crude|wti|brent|gold|silver|natural gas|copper|hormuz|"
                                        r"opec|diesel|gas price", re.I)),
    ("Trade & tariffs", re.compile(r"tariff|trade deal|trade deficit|sanction", re.I)),
    ("Geopolitics", re.compile(r"ceasefire|invade|military|strike|war|blockade|iran|israel|russia|"
                               r"ukraine|china|taiwan|korea|clash|putin|xi\b", re.I)),
    ("Elections & politics", re.compile(r"election|senate|house|president|prime minister|nominee|"
                                        r"out by|out before|leader", re.I)),
]


NOW_ISO = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                body = r.read()
                if r.headers.get("Content-Encoding", "").lower() == "gzip" or body[:2] == b"\x1f\x8b":
                    body = gzip.decompress(body)
                return json.loads(body)
        except Exception as e:  # noqa: BLE001 - network flake or 429
            if i == tries - 1:
                print(f"WARN fetch failed {url[:120]}: {e}", file=sys.stderr)
                return None
            time.sleep(4 * (i + 1))  # Kalshi answers 429 to bursts


def f(x):
    try:
        value = float(x)
        return value if isfinite(value) else None
    except (TypeError, ValueError):
        return None


def bucket(text):
    for name, rx in BUCKETS:
        if rx.search(text):
            return name
    return "Other macro"


def book_quote(bid, ask):
    """Compare quoted decimals at the inclusive ten-cent boundary on both venues."""
    if bid is None or ask is None or not 0 <= bid < ask <= 1:
        return None, False
    if Decimal(str(ask)) - Decimal(str(bid)) > Decimal("0.10"):
        return None, True
    return (bid + ask) / 2, False


def pm_quote(m):
    """-> (price, wide). wide: bid and ask are more than 10c apart, so the price is the last trade, not a mid."""
    bid, ask = f(m.get("bestBid")), f(m.get("bestAsk"))
    mid, wide = book_quote(bid, ask)
    if mid is not None:
        return mid, wide
    lt = f(m.get("lastTradePrice"))
    if lt is not None and lt > 0:
        return lt, wide
    try:
        return f(json.loads(m.get("outcomePrices") or "[]")[0]), wide
    except (ValueError, IndexError, TypeError):
        return None, wide


def pm_price(m):
    return pm_quote(m)[0]


def past(end, now_iso=None):
    """True when a sub-market's end date or time is already behind us (a date alone counts through its own day)."""
    now_iso = now_iso or NOW_ISO
    end = (end or "").strip()
    if not end:
        return False
    return end < now_iso if len(end) > 10 else end < now_iso[:10]


def kalshi_quote(m):
    """-> (price, wide), as pm_quote."""
    bid, ask, last = f(m.get("yes_bid_dollars")), f(m.get("yes_ask_dollars")), f(m.get("last_price_dollars"))
    mid, wide = book_quote(bid, ask)
    return (mid if mid is not None else last), wide


def tag(o):
    return " (last, wide)" if o.get("wide") else ""


def polymarket():
    seen, rows = set(), []
    for tag in PM_TAGS:
        q = urllib.parse.urlencode({"closed": "false", "active": "true", "limit": 100,
                                    "tag_slug": tag, "order": "volume24hr", "ascending": "false"})
        for e in get(f"{GAMMA}?{q}") or []:
            if e["id"] in seen:
                continue
            seen.add(e["id"])
            tags = {(t.get("slug") or "").lower() for t in e.get("tags") or []}
            if tags & PM_DROP_TAGS or PM_DROP_TITLE.search(e.get("title", "")):
                continue
            liq, v24 = f(e.get("liquidity")) or 0, f(e.get("volume24hr")) or 0
            if liq < PM_MIN_LIQ or (v24 < PM_MIN_V24 and liq < PM_BIG_LIQ):
                continue
            outs = []
            for m in e.get("markets") or []:
                if m.get("closed") or not m.get("active", True):
                    continue
                if past(m.get("endDate")):  # a dated sub-market whose day is over, still listed as open
                    continue
                p, wide = pm_quote(m)
                if p is None:
                    continue
                label = m.get("groupItemTitle") or m.get("question") or ""
                outs.append({"label": label.strip(), "p": p, "wide": wide, "d1": f(m.get("oneDayPriceChange")),
                             "d7": f(m.get("oneWeekPriceChange")), "end": (m.get("endDate") or "")[:10],
                             "id": f"pm:{m.get('id')}"})
            if not outs:
                continue
            outs.sort(key=lambda o: -o["p"])
            rows.append({"venue": "Polymarket", "title": e["title"].strip(),
                         "bucket": bucket(e["title"] + " " + " ".join(tags)),
                         "v24": v24, "liq": liq, "end": (e.get("endDate") or "")[:10],
                         "url": f"https://polymarket.com/event/{e.get('slug')}", "outcomes": outs})
    return rows


def kalshi():
    rows = []
    for s in KALSHI_SERIES:
        time.sleep(0.5)
        d = get(f"{KALSHI}?series_ticker={s}&status=open&with_nested_markets=true&limit=10") or {}
        evs = sorted(d.get("events") or [], key=lambda e: min((m.get("close_time") or "9")
                                                              for m in e.get("markets") or [{}]))
        for e in evs[:2]:  # nearest two events per series
            ms = e.get("markets") or []
            v24 = sum(f(m.get("volume_24h_fp")) or 0 for m in ms)
            oi = sum(f(m.get("open_interest_fp")) or 0 for m in ms)
            if oi < 20_000 and v24 < 1_000:
                continue
            outs = []
            for m in ms:
                if (m.get("close_time") or "9") < NOW_ISO:  # already past its close, not yet settled
                    continue
                last = f(m.get("last_price_dollars"))
                p, wide = kalshi_quote(m)
                if p is None:
                    continue
                prev = f(m.get("previous_price_dollars"))
                outs.append({"label": (m.get("yes_sub_title") or m.get("subtitle") or m["ticker"]).strip(),
                             "p": p, "wide": wide, "d1": (p - prev) if prev is not None and last else None, "d7": None,
                             "strike": f(m.get("floor_strike")), "type": m.get("strike_type"),
                             "end": (m.get("close_time") or "")[:10], "id": f"k:{m['ticker']}"})
            if not outs:
                continue
            row = {"venue": "Kalshi", "title": f"{e.get('title', '').strip()} ({e.get('sub_title') or ''})".replace(" ()", ""),
                   "bucket": bucket(e.get("title", "") + " " + s), "v24": v24, "liq": oi,
                   "end": min(o["end"] for o in outs),
                   "url": f"https://kalshi.com/markets/{s.lower()}", "outcomes": outs}
            ladder = [o for o in outs if o.get("type") == "greater" and o.get("strike") is not None]
            if len(ladder) >= 3:  # "Above X" ladder: read off the implied median
                ladder.sort(key=lambda o: o["strike"])
                row["ladder"] = True
                row["outcomes"] = ladder
                if not consistent(ladder):
                    row["ladder_warning"] = "Invalid ladder. Raw quotes only. No implied distribution."
                    rows.append(row)
                    continue
                row["median"] = implied_median(ladder)
                # Goel (2026, IREF 105577): the implied IQR tracks surprise MAGNITUDE (not direction);
                # its 10-90 band covered only ~2/3 of CPI prints 2022-26. Kept for our own calibration log.
                q = {k: implied_quantile(ladder, k) for k in (0.10, 0.25, 0.75, 0.90)}
                if q[0.25] is not None and q[0.75] is not None:
                    row["iqr"] = q[0.75] - q[0.25]
                if q[0.10] is not None and q[0.90] is not None:
                    row["w1090"] = q[0.90] - q[0.10]
                if s in ROUNDED_PRINT_SERIES:
                    row["prints"] = print_odds(ladder)
            else:
                outs.sort(key=lambda o: -o["p"])
            rows.append(row)
    return rows


def consistent(ladder):
    """Exceedance probabilities cannot increase as strikes rise."""
    return (bool(ladder)
            and all(isfinite(o["strike"]) and 0 <= o["p"] <= 1 for o in ladder)
            and all(a["strike"] < b["strike"] and a["p"] >= b["p"]
                    for a, b in zip(ladder, ladder[1:])))


def implied_median(ladder):
    return implied_quantile(ladder, 0.5)


# Series that resolve on a figure published to one decimal: "above 0.2" pays only on a print of 0.3 or more,
# so the interpolated median understates the odds of the next print up. Show the odds of each print instead.
ROUNDED_PRINT_SERIES = {"KXCPI", "KXCPICORE", "KXCPIYOY", "KXCPICOREYOY", "KXU3"}


def implied_quantile(ladder, t):
    """Value x with P(outcome <= x) = t, read off the 'Above X' ladder by linear interpolation (paper method)."""
    if not consistent(ladder) or not 0 <= t <= 1:
        return None
    target = 1 - t
    # First exact hit covers both endpoints and the left end of a plateau.
    for o in ladder:
        if abs(o["p"] - target) <= 1e-12:
            return o["strike"]
    for a, b in zip(ladder, ladder[1:]):
        if a["p"] > target > b["p"]:
            return a["strike"] + (a["p"] - target) / (a["p"] - b["p"]) * (b["strike"] - a["strike"])
    return None


def print_odds(ladder):
    """[(label, p)] for each published print: 'above a' minus 'above a+0.1' = P(print = a+0.1); ends open."""
    if not consistent(ladder):
        return []
    out = [(f"<={ladder[0]['strike']:.1f}", 1 - ladder[0]["p"])]
    for a, b in zip(ladder, ladder[1:]):
        lab = f"{b['strike']:.1f}" if abs(b["strike"] - a["strike"] - 0.1) < 1e-6 else f"{a['strike']:.1f}-{b['strike']:.1f}"
        out.append((lab, a["p"] - b["p"]))
    out.append((f">={ladder[-1]['strike'] + 0.1:.1f}", ladder[-1]["p"]))
    return out


def pct(x):
    return "-" if x is None else f"{100 * x:.0f}%"


def chg(x):
    if x is None:
        return ""
    v = round(100 * x)
    return "" if v == 0 else f"{v:+d}"


def num(x):
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:.2f}".rstrip("0").rstrip(".")


def moves(o):
    parts = [f"{k} {chg(o[k])}" for k in ("d1", "d7") if chg(o[k])]
    return f" ({', '.join(parts)})" if parts else ""


def render(rows, stamp):
    order = [b for b, _ in BUCKETS] + ["Other macro"]
    lines = [f"# Prediction-market odds, {stamp}",
             "Polymarket + Kalshi, public APIs. p = mid (or last) YES price = crowd-implied probability; "
             "d1/d7 = change in pp over 1 day / 7 days (Kalshi: d1 only). Polymarket volume and liquidity are USD; "
             "Kalshi volume and open interest are contracts. Ranked by volume within venue. Ladders ('Above X') show P(above) per strike "
             "and the implied median; CPI/unemployment ladders also show IQR, 10-90 width and the odds of each published "
             "print (the figure is rounded to 0.1, so 'above 0.2' means a print of 0.3 or more). Width speaks to the size of a "
             "surprise, not its sign, and Kalshi's 10-90 band has been too narrow (covered ~2/3 of CPI prints 2022-26). Contracts with p under 3% or over 97% are hidden unless they are the "
             "leading outcome. Evidence of what the crowd prices, not a view.", ""]
    for b in order:
        rs = [r for r in rows if r["bucket"] == b]
        if not rs:
            continue
        groups = {venue: sorted((r for r in rs if r["venue"] == venue), key=lambda r: -(r["v24"] or 0))
                  for venue in sorted({r["venue"] for r in rs})}
        # Interleave within-venue ranks under the existing total cap.
        rs = [g[i] for i in range(max(map(len, groups.values()))) for g in groups.values() if i < len(g)][:BUCKET_CAP]
        lines.append(f"## {b}")
        for r in rs:
            activity = (f"v24 {r['v24']:,.0f} contracts; OI {r['liq']:,.0f} contracts" if r['venue'] == 'Kalshi'
                        else f"v24 ${r['v24']:,.0f}; liq ${r['liq']:,.0f}")
            head = f"- {r['title']} [{r['venue']}; resolves {r['end'] or '?'}; {activity}]"
            if r.get("ladder"):
                if r.get("ladder_warning"):
                    head += " " + r["ladder_warning"]
                live = [o for o in r["outcomes"] if 0.03 <= o["p"] <= 0.97]
                med = r.get("median")
                head += f" implied median {num(med)}" if med is not None else ""
                if r.get("iqr") is not None:
                    head += f", IQR {r['iqr']:.2f}" + (f", 10-90 width {r['w1090']:.2f}" if r.get("w1090") is not None else "")
                if r.get("prints"):
                    head += " | print odds " + " · ".join(f"{lab} {pct(p)}" for lab, p in r["prints"] if p >= 0.03)
                body = "; ".join(f">{num(o['strike'])} {pct(o['p'])}{tag(o)}{(' ' + chg(o['d1'])) if chg(o['d1']) else ''}"
                                 for o in live[:8])
            else:
                live = [o for i, o in enumerate(r["outcomes"]) if i == 0 or 0.03 <= o["p"] <= 0.97][:6]
                single = len(r["outcomes"]) == 1
                body = "; ".join(("YES" if single else o['label'][:60]) + f" {pct(o['p'])}{tag(o)}" + moves(o) for o in live)
            lines.append(head + (": " + body if body else ""))
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-events", type=int, default=45)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    now = datetime.now(timezone.utc)
    stamp = f"{now:%Y-%m-%d %H:%M}Z ({(now + timedelta(hours=8)):%a %d %b %H:%M} SGT)"
    pm, ks = polymarket(), kalshi()
    pm.sort(key=lambda r: -(r["v24"] or 0))
    rows = pm[:a.max_events] + ks
    with open(os.path.join(a.out, "predmkt_latest.md"), "w") as fh:
        fh.write(render(rows, stamp) + "\n")
    with open(os.path.join(a.out, "predmkt_latest.json"), "w") as fh:
        json.dump({"asof": now.isoformat(), "rows": rows}, fh, indent=1)
    hist = os.path.join(a.out, "predmkt_daily.csv")
    new = not os.path.exists(hist)
    with open(hist, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["asof", "venue", "id", "event", "outcome", "p"])
        for r in rows:
            for o in r["outcomes"]:
                w.writerow([now.strftime("%Y-%m-%dT%H:%MZ"), r["venue"], o["id"], r["title"], o["label"], f"{o['p']:.4f}"])
    print(f"ok: {len(pm)} Polymarket events ({min(len(pm), a.max_events)} kept), {len(ks)} Kalshi events; "
          f"md {os.path.getsize(os.path.join(a.out, 'predmkt_latest.md'))} bytes")


if __name__ == "__main__":
    main()
