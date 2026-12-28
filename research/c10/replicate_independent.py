"""Independent clean-room reconstruction. Uses only Python's standard library and raw sources.

Run after refreshing the inputs and reconstructing the NY price tape:
    python replicate_independent.py --certified-through 2026-11-26
No imports from the model or its panel. The date argument is the endpoint of certification.
Reconstruct Japanese-era dates and read Japanese currency descriptions. Use the English
translations solely as an internal audit. Derive triggers and the rolling line with loops.
"""

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree as et
from zipfile import ZipFile
from zoneinfo import ZoneInfo


HERE = Path(__file__).resolve().parent


def parse_operations(path):
    """Each leg counts once. Exclude non-yen crosses. Aggregate across currencies per day."""
    records = defaultdict(lambda: {"buy": 0, "sell": 0})
    year = month = None
    with path.open(encoding="cp932", newline="") as src:
        for row in csv.reader(src):
            if not row[2].endswith("日") or not row[5].isdigit():
                continue
            if row[0]:
                era, idx = re.fullmatch(r"(平成|令和)([0-9]+)年", row[0]).groups()
                year = {"平成": 1988, "令和": 2018}[era] + int(idx)
                assert year == int(row[3])
            if row[1]:
                month = int(row[1].removesuffix("月"))
                if row[4]:
                    assert date(year, month, 1).strftime("%b") == row[4].strip()[:3]
            day = date(year, month, int(row[2].removesuffix("日")))
            assert day.day == int(row[5])
            units = int(row[6].replace(",", ""))
            if "日本円買い" in row[7]:
                side = "buy"
                assert "yen (bought)" in row[8].lower()
            elif "日本円売り" in row[7]:
                side = "sell"
                assert "yen (sold)" in row[8].lower()
            else:
                assert "yen" not in row[8].lower()
                continue
            records[day][side] += units
    assert records and all((r["buy"] > 0) != (r["sell"] > 0) for r in records.values())
    return dict(sorted(records.items()))


def read_h10(path):
    """Underlying H.10 noon New York series, directly from the Fed or FRED CSV."""
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            root = et.fromstring(archive.read("H10_data.xml"))
        series, = root.findall(".//{*}Series[@SERIES_NAME='RXI_N.B.JA']")
        assert series.get("FX") == "JPY"
        return {date.fromisoformat(obs.get("TIME_PERIOD")): float(obs.get("OBS_VALUE"))
                for obs in series.findall("{*}Obs") if obs.get("OBS_STATUS") == "A"}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        col = header.index("DEXJPUS")
        return {date.fromisoformat(row[0]): float(row[col]) for row in reader
                if row[col] not in {"", ".", "ND", "NA"}}


def read_yahoo(path):
    chart = json.loads(path.read_bytes())["chart"]["result"][0]
    assert chart["meta"]["dataGranularity"] == "1d"
    zone = ZoneInfo(chart["meta"]["exchangeTimezoneName"])
    ticks = chart["timestamp"]
    closes = chart["indicators"]["quote"][0]["close"]
    return {datetime.fromtimestamp(t, zone).date(): px for t, px in zip(ticks, closes, strict=True)
            if px is not None}


def two_year_floor(t):
    try:
        return t.replace(year=t.year - 2)
    except ValueError:  # Feb 29
        return t.replace(year=t.year - 2, day=28)


def preref(t, dates, closes):
    pos = bisect_left(dates, t)
    return closes[dates[pos - 1]] if pos > 0 else None


def within_regime(t, days, include_today=True):
    last = (bisect_right if include_today else bisect_left)(days, t)
    return last > 0 and (t - days[last - 1]).days <= 365


def rolling_line(t, days, quotes, include_today=True):
    lower = two_year_floor(t)
    valid = [quotes[d] for d in days if quotes[d] is not None and
             lower <= d and (d <= t if include_today else d < t)]
    return max(valid, default=None)


