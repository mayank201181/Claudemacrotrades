"""Make compact Markdown views of existing estimates. No fitting or re-ranking."""
import json

import pandas as pd

from config import CORE, DELAYED, ENTRIES, OUT, PERIODS, TICKER, UNIVERSE
from panel import STATES

GROUPS = ["All", "FX", "Rates", "Equity", "Energy", "Metals", "Volatility"]
TITLE = {
    "SPX": "S&P 500", "NDX": "Nasdaq 100", "RUT": "Russell 2000", "SX5E": "Euro Stoxx 50",
    "FTSE": "FTSE 100", "N225": "Nikkei 225", "HSI": "Hang Seng", "CSI300": "CSI 300",
    "NIFTY": "Nifty", "ASX200": "ASX 200", "JCI": "JCI", "BOVESPA": "Bovespa",
    "US2": "US 2y", "US5": "US 5y", "US10": "US 10y", "US30": "US 30y", "UK10": "UK 10y",
    "DE2": "Germany 2y", "DE10": "Germany 10y", "JP10": "Japan 10y", "AU10": "Australia 10y",
    "BRENT": "Brent", "NG": "US natural gas", "COPPER": "Copper", "GOLD": "Gold", "SILVER": "Silver",
}
FEATURES = {
    "scheduled": "Scheduled release", "action": "Official change", "company": "Breadth",
    "breakout": "One-year break", "trend": "Versus trend", "trend_up": "Prior trend",
    "month_end": "Month-end", "quarter_end": "Quarter-end", "expiry": "Expiry",
    "thin": "Holiday", "finish": "Close location", "vix_high": "VIX", "move_high": "MOVE",
    "evz_high": "EVZ", "fxrv_high": "G10 USD realised", "carry_support": "FX carry",
}


def name(k):
    return TITLE.get(k, TICKER[k])


def table(lines, labels, entries):
    lines.extend(["", "| " + " | ".join(labels) + " |",
                  "|---|" + "---:|"*(len(labels)-1)])
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in entries)
    lines.append("")


def write(lines, name):
    (OUT / name).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def fmt(x, spec="+.2f"):
    return format(x, spec).replace("-", "−") if pd.notna(x) else "—"


def clocks():
    c = pd.read_csv(OUT / "coverage.csv")
    periods = pd.read_csv(OUT / "clocks.csv")
    lines = ["# Observation order and round-trip assumptions", "",
             "Read down for the usual UTC sequence. Each row uses the latest observation basis. "
             "Times tied at the same cut can see one another. Daylight saving, holidays and previous-day releases can change the order. "
             "The last two timestamps give the actual final observation and the modelled availability of the complete record in UTC.",
             "", "The usual times are the UTC cutoffs still recorded in 2026 that account for at least 10% of observations among those clocks. "
             "See [all cuts](clocks.csv) for every combination, including shorter sessions and prefix sources, "
             "and [coverage](coverage.csv) for first dates, floors, costs and attribution by tier.",
             "", "Cost is the **larger** of the fixed native-unit amount and the stated fraction of preceding mean true range. "
             "The fixed amount is twice the [A33 mapping](../../technicals/a33_cost_map.csv) when present or an explicit yield/VIX scenario. "
             "A zero fixed amount still incurs the range charge. See [protocol](frozen.md) for incomplete candles and IV buffers.",
             "", "An asterisk marks an additional index. A dagger identifies delayed fixings and a double dagger marks limited-hour FX. "
             "The New York 17:00 buckets for these four currencies can contain an older final observation. Their earlier ECB records have their own clock."]
    rows = []
    def stamp(s):
        t = pd.Timestamp(s)
        return t.strftime("%d %b %H:%M")
    for m in UNIVERSE:
        sub = c.loc[c.market.eq(m)].sort_values("last")
        last = sub.iloc[-1]
        tag = " ∗" if m not in CORE else " †" if m in DELAYED else " ‡" if last.tier == "proxy" else ""
        terms = periods.loc[periods.market.eq(m) & periods.tier.eq(last.tier)]
        if last.tier == "proxy":
            terms = terms.loc[terms.source.str.contains("Yahoo")]
        terms = terms.loc[terms["last"].str.startswith("2026")]
        counts = terms.groupby("cut_utc").sessions.sum().sort_index()
        usual = list(counts.index[counts.ge(.10*counts.sum())])
        if not usual:
            usual = [counts.idxmax()]
        rows.append([", ".join(usual), name(m)+tag, stamp(last.last_utc), stamp(last.published_by_utc),
                     sub["first"].min(), f"{int(sub.ranges.sum()):,}", f"{int(sub.floors.sum()):,}",
                     f"{last.cost_floor_native:.5g}", fmt(last.range_factor, ".0%")])
    rows.sort(key=lambda s: (s[0],s[1]))
    table(lines, ["Usual UTC", "Market", "Last 2026", "Available", "History from", "Ranges", "Floors used",
                  "Fixed cost", "Range ×"], rows)
    lines += ["The history column includes earlier references. Range and floor counts sum all bases. "
              "Sourcing and clock caveats are in the [FX](fx_notes.md), [yield and commodity](curves_notes.md) and [calendar](calendar_notes.md) notes.",
              "", "Scheduled closures can differ from the exchange-calendar proxy. The screen compares the last observation with each calendar separately. "
              "A feed that has stopped publishing does not become current because it has five historical observations."]
    write(lines, "cutoffs.md")


