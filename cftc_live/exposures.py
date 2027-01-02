"""COT risk units, category option deltas and USD notionals. No raw quotes leave this module.

Independently check the two cuts against CFTC *_All. A missing supplemental feed
must never change the main publication. See docs/cftc_exposures.md.
"""
import csv
import datetime as dt
import io
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from .schedule import NY, SEMIWEEKLY_FROM, release_utc

# https://publicreporting.cftc.gov/  *_All contains BOTH report types.
ALL = {"tff": "udgc-27he", "legacy": "srt6-5q2f", "disagg": "rxbv-e226"}
DATE, CODE = "report_date_as_yyyy_mm_dd", "cftc_contract_market_code"
KIND, UNITS, OI = "futonly_or_combined", "contract_units", "open_interest_all"
FINANCIAL = ("lev", "am", "dealer", "nc", "cm")

# Sizes in foreign currency, verified against contract_units on both dates.
# No DXY overlay. The two baskets are disjoint and exhaustive for the tab's IMM pairs.
G10 = dict(EUR=125000, JPY=12500000, GBP=62500, CHF=125000, CAD=100000, AUD=100000, NZD=100000)
EM = dict(MXN=500000, BRL=100000, ZAR=500000)
FX = G10 | EM
DIRECT = {"EUR", "GBP", "AUD", "NZD"}

# (face USD, years). Earliest whole half-year in each deliverable basket,
# not the tenor in the product name. A synthetic issue, never a CTD claim.
# https://www.cmegroup.com/articles/2024/calculating-us-treasury-futures-conversion-factors.html
UST = {"UST2": (200000, 2), "UST5": (100000, 4.5), "UST10": (100000, 6.5),
       "ULTRA10": (100000, 9.5), "BOND": (100000, 15), "ULTRA": (100000, 25)}
NODES = (2, 3, 5, 7, 10, 20, 30)


def comparison(day):
    """Exact same weekday. Keep the inaugural Monday/Wednesday as labelled raw context."""
    pos = dt.date.fromisoformat(day)
    if release_utc(pos) is None:
        raise ValueError("unscheduled report")
    prior = pos - dt.timedelta(weeks=1)
    dow = ("Mon", "Tue", "Wed")[pos.weekday()]
    if pos >= SEMIWEEKLY_FROM > prior:
        return (SEMIWEEKLY_FROM - dt.timedelta(days=6)).isoformat(), f"{dow} vs Tue (transition)"
    return prior.isoformat(), f"{dow} vs {dow}"


def _number(n):
    return type(n) in (float, int) and math.isfinite(n)


def usd_per_ccy(payload, ccy, dates, now):
    """Use ONLY the completed 16:00–17:00 New York hour of the exact report day."""
    result, = payload["chart"]["result"]
    meta = result["meta"]
    symbols = {ccy+"USD=X"} if ccy in DIRECT else {ccy+"=X", "USD"+ccy+"=X"}
    if (meta["symbol"] not in symbols or meta["currency"] != ("USD" if ccy in DIRECT else ccy)
            or meta["instrumentType"] != "CURRENCY" or meta["dataGranularity"] != "1h"):
        raise ValueError("wrong FX instrument or cut")
    quote, = result["indicators"]["quote"]
    ts = result["timestamp"]
    if any(len(quote[k]) != len(ts) for k in ("open", "high", "low", "close")):
        raise ValueError("incomplete hourly array")
    values = []
    for day in dates:
        end = dt.datetime.combine(dt.date.fromisoformat(day), dt.time(17), NY)
        start = int(end.timestamp()) - 3600
        if (now < end or ts.count(start) != 1 or not _number(meta.get("regularMarketTime"))
                or meta["regularMarketTime"] < end.timestamp()):
            raise ValueError("incomplete or ambiguous NY close")
        idx = ts.index(start)
        o, h, l, c = (quote[key][idx] for key in ("open", "high", "low", "close"))
        if (not all(_number(x) for x in (o, h, l, c)) or l == h
                or not 0 < l <= min(o, c) <= max(o, c) <= h):
            raise ValueError("missing or invalid NY close")
        values.append(c if ccy in DIRECT else 1/c)
    return values


def _yield(row, years):
    """Linearly interpolate par yields in percentage points only between required nodes."""
    left = max(n for n in NODES if n <= years)
    right = min(n for n in NODES if n >= years)
    a, b = (float(row[f"{i} Yr"]) for i in (left, right))
    if not (-5 <= a <= 30 and -5 <= b <= 30):
        raise ValueError("invalid Treasury percentage")
    return (a if left == right else a + (b-a) * (years-left)/(right-left)) / 100


