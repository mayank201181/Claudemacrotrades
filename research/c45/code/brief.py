"""Publish the dated 14-row desk sheet and C20-shaped structured results."""
import json
import pandas as pd
from design import ROOT,T,I,LABEL,ASOF
from cascade import read
from run_lean import compute,iso
from scorecard import table,sign,model

CHANGES={
    "es":"Base points up below a 3.86 poll and down above 4.54. It failed. Pumps point down. Neither can set a call.",
    "kr":"Need a poll. Won Brent −4.09% sits inside −5.19% to +7.36%. Reference failed.",
    "cn":"At NBS 49.5, ≤49.1 or ≥49.6 activates the diagnostic on 31 Dec. Neither side qualifies.",
    "id":"Need a poll. Rupiah Brent −1.78% sits inside −3.22% to +5.73%. Reference failed.",
    "ph":"Need both a survey and a dated BSP band. Midpoint more than 0.058 pp above or below the poll sets that direction.",
    "th":"Baht Brent −2.34%. Below requires <−5.19%, above >+6.76%. Fixed window closed.",
    "ch":"Need a poll. EUR/CHF +0.82% clears +0.29%, but the rule failed. December has no January tariff reset.",
    "fr":"Spain ≤3.5 or ≥4.1 would trigger the Spain diagnostic against 3.7. It failed.",
    "de":"At the 2.9 poll the first three states need mean change <+0.186 or >+0.414 pp. Thin evidence only.",
    "au":"Need a poll. Prior-two mean 4.60% points up below 4.39 and down above 4.81. It failed.",
    "ea":"After Spain and France match, Germany ≤2.5 or ≥3.2. Below 52.6%, above 69.4%.",
    "ec":"After Spain and France match, Germany ≤2.4 or ≥3.3. Below 51.5%, above 52.9%.",
    "jp":"Need a poll. One extra workday passes the upside gate but the rule failed. November is outside rotation.",
    "ca":"Need a poll. December mean error +13.1k is inside ±19.8k. US payrolls are simultaneous."
}

INSIGHTS={
    "es":"Spanish pump prices fell 9.16% in the dated window. The annual roll points the other way and has more errors than hits.",
    "kr":"The retail fuel and food backfill looks much better than the real-time record can support. The won crude proxy does not improve MAE in either era.",
    "cn":"When the official PMI missed first, the private print beat 37 times and missed 36 times. Eight matched. New orders add too few verified calls.",
    "id":"The first and later December food baskets have opposite signs. The long crude proxy misses more often than it hits.",
    "ph":"BSP’s midpoint has information beyond the displayed survey in the recovered sample. The latest band belongs to November.",
    "th":"The crude signal is asymmetric. CPI missed on 42 of 49 downside calls. The 27 of 51 upside calls did not save absolute error.",
    "ch":"A weaker franc signals higher import costs, but the monthly surprise rule has more wrong signs than hits. The next annual tariff reset comes after December.",
    "fr":"Spain rarely leads a French annual survey with enough history. Regulated power produced only a handful of dated first calls.",
    "de":"The first state packet got 13 of 14 calls right with one exact print. All 43 paired third-state clocks were tied. Only six of the 14 survive every eligible tied set.",
    "au":"The previous two prints gave only 5 hits in 18 calls. The MI and NZ gauge gave 12 in 18, confined to one era.",
    "ea":"After Spain, France and Germany beat, euro headline beat 13 times and matched twice. Recent forecasts left less. On all 24 dates in 2025–26 with a later poll, the frozen headline adjustment slightly increased absolute error.",
    "ec":"Headline and core were both right on just 14 of 32 joint upside calls. Core gained only about 0.002 pp in mean absolute error.",
    "jp":"Scheduled pay is not an adequate substitute for a verified prior total-pay surprise. One extra working day did not make the calendar rule dependable.",
    "ca":"Eleven of 17 December payroll releases beat. The December rule cleared its own threshold only twice, one right and one wrong."
}

