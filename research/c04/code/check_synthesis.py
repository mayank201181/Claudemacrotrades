"""Audit the descriptive synthesis with independent return, scale and rank arithmetic.

Read the original public phase ledgers and private tapes. Separate data that
were used at a match from retrospective annotations and outcome grouping.
No generator imports, fitted rules or predictive evaluation.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urlparse

import numpy as np
import pandas as pd


STATES = {"Rebound":"Stabilise or rebound", "Continue":"Keep falling", "Worse":"Much worse"}
LABEL = dict(CORE="Five reference lenses", CORE_WEAK="Reference · both signs down", EXTENDED="Wider selection",
             EXTENDED_WEAK="Wider · both signs down", DROP="Raw losses", SHOCK="Volatility-scaled losses",
             BOTH="Both loss thresholds")
MONTHS = (1, 3, 6)
NA = np.nan


def read(path):
    return pd.read_csv(path, low_memory=False, float_precision="round_trip")


def txt(x):
    return "" if pd.isna(x) else str(x)


def rounded(x, digits=2, signed=True):
    if pd.isna(x):
        return "—"
    return format(x, ("+" if signed else "")+f".{digits}f").replace("-", "−")


def pct(x):
    return rounded(x)+"%" if pd.notna(x) else "—"


def fmt(d, form="%d %b %Y"):
    return pd.Timestamp(d).strftime(form)


def yn(yes, n):
    return f"{yes}/{n}" if n else "—"


def outcome(p, sigma):
    if not np.isfinite(p) or not sigma > 0:
        return ""
    return "Rebound" if p >= 0 else "Worse" if -p >= sigma else "Continue"


def link(s):
    return re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", s)


def tables(report):
    return [[v.strip() for v in line.strip("|").split("|")] for line in report.splitlines()
            if line.startswith("|") and not line.startswith("|---")]


def payload(p):
    data = re.search(r'<script [^>]*application/json[^>]*>([^<]+)</script>', p.read_text())[1].strip()
    return json.loads(gzip.decompress(base64.b64decode(data[5:])) if data.startswith("gzip:") else data)


class Review:
    def __init__(self, work, phase):
        self.work = work
        self.out = phase
        self.root = phase.parent
        self.count, self.fails = Counter(), Counter()
        self.notes, self.errors = {}, defaultdict(list)
        self.docs = {k:(phase/(k+".md")).read_text()
                     for k in ["synthesis","daily_evidence","monthly_evidence","desk_balance"]}
        self.tables = {k:tables(d) for k,d in self.docs.items()}
        self.clock = json.loads((phase/"clock.json").read_text())
        self.cut = pd.Timestamp((work/"core/as_of.txt").read_text().strip())
        self.books = {}
        self.h = self.clock["sessions"]
        self.m = self.clock["to_first_month_end"]
        self.market = {}

    def test(self, name, ok, key=""):
        self.count[name] += 1
        if not ok:
            self.fails[name] += 1
            if self.fails[name] < 5:
                self.errors[name].append(str(key))

    def fields(self, check, row, key, **data):
        for field, target in data.items():
            value = row[field]
            if isinstance(target, str):
                ok = txt(value) == target
            elif pd.isna(target):
                ok = pd.isna(value)
            elif isinstance(target, (float, np.floating)):
                ok = pd.notna(value) and abs(value-target) <= 1e-8
            else:
                ok = target == value
            self.test(check, ok, "" if ok else f"{key} {field} {value} vs {target}")

    def phrase(self, file, key, *values):
        line = next((s for s in self.docs[file].splitlines() if key in s), "")
        self.test("Prose numbers in "+file, bool(line), key)
        for s in values:
            self.test("Prose numbers in "+file, str(s) in line, (key, str(s)))

    def grid(self, file, *cells):
        row = [str(c) for c in cells]
        self.test("Markdown tables in "+file, row in self.tables[file], row[:5])

    def tape(self, asset):
        if asset not in self.market:
            p = self.work/"history/daily/USH_DOW_D.csv" if asset == "DOW" else self.work/"core/bars"/(asset+".csv")
            if not p.is_file():
                p = self.work/"wide/bars"/(asset+".csv")
            a = read(p).dropna(subset=["close"])
            d = pd.DatetimeIndex(a.date)
            self.test("Ordered source sessions through cutoff", d.is_unique and d.is_monotonic_increasing
                      and d[-1].date() <= self.cut.date(), asset)
            self.market[asset] = pd.Series(a.close.to_numpy(float), index=d)
        return self.market[asset]

    def book(self, path):
        p = path.resolve()
        if p not in self.books:
            b = payload(p)
            if "pages" in b:
                self.books[p] = {v["key"]:v for v in b["pages"]}
            elif "views" in b:
                self.books[p] = {v["id"]:v for v in b["views"]}
            else:
                self.books[p] = b
        return self.books[p]

    def page(self, href):
        path, key = href.split("#")
        return self.book(self.out/path)[key]

    def save(self):
        output = []
        for name, n in self.count.items():
            details = f"{n:,} checks. "+self.notes.get(name,"")
            if self.fails[name]:
                details += f" {self.fails[name]} failed. "+" | ".join(self.errors[name])
            output.append((name, "FAIL" if self.fails[name] else "PASS", details.strip()))
        pd.DataFrame(output, columns=["check","status","detail"]).to_csv(self.work/"synthesis_checks.csv", index=False)
        return not self.fails


def scaled(x):
    changes = np.diff(x)/x[:-1]
    return 100*np.sqrt(np.sum((changes-changes.mean())**2)/(len(changes)-1))


def clocks(q):
    x = q.tape("SPX")
    t = x.index[-1]
    vol = scaled(x.values[-61:])
    q.fields("Current SPX cutoff, distances and scale", q.clock, "snapshot",
             as_of_utc=q.cut.isoformat(), spx_close=str(t.date()), sd_60=vol,
             prior_5=100*(x.iloc[-1]-x.iloc[-6])/x.iloc[-6],
             prior_20=100*(x.iloc[-1]-x.iloc[-21])/x.iloc[-21],
             from_252_high=100*(x.iloc[-1]-x.iloc[-252:].max())/x.iloc[-252:].max(),
             one_horizon_sd_pct=vol*np.sqrt(q.h))
    q.era = str(q.tape("VIX").index[0].date())
    q.twenty = str((t-pd.DateOffset(years=20)).date())
    q.scenes = read(q.out/"scenarios.csv")
    q.exclusions = read(q.out/"scenario_exclusions.csv")
    q.fields("Raw and excluded counts", q.clock, "source count", rows=len(q.scenes), excluded=len(q.exclusions))
    q.summary = read(q.out/"scenario_summary.csv").set_index("lens")
    cases = read(q.out/"daily_cases.csv")
    q.counts = cases.set_index(["sample","scenario"])
    q.daily = {}
    before, after = np.triu_indices(q.h+1)
    for i in q.scenes.session.unique():
        p = x.values[i:i+q.h+1]
        change = (p-p[0])*100/p[0]
        pairwise = (p[after]-p[before])*100/p[before]
        daily = scaled(x.values[i-60:i+1])
        sigma = daily*np.sqrt(q.h)
        q.daily[i] = dict(scenario=outcome(change[-1], sigma), match=str(x.index[i].date()),
                          through=str(x.index[i+q.h].date()), daily_sd=daily, final_sd=change[-1]/sigma,
                          prior_5=100*(p[0]-x.values[i-5])/x.values[i-5],
                          prior_20=100*(p[0]-x.values[i-20])/x.values[i-20], first_end=change[q.m],
                          next_month=(p[-1]-p[q.m])*100/p[q.m], after_5=(p[-1]-p[5])*100/p[5],
                          final=change[-1], min_pct=min(change), min_session=np.argmin(change),
                          max_pct=max(change), max_session=np.argmax(change), max_dd=min(pairwise),
                          run_up=max(pairwise), deep_dip=min(change) <= -sigma, at_5pct=outcome(change[-1],5),
                          **{"next_"+str(k):(x.values[i+k]-p[0])*100/p[0] for k in (1,3,5,10,20)})
    for n,r in q.scenes.iterrows():
        q.fields("Every scenario terminal sign and trajectory", r, n, **q.daily[r.session])
    q.sets = {}
    for name, col in [("CORE","core"),("EXTENDED","wider")]:
        group = q.scenes[q.scenes[col] == "Keep"].sort_values("session")
        q.sets[name] = group
        weak = group[(group.prior_5 < 0) & (group.prior_20 < 0)]
        if len(weak):
            q.sets[name+"_WEAK"] = weak
    for lens,g in q.scenes.groupby("lens"):
        q.sets[lens] = g.sort_values("session") if lens in ("DROP","SHOCK","BOTH") else g.sort_values("rank")
    q.primary = "BOTH" if "BOTH" in q.sets else "CORE"
    for k in LABEL:
        if k not in q.sets:
            continue
        g = q.sets[k]
        for tag, mask in [("L20",g.match >= q.twenty), ("VIX",g.match >= q.era), ("EARLY",g.match < q.era)]:
            if mask.any():
                q.sets[k+"_"+tag] = g[mask]
    q.test("All daily sample splits and cases", q.counts.index.is_unique and
           set(q.counts.index) == {(k,c) for k in q.sets for c in ("All", *STATES)})
    q.notes["All daily sample splits and cases"] = f"{len(q.sets)} collections with {len(q.counts)} total summary rows."
    for name, g in q.sets.items():
        for state in ("All", *STATES):
            subset = g if state == "All" else g[g.scenario == state]
            row = q.counts.loc[name,state]
            f = subset["final"]
            n = len(subset)
            sample = sorted(subset.session)
            quartiles = np.quantile(f, [0,.25,.75,1]) if n else [NA]*4
            counts = Counter(subset.scenario)
            stats = dict(n=n, rebound=counts["Rebound"], keep_falling=counts["Continue"], much_worse=counts["Worse"],
                         first=min(subset.match,default=""), last=max(subset.match,default=""),
                         sessions_apart_min=min(np.diff(sample),default=NA), trough_severe=sum(subset.deep_dip),
                         severe_5pct=sum(f <= -5), green_first_week=sum(subset.next_5 > 0),
                         green_first_month=sum(subset.first_end > 0), green_second_month=sum(subset.next_month > 0),
                         higher_after_5=sum(subset.after_5 > 0),
                         dipped_then_recovered=sum(subset.deep_dip & (f >= 0)), dates=" ".join(subset.match),
                         example=subset.figure.iat[0] if n else "")
            stats.update(zip(("minimum","q25","q75","maximum"), quartiles))
            q.fields("Daily counts, membership, timestamps and ranges", row, (name,state), **stats)
            med = "prior_5 prior_20 next_1 next_3 next_5 next_10 next_20 first_end next_month after_5 final final_sd " \
                  "min_pct min_session max_pct max_session max_dd run_up"
            q.fields("Daily subgroup medians", row, (name,state),
                     **{c:np.median(subset[c]) if n else NA for c in med.split()})
    for group in LABEL.keys() & q.sets.keys():
        q.test("Spacing across pooled daily dates", np.all(np.diff(sorted(q.sets[group].session)) >= 60), group)


def backdrop(q):
    """Reconstruct display-only notes. Some landmarks postdate a match."""
    labels = read(q.work/"core/backdrop.csv").set_index("date")
    events = read(q.root/"landmarks.csv").sort_values("date", kind="stable")
    policy = read(q.work/"core/policy.csv")
    fed = policy[policy.bank == "Fed"].sort_values("date")
    after = 0
    for a in q.ledger.itertuples():
        meta = labels.loc[a.match]
        ecb = "pre-ECB" if meta.ecb == "Pre-ECB" else "ECB "+meta.ecb.lower()
        parts = ["Fed "+meta.fed.lower(), ecb, "US "+meta.recession.lower()]
        deltas = (pd.to_datetime(events.date)-pd.Timestamp(a.match)).dt.days
        last = deltas[deltas < 0]
        future = deltas[deltas >= 0]
        age = -last.iloc[-1] if len(last) else np.inf
        url = ""
        if age > 30 and len(future) and future.iloc[0] <= 21:
            item = events.loc[future.index[0]]
            wait = future.iloc[0]
            after += int(wait > 0)
            desc = "same day" if not wait else f"{wait}d later"
            parts.append(" · ".join([item.date, desc, item.landmark]))
            url = item.url
        elif age <= 120:
            item = events.loc[last.index[-1]]
            parts.append(item.date+" · "+item.landmark)
            url = item.url
        else:
            latest = fed[fed.date < a.match].tail(2)
            if len(latest) == 2 and (pd.Timestamp(a.match)-pd.Timestamp(latest.date.iat[-1])).days <= 365:
                parts.append(latest.date.iat[-1]+" · Latest Fed "+("hike" if latest.rate.iat[-1] > latest.rate.iat[0] else "cut"))
                url = "https://www.federalreserve.gov/monetarypolicy/openmarket.htm"
        q.test("Backdrop timing, provenance and hindsight", a.context == " | ".join(parts)
               and txt(a.landmark_url) == url, a.match)
    q.notes["Backdrop timing, provenance and hindsight"] = (
        f"{after} later events. Recession and landmark descriptions are retrospective. Rank replication uses only prices."
    )


def ranked_paths(q):
    q.ledger = read(q.out/"case_dates.csv")
    x = q.tape("SPX")
    t = len(x)-1
    dates = q.sets[q.primary].set_index("match")
    def trace(i, count=0):
        z = x.values[i-20:i+1+count]
        return (z-z[20])*100/z[20]/scaled(x.values[i-60:i+1])
    distances = {d:np.linalg.norm(trace(r.session)-trace(t))/np.sqrt(21) for d,r in dates.iterrows()}
    order = sorted(dates.index, key=lambda d:(distances[d],d))
    elapsed = (dates.original_clock != "daily").any()
    q.test("Pre-match rank independent of outcome", order == list(q.ledger.match))
    rows = q.ledger.set_index("match")
    for j, day in enumerate(order,1):
        row = rows.loc[day]
        s = dates.loc[day]
        expect = q.daily[s.session]
        q.fields("Global case ordering and source values", row, day, rank_in_set=j, distance20=distances[day],
                 sample=q.primary, start=str(x.index[s.session-20].date()),
                 **{k:v for k,v in expect.items() if k in row.index})

    charts = read(q.out/"case_charts.csv").set_index(["chart","rank"])
    pages = q.book(q.out/"case_paths.html")
    expected = defaultdict(list)
    for code in ("All",*STATES):
        items = [d for d in order if code == "All" or dates.at[d,"scenario"] == code]
        for rank,d in enumerate(items,1):
            page = f"{code}-{(rank+4)//5}"
            expected[page].append((d, rank))
            prefix = "" if code == "All" else "case_"
            q.fields("Rank in case, page and slot", rows.loc[d], d, **{
                prefix+"chart":"case_paths.html#"+page, prefix+"slot":1+(rank-1)%5,
                "rank_in_set" if code == "All" else "rank_in_case":rank})
    q.test("Complete case page and line counts", pages.keys() == expected.keys() and charts.index.is_unique and
           len(charts) == sum(1+len(g) for g in expected.values()))
    count = 0
    for page, items in expected.items():
        p = pages[page]
        q.test("Chart clocks and units", p["unit"]=="SPX in daily volatility units"
               and p["clock"]==("Months from comparison" if elapsed else "US sessions from comparison")
               and len(p["lines"])==1+len(items)<=6, page)
        for n, (match, rank) in enumerate([(q.clock["spx_close"],0), *items]):
            i = dates.at[match,"session"] if n else t
            forward = q.h if n else 0
            line = p["lines"][n]
            label = f"#{rank}" if n else "Current"
            attrs = dict(label=label, start=str(x.index[i-20].date()), through=str(x.index[i+forward].date()))
            q.fields("Case line anchors and annotations", line, (page,n), **attrs, end=match, zero=20)
            q.fields("Case chart index links and dates", charts.loc[page,n], (page,n), **attrs,
                     figure="case_paths.html#"+page, match=match, role="historical" if n else "current",
                     clock=p["clock"], category=p["category"], title=p["title"])
            if n:
                q.test("Retrospective case notes", rows.at[match,"context"] in line["note"]
                       and pct(rows.at[match,"final"]) in line["note"], (page,n))
            y = trace(i, forward)
            axis = np.arange(-20,forward+1)
            if elapsed:
                axis = (x.index[i+axis]-x.index[i]).days.to_numpy()*12/365.2425
            q.test("Fixed daily SD across lead and continuation", np.allclose(line["x"], axis, rtol=0, atol=5.00001e-6)
                   and np.allclose(y, line["y"], rtol=0, atol=5.00001e-6), (page,n))
            count += len(y)
    q.notes["Fixed daily SD across lead and continuation"] = f"{len(pages)} pages, {len(charts)} lines and {count:,} coordinate pairs."
    for code in ("All",*STATES):
        if code+"-1" in pages:
            q.test("Case PNG files", (q.out/"cases"/(code+".png")).read_bytes().startswith(bytes.fromhex("89504e470d0a1a0a")), code)
    backdrop(q)


def monthly_sources(q):
    raw = read(q.work/"raw/long/data.csv")
    sh = raw.set_index(pd.PeriodIndex(raw.Date, freq="M"))
    z = {"US_STOCK":sh.SP500, "SHILLER":sh.SP500, "US_REAL":sh.SP500/sh["Consumer Price Index"]}
    for name in ("BOE_SHARES_M", "USH_RAIL_SHARES_M"):
        tape = read(q.work/"history/monthly"/(name+".csv"))
        z[name] = tape.set_index(pd.PeriodIndex(tape.date, freq="M")).close
    timestamps = {}
    for name in ("SPX","DOW","N225","NDX","SHCOMP","XOP"):
        tape = q.tape(name)
        sessions = tape.index.to_period("M")
        z[name] = tape.groupby(sessions).last()
        timestamps[name] = tape.index.to_series().groupby(sessions).max().dt.strftime("%Y-%m-%d")
    return z,timestamps


def picks(q):
    phase2 = read(q.root/"phase2/history_matches.csv.gz")
    chosen = phase2[(phase2.method == "vol") & (phase2.window == 12) &
                    phase2.lens.isin(["US_STOCK","US_REAL","DOW"])]
    source = {}
    for t in chosen.itertuples():
        source[t.lens,t.rank] = (2, t.lens, t.start, t.end, "../phase2/history_paths.html#"+t.chart_id, "")
    panels = read(q.root/"phase3/panels.csv")
    outcomes = read(q.root/"phase3/outcomes.csv")
    for a in panels[panels.selected > 0].itertuples():
        g = outcomes[(outcomes.panel == a.panel) & outcomes.asset.isin(["SPX","SHILLER"])]
        t = g[g.asset == "SPX"] if (g.asset == "SPX").sum() == a.selected else g[g.asset=="SHILLER"]
        q.test("One fully covered equity lane per macro group", len(t)==a.selected
               and set(t["rank"]) == set(range(1,a.selected+1)), a.panel)
        for x in t.itertuples():
            source[a.panel,x.rank] = (3, x.asset, x.start, x.match, "../phase3/"+x.figure, "")
    episodes = read(q.root/"phase4/capex_comparison.csv").set_index("episode_id").episode
    markers = read(q.root/"phase4/boom_outcomes.csv")
    selected = markers[(markers.role=="main") & (markers.category=="Equity")].drop_duplicates(["asset","match"])
    stages = read(q.root/"phase4/boom_stage.csv")
    for code, group in [("MARKER", selected), ("CLOSEST", stages)]:
        for n,a in enumerate(group.itertuples(),1):
            source[code,n] = (4,a.asset,a.start,a.match,"../phase4/"+a.figure,episodes[a.episode_id])
    q.test("No duplicate milestone windows", set(selected.episode_id) == set(stages.episode_id)
           and not stages.duplicated(["asset","match"]).any())
    return source


def monthly(q):
    src = picks(q)
    tape, stamps = monthly_sources(q)
    data = read(q.out/"monthly_dates.csv")
    stats = read(q.out/"monthly_cases.csv")
    q.months = data
    q.month_stats = stats.set_index(["group","months"])
    q.test("Complete monthly choices", Counter(zip(data.group,data["rank"])) == Counter(src.keys()))
    q.test("Complete monthly summary", q.month_stats.index.is_unique and set(q.month_stats.index)
           == {(group,h) for group in data.group for h in MONTHS})
    moves = defaultdict(list)
    widths = Counter()
    coords = 0
    for _, row in data.iterrows():
        key = row.group, row["rank"]
        phase, asset, start, end, link, episode = src[key]
        q.fields("Source month, series, phase and exact link", row, key, start=start, match=end,
                 series=asset, phase=phase, figure=link, episode=episode)
        page = q.page(link)
        lines = [l for l in page["lines"][1:] if l["end"] == end and l["start"] == start]
        if phase == 4:
            label = "Main" if row.group == "MARKER" else "Closest"
        else:
            label = "#"+str(row["rank"])
        line = next(l for l in lines if l["label"] == label)
        n = 24 if row.group == "MARKER" else 12
        widths[n] += 1
        post = len(line["y"])-n-1
        date = pd.Period(end,"M")
        dates = pd.period_range(date-n, date+post, freq="M")
        x = tape[asset].reindex(dates).to_numpy(float)
        is_reference = phase == 2 or asset not in stamps
        labels = dates.end_time.strftime("%Y-%m-%d") if is_reference else stamps[asset].reindex(dates).to_numpy()
        q.test("Monthly coverage, no gaps and correct endpoint convention",
               np.isfinite(x).all() and min(x)>0 and labels[0]==start and labels[n]==end
               and labels[-1]==line["through"] and post>=max(MONTHS), key)
        sigma = scaled(x[:n+1])
        path = (x-x[n])*100/x[n]
        display = path / sigma if phase == 2 or row.group == "CLOSEST" else path
        q.test("Native monthly plot coordinates, alignment and scale",
               line["zero"] == n and np.array_equal(line["x"], np.arange(-n,post+1))
               and np.allclose(display, line["y"], atol=5.00001e-6, rtol=0), key)
        coords += len(path)
        q.fields("Monthly SD from native lead-in changes", row, key, monthly_sd=sigma)
        for h in MONTHS:
            result = path[n+h]
            case = outcome(result, sigma*np.sqrt(h))
            q.fields("Month-end signed outcome and square-root horizon threshold", row, (key,h),
                     **{f"move_{h}":result, f"case_{h}":case})
            moves[row.group,h].append((result,case))
    q.notes["Monthly SD from native lead-in changes"] = (
        f"{len(data)} anchors across {len(stats)//len(MONTHS)} groups. Prior return counts {dict(widths)}."
    )
    q.notes["Native monthly plot coordinates, alignment and scale"] = (
        f"{coords:,} coordinates. Phase 2 and boom stage use SD, macro and milestone use percent."
    )
    for (group,h), elements in moves.items():
        values, cases = zip(*elements)
        count = Counter(cases)
        f = data[data.group == group].iloc[0]
        q.fields("Monthly summaries and sign denominators", q.month_stats.loc[group,h], (group,h),
                 n=len(elements), rebound=count["Rebound"], keep_falling=count["Continue"], much_worse=count["Worse"],
                 median=np.median(values), high=max(values), low=min(values), unclassified=count[""],
                 market="Local" if f.phase == 4 else f.series, figure=f.figure, name=f["name"])


def triplet(v):
    return f"{v.rebound} / {v.keep_falling} / {v.much_worse}"


def monthly_text(q):
    doc = "monthly_evidence"
    for group in q.months.group.unique():
        row = q.month_stats.loc[group,1]
        cells = []
        for h in MONTHS:
            v = q.month_stats.loc[group,h]
            q.test("Common denominator across monthly horizons", v.n == row.n and v.unclassified == 0, group)
            cells.append(pct(v["median"])+" · "+triplet(v))
        q.grid(doc, f'[{row["name"]}]({row.figure})', row.market, row.n, *cells)
    for t in q.months[q.months.group == "MARKER"].itertuples():
        other = q.months[(q.months.episode == t.episode) & (q.months.group == "CLOSEST")].iloc[0]
        q.grid(doc, t.episode+" · "+t.series, f"[{t.match}]({t.figure})", pct(t.move_1), pct(t.move_3),
               f"[{other.match}]({other.figure})", pct(other.move_1), pct(other.move_3))
    for case, title in STATES.items():
        block = q.docs[doc].split("### "+title)[1].split("##")[0]
        for row in q.months[(q.months.phase==3)&(q.months.case_1==case)].itertuples():
            q.test("Macro narrative grouped on one month", f"[{row.match}]({row.figure}) ({pct(row.move_3)})" in block,
                   (row.group, row.match))
    annual = read(q.root/"phase2/jst_world.csv")
    for group,g in annual[annual.metric=="equity"].groupby("pool"):
        parts = []
        for h in ("plus_12m","plus_24m","plus_36m"):
            q.test("No annual missing denominator", g[h].notna().all(), (group,h))
            parts.append(f"{pct(g[h].median())} · {sum(g[h]>0)}/{len(g)} up")
        q.grid(doc, f"[{group.upper()}](../phase2/{g.figure.iloc[0]})", g.current_match.iloc[0], len(g), *parts)
        for t in g.itertuples():
            q.test("Separate JST annual windows", t.match-t.start==5 and t.through-t.match == 3, (group,t.rank))


def daily_text(q):
    doc = "daily_evidence"
    c = q.clock
    q.phrase(doc,"**Common clock.", c["spx_close"], q.m, c["first_month_end"], q.h, c["through"])
    q.phrase(doc,"For each historical date", len(q.scenes)+len(q.exclusions), len(q.scenes),
             q.scenes.match.nunique(), len(q.exclusions))
    q.phrase(doc,"**Outcome order", f"√{q.h}", f'{c["one_horizon_sd_pct"]:.2f}%')
    q.phrase(doc,"**Reference**", len(set(q.sets["CORE"].match) & set(q.sets["EXTENDED"].match)), len(q.sets["CORE"]))
    if "BOTH" in q.sets:
        joint = set(q.sets["BOTH"].match)
        q.phrase(doc, "**Loss screens.", pct(c["prior_5"]), pct(c["prior_20"]), len(joint),
                 len(joint & set(q.sets["DROP"].match)), len(joint & set(q.sets["SHOCK"].match)), q.era)
    for key in q.sets:
        v = q.counts.loc[key,"All"]
        if key in q.summary.index:
            summary = q.summary.loc[key]
            caption = LABEL.get(key,summary["name"])
            title = f"[{caption}]({summary.first_page})"
        else:
            base, suffix = key.rsplit("_",1)
            if base in ("CORE_WEAK", "EXTENDED_WEAK"):
                continue
            title = "↳ "+{"VIX":"VIX era", "EARLY":"Before VIX", "L20":"Last 20 years"}[suffix]
        q.grid(doc, title, v.n, triplet(v), pct(v.next_5), *([pct(v.next_20)] if q.h>20 else []),
               pct(v.final), pct(v.min_pct), v.severe_5pct)
    for t in q.ledger.itertuples():
        context = t.context.replace(" | "," · ")
        if txt(t.landmark_url):
            context += " [source]("+t.landmark_url+")"
        q.grid(doc, f"[{t.match}]({t.case_chart})", pct(t.prior_5), pct(t.prior_20), pct(t.next_5),
               *([pct(t.next_20)] if q.h>20 else []), pct(t.final), pct(t.min_pct), context)


def seasonal(q):
    y = read(q.out/"seasonal_years.csv")
    table = read(q.out/"seasonal_summary.csv").set_index(["asset","group","slice"])
    for asset in ("SPX","NDX"):
        tape = q.tape(asset)
        d = y[y.asset == asset]
        for k, target in [("all",d),("both",d[(d.prior_5_pct < 0) & (d.prior_20_pct < 0)])]:
            if target.empty:
                continue
            a, b, c = [tape.loc[pd.to_datetime(target[z])].to_numpy() for z in ("match","month_end","next_month_end")]
            for name, values in [("to_month_end",(b-a)*100/a), ("to_next_month_end",(c-a)*100/a), ("next_month",(c-b)*100/b)]:
                v = table.loc[asset,k,name]
                q.fields("Actual seasonal clocks, endpoints and returns", v, (asset,k,name), n=len(target),
                         up=sum(values>0), median_pct=np.median(values), low_pct=min(values), high_pct=max(values))
                if (q.m and name != "next_month") or (not q.m and name == "next_month"):
                    end = q.clock["first_month_end" if name == "to_month_end" else "through"]
                    caption = "All years" if k=="all" else "5d and 20d losses"
                    q.grid("desk_balance", asset, f"[{caption}]({v.chart})", end, v.n, v.up, pct(v.median_pct),
                           pct(v.low_pct)+" to "+pct(v.high_pct))
                if k == "both" and asset == "SPX" and q.m and max(q.clock['prior_5'],q.clock['prior_20'])<0:
                    q.phrase("synthesis", "actual calendar anniversaries", yn(v.up,v.n), pct(v.median_pct))
    n = sum((y.asset=="SPX") & (y.prior_5_pct <= q.clock["prior_5"]) & (y.prior_20_pct <= q.clock["prior_20"]))
    if q.m and ("SPX","both","next_month") in table.index and max(q.clock['prior_5'],q.clock['prior_20'])<0:
        q.phrase("synthesis", "actual calendar anniversaries", f"{n} anniversaries", fmt(q.clock["first_month_end"]))


def brief(q):
    f, k, c = "synthesis", q.primary, q.clock
    primary = q.counts.loc[k, "All"]
    q.phrase(f, "# Risk assets", fmt(c["through"]))
    q.phrase(f, "Start with the size", fmt(c["spx_close"]), pct(c["prior_5"]), pct(c["prior_20"]),
             pct(c["from_252_high"]), primary.n, primary.rebound, q.h, pct(primary.final), pct(primary.min_pct))
    q.phrase(f, "Public snapshot", fmt(q.cut,"%d %b %Y, %H:%M UTC"))
    if k+"_VIX" in q.sets:
        z = q.counts.loc[k+"_VIX","All"]
        q.phrase(f, "first VIX observation", fmt(q.era), f"{z.rebound} of {z.n}", pct(z.final),
                 z.keep_falling, z.much_worse)
    if k == "BOTH":
        q.phrase(f,"What would change the view", fmt(c["first_five"]))
    else:
        q.phrase(f,"No dual loss comparison", "reference")
    header = next(r for r in q.tables[f] if r[0]=="SPX outcome")
    positions = {"+1":("next_1",1), "+5":("next_5",5), "+10":("next_10",10),
                 "+20":("next_20",20), f"+{q.h}":("final",q.h), fmt(c["first_month_end"],"%d %b"):("first_end",q.m)}
    selectors = [positions[col] for col in header[2:-1]]
    expect = {d for d in (1,5,10,20,q.m,q.h) if 0 < d <= q.h}
    q.test("Daily horizon labels sorted by actual session", [d for _,d in selectors] == sorted(expect))
    for code, title in STATES.items():
        s = q.counts.loc[k,code]
        link_text = f"[{title}](cases/{code}.png)" if s.n else title
        q.grid(f,link_text,s.n,*[pct(s[col]) for col,_ in selectors],pct(s.min_pct))
        if s.n:
            ex = q.ledger[q.ledger.scenario == code].iloc[0]
            q.phrase(f, "**"+title+".", fmt(ex.match), ex.case_chart, pct(ex.final), pct(s.q25), pct(s.q75),
                     rounded(s.min_session,1,False).removesuffix(".0"), f"{s.green_first_week} of {s.n}")
    q.phrase(f,"“Much worse” means", f'{c["one_horizon_sd_pct"]:.2f}%', primary.severe_5pct, primary.n,
             primary.trough_severe, primary.dipped_then_recovered)
    for name in ("CORE","EXTENDED","EXTENDED_WEAK","DROP","SHOCK","BOTH","BOTH_VIX","BOTH_L20"):
        if name not in q.sets:
            continue
        s = q.counts.loc[name,"All"]
        desc = {"BOTH_VIX":"Both from "+fmt(q.era), "BOTH_L20":"Both · last 20 years"}.get(name)
        if not desc:
            desc = f"[{LABEL[name]}](scenarios.html#{name}-1)"
        q.grid(f,desc,s.n,s.rebound,s.keep_falling,s.much_worse,pct(s.next_5),pct(s.final),pct(s.min_pct))
    core = q.sets["CORE"]
    if k == "BOTH":
        q.phrase(f, "reference dates", f"{len(core)} reference dates, {sum(core.meets_raw & core.meets_scaled)}")
    q.phrase(f, "-session endpoint corresponds", fmt(c["through"]))
    if q.m:
        q.phrase(f, "-session endpoint corresponds", f"{q.m} historical sessions")
    mapping = {"SPX60":"SPX · 60","SPX120":"SPX · 120","SHAPE":"SPX · 120, shape","SPXTURN":"SPX · since turn",
               "DTW":"SPX · 120, time warp","BASKET120":"Six markets","NDX120":"Nasdaq 100","SOX120":"Semiconductors",
               "DOW120":"Dow · 120","FULL":"Full macro state","RELEASE":"Release-based macro","FED_HIKE":"Fed · first hike",
               "ECB_HIKE":"ECB · first hike","BOOM":"Capex milestones","BOOMPATH":"Capex price matches",
               "RETURN":"Repeat inaugural address","TARIFF":"Tariff increases"}
    for key, title in mapping.items():
        if key in q.sets:
            s = q.counts.loc[key,"All"]
            q.grid(f,f"[{title}](scenarios.html#{key}-1)",triplet(s),pct(s.next_5),
                   *([pct(s.next_20)] if q.h>20 else []),pct(s.final))


def comparison(q):
    f = "synthesis"
    top = q.ledger.head(5)
    pairs = [(a,b) for a in top.itertuples() for b in top.itertuples()
             if a.rank_in_set < b.rank_in_set and a.match[:4]==b.match[:4] and {a.scenario,b.scenario}=={"Rebound","Worse"}]
    if not pairs:
        q.test("No pair without two opposed outcomes", "## Two paths" not in q.docs[f])
        return
    a, b = sorted(pairs[0],key=lambda u:u.match)
    dates = [a.match,b.match]
    q.test("Selected illustrative contrast on first page", all(
        f"[{fmt(t.match)}]({t.chart})" in q.docs[f] and t.rank_in_set <= 5 for t in (a,b)))
    q.notes["Selected illustrative contrast on first page"] = "The same-year pair is deliberately selected on opposite outcomes."
    z = read(q.out/"diagnostic_matches.csv.gz").set_index(["match","metric"])
    for metric in ("mom20","vix","curve","usd21","GZ_SPREAD3"):
        current = q.now.loc[metric]
        values = []
        for d in dates:
            x = z.loc[d,metric]
            q.test("Contrast inputs dated at or before match", pd.isna(x.value) or
                   x.reference <= x.available <= d, (d,metric))
            values.append(rounded(x.value,2,False))
        q.grid(f, f"{current.title} ({current.unit})", rounded(current.value,2,False), *values)
    early = read(q.out/"early_by_date.csv.gz").set_index(["match","day"])
    for key,name in dict(spx="SPX",vix="VIX",sox="SOX relative to SPX",usd="DXY").items():
        cols = []
        for d in dates:
            t = early.loc[d,5]
            caption = rounded(t["move_"+key])+(" pts" if key == "vix" else "%")
            href = t["path_"+key]
            q.test("Contrast forward plots assigned to correct date", pd.isna(href) or
                   d in {l["end"] for l in q.page(href)["lines"][1:]}, (key,d))
            cols.append(caption if pd.isna(href) else f"[{caption}]({href})")
        q.grid(f,name,*cols)
    q.phrase(f, "By session", q.h, pct(a.final), pct(b.final))
    low = max((a,b),key=lambda t:t.final).min_pct
    line = next(l for l in q.docs[f].splitlines() if l.startswith("By session"))
    q.test("Contrast mentions the stronger episode's actual trough", pct(low) in line or
           (low < 0 and rounded(-low,2,False)+"% below" in line))


def signposts(q):
    f = "synthesis"
    data = read(q.out/"early_by_date.csv.gz")
    def calc(sample, flag, day=5, positive=False):
        a = data[(data.day==day)&data.match.isin(q.sets[sample].match)&data[flag].notna()]
        if positive:
            a = a[a.spx_first>0]
        selected = a[a[flag]==1]
        unselected = a[a[flag]==0]
        counts = [yn(sum(mask & (a[flag]==1)),sum(mask))
                  for mask in (a.scenario=="Rebound",a.scenario!="Rebound")]
        pair = " vs ".join(f"{pct(g.after.median())} ({len(g)})" for g in [selected, unselected])
        return counts, pair
    k = q.primary
    counts, pair = calc(k,"reclaim")
    q.phrase(f, "Does the bounce" if k=="BOTH" else "Does price finish", *calc(k,"up",1)[0], *counts, pair, fmt(q.clock["first_five"]))
    q.phrase(f, "Does funding", calc(k,"cp")[1], calc("EXTENDED","cp")[1])
    q.phrase(f, "Does dollar", calc(k,"carry")[1])
    q.phrase(f, "circular reasoning", calc(k,"reclaim",positive=True)[1], calc("EXTENDED","reclaim",positive=True)[1])


def desk(q):
    f = "desk_balance"
    q.phrase(f,"At "+q.clock["as_of_utc"],q.cut.isoformat())
    k = q.primary
    status = read(q.out/"technical_states.csv")
    active = status[status.current & (status["sample"]==k)]
    if not active.empty:
        t = active.iloc[0]
        q.phrase(f,"Trend and turns",t.trend+" "+t.state,f"{t.rebound} of {t.n}",t.continued,t.worse)
        q.phrase("synthesis","**Tape.",t.trend+" "+t.state, f'{q.now.at["breadthshort","value"]:.0f} of nine',
                 t.n,t.rebound,t.continued,t.worse)
    samples = read(q.out/"diagnostic_summary.csv").set_index(["sample","metric"])
    selected = samples.loc[k]
    def similar(r):
        if min(r.n_r,r.n_fall) < 3 or pd.isna(r.current):
            return r.nearer
        value = r.current
        a = r.lo_r <= value <= r.hi_r
        b = r.lo_fall <= value <= r.hi_fall
        return ("Outside","Rebound","Losses","Overlap")[int(a)+2*int(b)]
    measures = ("trend ma200 breadthshort mom5turn rvpct term tffSPX tffNDX cotVIX cotUST10 JP_EQ_FLOW "
                "ROW_US_EQ ETF_US_EQ rhondx252 rhousd252 rhoten60 usd21 usdres ujres cpi_yoy growth_us credit20 "
                "credit5 GZ_SPREAD3 EBP3 AA_CP_BILL_3M SOFR_IORB EFFR_IORB").split()
    for m in measures:
        v = q.now.loc[m]
        row = selected.loc[m]
        q.grid(f,f"{v.title} ({v.unit})",rounded(v.value,2,False),
               f"{rounded(row.med_r,2,False)} ({row.n_r})",f"{rounded(row.med_fall,2,False)} ({row.n_fall})",
               similar(row),similar(samples.loc["EXTENDED",m]))
    references = read(q.out/"desk_state.csv").query("category != 'Receipt'").set_index(["category","series"])
    quotes = {
        "TL1 trend and momentum":["SPX","NDX"],
        "Dollar positioning":["USD versus seven currencies, leveraged funds"],
        "Dollar drivers":["USD versus EUR","USD versus JPY"],
        "Realized volatility":["SPX"],"Implied term":["VIX less VIX3M"],"SPX correlations":["NDX"],
        "Flows":[k+" foreign_equity_flow" for k in ["Taiwan","India","South Korea","Japan"]],
        "Countries":["United States Weekly Economic Index","United States Core CPI y/y","China NBS manufacturing PMI"],
        "Credit and funding":["United States Chicago NFCI"]
    }
    for category, labels in quotes.items():
        for name in labels:
            r = references.loc[category,name]
            if not r.available_by_cutoff:
                q.test("Dated desk branch quotes", "No contemporaneous file" in q.docs[f], name)
                continue
            stamp = f'{r.derived_reading} ({r.observation_date}'+(" · stale" if r.stale else "")+")"
            q.test("Dated desk branch quotes", stamp in q.docs[f], name)
            q.test("Desk publication and reference bounds", pd.Timestamp(r.commit_utc) <= q.cut
                   and pd.Timestamp(r.observation_date).date() <= q.cut.date(), name)
    n = q.now
    together=(n.at['tffSPX','reference']==n.at['tffNDX','reference'] and
              all(n.at[k,'value']>90 and pd.notna(n.at[k,'reference']) for k in ('tffSPX','tffNDX')))
    q.test("Paired crowding needs two dated observations",("**Crowding." in q.docs[f])==together)
    for tag in ("tffSPX","tffNDX"):
        pos = n.loc[tag]
        if together:
            q.phrase(f,"Crowding",f"p{pos.value:.1f}",pos.reference)
        if pd.notna(pos.value) and pd.notna(pos.reference):
            q.phrase("synthesis","Crowd and currency",f"p{pos.value:.1f}",pos.reference)
    q.phrase(f, "**Dollar.", rounded(n.at["tffDXY","value"],1,False))
    if pd.notna(n.at['term','value']) and pd.notna(n.at['term','reference']):
        q.phrase(f, "**Volatility.", rounded(n.at["term","value"]), n.at["term","reference"])
    else:
        q.phrase(f,"**Volatility.","no complete contemporaneous pair")
    q.phrase(f, "**Financing.", rounded(n.at["GZ_SPREAD3","value"],1), rounded(n.at["EBP3","value"],1))
    for metric,desc,formatter in [('usd21','own 21 sessions',pct),('usdres','21 shared observations',rounded)]:
        if pd.notna(n.at[metric,'value']) and pd.notna(n.at[metric,'reference']):
            q.phrase("synthesis","Crowd and currency",desc,formatter(n.at[metric,'value']),n.at[metric,'reference'])
            spot=q.tape('DXY').loc[:n.at[metric,'reference']]
            if metric=='usd21':
                calc=100*(spot.iloc[-1]/spot.iloc[-22]-1)
            else:
                joined=pd.concat([spot,q.tape('US2Y')],axis=1,join='inner').dropna().iloc[-142:]
                ds=joined.iloc[:,0].pct_change().iloc[1:-21]*100
                dy=joined.iloc[:,1].diff().iloc[1:-21]
                beta=np.linalg.lstsq(np.c_[np.ones(len(dy)),dy],ds,rcond=None)[0][1]
                calc=100*(joined.iloc[-1,0]/joined.iloc[-22,0]-1)-beta*(joined.iloc[-1,1]-joined.iloc[-22,1])
            q.test("Dollar clocks and independent yield residual",abs(calc-n.at[metric,'value'])<1e-7,metric)
    for m,j in [("term",2),("EBP3",1),("SOFR_IORB",1)]:
        if pd.notna(n.at[m,'value']) and pd.notna(n.at[m,'reference']):
            q.phrase("synthesis","**Stress.",rounded(n.at[m,'value'],j),n.at[m,'reference'])
        else:
            q.phrase("synthesis","**Stress.","has no current reading")
    q.test('No missing-value tokens in reports',not any(re.search(r'\b(?:nan|nat|inf)\b',s,re.I) for s in q.docs.values()))
    line = next(l for l in q.docs["synthesis"].splitlines() if "Current resemblance." in l)
    parts = [next((s for s in line.split(". ") if group+" group" in s), "") for group in ("rebound","loss")]
    for m,title in dict(usd21="the dollar’s 21-session move", rvpct="realised vol rank", tffSPX="SPX positioning",
                        EBP3="the excess premium change",credit20="20-day HYG/LQD",ROW_US_EQ="foreign US equity transactions",
                        JP_EQ_FLOW="weekly Japan equity flows",cpi_yoy="the earlier CPI vintage",
                        rhondx252="SPX–NDX correlation").items():
        side = similar(selected.loc[m])
        q.test("One-sided middle-half descriptions", (title in parts[0]) == (side=="Rebound") and
               (title in parts[-1]) == (side=="Losses"), m)
    d = read(q.root/"phase1/divergence_episodes.csv")
    latest = d[d.latest & (d.clock=="futures")]
    if not latest.empty:
        z = latest.iloc[0]
        hit = z.equity_sd <= -1.5 and min(z.gbpusd_sd,z.eurusd_sd) >= -.25
        q.phrase("synthesis","Overnight premise", z.date,pct(z.equity_pct),pct(z.gbpusd_pct),pct(z.eurusd_pct),
                 "This met" if hit else "This did not meet")


def families(q):
    f = "synthesis"
    curve = read(q.out/"tenor_context.csv.gz")
    for asset, method in (("SPX","vol"),("SPX","shape"),("BASKET","vol")):
        series = curve[(curve.asset==asset)&(curve.method==method)&curve.window.between(110,130)]
        row = series[series.window==120].iloc[0]
        tape = read(q.root/"phase1"/("analogs_now.csv" if asset=="SPX" else "basket_now.csv"))
        members = tape[(tape.asset=="SPX") & (tape.window.astype(str)=="120") & (tape.method==method)]
        q.test("Tenor references and native clock", abs(members.next_20.median()-row.median_20_pct)<1e-8
               and set(members.end)=={row[f"end_{n}"] for n in range(1,6)}, (asset,method))
        q.phrase(f,"**Path.",pct(row.median_20_pct))
        if asset=="SPX":
            q.phrase(f,"**Path.",yn(sum(series.median_20_pct>0),len(series)))
    q.phrase(f, "**Very long prices.",*[pct(q.month_stats.at[key,"median"]) for key in
             (("US_STOCK",3),("US_REAL",3),("DOW",3))])
    data = read(q.root/"phase3/differences.csv")
    state = data[(data.panel=="FULL") & (data["rank"]==1)].copy()
    contributions = state.scaled_difference**2 * state.weight
    q.test("Macro feature weights reproduce distance shares", np.allclose(
        contributions/contributions.sum()*100, state.share_pct, atol=1.e-7, rtol=0))
    key = state.feature.isin(["eps","cape"])
    q.phrase(f, "**Macro.", f"{100*sum(contributions[key])/sum(contributions):.0f}%")
    for t in q.months[(q.months.group=="FULL")&(q.months["rank"]<=2)].itertuples():
        q.phrase(f,"**Macro.",fmt(t.match),pct(t.move_3))
    q.notes["Macro feature weights reproduce distance shares"] = (
        f"{state.loc[key, 'historical_availability_utc'].isna().sum()} of {sum(key)} valuation inputs "
        "lack a real-time publication stamp. Reference months cannot establish vintage availability."
    )
    cap = read(q.root/"phase4/capex_comparison.csv").set_index("episode_id").loc["US_TELECOM"]
    raw = read(q.root/"phase4/capex_facts.csv").dropna(subset=["operating_cash","cash_capex"])
    facts = raw[["entity","date","cash_capex","operating_cash"]].drop_duplicates().set_index(["entity","date"])
    now = facts.loc["Four buyers",cap.current_ttm_end]
    prior = facts.loc["Four buyers",cap.current_prior_year_end]
    old = facts.loc[cap.historical_issuer]
    historic = old[old.index.str.startswith(str(int(cap.historical_fy)))].iloc[0]
    share = lambda v: 100*v.cash_capex/v.operating_cash
    growth = 100*(now.operating_cash-prior.operating_cash)/prior.operating_cash
    # The historical comparison table reports two decimal places. Check
    # the full-precision historical series separately.
    q.test("Historical operating cash ratio", np.isclose(share(historic), raw[(raw.entity == cap.historical_issuer)
           & (raw.measure=="burden") & (raw.date==historic.name)].value.iloc[0], atol=1e-6, rtol=0))
    q.test("Operating cash and capex ratio attribution", np.allclose(
        [share(now),share(prior),round(share(historic),2),growth],
        [cap.current_capex_ocf_pct,cap.current_prior_capex_ocf_pct,cap.capex_ocf_pct,cap.current_ocf_yoy_pct],
        rtol=0,atol=1e-6))
    q.phrase(f, "**Investment.", cap.current_ttm_end, cap.historical_issuer, int(cap.historical_fy),pct(growth),
             *[f"{share(a):.1f}%" for a in [now,prior,historic]])
    local = q.months[q.months.episode==cap.episode]
    late = sum(local.match < historic.name)
    q.notes["Operating cash and capex ratio attribution"] = (
        f"{late} of {len(local)} telecom clocks precede the fiscal year-end of the quoted issuer. Retrospective comparison."
    )
    for t in local.itertuples():
        q.phrase(f,"**Investment.",fmt(t.match),pct(t.move_3))
        # The closest stage may move to a different month during a weekly refresh.
        # Check the instrument and arithmetic without requiring a particular sign.
        q.test("Telecom marker and price-stage continuation",
               t.series=="NDX" and np.isfinite(t.move_3) and t.case_3==outcome(t.move_3,t.monthly_sd*np.sqrt(3)),
               t.group)
    selected=read(q.root/"phase3/months.csv")
    full=set(selected.loc[selected.panel=="FULL","month"])
    rel=selected[selected.panel=="RELEASE"].sort_values("rank")
    if len(full)>=2 and len(rel):
        q.phrase(f,"**Sensitivity to dates.",yn(len(full&set(rel.month)),len(full)),rel.month.iat[0])
    p=q.scenes[q.scenes.lens=="BOOM"]
    t=q.scenes[q.scenes.lens=="BOOMPATH"]
    if len(p)==len(t)==len(set(p.detail)&set(t.detail)) and len(p):
        q.phrase(f,"**Two clocks for the same booms.", f"same {len(p)} booms")
        if max(q.clock['prior_5'],q.clock['prior_20'])<0:
            q.phrase(f,"**Two clocks for the same booms.",*[f"{sum((j.prior_5<0)&(j.prior_20<0))} of {len(j)}"
                     for j in [p,t]],f"were {sum(p.meets_scaled)} and {sum(t.meets_scaled)}")
    e = read(q.root/"phase4/event_time.csv")
    tariff = e[(e.asset=="SPX") & (e.event=="tariff") & (e.basis=="elapsed_days")].sort_values("end_date")
    interrupted = e[(e.asset=="USH_DOW_D")&(e.basis=="interrupted_days")]
    def distinct(ends):
        previous, count = "", 0
        for anchor, last in zip(tariff.end_date, ends):
            if previous < anchor:
                count += 1
                previous = last
        return count
    num = distinct(tariff.through_60)
    common = q.scenes[q.scenes.lens=="TARIFF"].sort_values("match")
    other = distinct(common.through)
    q.test("Tariff event dates cross-linked to session windows", list(common.match)==list(tariff.end_date))
    q.notes["Tariff event dates cross-linked to session windows"] = (
        f"Disjoint continuations among {len(tariff)} tariff matches, {num} at 60 sessions and {other} at {q.h}."
    )
    q.phrase(f,"**Event clocks.", len(interrupted),len(tariff),num)


def companions(q):
    data = read(q.out/"companions.csv")
    agg = read(q.out/"companions_summary.csv")
    idx = q.book(q.out/"companions_index.html")
    group = q.primary
    chosen = data[data[group.lower()]]
    members = q.sets[group].set_index("match")
    markets = "NDX SOX BKX N225 KOSPI TAIEX HSI DXY AUDJPY EURUSD US10Y VIX HYG_LQD BRENT GOLD_FUT".split()
    for market in markets:
        tile = [market.replace("HYG_LQD","HYG / LQD").replace("GOLD_FUT","Gold")]
        unit = {"US10Y":"bp", "VIX":"pts"}.get(market,"%")
        if market=="HYG_LQD":
            tape = (q.tape("HYG")/q.tape("LQD")).dropna()
        else:
            tape = q.tape(market)
        for state in STATES:
            f = chosen[(chosen.asset == market) & (chosen.scenario == state)]
            correct = members[members.scenario == state]
            q.test("Companion rows matched to SPX cases", Counter(f.match)==Counter(correct.index), (market,state))
            use = f[f.status_final == "ok"]
            q.test("Missing companion closes stay out", f.final.notna().sum() == len(use), (market,state))
            terminal = []
            for _, v in use.iterrows():
                start = tape.index.asof(pd.Timestamp(v.match))
                end = tape.index.asof(pd.Timestamp(correct.at[v.match,"through"]))
                diff = tape.loc[end]-tape.loc[start]
                value = diff*100/tape.loc[start] if unit=="%" else diff
                q.fields("Individual companion close dates and return units", v, (v.match,market),
                         local_match=str(start.date()), date_final=str(end.date()), final=value, unit=unit)
                terminal.append(value)
            median = np.median(terminal) if terminal else NA
            z = agg[(agg.asset == market)&(agg.collection == group)&(agg.scenario == state)].iloc[0]
            q.fields("Rebuilt local terminal counts and medians", z, (market,state), unit=unit, n_spx=len(correct),
                     n_final=len(terminal), median_final=median, horizon=q.h)
            href = f"{group}/{state}/{market}"
            q.test("Companion chart routing and counts", idx["sums"][href][-1][0]==len(terminal)
                   and idx["horizons"][-1]==q.h and idx["keys"][-1]=="final", href)
            if terminal:
                value = rounded(z.median_final,1 if unit=="bp" else 2)+("" if unit=="%" else " ")+unit
                tile.append(f"[{value} ({len(terminal)})](companions_index.html#{href}/final)")
            else:
                tile.append("—")
        q.grid("synthesis",*tile)


def references(q):
    marked = read(q.root/"landmarks.csv")
    official = set(marked.url) | {"https://www.federalreserve.gov/monetarypolicy/openmarket.htm"}
    for file, doc in q.docs.items():
        for href in re.findall(r"\]\(([^)]+)\)",doc):
            url = urlparse(href)
            if url.scheme:
                q.test("External links match source register", href in official and url.scheme in ("http","https"),href)
                continue
            path = q.out/url.path
            q.test("Internal markdown links and images", path.is_file(), href)
            if not path.is_file() or not url.fragment:
                continue
            book = q.book(path)
            key = url.fragment
            if path.name=="companions_index.html":
                route, h = key.rsplit("/",1)
                valid = route in book["sums"] and h in book["keys"]
            else:
                valid = key in book
            q.test("Every referenced chart key resolves", valid, href)
    q.notes["External links match source register"] = "Attribution and URL matching only. No claim of current remote availability."

def run(work: Path, phase: Path) -> bool:
    q = Review(Path(work), Path(phase))
    clocks(q)
    ranked_paths(q)
    monthly(q)
    monthly_text(q)
    daily_text(q)
    q.now = read(q.out/"diagnostic_now.csv").set_index("metric")
    seasonal(q)
    brief(q)
    comparison(q)
    signposts(q)
    desk(q)
    families(q)
    companions(q)
    references(q)
    return q.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", type=Path, nargs="?", default=Path(__file__).resolve().parents[1]/"phase5")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