def contract_dv01(face, years, y):
    """USD gain for 1 bp lower yield, symmetric cash bump / model conversion factor.
    https://www.cmegroup.com/trading/interest-rates/files/Calculating_the_Dollar_Value_of_a_Basis_Point.pdf
    """
    coupon = math.floor(y * 800 + 0.5) / 800  # nearest 1/8 percentage point
    periods = int(years * 2)

    def price(rate):
        v = 1 / (1 + rate/2)
        return v**periods + coupon/2 * sum(v**t for t in range(1, periods+1))

    factor = round(price(0.06), 4)
    return face * (price(y-0.0001) - price(y+0.0001)) / (2*factor)


def treasury_factors(rows, dates):
    out = {}
    for day in dates:
        stamp = dt.date.fromisoformat(day).strftime("%m/%d/%Y")
        matches = [r for r in rows if r.get("Date") == stamp]
        if len(matches) != 1:
            return {}
        for key, (face, years) in UST.items():
            try:
                value = contract_dv01(face, years, _yield(matches[0], years))
            except (KeyError, ValueError, TypeError, ZeroDivisionError):
                continue
            if value > 0 and math.isfinite(value):
                out.setdefault(key, []).append(value)
    return {k: v for k, v in out.items() if len(v) == 2}


def _get(url, params=None):
    """Two bounded attempts. Never print payloads, raw prices or request diagnostics."""
    for attempt in range(2):
        try:
            r = requests.get(url, params=params, headers={"User-Agent": "macro-desk-cftc-tab/1.0"},
                             timeout=(3, 10))
            r.raise_for_status()
            return r
        except requests.RequestException as exc:
            if attempt or (exc.response is not None and 400 <= exc.response.status_code < 500):
                raise
            time.sleep(1)


def _fx(ccy, dates, now):
    symbol = (ccy + "USD" if ccy in DIRECT else ccy) + "=X"
    resp = _get("https://query1.finance.yahoo.com/v8/finance/chart/" + symbol,
                {"interval": "1h", "range": "1mo"})
    return usd_per_ccy(resp.json(), ccy, dates, now)


def _treasury(dates):
    rows = []
    for year in sorted({d[:4] for d in dates}):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={year}&page&_format=csv")
        rows.extend(csv.DictReader(io.StringIO(_get(url).text)))
    return treasury_factors(rows, dates)


def _supplement(report, codes, dates, fields):
    """Two dates x two types x the desk contracts, well below the row limit."""
    filt = (f"{CODE} in({','.join(repr(c) for c in sorted(codes))}) and "
            f"{DATE} in({','.join(repr(d+'T00:00:00.000') for d in dates)})")
    response = _get("https://publicreporting.cftc.gov/resource/" + ALL[report] + ".csv",
                    {"$select": ",".join(sorted(fields | {KIND, UNITS})), "$where": filt, "$limit": 1000})
    pairs = {}
    date_keys = {d+suffix: d for d in dates for suffix in ("", "T00:00:00", "T00:00:00.000")}
    for row in csv.DictReader(io.StringIO(response.text)):
        if row[CODE] not in codes or row[KIND] not in ("FutOnly", "Combined"):
            continue
        date = date_keys.get(row[DATE])
        if not date:
            continue
        key = row[CODE], date, row[KIND]
        pairs[key] = row if key not in pairs or pairs[key] == row else None
    return pairs


def _count(value):
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    if _number(value) and value >= 0 and value == int(value):
        return int(value)


def _position(row, fields):
    """Original counts only. Spreads consume OI on both sides and cancel in net."""
    if row:
        oi, long, short, *spreads = [_count(row.get(k)) for k in fields]
        spread = spreads[0] if spreads else 0
        if oi and None not in (long, short, spread) and max(long, short)+spread <= oi:
            return oi, long, short, spread


def _units(key, row):
    if key in FX:
        return f"(CONTRACTS OF {key} {FX[key]:,})"
    if key in UST:
        return f"(CONTRACTS OF ${UST[key][0]:,} FACE VALUE)"
    return row.get(UNITS)


def _values(primary, source, key, code, day, fields, main=None):
    """Futures-only net and the options wedge. A lagging/revised secondary row cannot reprice the tab.

    Futures plus options is their sum, and must equal the tab's own combined row when `main` is given."""
    fut = source.get((code, day, "FutOnly"))
    combined = source.get((code, day, "Combined"))
    p = _position(fut, fields)
    if (not p or not fut.get(UNITS) or fut[UNITS] != _units(key, fut)
            or p != _position(primary.get((code, day)), fields)):
        return None, None
    net = p[1]-p[2]
    c = _position(combined, fields)
    if (not c or c[0] < p[0] or combined.get(UNITS) != fut[UNITS]
            or (main is not None and c != _position(main.get((code, day)), fields))):
        return net, None
    return net, c[1]-c[2]-net


