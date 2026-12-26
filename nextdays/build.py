"""Watch > Next 2 days: the coming releases, the markets each one usually moves, and what is unusual in them now.

    python -m nextdays.build --out out

study.json (made once, 26 Dec 2026, docs/next2days.md) says which releases move which markets. This job adds today's
calendar and today's markets and writes nextdays.json for the page. Dates, moves and ratios only: no price or yield
level is written. A source that fails is named in the file and costs only its own part.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import calendar, markets

DAYS = 12           # the page shows two or five; the rest answers "what is the next one that matters"
SGT, NY = ZoneInfo("Asia/Singapore"), ZoneInfo("America/New_York")
EXCHANGE = {"New York": "XNYS", "Toronto": "XTSE", "London": "XLON", "Frankfurt": "XFRA", "Paris": "XPAR", "Madrid": "XMAD",
            "Zurich": "XSWX", "Stockholm": "XSTO", "Oslo": "XOSL", "Tokyo": "XTKS", "Shanghai": "XSHG", "Hong Kong": "XHKG",
            "Seoul": "XKRX", "Taipei": "XTAI", "Mumbai": "XBOM", "Jakarta": "XIDX", "Manila": "XPHS", "Bangkok": "XBKK",
            "Kuala Lumpur": "XKLS", "Singapore": "XSES", "Sydney": "XASX", "Wellington": "XNZE"}
HOME = dict(JKSE="Jakarta", PSEI="Manila", SMI="Zurich", KOSPI="Seoul", KOSDAQ="Seoul", N225="Tokyo", TAIEX="Taipei",
            HSI="Hong Kong", HSCEI="Hong Kong", ASX200="Sydney", SPX="New York", RTY="New York", US="New York", UK="London",
            JP="Tokyo", AU="Sydney", CA="Toronto", SE="Stockholm", KR="Seoul", SG="Singapore")
FRESH = timedelta(hours=30)


def trading(market):
    """day -> did this market trade? By its own exchange, so a local holiday is not a missed close. Every working day
    counts for currencies and futures, and where the library cannot say."""
    code = EXCHANGE.get(HOME.get(market[:2] if markets.is_yield(market) else market))
    try:
        import exchange_calendars as xc
        book = xc.get_calendar(code) if code else None
    except Exception:  # noqa: BLE001  a missing library may only make a close look later, never fresher
        book = None

    def on(day):
        return book.is_session(str(day)) if book and day <= book.last_session.date() else calendar.workday(day)
    return on


def shut(now, days):
    """The weekdays on which an exchange of the desk is closed: [{d, closed, open, unknown}]. `open` is there only when it
    is the shorter list. `unknown` names those whose holidays the library does not have yet: Shanghai, Mumbai and
    Singapore publish theirs late in the year before."""
    import exchange_calendars as xc
    first, out = now.astimezone(SGT).date(), []
    for i in range(days + 1):
        day = first + timedelta(days=i)
        if day.weekday() >= 5:
            continue
        state = dict(closed=[], open=[], unknown=[])
        for place, code in EXCHANGE.items():
            book = xc.get_calendar(code)
            if day > book.last_session.date():
                known = (day.month, day.day) == (1, 1) and place in ("Shanghai", "Singapore")
                state["closed" if known else "unknown"].append(place)
            else:
                state["open" if book.is_session(str(day)) else "closed"].append(place)
        if state["closed"]:
            few = len(state["closed"]) <= len(state["open"])
            out.append(dict(d=str(day), **{k: v for k, v in state.items() if v and not (k == "open" and few)}))
    return out


def implied(doc):
    """{id: (one-month implied volatility, its date)} from the Vol tab's 21-session snapshot."""
    rows = json.loads(gzip.decompress(base64.b64decode(doc["data"])))
    return {r[0]: (r[12][2], r[5]) for r in rows if len(r) > 12 and r[12] and r[12][2] is not None}


def session(t):
    """The trading day a release falls in: a new one starts at 17:00 New York."""
    return (t.astimezone(NY) + timedelta(hours=7)).date()


def stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def table(now, closes, listed, vols):
    """{market: what the page prints beside it}."""
    out = {}
    for market, (days, values) in closes.items():
        ids = {market, *markets.ATTENTION.get(market, ())}
        row = markets.describe(market, days, values, now, [r for r in listed if re.split(r"[:_]W$|:", r["id"])[0] in ids],
                               trading(market))
        vol = vols.get(markets.IMPLIED.get(market, market))
        if vol and row["unit"] == "%":
            # One-month implied volatility as the average one-day move it prices: sigma / sqrt(252) * sqrt(2 / pi).
            row["implied"] = dict(day=round(vol[0] / 252 ** .5 * .798, 2), date=vol[1],
                                  **markets.missed(date.fromisoformat(vol[1]), now),
                                  **({"by": markets.IMPLIED[market]} if market in markets.IMPLIED else {}))
        out[market] = row
    return out