CAVEATS={
    "es":"The sole current national forecast comes from an inferred Myfxbook currency row. November’s final differs from its flash.",
    "kr":"The historical food and pump panel uses reconstructed observations. November’s first print predates a basket update.",
    "cn":"The discontinued flash preceded many old monthly releases. The current NBS survey also differs by provider.",
    "id":"The Jan 4 project date conflicts with a Jan 1 FXStreet listing. The local fuel programme does not cover every commercial fuel.",
    "ph":"Only one BSP archive commit also predates CPI. The others rely on dated reports. No matched PHP first-hour response.",
    "th":"Calendar conflict between Jan 5 and Jan 7. Most historical polls use one archive. The December diesel cut is separate from Brent.",
    "ch":"National electricity and a city tariff differ. The dated first rent series is short.",
    "fr":"The annual survey archive is discontinuous. Monthly proxies in the euro rules never replace the French target.",
    "de":"No pre-2019 state sample. Cash and futures coverage differ across regimes.",
    "au":"The monthly indicator and complete index differ. The support proxy tracks direction, not individual bills.",
    "ea":"Some country inputs are monthly. The annual-only result is 10 of 11. Only two upside calls appear in the last 24 observations.",
    "ec":"Core and headline share one market event. The annual-only unanimity sample is small.",
    "jp":"Settlement growth does not identify November payroll payments. The older scheduled-pay panel differs in scope.",
    "ca":"US payrolls at the same minute can cancel a Canadian move in USD/CAD. Use peers for attribution."
}


def pretty(v):
    if pd.isna(v):return "—"
    return f"{v:g}".replace("-","−")


def market(row):
    m=row["market"]
    def value(which):
        n=int(m[which+"_n"])
        return f"{sign(m[which+'_med'],1)} ({n})" if n else "— (0)"
    return f"{m['asset']} {m['horizon']}<br>{value('right')} / {value('wrong')}<br>usual {m['ordinary_abs']:.1f}"


def alignment(row):
    m=row["market"]
    if m["pre_n"]:
        return f"{m['pre_aligned']:.0%} of {m['pre_n']:.0f}"
    if m["prior_hour_aligned"] is not None:
        return f"—<br>hour {m['prior_hour_aligned']:.0%} of {m['hour_n']:.0f}"
    return "—"