def market_lines():
    grid = pd.read_csv(OUT / "markets.csv").set_index("market")
    lines = ["# After a big up day or a big down day", "",
             "Five-session mean, with direction fixed through 2018. Each entry gives the reading, the number of resolved cases and its grade. "
             "Only rows that clear costs and beat ordinary days in both periods can say **continues** or **fades**. "
             "A also clears the early false-discovery test. B falls short on one check. C is descriptive. D reverses. "
             "For a given market, one event is one date. Up means the displayed quote or yield rose.",
             "", "An em dash means there is no observed opening print. Delayed yield curves and four sparse currency series are reference-only. "
             "Read a VIX result as index behaviour. The [worksheet](markets.csv) includes each mean, fee, period count and rejection explanation. "
             "The [tests](tests.csv) give all horizons and band splits. See [cutoffs](cutoffs.md) for dates and charges."]
    for title, group in (("Requested markets", CORE), ("Additional indices", [m for m in UNIVERSE if m not in CORE])):
        lines += ["", "## " + title]
        rows = []
        for m in group:
            ix = grid.loc[m]
            def one(s,e):
                prefix = s+"_"+e+"_"
                n = ix[prefix+"n"]
                if not n:
                    return "—"
                reading = ix[prefix+"reading"]
                if reading != "nothing":
                    reading = "**"+reading+"**"
                return f"{reading} · {int(n)} · {ix[prefix+'grade']}"
            rows.append([name(m), ix.tier] + [one(s, e) for s in ("up", "down") for e in ENTRIES])
        table(lines, ["Market", "Basis", "Up · close", "Up · open", "Down · close", "Down · open"], rows)
    write(lines, "markets.md")


