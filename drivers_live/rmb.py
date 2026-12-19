"""Same-cut offshore vs onshore USD quotes. No daily FX proxies, synthetic fills or Fed noon fixes."""
from datetime import UTC, date, datetime, time, timedelta
import json
from zoneinfo import ZoneInfo

from scripts.freshness import is_session

NY = ZoneInfo("America/New_York")
CN = ZoneInfo("Asia/Shanghai")
COUNTRIES = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/countries-data/countries.json"
CFETS = "https://www.chinamoney.org.cn/r/cms/www/chinamoney/data/fx/ccpr-chrt-usd.xml"
PAIR = ("USDCNH", "USDCNY")
DAY = timedelta(days=1)
MIN_PRIOR, MAX_PRIOR = 60, 252

# China.IB in QuantLib 1.44 and XSHG in holidays 0.110 lack 2027 closures.
# CFETS weekday closures, matching the official calendar used for Seasonality.
# https://www.chinamoney.com.cn/chinese/rdgz/20261218/3468757.html
# https://www.gov.cn/zhengce/content/202611/content_7085101.htm
CFETS_2027 = frozenset("0101 0205 0208 0209 0210 0211 0212 0405 0503 0504 0505 0609 0915 "
                     "1001 1004 1005 1006 1007".split())


def parity_day(day):
    # Adjusted interbank working weekends are not weekday FX fixing dates.
    return day.weekday() < 5 and (day.strftime("%m%d") not in CFETS_2027 if day.year == 2027
                                  else is_session("CNY", day))


def joint_day(day):
    return is_session("FX", day) and parity_day(day)


def previous_parity(day):
    prior = day - DAY
    while not parity_day(prior):
        prior -= DAY
    return prior


def price(value):
    # Same wide scale guard as hybrid.duka_guard for USDCNH.
    return type(value) in (int, float) and 3 < value < 15


def validate_hourly(hourly, symbol):
    meta = hourly["meta"]
    if (meta.get("symbol") != symbol or meta.get("currency") != symbol[:3]
            or meta.get("instrumentType") != "CURRENCY" or meta.get("dataGranularity") not in ("60m", "1h")):
        raise ValueError("Unexpected RMB hourly feed")


def close(day):
    return datetime.combine(day, time(17), NY).astimezone(UTC)


def expiry(day):
    nxt = day + DAY
    while not joint_day(nxt):
        nxt += DAY
    return close(nxt).isoformat()


def fixing(doc, day, now):
    """Match the *same dated* Shanghai fixing to the NY close, including the afternoon Asia run."""
    row, = (r for r in doc["rows"] if r.get("c") == "China" and r.get("i") == "fx_fix")
    latest = date.fromisoformat(row["d"])
    issued = datetime.fromisoformat(doc["fetch_utc"])
    if (row["src"] != CFETS or row["ag"] != "China Foreign Exchange Trade System / PBoC"
            or row["u"] != "CNY per USD" or row["b"] != "fx_detail" or row["f"] != "daily"
            or row["st"] != "ok" or row["session_status"] != "fresh" or row["session"] != "CNY"
            or not price(row["v"]) or round(row["v"], 4) != row["v"]
            or not datetime.combine(latest, time(9, 15), CN) <= issued <= now
            or not latest <= date.fromisoformat(doc["as_of"]) <= now.astimezone(CN).date()
            or not parity_day(latest)):
        return None
    # Never subtract the next day's fix from an earlier NY mark. Both changes
    # come from the very edition that supplied the latest parity, including revisions.
    current = latest == day
    if not current and not (latest > day and previous_parity(latest) == day):
        return None
    change = row["fix_changes"]["latest" if current else "previous"]
    offset = 0 if current else change["to_latest"]
    base = date.fromisoformat(change["base"])
    delta = change["pips"]
    if (change["d"] != day.isoformat() or (day-base).days not in (7, 28)
            or not joint_day(base) or type(offset) is not int or type(delta) is not int):
        return None
    at = (round(row["v"] * 10000) - offset) / 10000
    before = at - delta / 10000
    if price(at) and price(before):
        return at, before, base


def pips(a, b):
    # Yahoo decimals contain binary quote noise. Rank at the displayed precision.
    return round((a - b) * 10000, 1) or 0.0


def gaps(pairs, end, now, fetch):
    obs = fixing(json.loads(fetch(COUNTRIES, timeout=8, tries=1)), end, now)
    if not obs or obs[2] not in pairs:
        return None
    at, before, base = obs
    out = {"d": str(end), "base": str(base)}
    for key, latest, prior in zip(("cnh", "cny"), pairs[end], pairs[base], strict=True):
        gap = pips(latest, at)
        out[key] = gap
        out[key + "_change"] = round(gap - pips(prior, before), 1)
    return out


def compare(levels, native_from, now, fetch):
    """One derived snapshot. A missing leg never gets a later date or a zero spread."""
    if not all(key in levels and levels[key].index.is_unique for key in PAIR):
        return None
    h, y = (levels[key].to_dict() for key in PAIR)
    pairs = {d: (h[d], y[d]) for d in sorted(h.keys() & y.keys())
             if native_from <= d and close(d) <= now and joint_day(d) and price(h[d]) and price(y[d])}
    if not pairs:
        return None
    days = list(pairs)
    end, past = days[-1], days[-MAX_PRIOR-1:-1]
    n = len(past)
    out = dict(as_of=str(end), n=n, next_close=expiry(end))
    if n < MIN_PRIOR:
        return out
    basis = pips(*pairs[end])
    history = [pips(*pairs[d]) for d in past]
    rank = 100 * (sum(x < basis for x in history) + history.count(basis)/2) / n
    out.update(basis=basis, pct=round(rank, 1), first=str(past[0]), last=str(past[-1]))
    for weeks in (1, 4):
        ref = end - timedelta(weeks=weeks)
        if ref in pairs:
            cnh, cny = (round((a/b-1)*100, 3) for a, b in zip(pairs[end], pairs[ref], strict=True))
            out[f"w{weeks}"] = dict(base=str(ref), cnh=cnh, cny=cny)
    try:
        out["fix"] = gaps(pairs, end, now, fetch)
    except Exception:
        # Countries is optional. A delayed release or a malformed comparison cannot withhold the basis.
        out["fix"] = None
    return out