def build():
    calls=compute(pd.read_csv(I/"update.csv"))
    cal=read("calendar").set_index("release")
    scores=read("scores").query("run=='all' and part=='full' and side=='both'").set_index(["release","model"])
    grades=read("grades").set_index(["release","model"])
    m=read("market_summary")
    articles=[]
    out=[]
    for d in calls:
        k=d["release"]
        name=d["name"]
        v=cal.loc[k]
        times=pd.Timestamp(d["time_sgt"])
        when=times.strftime("%d %b %H:%M")
        if k=="th":when+="*"
        if k=="id":when+="†"
        benchmark=d["consensus"]
        if benchmark is None:
            poll="— · checked "+pd.Timestamp(v.checked_through).strftime("%H:%M")
        else:
            poll=pretty(benchmark)+" · "+("MFB" if k=="es" else "TV")+" "+v.snapshot_utc.strftime("%H:%M")
        last=pretty(d["last_first"])
        if k=="es":last+=" flash, 4.0 final"
        if k=="jp":last+=" first, 3.5 later"
        if k=="kr":last+=" first, 2.8 rebased"
        p="—" if d["p"] is None else f"{d['p']:.1%}"
        out.append([when,name+(" · Nov" if k in ("jp","au") else ""),poll+"<br>last "+last,
                    "**"+d["lean"]+"** · "+p,d["grade"]+" · "+model(d["reference"])+
                    f"<br>{d['hits']}/{d['n']}",market(d),alignment(d),CHANGES[k]])
        j=(k,d["reference"])
        s=scores.loc[j]
        g=grades.loc[j]
        if d["grade"]=="A":
            basis=f"The reference passes both eras and the pooled test at q {g.q:.4f}."
        else:
            basis="Reference failed eligibility for a live call. "+str(g.why).capitalize()+"."
        reason={"below gate":"Current input is inside the gate.",
                "waiting for input or history":"Wait for all three national releases.",
                "no survey":"No current consensus.",
                "reference below A":"The signal is diagnostic only."}.get(d["reason"],"")
        assets=m.loc[m.release==k,"asset"].drop_duplicates().sort_values().tolist()
        articles.append(dict(topic=name+" · "+model(d["reference"]),headline=INSIGHTS[k],
                             n=int(d["n"]),base_rate=f"On the same {s.n} calls, {s.always_above} above, {s.always_below} below and {s.ties} exact.",
                             caveat=CAVEATS[k],assets=assets,as_of=iso(ASOF),grade=d["grade"],why_rejected=basis+" "+reason))
    def write_json(name,data):
        (ROOT/name).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    write_json("leans.json",calls)
    write_json("codex_research.json",articles)
    count=sum(v["lean"]=="none" for v in calls)
    empty=sum(v["lean"]=="not tested" for v in calls)
    assert count+empty==14
    parts=["# First-week surprise sheet · 27 December 2026",
           f"**No active direction at 08:17 Singapore.** {count} surveys, {count} abstentions. The other {empty} releases have no verified poll. The next inputs that can change that are the national CPI releases and the Philippine central bank’s range.",
           """- **The euro headline often surprised twice.** Spain, France and Germany all beat 15 times. Headline then beat 13 times and matched twice. Using only annual surveys, it beat 10 of 11 times. Yet EUR/USD fell in 12 of those 15 first hours and the median German two-year yield change was zero from noon to noon.
- **The German “first three” were never unique.** The third timestamp was tied on all 43 paired dates. The fixed selection got 13 of 14 calls right with one exact. Only six calls cleared the same threshold for every eligible triplet at that minute.
- **Thai downside carried the oil result.** CPI missed on 42 of 49 downside calls against a 63% unconditional miss rate. The rule won 27 of 51 upside calls but slightly increased absolute error on that side. The December oil observation is too small.""",
           "## Release order · Singapore",
           """December reference months except where marked. CPI and wages are y/y percentages except Swiss m/m. PMI is in points and jobs in thousands. Survey times below are **26 Dec UTC**. TV is the staged TradingView snapshot at 04:38:40, MFB the Myfxbook mirror at 02:01:26. A blank shows the latest check time, including calendar feeds without a poll. Last uses the prior first print. [Every source and timestamp](tables/calendar_checks.csv) · [Clock evidence](tables/schedule_audit.csv).""",
           table(["SGT","Number","Poll · source UTC / prior","Lean · p","Grade · right / n",
                  "FX bp right / wrong (n)","Pre-aligned","What changes it"],out),
           """**Reading the table.** Grades and right counts refer to the preselected mechanical rule, across both directions. An abstention has no directional probability. The Philippine conditional probabilities are 58.8% above and 61.1% below. A missing survey is **not tested**. Only an A reference outside its strict half-SD gate can move the survey. Non-A thresholds illustrate the rejected calculation. No further in-window release can promote it. Thresholds shown here are rounded. The [updater](code/run_lean.py) uses full precision.""",
           """FX medians are signed to the mechanical call. Positive means appreciation on an above call or depreciation on a below call. Usual is the median absolute move on all releases at the same horizon. Exact prints sit outside right and wrong. A dash with zero means no matched window. Pre-aligned is the share of observed moves from the last input to just before the release in the anticipated direction, within two sessions. “Hour” is a separate prior-hour check where that interval is missing. Neither proves positioning. PHP uses consecutive ECB fixes. [Right and wrong across FX and rates](pricing.md) · [Controls](markets.md) · [Full prior drift](tables/market_full_pre.csv).""",
           """\\* Thailand also appears on 7 Jan in the IMF member calendar and the project’s alternate field. The polled TV feed and FXStreet show 5 Jan. † Indonesia’s project day is 4 Jan. FXStreet lists the Jan 1 holiday. Indonesia and the Philippines use usual minutes on the project dates. Spain’s national MFB row is identified by the coincident release, label, adjacent HICP and prior. Korea’s later 2.8 is a reported rebase. The prior 2.7 is retained.""",
           "## What changes before Eurostat",
           """On 30 Dec, record the Spanish national error versus **its own** last poll. On 5 Jan at 15:45 SGT, add France. Both euro references still abstain. The German states at 17:00 inform the national diagnostic. Only the German national print at 21:00 completes the reference. At unchanged polls, these are the last German tenths that trigger downside and the first that trigger upside. Between the two, abstain.""",
           grid_table(),
           """A +0.1 pp beat in **each** country still leaves both rules silent. Their combined standardised surprise is too small. A +0.2 pp beat in each activates both. Each euro signal refers to its own latest survey.

**The recent check is weaker.** In 2025–26, the headline rule made 11 calls against polls observed after all three countries. Four were right, six matched and one was wrong. Across all 24 releases MAE rose from 0.0583 to 0.0591 pp. Only two calls were up. The 69.4% estimate comes from the longer history. [Dated polls](tables/post_country_dates.csv) · [Paired comparison](tables/post_country_summary.csv). [All 242 combinations](tables/euro_grid.csv) · [Thresholds and current inputs](tables/triggers.csv) · [Method and rerun](README.md) · [Verdict](verdict.md)."""]
    (ROOT/"brief.md").write_text("\n\n".join(parts)+"\n")


def grid_table():
    a=read("euro_grid")
    output=[]
    for (es,fr),g in a[a.es_news.isin([-.2,0,.2])&a.fr_news.isin([-.2,0,.2])].groupby(["es","fr"]):
        def cell(k):
            x=g[g.release==k].iloc[0]
            return f"≤{x.de_for_below_max:.1f} / ≥{x.de_for_above_min:.1f}"
        output.append([f"{es:.1f}",f"{fr:.1f}",cell("ea"),cell("ec")])
    return table(["Spain","France","Germany for headline ↓ / ↑","Germany for core ↓ / ↑"],output)


if __name__=="__main__":
    build()