def conditional():
    f = pd.read_csv(OUT / "tests.csv", low_memory=False).set_index(["entry", "cell", "test"])
    lines = ["# What was known at the close", "",
             "Each row compares the two indicated states, one distinction at a time. All requested native venues are pooled except for the FX-only carry rows. "
             "The [calendar](calendar_notes.md) identifies the actual releases. Missing labels do not enter either side.",
             "", "The two signed means and two round-trip costs are in N at five sessions. "
             "The next columns give full retracement within ten sessions and 21-session RV divided by the preceding 21-session RV. "
             "Every pair reads left state / right state. Dates are the five-session denominators. Other windows use their own support.",
             "", "The three grades are for the **contrast** in the same order as the outcomes. "
             "The q-values test the difference between the two matched effects. "
             "Only the early window sets the false-discovery cut. See [all tests](tests.csv) for both legs, exact denominators and reversals."]
    metrics = ["mean_5", "full", "rv_prior_21"]
    for entry in ENTRIES:
        lines.extend(["", "## " + ("Shock close" if entry == "close" else "Next open")])
        for period, suff in [("Through 2018", "_early"), ("2019–26", "_late")]:
            lines.extend(["", "### " + period])
            rows = []
            for k, (a,b) in STATES.items():
                label = "FX" if k == "carry_support" else "All"
                l, r = (f"{label}/both/{k}/{choice}" for choice in (a,b))
                def pair(j, field, spec):
                    out = []
                    for cell in [l,r]:
                        if (entry,cell,j) in f.index:
                            value = f.at[(entry,cell,j),field+suff]
                            if j.startswith("rv_") and field == "raw":
                                value += 1
                            out.append(fmt(value, spec))
                        else:
                            out.append("—")
                    return " / ".join(out)
                grades = []
                qs = []
                for j in metrics:
                    ix = (entry,l+" minus "+r,j)
                    grades.append(f.at[ix, "grade"] if ix in f.index else "—")
                    qs.append(fmt(f.at[ix,"q_early"], ".3f") if ix in f.index else "—")
                rows.append([FEATURES[k],a+" / "+b,pair("mean_5","dates",",.0f"),pair("mean_5","raw","+.2f"),
                             pair("mean_5","cost",".2f"),pair("full","raw",".1%"),pair("rv_prior_21","raw",".2f"),
                             " · ".join(grades), " · ".join(qs)])
            table(lines, ["State","Left / right","Dates","Mean","Cost","Full","RV ratio","Grades","Early q"], rows)
    write(lines, "conditions.md")


def horizon_tables():
    d = pd.read_csv(OUT / "directions.csv.gz")
    paths = pd.read_csv(OUT / "paths.csv.gz")
    vols = pd.read_csv(OUT / "volatility.csv.gz")
    lines = ["# Magnitude, path and volatility", "",
             "Each date has one vote. Positive N follows the shock. Ordinary outcomes average the eligible matches per event. "
             "Full-sample shock means may use more dates than their matched comparisons. Each grade applies to a single test.",
             "", "The underlying tables are [direction](directions.csv.gz), [paths](paths.csv.gz), "
             "[losses](losses.csv.gz), [volatility](volatility.csv.gz) and [the entry gap](entry_gap.csv.gz)."]
    cells = ["All/both/all"]+[f"All/{s}/{b}" for s in ("up","down") for b in ("2-3","3-4","4+")]
    for entry in ENTRIES:
        lines += ["", "## " + ("Shock close" if entry == "close" else "Next open"),
                  "", "Each row gives the same-direction share and signed N after the indicated number of sessions. "
                  "The matched column shows shock versus ordinary signed means and the respective round trips."]
        for period in PERIODS:
            t = d.loc[d.entry.eq(entry) & d.period.eq(period) & d.cell.isin(cells)]
            rows = []
            lines += ["", "### " + {"all":"All years","2000-18":"Through 2018","2019-26":"2019–26"}[period]]
            for r in t.itertuples():
                label = r.cell.replace("All/","").replace("both/all","both").replace("/"," ")
                rows.append([label,r.h,f"{r.dates:,}",fmt(r.same,".1%"),fmt(r.ordinary_same,".1%"),
                             fmt(r.median),fmt(r.ordinary_median),fmt(r.mean),fmt(r.cost,".2f"),
                             fmt(r.net_follow),fmt(r.net_fade),
                             f"{fmt(r.paired_mean)} / {fmt(r.ordinary_mean)}",
                             f"{fmt(r.paired_cost,'.2f')} / {fmt(r.ordinary_cost,'.2f')}"])
            table(lines, ["Size","h","Dates","Same","Ord.","Median","Ord.","Mean","Cost","Follow net","Fade net",
                          "Matched","Their costs"], rows)
        lines += ["", "### Ten-session paths", "",
                  "Every touch cell shows observed / prior-scale walk / subsequent-scale walk. "
                  "Time is the median among hits for full, half and extension. Extension first is against full retracement. "
                  "Ties and no exit are separate. An opening beyond a barrier counts at day zero for next-open entry."]
        rows = []
        for r in paths.loc[paths.entry.eq(entry) & paths.cell.isin(cells)].itertuples():
            def triple(k):
                return " / ".join(fmt(getattr(r,prefix+k),".1%") for prefix in ["","rw_","rvwalk_"])
            rows.append([r.cell[4:],r.period,r.dates,triple("full"),triple("half"),triple("one"),
                         " / ".join(fmt(getattr(r,"median_day_"+k),"g") for k in ("full","half","one")),
                         fmt(r.one_before_full,".1%"),fmt(r.rw_one_before_full,".1%"),
                         fmt(r.ambiguous_full,".1%"),fmt(r.neither_full,".1%")])
        table(lines, ["Size","Period","Dates","Full","Half","One more","Time","Ext. first","Walk","Tied","Neither"], rows)
        lines += ["", "### Volatility benchmarks", "",
                  "All years, native pool and mapped IV series. Each ratio is realised divided by the column benchmark. "
                  "IV also has its own sample. Known counts **events** with the mark available at this entry. "
                  "The final columns give the round trip and volatility margins as fractions of IV, before any option replication effects."]
        bases = ["All/both/all","IV/on-time","IV/after-cut","IV/cash-index","IV/ETF-proxy"]+[
            k+"/both/all" for k in ["SPX","NDX","RUT","EUR","GOLD","SILVER","WTI","BOVESPA","US5","US10","US30"]]
        rows = []
        for r in vols.loc[vols.entry.eq(entry) & vols.period.eq("all") & vols.cell.isin(bases)].itertuples():
            rows.append([r.cell.replace("/both/all",""),r.h,r.dates,fmt(r.ratio,".2f"),fmt(r.quieter,".1%"),
                         fmt(r.iv_dates,",.0f"),fmt(r.iv_observable,".0f")+" / "+fmt(r.iv_n,".0f"),
                         fmt(r.iv_ratio,".2f"),fmt(r.iv_paired_ratio,".2f")+" / "+fmt(r.iv_ordinary_ratio,".2f"),
                         fmt(r.cost_over_iv,".1%"),fmt(r.net_buy_over_iv,"+.1%"),fmt(r.net_sell_over_iv,"+.1%")])
        table(lines, ["Group","h","Dates","vs prior","Quieter","IV dates","Known / n","vs IV",
                      "Matched vs IV","Cost","Long net","Short net"], rows)
    write(lines, "horizons.md")