def _risk(nets, factors):
    """Revalue each leg on its own date. Sum USD risk, never heterogeneous contract counts."""
    if "UST10" not in factors:
        return {}
    amounts = {k: [a*b for a, b in zip(nets[k], factors[k])] for k in UST if k in nets and k in factors}
    if len(amounts) == len(UST):
        amounts["total"] = [math.fsum(x) for x in zip(*amounts.values())]
    out = {}
    for key, (old, new) in amounts.items():
        ty0, ty1 = old/factors["UST10"][0], new/factors["UST10"][1]
        out[key] = dict(dv01=round(new, 2), dv01_chg=round(new-old, 2),
                        ty=round(ty1, 2), ty_chg=round(ty1-ty0, 2))
    return out


def _dollars(nets, spots):
    """Long foreign currency = short USD, including inverse spot quotes."""
    missing = [c for c in FX if c not in nets or c not in spots]
    out = {"missing": missing}
    for name, basket in (("G10", G10), ("EM", EM), ("total", FX)):
        if any(c in missing for c in basket):
            continue
        old, new = (math.fsum(-nets[c][i]*size*spots[c][i] for c, size in basket.items()) for i in (0, 1))
        out[name] = dict(usd=round(new), chg=round(new-old))
    return out


def _optional(name, task):
    try:
        return task.result()
    except Exception as exc:
        print(f"COT supplemental {name} unavailable ({type(exc).__name__})", file=sys.stderr)
        return {}


def exposures(data, rows, groups, spreads, day, now, main=None):
    """`data` = futures-only reports, `main` = the combined reports behind the tab. Risk and USD count both."""
    prior, leg = comparison(day)
    dates = (prior, day)
    active = [r for r in rows if r["d"] == day]
    primary, tab = {}, {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        reports = {}
        for report, frame in data.items():
            cols = {CODE, DATE, OI}
            for k, (rep, long, short, _) in groups.items():
                if rep == report:
                    cols.update([long, short])
                    if k in spreads:
                        cols.add(spreads[k])
            if not cols.issubset(frame.columns):
                continue
            cuts = frame[frame[DATE].isin(dates)]
            primary[report] = {(r[CODE], r[DATE]): r for r in cuts.to_dict("records")}
            if main is not None:
                both = main[report]
                both = both[both[DATE].isin(dates)]
                tab[report] = {(r[CODE], r[DATE]): r for r in both.to_dict("records")}
            codes = {r["code"] for r in active if report in (r["report"], "legacy")}
            if codes:
                reports[report] = pool.submit(_supplement, report, codes, dates, cols)
        if not reports:
            return {}
        keys = {r["key"] for r in active}
        curve = pool.submit(_treasury, dates) if keys.intersection(UST) else None
        fx = {c: pool.submit(_fx, c, dates, now) for c in FX if c in keys}
        combined = {rep: _optional(rep, task) for rep, task in reports.items()}
        factors = _optional("Treasuries", curve) if curve else {}
        spots = {c: v for c, task in fx.items() if (v := _optional(c, task))}

    nets, nets_fut = {g: {} for g in FINANCIAL}, {g: {} for g in FINANCIAL}
    wedges = {}
    for row in active:
        key = row["key"]
        for g in row["g"]:
            rep, long, short, _ = groups[g]
            if rep not in combined:
                continue
            fields = [OI, long, short] + ([spreads[g]] if g in spreads else [])
            values = [_values(primary[rep], combined[rep], key, row["code"], d, fields,
                              tab[rep] if main is not None else None) for d in dates]
            net, wedge = zip(*values)
            if None not in net and g in nets:
                nets_fut[g][key] = net
                if None not in wedge:  # never pass futures only off as the full position
                    nets[g][key] = tuple(a+b for a, b in zip(net, wedge))
            if None not in wedge:
                # Equity and commodity contract multipliers must also match across dates.
                units = {combined[rep][row["code"], d, "FutOnly"][UNITS] for d in dates}
                if len(units) == 1:
                    wedges.setdefault(key, {})[g] = dict(net=wedge[1], chg=wedge[1]-wedge[0])
    return {"d": day, "from": prior, "leg": leg, "wedge": wedges,
            "ust": {g: _risk(n, factors) for g, n in nets.items()},
            "usd": {g: _dollars(n, spots) for g, n in nets.items()},
            "ust_fut": {g: _risk(n, factors) for g, n in nets_fut.items()},
            "usd_fut": {g: _dollars(n, spots) for g, n in nets_fut.items()}}