def export(path, rows):
    assert rows
    with path.open("w", encoding="utf-8", newline="") as dest:
        out = csv.DictWriter(dest, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fast_week(prices, i, convention):
    # The note does not specify scaling. Test both interpretations, never optimize on matches.
    if convention == "log_sqrt5":
        sigma = statistics.stdev(math.log(prices[j] / prices[j-1]) for j in range(i-19, i+1))
        z = math.log(prices[i] / prices[i-5]) / (sigma * math.sqrt(5))
    else:
        sigma = statistics.stdev(prices[j] / prices[j-1] - 1 for j in range(i-19, i+1))
        scale = math.sqrt(5) if convention == "simple_sqrt5" else 1
        z = (prices[i] / prices[i-5] - 1) / (sigma * scale)
    return prices[i] / prices[i-5] - 1 >= 0.02 or z >= 1.5


def desk_counts(calendar, bought, cutoff, origin_inclusive, line_inclusive, convention, padded, cache):
    dates = sorted(calendar)
    prices = [calendar[t] for t in dates]
    refs = {d: preref(d, dates, calendar) for d in bought}
    groups = {name: [0, 0] for name in ("all", "near", "near_fast", "near_slow", "fast_not_near")}
    for i in range(20, len(dates) if padded else len(dates)-5):
        t = dates[i]
        end_session = min(i+5, len(dates)-1)
        if t.year < 2022 or dates[end_session] > cutoff:
            continue
        if not within_regime(t, bought, origin_inclusive):
            continue
        line = rolling_line(t, bought, refs, line_inclusive)
        near = line is not None and calendar[t] >= line * .99
        if (i, convention) not in cache:
            cache[i, convention] = fast_week(prices, i, convention)
        fast = cache[i, convention]
        hit = bisect_right(bought, dates[end_session]) > bisect_right(bought, t)
        for key, condition in zip(groups, [True, near, near and fast, near and not fast, fast and not near], strict=True):
            if condition:
                groups[key][0] += 1
                groups[key][1] += int(hit)
    return groups


def episode_starts(bought, dates):
    # Prior 20 observed sessions, exact-date purchases, no calendar-day shortcut.
    episodes = set()
    for j, day in enumerate(bought):
        pos = bisect_left(dates, day)
        if j == 0 or (pos >= 20 and bought[j-1] < dates[pos-20]):
            episodes.add(day)
    return episodes


def line_audit(prices, bought, start):
    dates = sorted(prices)
    refs = {d: preref(d, dates, prices) for d in bought}
    rows = []
    for i,d in enumerate(dates):
        if d < start:
            continue
        level = rolling_line(d, bought, refs)
        distance = None if level is None else 100 * (prices[d] / level - 1)
        sd = statistics.stdev(100*(prices[dates[j]]/prices[dates[j-1]] - 1)
                              for j in range(i-19,i+1)) if i>=20 else None
        unit_gap = distance / sd if distance is not None and sd else None
        rows.append({"date": d, "close": prices[d], "level": level,
                     "distance_pct": distance, "distance_sd": unit_gap,
                     "regime": int(within_regime(d, bought))})
    return rows


def desk_audit(markets, bought, certified, end):
    rows = []
    for name, prices in markets.items():
        cache = {}
        for cutoff, padded in [(end,False), (certified,False), (end,True)]:
            for regime_incl, line_incl in [(True,True),(False,False),(False,True),(True,False)]:
                for convention in ["simple_daily","simple_sqrt5","log_sqrt5"]:
                    groups = desk_counts(prices, bought, cutoff, regime_incl, line_incl, convention, padded, cache)
                    row = {"prices": name, "through": cutoff, "regime_includes_t": int(regime_incl),
                           "line_includes_t": int(line_incl), "scaling": convention,
                           "cluster_unit": "episode", "pad_partial": int(padded),
                           "label_status": "uncertified tail assumed clear" if cutoff > certified else "certified"}
                    for group, (n, hit) in groups.items():
                        row[group + "_days"] = n
                        row[group + "_hits"] = hit
                    rows.append(row)
    return rows


def attribute_hits(markets, bought, episode_starts, certified):
    """Why do hit counts move? Keep one record per positive 5-session window and tape.

    The order of the raw dates fixes the nearest next buy, including repeats.
    Dropping all buy-day origins is a diagnostic; the specified universe includes them.
    """
    result = []
    clusters = sorted(episode_starts)
    for name, tape in markets.items():
        dates = sorted(tape)
        prices = [tape[d] for d in dates]
        refs = {d: preref(d, dates, tape) for d in bought}
        for i in range(20, len(dates) - 5):
            t = dates[i]
            if t.year < 2022 or not within_regime(t, bought):
                continue
            j = bisect_right(bought, t)
            if j == len(bought) or bought[j] > dates[i+5]:
                continue
            next_buy = bought[j]
            cluster = clusters[bisect_right(clusters, next_buy)-1]
            level = rolling_line(t, bought, refs)
            result.append({
                "prices": name, "date": t, "origin_is_buy": int(t in bought),
                "first_buy_in_5": next_buy, "episode": cluster,
                "label_certified": int(dates[i+5] <= certified),
                "near": int(level is not None and prices[i] >= .99 * level),
                "fast_simple_daily": int(fast_week(prices, i, "simple_daily")),
                "fast_simple_sqrt5": int(fast_week(prices, i, "simple_sqrt5")),
                "cluster_unit": "episode",
            })
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=Path, default=HERE / "work/raw")
    ap.add_argument("--ny", type=Path, default=HERE / "work/redteam/ny.csv")
    ap.add_argument("--end", type=date.fromisoformat, default=date.fromisoformat("2026-12-16"))
    ap.add_argument("--start", type=date.fromisoformat, default=date.fromisoformat("1991-04-01"))
    ap.add_argument("--certified-through", type=date.fromisoformat, required=True)
    args = ap.parse_args()
    freeze_hash = sha256(HERE / "definitions.md")
    if freeze_hash not in (HERE / "manifest.json").read_text():
        raise RuntimeError("definitions.md must match the signed-off manifest")
    paths = {name: args.raw/name for name in ("mof.csv", "h10.zip", "yahoo.json")}
    operations = parse_operations(paths["mof.csv"])
    bought = [d for d, r in operations.items() if r["buy"]]
    def clean(prices):
        return {d: price for d, price in prices.items() if d <= args.end and d.weekday() < 5}
    fed, yahoo = clean(read_h10(paths["h10.zip"])), clean(read_yahoo(paths["yahoo.json"]))
    paths["ny.csv"] = args.ny
    with args.ny.open() as stream:
        ny = clean({date.fromisoformat(r["date"]): float(r["close"])
                    for r in csv.DictReader(stream) if r["close"] and math.isfinite(float(r["close"]))})
    tapes = {"Yahoo": yahoo, "H10": fed, "NY": ny}
    desk = desk_audit(tapes, bought, args.certified_through, args.end)
    export(HERE/"independent_desk.csv", desk)
    primary = ({d: val for d, val in fed.items() if d.year < 2015} |
               {d: val for d, val in ny.items() if d.year >= 2015})
    fills = {}
    for day in sorted(set(operations) - set(primary)):
        if day in yahoo:
            primary[day] = yahoo[day]
            fills[day.isoformat()] = "Yahoo"
        else:
            primary[day] = preref(day, sorted(primary), primary)
            fills[day.isoformat()] = "carry"
    dates = sorted(primary)
    starts = episode_starts(bought, dates)
    attribution = attribute_hits(tapes, bought, starts, args.certified_through)
    for name in tapes:
        positives = [r for r in attribution if r["prices"] == name]
        baseline = next(r for r in desk if r["prices"] == name)
        assert len(positives) == baseline["all_hits"]
        assert sum(r["near"] for r in positives) == baseline["near_hits"]
        assert sum(r["near"] * r["fast_simple_daily"] for r in positives) == baseline["near_fast_hits"]
    export(HERE/"independent_attribution.csv", attribution)
    events = [{"date": d, "buy_100m_jpy": row["buy"], "sell_100m_jpy": row["sell"],
               "prior_close": preref(d, dates, primary), "first_day": int(d in starts)}
              for d, row in operations.items()]
    export(HERE/"independent_operations.csv", events)
    lines = line_audit(primary, bought, args.start)
    export(HERE/"work/independent_line.csv", lines)
    metadata = {"definitions_sha256": freeze_hash, "sha256": {k: sha256(p) for k,p in paths.items()},
                "operation_date_fills": fills,
                "buy_days": len(bought), "sell_days": len(operations)-len(bought),
                "episode_count": len(starts), "n_sessions": len(lines),
                "n_with_line": sum(r["level"] is not None for r in lines),
                "line_file_sha256": sha256(HERE/"work/independent_line.csv")}
    (HERE/"independent_summary.json").write_text(json.dumps(metadata,indent=2)+"\n")
    print(json.dumps(metadata,indent=2))


if __name__ == "__main__":
    main()
