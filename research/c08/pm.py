"""Generate the descriptive follow-up list from the frozen selection criteria."""
from __future__ import annotations

import pandas as pd

from panel import KEY,activities,phase,read_all,DAY
from snapshots import ROOT,CACHE
from freeze import verify

# Qualitative interpretations only. Statistics come from the sealed comparison.
NOTES={
"PMI_USA":("US manufacturing PMI upturn before a production trough",
"Watch for US front-end yields to stop falling as factory activity bottoms. Falling output despite broader new orders would break the link. Rebuild the early ISM publication archive and test against real-time G.17, holding out later manufacturing cycles."),
"curve2":("US 2s10s steepening before S&P 500 stabilisation",
"Reassess equity downside once the index also clears its recovery high. A long-end supply shock can steepen the curve while risk deteriorates. Separate front-end-led from long-end-led changes and count only one release per decline across both drawdown depths."),
"IP_USA":("US production weakening before a dollar-index peak",
"Test for a loss of dollar upside as the US growth advantage narrows. A global funding squeeze could lift the dollar despite weak domestic output. Compare relative activity with an ex-US benchmark and repeat on non-overlapping dollar cycles."),
"hours":("US factory hours recovering before the final Fed cut",
"Treat the upswing as a reason to question further front-end easing. A payroll contraction alongside longer shifts for remaining workers would undermine it. Secure first-issued hours and score recognition only after the full policy waiting period."),
"CLI_BRA":("Brazilian CLI recovery before a production trough",
"Look for a domestic activity floor that could limit additional local easing. Commodity-led growth without broader industrial demand would weaken the case. Separate commodity cycles and rerun only on dated OECD editions with independent output vintages."),
"ORDERS_CHN":("China manufacturing orders recovering before a CSI 300 low",
"Track a possible reduction in equity downside, conditional on actual price stabilisation. A holiday-related rebound without a pickup in deliveries would invalidate it. Match the lunar calendar, use one drawdown per orders release and repeat at the deeper threshold."),
"CLI_ESP":("Spanish CLI rollover before a EURUSD high",
"Question euro upside if weaker activity spreads to the rest of the currency union. A Spain-only services reversal would offer little support. Test the incremental content beyond the area CLI and US rates on unique EURUSD episodes."),
"CLI_EMU":("Euro-area CLI deterioration before a Euro Stoxx 50 peak",
"Watch European equity downside if broader demand weakens. A temporary survey wobble while earnings breadth improves would count against it. De-duplicate shared releases, distinguish domestic from global shocks and repeat at the deeper drawdown threshold."),
"CLI_USA":("US CLI recovery before a dollar-index low",
"Assess whether improving relative growth can arrest dollar weakness. Synchronized global expansion with stronger non-US activity could reverse the sign. Require the US release to add information beyond OECD growth and the prevailing Fed phase."),
"copper_gold":("Copper/gold recovery before a China production low",
"Look for industrial demand to support Chinese equities. A rise driven entirely by falling gold or copper supply disruption invalidates the demand interpretation. Decompose the two legs and retest against dated mainland releases with holiday and commodity controls."),
"sahm":("Easing US labour-market stress before a manufacturing PMI trough",
"Watch for reduced cyclical equity downside if hiring breadth also improves. A smaller labour force could lower unemployment without stronger demand. Reconstruct contemporaneous payroll releases and compare with claims before a new PMI evaluation period."),
"IP_EMU":("Euro-area production weakening before a severe Euro Stoxx 50 decline",
"Monitor European equity drawdown risk when actual output rolls over. A strike or energy outage followed by rapid normalization could generate an isolated reading. Test with area-level vintage releases, sector breadth and one observation per equity episode."),
"curve3m":("US 3m10y flattening before the first Fed cut",
"Revisit front-end downside risk when the short rate stays high while long yields fall. A term-premium decline unrelated to growth would weaken the policy inference. Separate recession and insurance episodes without using later recession dates at entry."),
"baa":("US Baa spread widening before a severe S&P 500 decline",
"Watch equity downside when credit conditions deteriorate. Treasury scarcity can widen the spread without corporate stress. Confirm with credit-only measures, control for the level of realized volatility and score one release per distinct credit cycle."),
"CLI_FRA":("French CLI recovery before a EURUSD low",
"Assess a possible floor in the euro if the recovery extends to area demand. An inventory rebound confined to France would invalidate the interpretation. Require incremental content beyond the common CLI, on the same unique FX calendar used for Spain."),
}


