"""Build the dated PM readout from publication outputs. No access to raw prices or scoring code."""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
import csv
import json
import math
from pathlib import Path

from c03io import read, require
from design import BANKS, COUNTRY, EVENTS, ROOT, SPILL, WORLD, digest, registered, scale

LOCK = "905b905c99764cb05b0eba8a227c3248bfc7c660"
REPO = "https://github.com/mayank201181/Claudemacrotrades"
NULL = "—"


def num(value, prec=2, signed=True):
    if value is None or value == "":
        return NULL
    x = float(value)
    require(math.isfinite(x), "Non-finite report input")
    if x == 0:
        return "0"
    if abs(x) < .5 * 10**(-prec):
        if abs(x)<.00005:
            return "≈0"
        prec = 3 if abs(x)>=.0005 else 4
    return format(x, f"{'+' if signed else ''}.{prec}f").replace("-", "−")


def percent(value):
    if value in ("",None):
        return NULL
    x = 100 * float(value)
    return "<0.1%" if 0 < x < .05 else f"{x:.1f}%"


def prob(value):
    if value in ("",None):
        return NULL
    x = float(value)
    if x < .001:
        return "<0.001"
    return f"{x:.3f}"


def slope(r):
    return num(r["slope_1sd"])


def beta_n(r):
    return f"{slope(r)} ({r['n']})" if r["slope_1sd"] else NULL


def trio(values):
    return " / ".join(map(str, values))


def standard_unit(e):
    return dict(pp="pp",bp="bp",k_jobs="k",index_pt="pt",USD_bn="bn")[scale(e)[0]]


def raw_step(e):
    return f"{scale(e)[1]}{standard_unit(e)}"


def quote(r):
    val = r["consensus"]
    if val is None:
        return NULL
    if r["event"] in BANKS:
        return f"{val:.2f}%"
    if r["consensus_unit"] == "percent":
        return f"{val:.1f}%"
    return f"{val:g}{standard_unit(r['event'])}"


def move(a):
    if a["working_move_1sd"] is None:
        return NULL
    tag = {"all":" A","hiking":" P","hold":" P","cutting":" P",
           "vix_low":" V","vix_high":" V"}.get(a["working_regime"], "")
    return num(a["working_move_1sd"])+tag


def data(calendar):
    spec = registered()
    proof = json.loads((ROOT/"receipt.json").read_bytes())
    require(proof["git_head"] == LOCK, "Original publication required")
    for f, sha in proof["sha256"].items():
        require(digest(ROOT/f) == sha, "Historical input changed")
    for f, sha in json.loads((ROOT/"seal.json").read_bytes())["study_files"].items():
        require(digest(ROOT/f) == sha, "Study artifact changed")
    clock = json.loads((ROOT/"refresh_receipt.json").read_bytes())
    require(digest(calendar)==clock["sha256"], "Pass --calendar with the original dated upcoming.json")
    forward = json.loads(calendar.read_bytes())
    require(forward["as_of"] == "2026-12-15T01:36:55Z" and forward["event_count"] == 18,
            "The narrative belongs to the original calendar snapshot")
    by_key = {}
    with (ROOT/"reaction_table.csv").open(encoding="utf-8",newline="") as stream:
        for r in csv.DictReader(stream):
            key = r["event"], r["asset"], r["window"], r["regime"]
            require(key not in by_key, "Duplicated reaction key")
            if r["window"] in ("D0","DRIFT_1_5") or (r["scope"]=="local" and r["regime"]=="all"):
                by_key[key] = r
    require(sum(k[2]=="DRIFT_1_5" for k in by_key)==spec["drift_family"], "Missing drift rows")
    return by_key, forward, clock


