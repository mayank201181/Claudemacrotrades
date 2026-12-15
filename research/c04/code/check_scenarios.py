"""Independent audit of Phase 5 SPX scenario membership, arithmetic and plots.

Inputs are the public source tables and chart payloads plus the private
SPX tape and wide scans. Never import the scenario generator. The only
output is a check register in the private work directory.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re
import statistics
from urllib.parse import parse_qsl

import exchange_calendars as xc
import numpy as np
import pandas as pd


CORE = "SPX120 BASKET120 DOW120 FULL FED_HIKE".split()
WIDER = CORE + (
    "SPX20 SPX60 SPX250 SPXTURN SHAPE DTW BASKET20 BASKET60 BASKET250 "
    "BASKETSHAPE BASKETDTW NDX120 SOX120 BKX120 SPXEW120 VIX120 USIG120 USHY120 "
    "SHILLER12 DOW12 CYCLE INDUSTRY LONG RELEASE RANK CORPORATE EX_VAL YIELDS "
    "FED_TURN ECB_HIKE RETURN TARIFF"
).split()
SCREENS = {"DROP", "SHOCK", "BOTH"}
CATEGORIES = {"Rebound": "Stabilise or rebound", "Continue": "Keep falling", "Worse": "Much worse"}


class Checks:
    def __init__(self):
        self.counts = Counter()
        self.errors = defaultdict(list)
        self.notes = {}

    def test(self, name, success, where=""):
        self.counts[name] += 1
        if not success:
            self.errors[name].append(str(where))

    def fields(self, name, actual, expected, where):
        for key, target in expected.items():
            value = actual[key]
            if isinstance(target, (float, np.floating)):
                success = abs(value - target) <= 1e-9
            else:
                success = value == target
            self.test(name, success, f"{where} {key} {value} vs {target}")

    def save(self, work):
        rows = []
        for name, count in self.counts.items():
            errors = self.errors[name]
            info = self.notes.get(name, "")
            if errors:
                info += f" {len(errors)} failed. " + " | ".join(errors[:6])
            rows.append((name, "FAIL" if errors else "PASS", f"{count} checks. {info}".strip()))
        pd.DataFrame(rows, columns=["check", "status", "detail"]).to_csv(work / "scenario_checks.csv", index=False)
        return bool(rows) and not any(self.errors.values())


def payload(path):
    text = re.search(r'<script [^>]*application/json[^>]*>([^<]+)</script>', path.read_text())[1].strip()
    return json.loads(gzip.decompress(base64.b64decode(text[5:])) if text.startswith('gzip:') else text)


def iso(day):
    return str(day)[:10]


def calendar(work, clock, tests):
    raw = pd.read_csv(work / "core/bars/SPX.csv", float_precision="round_trip")
    cutoff = pd.Timestamp((work / "core/as_of.txt").read_text().strip())
    idx = pd.DatetimeIndex(raw.date)
    x = raw.close.to_numpy(float)
    test = "Input close integrity and public cutoff"
    tests.test(test, idx.is_unique and idx.is_monotonic_increasing)
    tests.test(test, np.all(np.isfinite(x) & (x > 0)))
    cuts = pd.to_datetime(raw.cut_utc, utc=True)
    release = pd.to_datetime(raw.available_utc, utc=True)
    tests.test(test, ((cuts <= release) & (release <= cutoff)).all())
    # Build a weekday calendar independently, removing both types of exchange holiday.
    t = idx[-1]
    cal = xc.get_calendar("XNYS")
    end = (t.to_period("M") + 1).end_time.normalize()
    closed = cal.regular_holidays.holidays(t, end).union(pd.DatetimeIndex(cal.adhoc_holidays))
    sessions = pd.bdate_range(t, end).difference(closed)
    h = len(sessions) - 1
    m = int((sessions.month == t.month).sum()) - 1
    # A full next month can have fewer than 20 exchange sessions. The
    # independent ten-session milestone is the last one required inside h.
    tests.test("NYSE session calendar", sessions[0] == t and h >= 10 and 0 <= m < h)
    tests.fields("NYSE session calendar", clock, dict(
        as_of_utc=cutoff.isoformat(), spx_close=iso(t), through=iso(sessions[-1]),
        first_five=iso(sessions[5]), first_ten=iso(sessions[10]), sessions=h,
        to_first_month_end=m, first_month_end=iso(sessions[m])
    ), "clock.json")
    tests.notes["NYSE session calendar"] = f"{h} forward closes, {m} through first month-end."
    # Use centered sums of squares, independent of dataframe rolling variance.
    returns = np.diff(x) * 100 / x[:-1]
    z = np.lib.stride_tricks.sliding_window_view(returns, 60)
    sd = np.r_[np.full(60, np.nan), np.sqrt(((z - z.mean(1)[:, None]) ** 2).sum(1) / 59)]
    d5, d20 = (np.r_[np.full(k, np.nan), (x[k:] - x[:-k]) * 100 / x[:-k]] for k in (5, 20))
    peak = max(x[-252:])
    tests.fields("Current volatility, prior changes, drawdown", clock, dict(
        sd_60=sd[-1], one_horizon_sd_pct=sd[-1]*np.sqrt(h), prior_5=d5[-1], prior_20=d20[-1],
        from_252_high=(x[-1]-peak)*100/peak
    ), "clock.json")
    return idx, x, h, m, sd, d5, d20


def sources(work, phase, tape, tests):
    """Reconstruct source rows and link targets, without using published selections."""
    idx, x, h, m, sd, d5, d20 = tape
    root = phase.parent
    expected = {}

    def add(key, rank, day, number, freq, plot, anchor="", detail=None):
        ref = key, int(rank)
        tests.test("Unique source keys", ref not in expected, ref)
        rule = "most recent first" if freq == "event" or key == "BOOMPATH" else "distance"
        if key in SCREENS:
            rule = "chronological, 60 sessions apart"
        meta = dict(source_date=iso(day), original_clock=freq, phase=number, ranking=rule)
        if detail is not None:
            meta["detail"] = detail
        expected[ref] = (meta, plot, anchor)

    for basket, name in enumerate(["analogs_now", "basket_now"]):
        table = pd.read_csv(root / f"phase1/{name}.csv", dtype={"window": str})
        for r in table[table.asset.eq("SPX")].itertuples():
            if r.method == "vol":
                if basket and r.window == "turn":
                    continue
                key = ("BASKET" if basket else "SPX") + r.window.upper()
            elif r.window == "120" and r.method in ("dtw", "shape"):
                key = ("BASKET" if basket else "") + r.method.upper()
            else:
                continue
            q = dict(asset="BASKET · SPX" if basket else "SPX", method=r.method, window=r.window, rank=str(r.rank))
            add(key, r.rank, r.end, 1, "daily", "phase1/atlas.html", q, r.backdrop)

    wide = pd.read_csv(root / "phase1/wide/analogs_now.csv")
    for symbol in "NDX SOX BKX SPXEW VIX USIG USHY".split():
        part = next(p for p in ("A_F", "G_N", "O_T", "U_Z") if p[0] <= symbol[0] <= p[-1])
        w = wide[(wide.asset == symbol) & (wide.method == "vol") & (wide.window == 120)]
        private = pd.read_parquet(work / "scans" / symbol / "matches.parquet")
        p = private[(private.method == "vol") & (private.window == 120)]
        tests.test("Wide private and public dates", sorted(zip(w["rank"], w.end)) ==
                   sorted((r.rank, iso(r.end)) for r in p.itertuples()), symbol)
        for r in w.itertuples():
            tests.test("Wide source clocks", pd.Timestamp(r.as_of) <= idx[-1], symbol)
            add(symbol+"120", r.rank, r.end, 1, "daily", f"phase1/wide/paths_{part}.html",
                symbol+"/120/vol/0", "Input through "+r.as_of)

    history = pd.read_csv(root / "phase2/history_matches.csv.gz", usecols=[
        "lens", "window", "method", "rank", "end", "frequency", "chart_id"])
    for symbol, key in dict(DOW_D="DOW120", DOW="DOW12", US_STOCK="SHILLER12", US_REAL="REAL12").items():
        w = 120 if symbol == "DOW_D" else 12
        rows = history[(history.lens == symbol) & (history.window == w) & (history.method == "vol")]
        for r in rows.itertuples():
            add(key, r.rank, r.end, 2, r.frequency, "phase2/history_paths.html", r.chart_id)

    for r in pd.read_csv(root / "phase3/months.csv").itertuples():
        eom = pd.Period(r.month, "M").end_time
        tests.test("Macro reference month", r.month_end == iso(eom), (r.panel, r.rank))
        add(r.panel, r.rank, eom, 3, "monthly", "phase3/macro_paths.html", r.panel+"-SHILLER", r.backdrop)

    events = pd.read_csv(root / "phase4/event_time.csv")
    events = events[(events.asset == "SPX") & (events.basis == "elapsed_days") & ~events.is_current]
    for (bank, typ, cohort), group in events.groupby(["clock", "event", "cohort"]):
        if bank == "US":
            key = {"increase": "TARIFF", "return": "RETURN", "first": "FIRST"}[cohort]
        else:
            key = bank.upper() + "_" + {"first_hike": "HIKE", "first_cut": "CUT", "hawkish": "TURN"}[typ]
        for n, r in enumerate(group.sort_values("end_date", ascending=False).itertuples(), 1):
            day = pd.Timestamp(r.anchor_date) + pd.Timedelta(days=r.age_days)
            tests.test("Policy and event clocks", iso(day) == r.align_date, (key, n))
            add(key, n, r.end_date, 4, "event", "phase4/event_paths.html", r.chart_id,
                f"Event {r.anchor_date}, age {r.age_days} calendar days")

    daily = pd.read_csv(root / "phase4/boom_daily.csv")
    daily = daily[(daily.role == "main") & (daily.market == "SPX")]
    for n, day in enumerate(sorted(set(daily.match), reverse=True), 1):
        row = daily[daily.match == day].iloc[0]
        path, marker = row.figure.split("#")
        add("BOOM", n, day, 4, "event", "phase4/"+path, marker, row.episode_id)
    stages = pd.read_csv(root / "phase4/boom_stage.csv")
    for n, r in enumerate(stages.sort_values("closest", ascending=False).itertuples(), 1):
        path, marker = r.figure.split("#")
        add("BOOMPATH", n, pd.Period(r.closest, "M").end_time, 4, "monthly", "phase4/"+path, marker, r.episode_id)
    years = pd.read_csv(phase / "seasonal_years.csv")
    weak = years[(years.asset == "SPX") & (years.prior_5_pct < 0) & (years.prior_20_pct < 0)]
    for n, r in enumerate(weak.sort_values("year", ascending=False).itertuples(), 1):
        path, marker = r.both_chart.split("#")
        add("SEASON", n, r.match, 5, "event", "phase5/"+path, marker)
    divergence = pd.read_csv(root / "phase1/divergence_episodes.csv")
    for freq, key in [("daily", "DIVERGE"), ("futures", "NIGHT")]:
        rows = divergence[(divergence.clock == freq) & (divergence.kind == "trigger") & divergence.eligible]
        for n, day in enumerate(sorted(rows.date, reverse=True), 1):
            add(key, n, day, 1, "event", "phase1/divergence_paths.html", freq+"-"+day)

    if max(d5[-1], d20[-1]) < 0:
        for key in sorted(SCREENS):
            i, n = 60, 0
            while i < len(x)-121:
                raw = d5[i] <= d5[-1] and d20[i] <= d20[-1]
                scaled = d5[i]*sd[-1] <= d5[-1]*sd[i] and d20[i]*sd[-1] <= d20[-1]*sd[i]
                qualifies = {"DROP": raw, "SHOCK": scaled, "BOTH": raw and scaled}[key]
                if qualifies and sd[i] > 0:
                    n += 1
                    add(key, n, idx[i], 5, "daily", "phase5/scenarios.html", f"{key}-{(n+4)//5}")
                    i += 60
                else:
                    i += 1
    return expected

def verify_sources(phase, expected, full, tests):
    links = defaultdict(list)
    keys = set()
    for row in full.to_dict("records"):
        key = row["lens"], row["rank"]
        tests.test("No double-counted or stray source keys", key in expected and key not in keys, key)
        keys.add(key)
        if key not in expected:
            continue
        meta, plot, anchor = expected[key]
        tests.fields("Source rank, date and matching clock", row, meta, key)
        url, _, target = row["source_plot"].partition("#")
        tests.test("Source plot path and anchor", (phase/url).resolve() == (phase.parent/plot).resolve()
                   and (dict(parse_qsl(target)) if isinstance(anchor, dict) else target) == anchor, key)
        links[plot].append((key, anchor, meta["source_date"]))
    tests.test("Complete source universe including exclusions", keys == expected.keys(), expected.keys()-keys)
    tests.notes["Complete source universe including exclusions"] = f"{len(keys)} sources across {len(set(k for k,n in keys))} lenses."
    for plot, targets in links.items():
        content = payload(phase.parent / plot)
        if "pages" in content:
            entries = {v["key"]: v for v in content["pages"]}
        elif plot.endswith("/atlas.html"):
            entries = {(v["asset"], str(v["window"]), v["method"]): v for v in content["views"]}
        elif "views" in content:
            entries = {v["id"]: v for v in content["views"]}
        else:
            entries = content["markets"]
        for (lens, rank), anchor, date in targets:
            if isinstance(anchor, dict):
                source = entries[(anchor["asset"], anchor["window"], anchor["method"])]
                found = source["matches"][rank-1]["end"] == date
            elif "markets" in content:
                symbol = anchor.split("/")[0]
                market = entries[symbol]
                leg = market["legs"][0]
                j = market["menu"][0][120-5][rank-1]
                found = leg["d"][leg["j"][j]] == date
                if symbol in ("USIG", "USHY"):
                    tests.test("Credit paths expose only the SPX leg", market["limited"]
                               and len(market["legs"]) == 1 and "SPX" in leg["title"], symbol)
            elif anchor not in entries:
                found = False
            elif lens in ("DIVERGE", "NIGHT"):
                found = entries[anchor]["date"] == date
            elif plot.endswith("/event_paths.html"):
                source = entries[anchor]
                found = source["asset"] == "SPX" and any(p["match"] == date for p in source["past"])
            else:
                histories = entries[anchor]["lines"][1:]
                if lens == "BOOMPATH":
                    found = any(p["label"] == "Closest" and p["end"][:7] == date[:7] for p in histories)
                elif lens == "BOOM":
                    found = any(p["label"] == "Main" and p["end"] == date for p in histories)
                elif lens == "SEASON":
                    found = any(p["label"] == date[:4] and p["end"] == date for p in histories)
                else:
                    found = any(p["label"] == f"#{rank}" and p["end"] == date for p in histories)
            tests.test("Plotted match in "+plot, found, (lens, rank, date))
        del content, entries


def classify(number, limit):
    if number < 0:
        return "Continue" if -number < limit else "Worse"
    return "Rebound"


def continuations(tape, expected, included, omitted, tests):
    idx, x, h, m, sd, d5, d20 = tape
    # Check all peak-to-later-trough and trough-to-later-peak pairs, including
    # the zero-date close. No rolling maximum or minimum.
    earlier, later = np.triu_indices(h+1)
    result = {}
    missing = {}
    dates = pd.DatetimeIndex([mdata["source_date"] for mdata, _, _ in expected.values()])
    positions = idx.get_indexer(dates, method="pad", tolerance=pd.Timedelta(days=5))
    for key, date, i in zip(expected, dates, positions):
        i = int(i)
        if i == -1:
            missing[key] = "No same or preceding SPX close within five days"
        elif not np.isfinite(sd[i]) or sd[i] <= 0:
            missing[key] = "Less than 60 SPX changes or no valid SD"
        elif i+max(h, 20) >= len(x)-61:
            missing[key] = "Continuation touches current 60-session path"
        elif max(np.diff(idx[i-60:i+max(h, 20)+1].values)) > np.timedelta64(14, "D"):
            missing[key] = "Break in SPX observations"
        if key in missing:
            continue

        p = x[i:i+h+1]
        moves = (p-p[0])*100/p[0]
        pairs = (p[later]-p[earlier])*100/p[earlier]
        sigma = sd[i]*np.sqrt(h)
        end = moves[-1]
        datespec = dict(session=i, match=iso(idx[i]), through=iso(idx[i+h]),
                        match_offset_days=(date-idx[i]).days)
        prior = dict(prior_5=d5[i], prior_20=d20[i], prior_both_down=d5[i] < 0 and d20[i] < 0,
                     daily_sd=sd[i], horizon_sd=sigma,
                     meets_raw=d5[i] <= d5[-1] and d20[i] <= d20[-1],
                     meets_scaled=(d5[i]*sd[-1] <= d5[-1]*sd[i] and d20[i]*sd[-1] <= d20[-1]*sd[i]))
        forward = {f"next_{j}": moves[j] for j in (1, 3, 5, 10)}
        # The fixed +20 statistic is supplemental. Never extend the
        # through-date, range, case or drawdown window to accommodate it.
        forward["next_20"] = (x[i+20]-x[i])*100/x[i]
        forward.update(first_end=moves[m], next_month=(p[-1]-p[m])*100/p[m],
                       after_5=(p[-1]-p[5])*100/p[5], final=end, final_sd=end/sigma)
        extrema = dict(min_pct=min(moves), max_pct=max(moves), min_session=list(p).index(min(p)),
                       max_session=list(p).index(max(p)), max_dd=min(pairs), run_up=max(pairs))
        outcomes = dict(deep_dip=min(moves) <= -sigma, scenario=classify(end, sigma), at_5pct=classify(end, 5))
        result[key] = dict(**datespec, **prior, **forward, **extrema, **outcomes)
        if key in included:
            r = included[key]
            for name, fields in [
                ("SPX anchor and terminal dates", datespec), ("Trailing changes, screens and volatility", prior),
                ("Returns across all segments", forward), ("Excursions and dates of extremes", extrema),
                ("Realized categories and secondary threshold", outcomes)
            ]:
                tests.fields(name, r, fields, key)
            tests.test("Precedence and non-overlap with current path",
                       pd.Timestamp(r["through"]) < idx[-61] and pd.Timestamp(r["match"]) <= date, key)
    tests.test("All and only eligible continuations", included.keys() == result.keys(), included.keys() ^ result.keys())
    tests.test("Excluded rows and reasons", {k: r["reason"] for k, r in omitted.items()} == missing)
    tests.notes["Excluded rows and reasons"] = f"{len(missing)} excluded across {len(set(missing.values()))} reasons."
    tests.notes["All and only eligible continuations"] = (
        f"{len(result)} rows, {len(set(r['session'] for r in result.values()))} distinct anchor sessions."
    )
    return result

def groups(clock, result, inc, tests):
    """Reconstruct rank-by-rank choices by blocking 59 sessions either side."""
    tests.test("Core and additional lens order",
               clock["core_lenses"] == CORE and CORE + clock["additional_lenses"] == WIDER)
    groups = defaultdict(list)
    for k in sorted(result):
        groups[k[0]].append(k)
    raw_overlap = {}
    h = clock["sessions"]
    for lens, keys in groups.items():
        gaps = np.diff(sorted(result[k]["session"] for k in keys))
        if lens in SCREENS:
            tests.test("Conditional screens spaced 60 sessions", (gaps >= 60).all(), lens)
        if (gaps < h).any():
            raw_overlap[lens] = int((gaps < h).sum())
    tests.notes["Conditional screens spaced 60 sessions"] = (
        f"Other raw collections can overlap. Adjacent pairs less than {h} apart {raw_overlap}."
    )
    for field, pool, lenses in [("core", "CORE", CORE), ("wider", "EXTENDED", WIDER)]:
        blocked = {}
        decision = defaultdict(str)
        length = max(n for lens, n in result if lens in lenses)
        for rank in range(1, length+1):
            for lens in lenses:
                k = lens, rank
                if k not in result:
                    continue
                item = result[k]
                i = item["session"]
                if i in blocked:
                    decision[k] = "Near " + blocked[i]
                else:
                    decision[k] = "Keep"
                    for j in range(i-59, i+60):
                        blocked.setdefault(j, item["match"])
        for k in result:
            tests.test(pool+" rank priority and rejection reason", inc[k][field] == decision[k], k)
        chosen = [k for k, v in decision.items() if v == "Keep"]
        groups[pool] = chosen
        groups[pool+"_WEAK"] = [k for k in chosen if result[k]["prior_both_down"]]
        gaps = np.diff(sorted(result[k]["session"] for k in chosen))
        tests.test(pool+" separated terminal windows", (gaps >= max(60, h)).all())
        tests.notes[pool+" separated terminal windows"] = (
            f"{len(chosen)} dates, minimum {min(gaps)} sessions apart. "
            f"{len(groups[pool+'_WEAK'])} with both trailing moves negative."
        )
    retained = {result[k]["match"] for k in groups["CORE"]} & {result[k]["match"] for k in groups["EXTENDED"]}
    tests.notes["Core and additional lens order"] = (
        f"Re-selection shares {len(retained)} dates. Core and extended results are dependent."
    )
    return {k: vals for k, vals in groups.items() if vals}


def summaries(phase, result, grouped, tests):
    rows = pd.read_csv(phase/"scenario_summary.csv", keep_default_na=False).to_dict("records")
    tests.test("Lens and combined summary coverage", Counter(r["lens"] for r in rows) == Counter(grouped.keys()))
    for row in rows:
        name = row["lens"]
        items = [result[k] for k in grouped[name]]
        hist = Counter(r["scenario"] for r in items)
        discrete = dict(n=len(items), rebound=hist["Rebound"], continue_down=hist["Continue"], worse=hist["Worse"],
                        severe_excursion=sum(r["deep_dip"] for r in items),
                        recovered=sum(r["deep_dip"] and r["scenario"] == "Rebound" for r in items),
                        same_5_20_direction=sum(r["prior_both_down"] for r in items),
                        meets_raw=sum(r["meets_raw"] for r in items),
                        meets_scaled=sum(r["meets_scaled"] for r in items),
                        meets_both=sum(r["meets_scaled"] and r["meets_raw"] for r in items),
                        worse_at_5pct=sum(r["final"] <= -5 for r in items),
                        first_page="scenarios.html#"+name+"-1")
        metrics = dict(median_5="next_5", median_10="next_10", median_20="next_20",
                       median_first_month_end="first_end", median_second="next_month", median="final",
                       median_trough="min_pct", median_dd="max_dd")
        stats = {out: statistics.median(r[col] for r in items) for out, col in metrics.items()}
        stats.update(low=min(r["final"] for r in items), high=max(r["final"] for r in items))
        tests.fields("All summary counts and collection links", row, discrete, name)
        tests.fields("All summary quantiles and extremes", row, stats, name)
        tests.test("Mutually exclusive terminal categories",
                   row["rebound"] + row["continue_down"] + row["worse"] == row["n"], name)



def context(phase, tape, grouped, result, tests):
    """Quantify denominator differences without treating groups as independent."""
    idx, x, h, m, sd, d5, d20 = tape
    years = pd.read_csv(phase / "seasonal_years.csv")
    years = years[(years.asset == "SPX") & years.both].set_index("match")
    historical = {result[k]["match"]: result[k] for k in grouped.get("SEASON", [])}
    changed = Counter()
    for day, r in historical.items():
        row = years.loc[day]
        i = r["session"]
        a = i + int(row.to_month_end_sessions)
        b = a + int(row.next_month_sessions)
        current = (x[a]-x[i])*100/x[i]
        both = (x[b]-x[i])*100/x[i]
        tests.fields("Fixed horizon and actual calendar clock", row, dict(
            month_end=iso(idx[a]), next_month_end=iso(idx[b]), to_month_end_pct=current,
            to_next_month_end_pct=both
        ), day)
        changed["date"] += r["through"] != iso(idx[b])
        changed["first"] += (current < 0) != (r["first_end"] < 0)
        changed["last"] += (both < 0) != (r["final"] < 0)
    tests.notes["Fixed horizon and actual calendar clock"] = (
        f"{changed['date']} of {len(historical)} seasonal end dates differ. Signs differ for "
        f"{changed['first']} first-period and {changed['last']} total changes."
    )
    if not SCREENS.issubset(grouped):
        return
    dates = {g: {result[k]["session"] for k in grouped[g]} for g in ["CORE", "EXTENDED", *sorted(SCREENS)]}
    for key in sorted(SCREENS):
        keys = grouped[key]
        eligible = [result[k] for k in keys]
        tests.test("Independent placement of joint severity screen",
                   all((key == "SHOCK" or r["meets_raw"]) and (key == "DROP" or r["meets_scaled"])
                       for r in eligible), key)
    shared = [len(dates[s] & dates["BOTH"]) for s in ("DROP", "SHOCK")]
    tests.notes["Independent placement of joint severity screen"] = (
        f"{len(dates['BOTH'])} BOTH dates share {shared[0]} with spaced DROP and {shared[1]} with spaced SHOCK."
    )
    # Report calendar vintage mix against the first day of the Unix epoch.
    epoch = pd.Timestamp(0)
    early = {}
    for key, members in dates.items():
        early[key] = int((idx[list(members)] < epoch).sum())
        tests.test("Historical sample mix", len(members) == len(grouped[key]), key)
    tests.notes["Historical sample mix"] = f"Unique anchors before {iso(epoch)} by group {early}."
    mask = np.arange(len(x))
    between = (mask + max(h, 20) < len(x)-61) & (mask + 60 >= len(x)-61)
    raw = (d5 <= d5[-1]) & (d20 <= d20[-1])
    scaled = (d5*sd[-1] <= d5[-1]*sd) & (d20*sd[-1] <= d20[-1]*sd)
    tests.test("Longer exclusion reserve for severity screens",
               not any(between[i] for k in SCREENS for i in dates[k]))
    tests.notes["Longer exclusion reserve for severity screens"] = (
        f"Before spacing, {(between & (raw | scaled)).sum()} raw or scaled hits in the extra "
        f"{between.sum()} sessions reserved beyond the common horizon."
    )


def charts(phase, tape, result, inc, grouped, clock, tests):
    idx, x, h, *_ = tape
    index = pd.read_csv(phase / "scenario_charts.csv", keep_default_na=False)
    record = {(v["chart"], v["rank"]): v for v in index.to_dict("records")}
    pages = payload(phase / "scenarios.html")["pages"]
    lookup = {p["key"]: p for p in pages}
    planned = {}
    cases = {}
    composite = {"CORE", "CORE_WEAK", "EXTENDED", "EXTENDED_WEAK"}
    sets = dict(grouped)
    for case in CATEGORIES:
        title = "Core-" + case
        sets[title] = [k for k in grouped["CORE"] if result[k]["scenario"] == case]
        composite.add(title)
    for name, group in sets.items():
        multi = name in composite
        if multi:
            group = sorted(group, key=lambda k: -result[k]["session"])
        for pos, k in enumerate(group):
            ident = f"{name}-{1+pos//5}"
            href = "scenarios.html#"+ident
            planned.setdefault(ident, []).append((k, multi))
            if name.startswith("Core-"):
                cases[k] = href
            elif not multi:
                tests.fields("Primary row figure and slot", inc[k], dict(figure=href, slot=1+pos%5), k)
    tests.test("All expected chart pages exactly once", len(pages) == len(lookup) == clock["pages"]
               and planned.keys() == lookup.keys(), planned.keys() ^ lookup.keys())
    tests.test("All expected chart lines exactly once", len(index) == len(record) == sum(
        len(historical)+1 for historical in planned.values()))
    for k in result:
        tests.test("Case plots only for retained core dates", inc[k]["case_plot"] == cases.get(k, ""), k)

    plotted = 0
    largest = np.zeros(2)
    categories = CATEGORIES
    if max(clock["prior_5"], clock["prior_20"]) >= 0:
        categories = {"Rebound": "Flat or higher", "Continue": "Smaller loss", "Worse": "Loss of at least one horizon SD"}
    for ident, history in planned.items():
        page = lookup[ident]
        first, multi = history[0]
        elapsed = multi or inc[first]["original_clock"] != "daily"
        clockname = "Months from comparison" if elapsed else "US sessions from comparison"
        lines = page["lines"]
        tests.test("Plot size, axis and units", len(lines) == 1 + len(history) <= 6
                   and page["clock"] == clockname and page["unit"] == "SPX price change (%)", ident)
        for slot, line in enumerate(lines):
            target = record[(ident, slot)]
            if slot == 0:
                i = len(x)-1
                j = i
                label = "Current"
            else:
                k, multi = history[slot-1]
                i = result[k]["session"]
                j = i+h
                label = k[0] if multi else f"#{k[1]}"
                if not multi:
                    tests.test("Realized category annotations", line["note"].startswith(
                        categories[result[k]["scenario"]]), (ident, slot))
            attrs = dict(start=iso(idx[i-60]), through=iso(idx[j]), label=label)
            tests.fields("Chartbook line dates, labels and zero", line, dict(**attrs, end=iso(idx[i]), zero=60),
                         (ident, slot))
            tests.fields("Index dates, labels, clock and links", target, dict(
                **attrs, match=iso(idx[i]), clock=clockname, figure="scenarios.html#"+ident, title=page["title"],
                role="historical" if slot else "current", category=page["category"]
            ), (ident, slot))
            offsets = np.arange(-60, j-i+1)
            t = (idx[i+offsets] - idx[i]).days.to_numpy() * 12/365.2425 if elapsed else offsets
            y = (x[i+offsets] - x[i])*100/x[i]
            using = np.vstack([line["x"], line["y"]])
            actual = np.vstack([t, y])
            tests.test("Lead-in and continuation lengths", using.shape == actual.shape, (ident, slot))
            if using.shape == actual.shape:
                dev = np.max(abs(using-actual), axis=1)
                largest = np.maximum(largest, dev)
                plotted += len(y)
                tests.test("Every plotted coordinate", (dev <= 5.00001e-6).all(), (ident, slot, dev))
    tests.notes["Every plotted coordinate"] = (
        f"{plotted:,} points in {len(pages)} pages. Max axis and ordinate error "
        f"{largest[0]:.6g} and {largest[1]:.6g}. Figure rounding is five decimals."
    )
    images = set(p.stem for p in (phase/"scenario_charts").glob("*.png"))
    required = {name+"-1" for name in CORE+["SHAPE", "DTW", "RETURN"]+sorted(SCREENS) if name in grouped}
    required.update(p for p in planned if p.startswith("Core-"))
    tests.test("All requested first pages and case images", required <= images <= planned.keys(), required ^ images)
    for path in (phase/"scenario_charts").glob("*.png"):
        tests.test("PNG file header", path.read_bytes()[:8] == bytes.fromhex("89504e470d0a1a0a"), path.name)


def run(work: Path, phase: Path) -> bool:
    work, phase = Path(work), Path(phase)
    tests = Checks()
    clock = json.loads((phase/"clock.json").read_text())
    tape = calendar(work, clock, tests)
    expected = sources(work, phase, tape, tests)
    rows, gaps = [pd.read_csv(phase/(stem+".csv"), keep_default_na=False, float_precision="round_trip")
                  for stem in ["scenarios", "scenario_exclusions"]]
    tests.fields("Published row counts", clock, dict(rows=len(rows), excluded=len(gaps)), "clock.json")
    verify_sources(phase, expected, pd.concat([rows, gaps]), tests)
    included, omitted = ({(r["lens"], r["rank"]): r for r in f.to_dict("records")} for f in (rows, gaps))
    result = continuations(tape, expected, included, omitted, tests)
    grouped = groups(clock, result, included, tests)
    summaries(phase, result, grouped, tests)
    context(phase, tape, grouped, result, tests)
    charts(phase, tape, result, included, grouped, clock, tests)
    return tests.save(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", type=Path, nargs="?", default=Path(__file__).resolve().parents[1]/"phase5")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
