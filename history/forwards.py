"""Published forward points. Each source uses its own contemporaneous spot."""
from __future__ import annotations

import csv
from datetime import date, datetime
import io
import json
import math

from hybrid import transport
from . import catalog, sources

DAYS = {"1W": 7, "2W": 14, "1M": 30, "3M": 91, "6M": 182, "1Y": 365}
CFETS = "https://www.chinamoney.org.cn/r/cms/www/chinamoney/data/fx/fx-sw-curv-{}.json"
PUBLISHED = {"USDCNY", "USDJPY", "EURUSD", "GBPUSD", "AUDUSD", "USDHKD"}
BOE = "https://www.bankofengland.co.uk/boeapps/database/"
BOE_TABLE = BOE + "FromShowColumns.asp?searchText=forward+exchange+rate"
BOE_DATA = (BOE + "_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/1963&Dateto=now"
            "&SeriesCodes=XUDLDS1,XUDLDS3,XUDLDS6,XUDLDSY,XUDLUSS&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
STERLING = {"1M": "XUDLDS1", "3M": "XUDLDS3", "6M": "XUDLDS6", "1Y": "XUDLDSY"}


def scale(pair):
    return 100 if pair.endswith("JPY") else 10_000


def _spec(spot, tenor, suffix, name, provider, url, note):
    pair = spot["id"]
    spec = catalog.item(
        f"FWD_{pair}_{tenor}_{suffix}", f"{spot['name']} {tenor} · {name}", "FX", "TRADED",
        spot["region"], "fwd_official", pair,
        aliases=spot["aliases"] + " forward swap points " + provider,
        cal=spot["calendar"], bar="close", unit="pips", source=provider, tenor=tenor,
        conv=f"TRADED · {note}")
    spec.update(source_url=url, source_note=f"{note} {scale(pair):,} points per unit.",
                second_source_url="", second_source_note="", prefix_url="", prefix_note="",
                licence=catalog.PRIVATE)
    if suffix == "B":
        spec["discontinued"] = "2021-06-30"
    return spec


def universe():
    entries = []
    for spot in catalog.raw_universe():
        pair = spot["id"]
        if pair not in PUBLISHED:
            continue
        code = pair[:3] + "." + pair[3:]
        for tenor in DAYS:
            entries.append(_spec(spot, tenor, "O", "CFETS", "CFETS", CFETS.format(code),
                f"{code} {tenor} · published 16:30 China curve, quotes or trades. "
                "Spot from published outright less points. Daily snapshot."))
            if pair == "GBPUSD" and tenor in STERLING:
                entries.append(_spec(spot, tenor, "B", "BoE · Discontinued", "Bank of England",
                    BOE_TABLE, f"BoE {STERLING[tenor]} less synchronous XUDLUSS spot. Ends 30 Jun 2021."))
    return entries


def _sterling(body):
    out = {tenor: {} for tenor in STERLING}
    for row in csv.DictReader(io.StringIO(body.decode("utf-8-sig"))):
        stamp = datetime.strptime(row["DATE"], "%d %b %Y").date().isoformat()
        if stamp > "2021-06-30" or row["XUDLUSS"] in ("", ".."):
            continue
        for tenor, code in STERLING.items():
            if row[code] not in ("", ".."):
                spot = float(row["XUDLUSS"])
                out[tenor][stamp] = (round((float(row[code]) - spot) * 10000, 8), spot)
    return out


def _curve(pair):
    from countries import fetch_all
    from countries.mod import market_more
    code = pair[:3] + "." + pair[3:]
    body, info = fetch_all.request_body(("GET", CFETS.format(code), "{}", "{}"))
    if info.get("http") != 200:
        raise ValueError("CFETS unavailable")
    # Countries checks identity and value date of the anchor maturity.
    [(stamp, _)] = market_more.parse(body, {"params": {"kind": "cfwd", "pair": code}})
    curve = json.loads(body)["data"]
    if curve["time"] != "16:30":
        raise ValueError("Unexpected CFETS fixing")
    out = {}
    for row in curve["voArray"]:
        tenor = row["tenor"]
        if tenor not in DAYS:
            continue
        gap = (date.fromisoformat(row["valueDate"]) - date.fromisoformat(stamp)).days
        if tenor in out or abs(gap - DAYS[tenor]) > 20 or gap <= 0:
            raise ValueError("CFETS tenor mismatch")
        points = float(row["points"])
        spot = float(row["swapAllPrc"]) - points / scale(pair)
        out[tenor] = {stamp: (points, spot)}
    return out


def fetch(ctx, spec, start, end):
    pair, tenor = spec["symbol"], spec["tenor"]
    if spec["id"].endswith("_B") and pair == "GBPUSD":
        rows = ctx.once("fwd-boe", lambda: _sterling(transport.get_bytes(BOE_DATA)))[tenor]
    elif spec["id"].endswith("_O") and pair in PUBLISHED:
        rows = ctx.once(("fwd-cfets", pair), lambda: _curve(pair))[tenor]
    else:
        raise ValueError("Unknown official forward")
    points, spot = {}, {}
    for day, (p, s) in rows.items():
        if start <= day <= end and math.isfinite(p) and math.isfinite(s) and s > 0 and s + p/scale(pair) > 0:
            points[day], spot[day] = p, s
    if not points:
        raise ValueError("No dated forward observations")
    return dict(primary=sources._closes(points), spot=spot, secondary=[], prefix=[], rolls=[], warnings=[])