def build(calendar):
    rows, forward, receipt = data(calendar)
    coverage = {r["event"]:r for r in read(ROOT/"coverage.csv")}
    metadata = {r["asset"]:r for r in read(ROOT/"series.csv")}
    due = {r["event"]:r for r in forward["events"]}
    drift = [v for k,v in rows.items() if k[2]=="DRIFT_1_5"]
    watch = [r for r in drift if r["label"]=="WATCH"]
    tradable = [r for r in drift if r["label"]=="TRADABLE DRIFT"]
    require(not tradable and len(watch)==25, "Study mismatch")
    count = Counter(r["label"] for r in drift)
    context = read(ROOT/"positioning.csv")
    pos = {(r["market"],r["group"]):int(r["net_contracts"]) for r in context}
    assert (pos["GBP","lev"],pos["JPY","lev"],pos["EUR","lev"]) == (7144,-644,-81580)
    def local(e, kind):
        if kind in WORLD or "_" in kind:
            return kind
        return "DXY" if e[:2]=="US" and kind=="FX" else e[:2]+"_"+kind
    def row(e, kind="2Y", g="all", h="D0"):
        return rows[e,local(e,kind),h,g]
    def f(e, g="all", kind="2Y", field="slope_1sd", decimals=2):
        return num(row(e,kind,g)[field],decimals)
    def exact(e):
        return due[e]["current_regime"]["joint"]
    def asset(e, kind):
        return due[e]["assets"][local(e,kind)]
    def event_id(e):
        return f"`{e}`"
    def section(title):
        lines.extend(["","## "+title,""])
    def table(cols, values, left=1):
        def line(items):
            require(len(items)==len(cols), "Unexpected number of columns")
            return "| "+" | ".join(map(str,items))+" |"
        lines.extend([line(cols),line(["---" if i<left else "---:" for i in range(len(cols))])])
        lines.extend(line(r) for r in values)
    lines=[]
    emit = lines.append

    # The five lead lines are calibrated against D0 only. The drift decision is taken from the sealed labels.
    emit(f"1. **UK inflation matters more than pay for gilt risk.** The two-year gilt response per 0.1pp of headline CPI surprise rose from {f('GB_CPI','prior_3y',field='slope_step')}bp to {f('GB_CPI','last_3y',field='slope_step')}bp across the last two three-year blocks. Both fits use upside and downside misses. Strict pre-release quotes give {f('GB_CPI','pre_only/all',field='slope_step')}bp. Recent regular pay gives {f('GB_PAY','last_3y',field='slope_step')}bp.")
    emit(f"2. **The surprise risk is a BoE hold.** [Reuters on 14 December](code/pricing_evidence.csv) put market pricing for a hike near 81%. Only 34 of 60 economists called one. On {row('GB_BOE')['n_at_consensus']} decisions that matched consensus, two-year gilts still moved {num(row('GB_BOE')['mean_abs_at_consensus'],signed=False)}bp on average in absolute terms.")
    emit(f"3. **Australian unemployment is the cleaner AUD read.** The slope per 0.1pp unemployment overshoot was {f('AU_UNEMP','pre_only/all','FX','slope_step')}% AUD on strict quotes, with 14 of 16 nonzero surprises moving AUD in the fitted direction. The {f('AU_EMP',exact('AU_EMP'))}bp jobs slope per SD masks a {f('AU_EMP',exact('AU_EMP'),field='mean_pos')}bp average two-year move on five jobs beats in the current regime.")
    emit(f"4. **US retail and core PCE carry different front-end risk.** Two-year responses in the current regime per +1 SD are {f('US_RETAIL',exact('US_RETAIL'))}bp and {f('US_CORE_PCE',exact('US_CORE_PCE'))}bp respectively. Only eight PCE misses support the latter. The strict panel cannot identify this state. Its pooled estimate is {f('US_CORE_PCE','pre_only/all')}bp (t = −0.34).")
    emit(f"5. **No five-session drift qualifies** after correcting for all {len(drift):,} hypotheses. The {len(watch)} WATCH rows include just one release due this fortnight, US retail sales against the two-year Treasury during hiking cycles. Its holdout q is 1.00.")
    section("The next 14 days")
    risk = next(iter(due.values()))["current_regime"]
    emit(f"**As of 15 December 2026 at 01:36:55 UTC**, ending just before 29 December at the same time. Historical cutoff 14 December at 23:51:24 UTC. The [VIX close](regime_snapshot.json) at 21:15 UTC on 14 December was {risk['vix']:.2f} against a 252-close median of {risk['vix_median_252']:.2f}. All scheduled countries except Thailand are in the registered hiking state. Thailand is on hold. These are trailing 183-day net moves, so a meeting can be priced for no change during a hiking cycle.")
    emit("")
    emit("**D0 sensitivities are DESCRIPTIVE.** The source class refers to the upcoming forecast alone. All displayed working slopes use primary history, including retrospective surveys. Each move is the fitted difference between a positive shock of the stated size and zero surprise. The intercept cancels. Front yields are in bp. FX and equities are log percent, with positive FX denoting a stronger local currency, or stronger DXY for US releases. A higher unemployment rate is a positive survey error. The **V** suffix uses high VIX alone and **A** uses all periods. Unmarked estimates clear the support screen in the joint state. A dash means the working estimate fails its scale or support rule. The exact joint coefficient and each alternative are separate in [upcoming.json](upcoming.json).")
    emit("")
    timing = {"pre_release":"Strict","date_only":"Date only","reported_poll":"Poll",
              "long_lead":"Early","long_lead_calendar":"Calendar","secondary_majority":"Secondary"}
    items = []
    for e,r in due.items():
        a = asset(e,"2Y")
        at = (r["release_utc"][11:16] if r["release_utc"] else "TBC")
        moment = r["release_date"][-2:]+" "+at
        sz = num(r["surprise_1sd"], 1 if e in BANKS or e=="AU_EMP" else 3,False)
        support = NULL if not a["working_n"] else f"{a['working_n']} / {a['working_nonzero']}"
        items.append([moment,event_id(e),quote(r),timing[r["consensus_timing"]],sz+standard_unit(e),
                      move(a),support,move(asset(e,"10Y")),move(asset(e,"FX")),move(asset(e,"EQ"))])
    table(["Dec UTC","Event","Survey","Source class","1 SD","Front","n / ≠0","10y","FX","Equity"],items,2)
    emit("")
    all_assets = [a for r in due.values() for a in r["assets"].values()]
    work = Counter(a["working_regime"] for a in all_assets)
    strict = sum(r["consensus_timing"]=="pre_release" for r in due.values())
    emit(f"- {strict} of {len(due)} forecasts meet the seven-day timestamp rule. Of {len(all_assets)} event–asset lookups, {sum(a['expected_move_1sd'] is not None for a in all_assets)} have an estimable exact joint response and a usable current scale. The working screen keeps {work['hiking_vix_high']+work['hold_vix_high']} joint, {work['vix_high']} VIX-only and {work['all']} pooled estimates. It leaves {work[None]} blank. Counts in the table are standardized front observations and nonzero shocks in the working bucket.")
    emit("- [Survey sources](code/calendar_sources.md) retain the competing numbers. The 16 December BI time is uncertain. Calendar indications include 07:30 and 08:00 UTC. The [BoJ](https://www.boj.or.jp/en/about/calendar/) explicitly left the announcement time open, with estimates around 03:00–03:30 UTC. Its 06:30 UTC press conference is a separate clock within the same event. BSP uses the new 06:30 UTC announcement and 07:00 UTC briefing protocol.")
    emit("- The [Australian Bureau of Statistics](https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia) schedules November CPI for 6 January. [Korea](https://www.mods.go.kr/schdl.es?mid=a20301000000) schedules December CPI for 31 December local time. Partial-month export updates do not count as full-month releases.")
    emit("")
    emit("[Event risk](#where-the-risk-sits) · [Drift gates](#five-session-drift) · [Markets](#market-by-market) · [Regimes](#regime-changes) · [Spillovers](#us-spillovers) · [Limitations](#where-the-estimates-can-mislead) · [Sources wanted](#sources-wanted)")

    section("Where the risk sits")
    emit("<details>")
    emit("<summary>When a large slope has a poor hit rate · current front-end estimates</summary>")
    emit("")
    emit("For each working D0 front response, the signed means show what actually happened after positive and negative survey errors in the same standardized sample. A positive surprise can coincide with a negative average even when the fitted slope is positive. A slope is a marginal sensitivity with an intercept. Hit uses nonzero surprises. Weight is the largest observation's share of centered shock variation. Residual is the standard deviation around the fitted line in bp. These measures describe historical fit only.")
    emit("")
    def stress(e):
        a = asset(e,"2Y")
        if a["working_regime"] is None:
            return None
        r = row(e,g=a["working_regime"])
        def side(key):
            return f"{num(r['mean_'+key])} ({r['n_'+key]})" if int(r["n_"+key]) else NULL
        g = r["regime"].replace("hiking_vix_high","Hiking, high VIX").replace("vix_high","High VIX")
        return [event_id(e),g,slope(r),num(r["t_hac"]),percent(r["r2"]),side("pos"),side("neg"),
                percent(r["hit_rate"]),percent(r["max_x_weight"]),num(r["residual_sd"],signed=False)]
    table(["Event","Working state","bp / SD","t","R²","Mean if + (n)","Mean if − (n)","Hit","Weight","Residual"],
          (v for e in due if (v:=stress(e)) is not None),2)
    emit("")
    emit("</details>")
    emit("")

    emit("### Britain and the euro area · 15–17 December")
    emit("")
    emit("- **Watch for a hold if both releases soften.** The [wire panel](code/calendar_polls.csv) went from 30 of 56 expecting a hold on 10 December to 34 of 60 expecting 4.25% a day later. Changing samples preclude a vote-by-vote comparison. [Reuters](https://www.globalbankingandfinance.com/sterling-dips-bank-england-comes-focus/) reported about 81% hike pricing at 12:19 UTC on 14 December. [MUFG](https://www.mufgresearch.com/macro/european-macro-14-december-2026-boe/) put its own probability at 60% that day. Forecaster shares, risk-neutral pricing and subjective probabilities answer different questions.")
    emit("- **Use inflation to confirm the labour signal.** The 15 December hurdle is 3.4% regular pay and 4.6% joblessness. The current two-year pay coefficient is −0.39bp per SD with t = −0.19. On 16 December watch for headline below 3.7% **and** services below 3.8%. In the recent headline sample, 13 downside surprises averaged −6.66bp, while 12 upside surprises averaged +3.54bp. Those are conditional means with different shock sizes. The exact hiking and high-VIX headline slope is only +0.84bp per SD against +7.08bp in the last three years. The two screens overlap and give very different magnitudes. Survey provenance changes too. Strict quotes supply 2 of 36 earlier headline prints, 27 of 36 recent prints and only 1 of 20 in the exact current state. That makes a pure regime interpretation unsafe.")
    emit("- **Services is a thin fallback.** A +0.218pp surprise maps to +4.88bp at the high-VIX slope, n = 20, 18 nonzero, HAC t = 3.96. One date contributes 42% of centered shock variation. Only one standardized observation falls in the exact state and only one survey passes the strict timestamp test across all states. Headline and services share a timestamp. Adding their slopes double-counts the news.")
    emit("- **Scenario arithmetic.** If 81% of a 25bp step is still priced after soft data, a receiver in the MPC-dated SONIA interval has about 20.25bp of favorable repricing on a hold versus 4.75bp adverse on a hike, roughly 4.3 to 1 before costs and basis. The calculation measures the policy step and excludes any move along the gilt curve. At 75% the ratio falls to 3 to 1. Pass below that pricing threshold, on a services beat or if regular pay exceeds consensus. A hawkish hold, a nonbinary outcome or a shift in the SONIA–Bank Rate spread changes this estimate. This judgment is separate from the five-session test.")
    emit("- **Separate the two meetings.** The BoE precedes the ECB decision by 75 minutes. The ECB refi consensus is 2.90%, while the deposit poll is 73 of 73 for 2.75%. The [14 December 08:16 UTC report](code/pricing_evidence.csv) put about 96% on a deposit hike. Guidance can dominate both closes. The ECB AAA curve is fixed at noon Frankfurt, before the decision, so its D0 mark is normally the following session.")
    emit("")
    emit("### Australia, Asia and the Nordics · 16–24 December")
    emit("")
    emit("- **Australian labour.** The [latest eligible forecast](code/calendar_quotes.csv) is +20.5k versus +25k in the earlier Myfxbook capture. A +39.3k surprise puts employment near +60k. In the exact state, the largest of 14 observations accounts for 47% of centered shock variation. The two-year slope has t = 2.15, but the fitted direction was right just 6 times. The AUD slope is only +0.06% per SD with t = 0.24. Use the jobs slope only to stress the rate exposure. Strict raw slopes are +1.13bp per 10k jobs and −0.226% AUD per 0.1pp higher unemployment, with HAC t of 3.88 and −4.18. Both have 29 observations. [Eligible sources](coverage.csv) disagree on 22 of 29 jobs forecasts but only 1 of 29 unemployment forecasts. The chosen forecast differs from the retrospective archive on 18 and 1 respectively. At 5.0% unemployment against 4.9% expected, the downside AUD case strengthens if hiring also misses. A participation-led rise with firm hiring would weaken that reading. Daily AUD includes subsequent US news.")
    emit("- **BI versus BSP.** [Reuters](code/forward_polls.csv) had 19 of 31 for a BI hold at 6%, with a separate Bloomberg panel split 20 of 37 for a hold by residual count. The two-year high-VIX response is +1.17bp per 10bp surprise, with only six nonzero standardized surprises. A 25bp upside miss would scale to about +2.93bp at the raw slope. Jakarta timing is uncertain. For BSP, 19 of 22 in BusinessWorld expected 5.75%. The Philippine front sample has only four nonzero standardized shocks in all regimes and no working estimate.")
    emit("- **Nordic holds are consensus.** Infront panels each had 10 of 10 for unchanged rates. For Norges a pooled +10bp miss was associated with +2.37bp in the three-year yield and +0.47% NOK. The yield history ends in June 2026. For Sweden, a single observation supplies 92% of the high-VIX front-end shock variation. Avoid using the smaller Swedish slope to rank like-for-like meeting risk.")
    emit("- **Japan has two very different CPI windows.** National core at 2.6% comes just before the BoJ decision in the same Tokyo session. All 70 economists in the [wire poll](code/calendar_polls.csv) saw 1.50%. [Deutsche Bank](code/pricing_evidence.csv) reported 97% futures pricing at 12:28 UTC on 14 December. With no nonzero *standardized* BoJ rate shocks, even a large native t is fragile. Matching the forecast still coincided with a 0.66% average absolute JPY move across 98 meetings.")
    emit("- **Tokyo CPI comes at [08:30 local on Christmas Day](https://www.e-stat.go.jp/release-calendar/detail/00200573/202612250830).** The JPY coefficient in the joint sample is +0.19% per SD, but one shock supplies 73% of variation. The [US holiday](https://www.stlouisfed.org/about-us/resources/legal-holiday-schedule) pushes the H.10 observation beyond the local equity and rates session. The BoJ policy state may also have changed by then. The 23 December BoT number is a long-lead calendar estimate with no named panel. Its policy history is 11 days behind the previous day at publication.")
    emit("")
    emit("### US releases and positioning")
    emit("")
    emit("- The 16 December retail hurdle is flat. The full-sample two-year raw response is +0.02bp per 0.1pp, rising to +0.66bp in the last three years. The strict estimate is +0.46bp, t = 1.49. Revisions and the control group can dominate the headline. For 23 December core PCE, 0.2% is an early forecast. The current regime gives +3.03bp per 0.1pp with t = 2.10. The strict pooled raw estimate is +2.69bp (32 prints), even though its SD slope is slightly negative (24 prints). Only seven nonzero standardized surprises survive. The smaller sample and different weighting matter. [Third-estimate GDP and profits](https://www.bea.gov/node/43027) are due at the same time as [personal income and outlays](https://www.bea.gov/node/43028).")
    emit("- [CFTC futures-only TFF](positioning.csv), positions on 8 December released 11 December at 20:30 UTC. Leveraged funds were short 81,580 EUR contracts, the lowest net in 156 weeks, while asset managers were long 241,488. GBP leveraged longs fell 13,549 to 7,144, near the sixth percentile of net positions. The relative pain is EUR short-covering if sterling loses rate support. It is hard to argue that leveraged funds are heavily long GBP. JPY was near flat at −644 and AUD was +8,728. These are lagged USD legs, with no direct observation of cross positions, swaps, option books or dealer gamma.")
    emit("- Leveraged funds were short 1,123,673 two-year Treasury futures, yet that was their **smallest net short** in 156 weeks. Three-month SOFR net was −2,360,060, at the 15.5th percentile. Basis activity and different contract durations make a single directional crowding inference unsafe. No instrument-specific positioning was verified for the Asian policy meetings.")

    emit("")
    emit("### When a central bank delivers consensus")
    emit("")
    emit("The BoE and the ECB each matched consensus on all 23 surveyed decisions in the last three years. A zero three-year survey-error SD leaves their standardized working moves blank. Yet the typical absolute move on a meeting day is material. Across the entire sample, in-line ECB decisions coincided with an average absolute 1.02% move in EURO STOXX 50 and in-line BoE decisions with 0.58% in GBP. The table captures the statement, any conference before the mark, simultaneous news and background volatility together. It cannot value an event straddle or isolate guidance.")
    emit("")
    def at_consensus(e, kind):
        r = row(e, kind)
        if not r["mean_abs_at_consensus"]:
            return NULL
        return num(r["mean_abs_at_consensus"],signed=False)+f" ({r['n_at_consensus']})"
    def meeting(e):
        c = coverage[e]
        raw = f"{c['nonzero']} / {c['paired']}"
        r = row(e)
        z = f"{r['n_nonzero']} / {r['n']}" if int(r["n"]) else NULL
        return [event_id(e),raw,z,*[at_consensus(e,k) for k in ("2Y","10Y","FX","EQ")]]
    table(["Decision","Surprises / polls","Front ≠0 / scaled","Front bp (n)","10y bp (n)","FX % (n)","Equity % (n)"],
          (meeting(e) for e in BANKS))
    emit("")
    emit("The first count covers all surveyed releases since 2012. The second is conditional on an observed front yield and valid rolling scale. The four return columns are mean absolute D0 changes on **zero raw surprises only**, each with its own count. US FX is DXY. The [reaction table](reaction_table.csv) also carries the mean and median magnitude across all available meetings, including those without a poll.")

    section("Five-session drift")
    emit(f"**{len(tradable)} TRADABLE DRIFT · {len(watch)} WATCH · {count['NONE']:,} NONE.** A nonzero surprise and a nonzero D0 move are required. Positive signed follow-through means extension. Negative means reversal. Each change uses the return unit of its own asset. No return accounts for costs. Only the five-session leg is tested.")
    emit("")
    def funnel(panel):
        group = [r for r in drift if r["panel"]==panel]
        both = sum(bool(r["is_p"] and r["oos_p"]) for r in group)
        return [panel, f"{len(group):,}", f"{sum(bool(r['is_p']) for r in group):,}",
                f"{sum(bool(r['oos_p']) for r in group):,}", f"{both:,}",
                f"{sum(int(r['holdout_same_sign']) for r in group):,}",
                sum(float(r["oos_p"] or 1) < .10 for r in group),
                sum(float(r["oos_q"] or 1) < .10 for r in group),
                sum(r["label"]=="WATCH" for r in group)]
    table(["Panel","Registered","Dev tests","OOS tests","Both valid","Same sign","OOS p < .10","OOS q < .10","WATCH"],
          [funnel(p) for p in ("primary","pre_only")])
    emit("")
    emit("- The [registration](definitions.md) fixes 2012–21 for development and 2022 through the cutoff for holdout. A development leg cannot end in 2022. The test uses calendar-time HAC with a 63-day Bartlett kernel and a minimum of eight observations per split. Each split has one Benjamini–Hochberg family of 16,448. Missing tests count as p = 1. The raw-p and q columns above refer to all defined holdout tests irrespective of development.")
    emit("- Random dates preserve the mark year, weekday, announcement-to-mark lag, prior policy and VIX states. Each placebo uses its own D0 sign. There are 1,999 draws, with ≥8 matches and ≥80% coverage required. The development mean fixes the direction. TRADABLE DRIFT requires matching nonzero signs in both valid tests, holdout q < 0.10 and a matched holdout mean in that direction with placebo p < 0.05. Among the remaining cells, matching nonzero signs and both raw p < 0.10 earn WATCH. Of 2,985 cells with both tests, 1,487 repeat the sign and 224 also beat the matched control. None clears q < 0.10. The 25 WATCH cells represent 18 distinct event–asset pairs. Twenty beat the control.")
    emit("- **The lowest q still fails.** For US core CPI and DXY in high VIX, the strict sample has q = 0.156 on 11 holdout shocks, with no development observations. The primary sample has q = 0.476 on 22 holdout shocks. Its raw p of 0.000084 is a useful warning against a single-cell reading. Both labels are NONE.")
    emit("- **This fortnight's sole WATCH.** In US hiking cycles, retail surprises had mean signed two-year follow-through of +2.32bp in development and +4.23bp in the holdout, with 59% extension in the latter. Holdout p = 0.097, q = 1.00 and placebo p = 0.056. No five-day exposure follows from that result.")
    emit("")
    emit("<details>")
    emit("<summary>All 25 WATCH cells · gross signed moves and holdout tests</summary>")
    emit("")
    emit("Positive means continuation. The test fixes direction in development. The initial price move sets the sign, independent of the sign of the surprise. A cell and its parent can contain many of the same releases. The NO_2Y key represents the Norwegian three-year benchmark.")
    emit("")
    shown=[]
    for r in watch:
        unit=dict(bp="bp",log_pct="%",vol_pt="pt")[r["move_unit"]]
        shown.append([event_id(r["event"]),event_id(r["asset"]),r["regime"].replace("_"," "),
                      r["direction"],unit,trio([r["is_n"],num(r["is_aligned_mean"]),prob(r["is_p"])]),
                      trio([r["oos_n"],num(r["oos_aligned_mean"]),prob(r["oos_p"])]),
                      percent(r["oos_extend_share"]),prob(r["oos_q"]),percent(r["oos_matched_share"]),
                      prob(r["oos_placebo_p"])])
    table(["Release","Asset","State","Dev sign","Unit","IS n / mean / p","OOS n / mean / p","Extend","q","Matched","Control p"],shown,4)
    emit("")
    emit("</details>")

    section("Market by market")
    emit("**Pooled primary panel, DESCRIPTIVE.** D0 moves per +1 trailing SD. Front column shows the actual tenor. Yields are in bp, FX, equity, DXY and Brent in log percent and VIX in points. A dash denotes a missing or unidentified response. The support counts apply to the front slope. The raw response is a separate regression per stated step, with its own sample. A large t with only one or two nonzero shocks is especially misleading. [All cells](reaction_table.csv) retain the raw and scaled sample sizes, HAC statistics, R², hit rates, both sides of the distribution and all windows.")
    emit("")
    notes = {
        "US":"DXY represents the dollar. One payroll observation supplies 79% of full-sample standardized regressor variation. Only two surveyed Fed decisions differed from consensus, +25bp on 15 June 2022 and −25bp on 18 September 2024. Only the latter can be scaled. A sign on that coefficient has little economic meaning.",
        "EA":"The AAA spot curve uses a noon Frankfurt mark. HICP is the flash estimate. ECB shocks refer to MRO, while deposit rates define the policy cycle. The press conference is included when it precedes the first eligible price.",
        "GB":"The regular-pay and jobless surprises share one clock, as do headline and services CPI. Most early services prints have no numerical public consensus. The seven-day subset has one unscaled services surprise.",
        "JP":"Both inflation series exclude fresh food. Policy regimes are missing when there was no numeric BIS target. Three policy decisions surprised in raw units. No nonzero shock survived standardization.",
        "AU":"Quarterly q/q and monthly y/y inflation measure different releases. The monthly indicator starts in October 2022 and includes the subsequent change to comprehensive monthly CPI. An employment beat and an unemployment miss can coexist.",
        "NZ":"Inflation and unemployment are quarterly. Missing two-year sessions depress the front sample. The FX response to a positive unemployment surprise has the opposite sign to an inflation beat.",
        "CA":"Use headline CPI m/m. Employment and US payrolls often print simultaneously. Only five nonzero standardized BoC decisions support the front slope.",
        "KR":"Use the full-month preliminary exports estimate, including weekend announcements. The continuous front instrument is the three-year KTB. The two-year series starts in 2021.",
        "CN":"Trade is the USD balance, including combined January–February releases. The spot series is onshore CNY. PPI and CPI share a window, and the first post-release local mark can differ from the New York FX observation.",
        "IN":"The rate panel ends in 2026 before the study cutoff. The first 16 CPI announcements have reported outcomes without qualifying polls. No national headline is used for April or May 2020.",
        "ID":"Fitted two-year records begin on 23 October 2023. The front sample is much shorter than FX. A BI poll must reference the target in force at the announcement.",
        "PH":"The two-year BVAL panel begins on 15 August 2022 and misses July 2025. The ECB reference cross is the peso mark. Off-cycle meetings with no poll enter absolute-move statistics only.",
        "TH":"There is no continuous short sovereign series in the approved sources. All Thai front reactions remain blank for domestic and US releases. The ten-year series starts in 2016 and has large gaps in 2022–23.",
        "TW":"The release is exports, excluding orders. The fitted government curve starts in November 2021. Trade announcements at 16:00 Taipei are after the regular local equity close.",
        "CH":"Swiss target conventions change over time. Comparable observations use a like-for-like rate. The 2019 target transition has no comparable poll. Four standardized nonzero decisions support the front slope.",
        "NO":"The front slot uses the three-year sovereign. The linked benchmark history ends on 9 June 2026. June 2021 overlap offsets remove the artificial jump at the curve change.",
        "SE":"The benchmark is a two-year government yield. One observation supplies 82% of the standardized shock variation in the pooled sample. Compare the raw fit before using the SD measure."
    }
    emit(" · ".join(f"[{cc}](#{cc.lower()}-{name.lower().replace(' ','-')})" for cc,name in COUNTRY.items()))
    for cc,name in COUNTRY.items():
        emit("")
        emit(f"### {cc} {name}")
        emit("")
        emit(notes[cc])
        emit("")
        members = [e for e in EVENTS if e[:2]==cc]
        front = metadata[cc+"_2Y"]["tenor"] or "Front"
        fields = ["Release","Pairs / strict","n / ≠0",f"{front} bp","t","Step","bp / step","10y","FX","Index","DXY","VIX","Brent"]
        if cc=="US":
            fields.remove("FX")
        panel=[]
        for e in members:
            r = row(e)
            cov = coverage[e]
            columns = [EVENTS[e],f"{cov['paired']} / {cov['strict']}",f"{r['n']} / {r['n_nonzero']}",
                       slope(r),num(r["t_hac"]),raw_step(e),num(r['slope_step']),f(e,kind="10Y")]
            if cc!="US":
                columns.append(f(e,kind="FX"))
            panel.append(columns+[f(e,kind="EQ")]+[f(e,kind=k) for k in WORLD])
        table(fields,panel)

    section("Regime changes")
    emit("**The UK and US examples show why the units matter.** A larger SD slope can reflect a different shock distribution. For UK headline CPI, the two-year sensitivity rose in both units. For payrolls the two-year response fell from +16.38bp to +5.13bp per trailing SD while the response per 100k rose from +1.24bp to +7.37bp. The earlier block contains a period when the rolling denominator still included pandemic volatility. Treat a change in point estimates as descriptive.")
    emit("")
    emit("The first block spans 15 December 2020 to 14 December 2023. The latest starts 15 December 2023. Deltas equal latest minus earlier. Each SD coefficient shows its own n. FX is local appreciation or DXY. Strict uses its own pre-release history across all years and mostly represents recent data. Fewer than five observations or no x variation yields a dash.")
    emit("")
    table(["Event","Front earlier","Front latest","Δ bp","Δ bp / step","Strict front","FX earlier","FX latest","Δ %","Strict FX"],
          ([event_id(e),beta_n(row(e,g="prior_3y")),beta_n(row(e,g="last_3y")),num(row(e)["delta_3y_slope_1sd"]),
            num(row(e)["delta_3y_slope_step"]),beta_n(row(e,g="pre_only/all")),
            beta_n(row(e,"FX","prior_3y")),beta_n(row(e,"FX","last_3y")),num(row(e,"FX")["delta_3y_slope_1sd"]),
            beta_n(row(e,"FX","pre_only/all"))] for e in EVENTS))
    emit("")
    emit("<details>")
    emit("<summary>All 47 front-end slopes by policy cycle, VIX and era · bp per SD (n)</summary>")
    emit("")
    emit("The event country's effective rate path determines policy state. High VIX means the last close exceeded its trailing 252-close median. These are marginal splits. Unknown prior states need not enter any column of the corresponding split.")
    emit("")
    table(["Event","Hiking","Hold","Cutting","High VIX","Low VIX","2012–19","2020–26"],
          ([event_id(e)]+[beta_n(row(e,g=g)) for g in ("hiking","hold","cutting","vix_high","vix_low","2012_2019","2020_2026")] for e in EVENTS))
    emit("")
    emit("</details>")
    emit("")
    emit("<details>")
    emit("<summary>Horizon and sign diagnostics · all 47 domestic front-end series</summary>")
    emit("")
    emit("All pooled primary D0, D1, D5 and D20 coefficients measure a +1 SD surprise from the same pre-event observation. Positive and negative columns are separate D0 slopes with their own intercepts. Hit is the fraction of nonzero shocks whose fitted response sign matched the realized move. It is in-sample. The last three columns give eligible count, average signed D0-to-D5 change in bp, and extension share. Those use nonzero raw surprises with nonflat D0. See the label before interpreting them.")
    emit("")
    def paths(e):
        r = row(e)
        q = row(e,h="DRIFT_1_5")
        return [event_id(e), *[slope(row(e,h=h)) for h in ("D0","D1","D5","D20")],
                num(r["slope_pos_1sd"]),num(r["slope_neg_1sd"]),percent(r["r2"]),percent(r["hit_rate"]),
                q["drift_n"],num(q["aligned_mean"]),percent(q["extend_share"]),q["label"]]
    table(["Event","D0","D1","D5","D20","Positive","Negative","R²","Hit","Drift n","Mean","Extend","Label"],
          (paths(e) for e in EVENTS))
    emit("")
    emit("</details>")

    section("US spillovers")
    emit("**Watch the currency leg first.** Over the last three years a +1 SD US core CPI surprise coincided with −0.29% EUR (t = −3.24) and −0.18% JPY (t = −1.83). A +1 SD payroll surprise coincided with −0.31% EUR and −0.30% JPY. Australian two-year and Korean three-year payroll sensitivities over the same period had absolute t below 0.25. Local closes, weekend carry and the next session's data can obscure the immediate move.")
    emit("")
    emit("Each entry is **front bp / local FX % / equity %**. D0 uses the destination market clock. Rates for Norway and Korea are three-year. Joint splits elsewhere in the CSV use US policy for US news. CPI components coincide and must not be added. The full-sample payroll coefficient is dominated by a single shock. One nonzero scaled Fed observation at most supports each destination. Even when reported, those Fed coefficients cannot reliably separate a decision from guidance.")
    emit("")
    def cross_table(g):
        entries = []
        for market in COUNTRY:
            if market == "US":
                continue
            entries.append([COUNTRY[market]]+[trio(slope(row(e,market+"_"+k,g)) for k in ("2Y","FX","EQ")) for e in SPILL])
        table(["Destination","Headline CPI","Core CPI","Payrolls","Fed upper bound"],entries)
    emit("**Last three years**")
    emit("")
    cross_table("last_3y")
    emit("")
    emit("<details>")
    emit("<summary>Full-sample D0 spillover slopes · 2012 through the cutoff</summary>")
    emit("")
    cross_table("all")
    emit("")
    emit("</details>")

    section("Where the estimates can mislead")
    emit("### What was observed")
    emit("")
    release_count = sum(int(v["releases"]) for v in coverage.values())
    paired = sum(int(v["paired"]) for v in coverage.values())
    pres = sum(int(v["strict"]) for v in coverage.values())
    estimable = sum(r["window"]=="D0" and r["regime"]=="all" and bool(r["slope_1sd"]) for r in rows.values())
    emit(f"- [Coverage](coverage.csv) spans {release_count:,} timed targets, including simultaneous components separately, plus 1,008 warm-up records. {paired:,} have usable forecasts ({paired/release_count:.1%}), of which {pres:,} pass the strict test ({pres/paired:.1%}). The other {paired-pres:,} are retrospective. Of 514 pooled primary D0 cells, {estimable} have a one-SD slope. Missing cells remain in the file. [Seven untimed releases](excluded_events.csv) are all in 2011.")
    emit("- [C02](https://github.com/mayank201181/Claudemacrotrades/tree/bf10242f71adf091f915c10e1e787cf5e51f063e/research/c02/consensus) supplied 250 verified archive pins. We reproduced 228 overlapping UK pre-release records before applying C03's final clock and target filters. There are 850 [calendar files](code/pre_sources.md) plus four sidecars, 3,993 qualifying snapshot candidates and 1,177 distinct calendar clocks before matching. Only one strict quote falls in development. Git timestamps establish file revisions. They do not establish the field's first availability or a survey submission deadline.")
    emit("- Competing eligible values differ on 200 of 830 strict releases. The chosen quote and the retrospective archive disagree on 134 of 829 overlaps. The latest eligible observation wins. Replacing an archive quote can change both today's surprise and subsequent SDs. The strict subset and primary panel overlap, so agreement is a robustness check with a different time mix.")
    emit("- [The dated article review](code/supplements.md) adds 242 survey records and 22 outcomes without point surveys. Of the 7,074 timed targets, 4,379 carry the `calendar_first_proxy` tag. Other dated evidence ranges from official vintages to later snapshots. Historical revision risk remains material for the earnings and unemployment series. Closing-time estimates also matter, particularly for Indonesia.")
    emit("")
    emit("### Vintages, clocks and co-releases")
    emit("")
    emit("- [US vintage checks](us_first_prints.csv) cover 1,057 observations including warm-up. On 8 May 2020 the published CES change was −20,537k and differencing the archived employment levels implied −20,500k. The direct first-release change wins. [Canada](code/g10_sources.md) on 8 August 2014 uses the first +0.2k jobs figure ahead of the corrected +41.7k. The [September 2019 HICP flash](code/flash_sources.md) was 0.9%, later 0.8%. [India](code/asia_sources.md) withheld two pandemic headlines. A March revision never becomes April news.")
    emit("- [A15](../../astra_tasks/A15_event_reaction_database.md) applies separately to every mark. Use the last strictly earlier and first strictly later observed price. Skip ties and reject gaps over seven days. [Timing checks](timing_audit.csv) cover 56 exact ties in the full audit, with selected cases in the file. D0, D1, D5 and D20 have 75,935, 75,824, 75,543 and 74,651 usable event–asset windows across all timed primary releases before the survey requirement.")
    emit("- [Daily closes and fixings](code/markets_sources.md) are not executable release prices. H.10 is New York noon. IDR and PHP use the ECB reference cross. For US afternoon decisions, these normally react in the following day's fixing. The [yield clocks](code/rates_sources.md) include local proxies. DXY and physical Brent use 21:00 UTC because only dates are available. The Brent assessment can in practice precede a US afternoon decision. VIX uses the regular or shortened Cboe close.")
    emit("- The policy surprise is decision less same-instrument survey. The statement and conference belong to the same event. A mark may fall before the conference. No separate communication shock was estimated. Measured absolute moves at consensus include other news, revisions and positioning. A scheduled decision that matches economists can still surprise a probabilistically priced market.")
    emit("- Each regression uses one survey error and an intercept. Correlated releases, revisions, concurrent foreign decisions and the longer windows defeat clean causal attribution. Daily data cannot establish the first intraday reaction, a barrier touch or the realized price obtainable after entry. Conditional t-statistics and slope changes are descriptive and have no multiple-testing label.")

    section("Sources wanted")
    emit("1. **Thailand and the shorter Asian histories.** ThaiBMA, Bank of Thailand and AsianBondsOnline were outside the direct download allowlist. A public Git LFS short-curve source and an OECD financial-market request returned 403. There is no daily Thai front series. The Thai ten-year series is incomplete. Direct histories from RBNZ, BoC, SNB, Norges, Riksbank, BoK, ChinaBond, RBI or FBIL, PHEI, PDEx and TPEx would improve coverage and timing verification. The largest gaps are early Indonesia, Philippines and Taiwan, late Norway and India, and several New Zealand periods.")
    emit("2. **Original yields, prices and precise fixes.** BoE IADB, bulk gilt and MPC date pages returned 403. Direct FRED and ALFRED requests returned 503. A Cboe CSV redirected outside the allowed hosts. Stooq's index export returned 404 and an alternate ECB market-rate query gave no usable series. Yahoo initially rate-limited a request. Its SET and PSEi histories held only a snapshot. Public index archives supply both series. Exact DXY and Brent cutoffs, auction times, early closes and official intraday observations would improve identification.")
    emit("3. **Contemporaneous survey editions.** UK services CPI before late 2023, older payroll and Asia survey snapshots, time-stamped panel counts, contributors, quote validity and publication deadlines are the priorities. Direct Investing and Trading Economics history downloads were outside the allowlist. Commit search for Japanese releases encountered a secondary limit. Without the older vintages a strict-panel development test is infeasible.")
    emit("4. **Original release clocks.** Direct historical downloads from NBS and China Customs, Korean statistics and trade agencies, MoSPI, RBI, BPS, BI, PSA, BSP, TPSO, BoT and Taiwan MoF were outside the allowlist. Archived public issuer releases, indexed reports and exchange calendars supply partial evidence. Original wire times for exceptional meetings, a fixed BI or BoJ release time when announced, and reliable 2027 calendars remain useful. No blocked host was bypassed.")
    emit("")
    emit("### Audit trail")
    emit("")
    emit(f"- [Registration]({REPO}/commit/93ec0813c7034db5bcb2ba0fbe87edf130480a0b) at 00:01:53 UTC on 15 December. [Input and development seal]({REPO}/commit/{LOCK}) preceded the [single holdout pass](receipt.json) from 01:36:09 to 01:36:40 UTC. The separate [start witness](holdout.started.json) records the Git tree and seal hash. [Checks](checks.csv) verify all candidate keys, the two BH families, the label gates and all saved development rows.")
    emit(f"- Two independently downloaded caches matched across 17 normalized input and study files. The independent development calculation covered 90 event–asset–panel–window combinations. [Live refresh](refresh_receipt.json) took {receipt['live_seconds']:.2f}s including startup. All {receipt['live_event_count']} events matched the same-clock offline run excluding feed names. [Rebuild and reading guide](README.md) · [Data contract](upcoming.schema.json).")
    emit("- [Source register](event_sources.csv) · [G10](code/g10_sources.md) · [Asia](code/asia_sources.md) · [Flash HICP](code/flash_sources.md) · [Strict captures](code/pre_sources.md) · [Article register](code/supplements.md) · [Forward polls](code/forward_polls.csv) · [Market pricing](code/pricing_evidence.csv) · [Sovereigns](code/rates_sources.md) · [FX and indices](code/markets_sources.md). C01 evidence includes public meeting dates and additional rate cross-checks from [InterestRateDecision.com](https://interestratedecision.com/).")
    return "\n".join(lines).strip()+"\n"


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--calendar",type=Path,default=ROOT/"upcoming.json")
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    text = build(args.calendar)
    output = ROOT/"results.md"
    if args.check:
        require(output.read_text(encoding="utf-8") == text, "Report differs from the original figures")
        print("Verified historical report")
    else:
        output.write_text(text,encoding="utf-8")
        print("Wrote",output.name,len(text.splitlines()),"lines")