def pct(v):
    return f"{100*v:.1f}%" if pd.notna(v) else "—"


def matched_history(row):
    events=read_all()
    for k in KEY:
        events=events[events[k]==row[k]]
    history=dict(activities(row.economy))[row.series]
    history=history[history.usable]
    unique=[]
    for date,state in zip(events.date,phase(row.economy,events.date)):
        g=history[history.available.between(date-270*DAY,date-30*DAY)]
        if not state or g.available.nunique()<7:
            continue
        ok=g[g.direction.eq(row.direction)]
        if len(ok):
            unique.append(ok.available.max())
    assert len(unique)==row.n_hit
    return len(set(unique))


def generate():
    verify()
    q=pd.read_csv(CACHE/"picks.csv")
    assert len(q)<=15 and not q.series.duplicated().any()
    lines=["# Follow-up leads for the PM","",
           f"**DESCRIPTIVE · {len(q)} candidates.** None clears the joint 10% screen. "
           "The ordering rewards a higher hit rate than month-and-phase controls and more covered events. "
           "Both periods had to improve and the all-history false-alarm fraction could be no higher than the control. "
           "Selection used both periods. A narrow advantage in a small sample is weak stability evidence.","",
           "All lead times run from publication to the dated event. An equity peak or trough was identified later. "
           "Stabilisation is observable at the recovery close. Split entries give hits / events against the matched rate. "
           "Strict comparisons exclude revised-only inputs and ineligible events. Several events can share one release.","",
           "For any selected question, fix the market, direction, horizon, comparator and eligible releases before testing. "
           "Reserve new observations, cluster overlapping episodes and apply the confirmatory procedures in "
           "[the research guide](../../docs/codex_research.md). The working archive has already been explored.",""]
    for i,r in q.iterrows():
        title,prose=NOTES[r.series]
        strict=(f"Strict coverage gives {int(r.n_hit_strict)}/{int(r.n_events_strict)} versus {pct(r.null_hit_strict)}."
                if r.n_events_strict else "No strict comparison is available.")
        n=matched_history(r)
        depth={"equity15":"15%","equity10":"10%"}.get(r.family,"")
        label=(depth+" calendar · " if depth else "")+r.instrument+" · "+r.event.replace("_"," ")
        chart=f"charts/events/{r.economy}/{r.series}_{r.family}.png"
        if (ROOT/chart).exists():
            label=f"{label} · [family paths]({chart})"
        lines.extend([f"## {i+1}. {title}","",
                      f"{label}. **{int(r.n_hit)}/{int(r.n_events)} ({pct(r.hit_rate)}) versus {pct(r.null_hit)}**, "
                      f"median {r.lead_median:g} days from {n} distinct latest releases. "
                      f"False alarms {int(r.n_false)}/{int(r.n_turns)} ({pct(r.false_alarm)}) versus {pct(r.null_false)}. "
                      f"2000–17 gave {int(r.n_hit_dev)}/{int(r.n_events_dev)} versus {pct(r.null_hit_dev)}, "
                      f"2018 onward {int(r.n_hit_later)}/{int(r.n_events_later)} versus {pct(r.null_hit_later)}. "
                      f"{strict} {prose}",""])
    (ROOT/"leads_for_pm.md").write_text("\n".join(lines),encoding="utf-8")


if __name__=="__main__":
    generate()