def research_record():
    """Anchor the record to the date-weighted ten-session 4+ path comparison."""
    key = "All/both/4+"
    p = pd.read_csv(OUT / "paths.csv.gz")
    x = p.loc[p.cell.eq(key) & p.entry.eq("close") & p.period.eq("all")].squeeze()
    t = pd.read_csv(OUT / "tests.csv", usecols=["cell", "entry", "test", "grade", "q_early"])
    r = t.loc[t.cell.eq(key) & t.entry.eq("close") & t.test.eq("full")].squeeze()
    e = pd.read_csv(OUT / "events.csv.gz", usecols=["market","entry","tier","band","full","date"])
    cohort = e.loc[e.tier.eq("core") & e.entry.eq("close") & e.band.eq("4+") & e.full.notna()]
    assert cohort.date.nunique() == x.dates and len(cohort) == x.n and r.grade == "A"
    extended = (x.full - x.full_before_one - x.ambiguous_full) / x.full
    record = dict(
        topic="C25 | Ten-session retracements after moves of four or more normal days",
        headline=(f"After moves of at least four normal days, markets returned to the previous close "
                  f"within ten sessions {x.full:.1%} of the time. A random walk gives {x.rw_full:.1%} "
                  f"using prior volatility and {x.rvwalk_full:.1%} using the volatility that followed."),
        n=int(x.dates),
        base_rate=float(x.rw_full),
        caveat=(f"One vote per date across {x.n:,} shocks. The base rate is the prior-volatility walk. "
                f"Subsequent volatility was unknown at entry. In {extended:.1%} of completed retracements "
                "the market first extended another normal day."),
        assets=sorted(TICKER[a] for a in cohort.market.unique()),
        as_of="2026-12-26",
        grade=r.grade,
        why_rejected=(f"The touch result passed the three checks with early q of {r.q_early:.4f}. "
                      "The broader reversal claim fails. The five-session signed mean changed sign "
                      "across periods, and the walk using subsequent volatility gives a similar hit rate."),
    )
    (OUT / "codex_research.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")


if __name__ == "__main__":
    clocks()
    market_lines()
    conditional()
    horizon_tables()
    research_record()