def events(rows, types, table, season):
    out = []
    for r in rows:
        kind = types[r["type"]]
        shown = []
        for m in kind["markets"]:
            line = {**m}
            if m["m"] in table:
                day = table[m["m"]]["day"]
                line["usual"] = round(m["est"] * day, 1 if table[m["m"]]["unit"] == "bp" else 3)
                if season:
                    line["season"] = markets.season(m["m"], session(r["t"]), *season)
            shown.append({k: v for k, v in line.items() if v is not None})
        crit = max((table[m["m"]]["score"] + (1 if m.get("season", {}).get("strong") else 0) for m in shown if m["m"] in table), default=0)
        out.append(dict(id=r["type"], name=kind["name"], country=kind["country"], utc=stamp(r["t"]), tier=kind["tier"],
                        est=kind["est"], crit=crit, markets=shown,
                        **{k: r[k] for k in ("cons", "prev") if r[k]},
                        **({"estimated": True} if r["trust"] == "estimate" else {}),
                        **({"also": sorted(stamp(t) for t in r["also"])} if r["also"] else {})))
    return out


def fresh(text, now):
    return now - datetime.fromisoformat(text.replace("Z", "+00:00")) < FRESH


def build(now, read=calendar.get, closes=markets.closes, closed=shut, folder="supabase/migrations", pause=1.5):
    types = calendar.study()
    rows, small, state = calendar.collect(now, DAYS, folder, read, pause)
    if state["consensus calendar"] == "missing" and state["ForexFactory"] == "missing":
        raise SystemExit("Both consensus calendars failed: the last edition stays")

    def optional(label, load, empty):
        try:
            state[label] = "ok"
            return load()
        except Exception as exc:  # noqa: BLE001  the page names what is missing
            state[label] = "missing"
            print(label, "failed:", type(exc).__name__)
            return empty

    def attention():
        doc = json.loads(read(calendar.DESK + "attention-data/desk_attention.json"))
        if not fresh(doc["built_at"], now):
            state["Attention list"] = "more than a day old, left out"
            return []
        # A four-hour or daily reading can expire after the morning list was written.
        ends = [(r, (r.get("x") or {}).get("stale_after")) for r in doc["rows"] if not r.get("stale")]
        return [r for r, end in ends if not end or datetime.fromisoformat(end.replace("Z", "+00:00")) > now]

    def seasonality():
        folder = calendar.DESK + "seasonality-data/"
        return json.loads(read(folder + "upcoming.json")), json.loads(read(folder + "meta.json"))
    listed = optional("Attention list", attention, [])
    vols = optional("implied volatility", lambda: implied(json.loads(read(calendar.DESK + "vol-data/snap/21.json"))), {})
    season = optional("seasonality", seasonality, None)
    holidays = optional("exchange holidays", lambda: closed(now, DAYS), [])
    need = sorted({m["m"] for r in rows for m in types[r["type"]]["markets"]})
    got = table(now, closes(need, now), listed, vols)
    lost = [markets.name(m) for m in need if m not in got]
    if len(lost) > len(need) / 2:
        raise SystemExit("Most closes failed: the last edition stays")
    late = sum("late" in m for m in got.values())
    state["closes"] = ("missing for " + ", ".join(lost) if lost else
                       f"behind for {late} of {len(got)} markets" if late > len(got) / 2 else "ok")
    return dict(version=1, built_at=stamp(now), until=stamp(now + timedelta(days=DAYS)), sources=state, shut=holidays,
                markets=got, events=events(rows, types, got, season),
                smaller=[dict(utc=stamp(r["t"]), country=r["country"], name=r["name"][:1].upper() + r["name"][1:],
                              **{k: r[k] for k in ("cons", "allday") if r.get(k)}) for r in small])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    out = Path(ap.parse_args().out)
    doc = build(datetime.now(UTC))
    out.mkdir(parents=True, exist_ok=True)
    (out / "nextdays.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    print(f"{len(doc['events'])} studied releases, {len(doc['smaller'])} smaller, {len(doc['markets'])} markets;",
          "; ".join(f"{k}: {v}" for k, v in doc["sources"].items()))


if __name__ == "__main__":
    main()
