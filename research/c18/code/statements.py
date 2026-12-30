"""Translate the frozen grade sheet into self-contained statements. No re-ranking."""
import json
import math
import numpy as np
import pandas as pd

from acquire import ROOT, TABLES, END, G10, NY_FX
from feeds import table

LABELS = {"calendar":"the calendar", "linked":"linked markets", "regime":"the eight market flags",
          "interaction":"calendar effects that vary with the flags"}
SPAN = {"W1":"24–31 Dec","W1b":"First post-Christmas close to 31 Dec","W2":"31 Dec to 8 Jan"}


def num(x):
    return f"{x:+.4f}" if math.isfinite(x) else "unavailable"


def asset(p):
    return "the nine-currency USD basket" if p=="D" else p


def score_text(row):
    return (f"Annual walk-forward gains were {num(row.brier_gain)} in Brier, "
            f"{num(row.log_gain)} in log score and {num(row.payoff_gain)} EM in payoff.")


def score_evidence(row,cal,cuts,early):
    """Separate the motivation, counter-evidence, residual support and withdrawal test."""
    calendar = row.stage=="calendar"
    fields = [("Brier",row.brier_gain),("log score",row.log_gain),("payoff",row.payoff_gain)]
    if calendar:
        tilt = "lower" if row.window!="W2" else "higher"
        motivation = (f"The proposed tilt is USD {tilt}. The observed down rate was "
                      f"{cal.p:.1%} against {cal.base:.1%} across all comparable windows.")
        split = (f"The lift toward USD {tilt} was {row.early*100:+.1f} and {row.late*100:+.1f} points"
                 " in the two halves.")
        remaining = (f"Removing the two strongest years leaves {int(cuts.down)}/{int(cuts.n)} down"
                     f" against {cuts.base:.1%} normally.")
        if early.n>0:
            remaining += f" Before 2005 it was {int(early.down)}/{int(early.n)} down on available clocks."
        else:
            remaining += " There is no earlier complete turn."
        cancel = (f"Withdraw the {tilt}-USD tilt if its frequency advantage vanishes on fresh turns "
                  "or the calendar fails to improve Brier, log score and payoff together.")
        reason = []
        if (row.window=="W2" and cal.delta>=0) or (row.window!="W2" and cal.delta<=0):
            reason.append(f"the observed lift was {100*cal.delta:+.1f} points toward USD down")
    else:
        reason = []
        split = (f"Brier gains were {num(row.early)} in 2005–14 and {num(row.late)} in 2015–25.")
        hook = {"linked":"Prior moves and relative gaps might distinguish a reversal from continuation.",
                "regime":"Rates, risk appetite and volatility might change the odds after accounting for linked markets.",
                "interaction":"The size of the calendar move might depend on the entry state."}
        motivation = hook[row.stage]
        positive = [f"{name} {num(value)}" for name,value in fields if value>0]
        if positive:
            remaining = "Positive walk-forward gains remain in "+", ".join(positive)+"."
        elif row.early>0 or row.late>0:
            remaining = "Only part of the sample helped. "+split
        else:
            remaining = (f"The raw window still averaged {cal.mean_em:+.2f} EM. "
                         "None of the three scores supports the extra layer.")
        cancel = ("Drop this adjustment if any of its three score gains is nonpositive for D or the date pool "
                  "on new folds. Recompute the state at entry.")
    for name,value in fields:
        if not value>0:
            reason.append(f"{name} gain was {num(value)}")
    if not row.pass_halves:
        reason.append("the effect did not hold in both halves")
    if not row.pass_null:
        reason.append(f"placebo p {row.p:.4f} and adjusted q {row.q:.4f} did not clear both thresholds")
    if row.grade=="A":
        why = "All three checks passed. The calendar split was previously observed."
    else:
        why = "Evidence falls short because "+" and ".join(reason)+"."
    if row.grade in ("C","D") and not calendar and "Only part" not in remaining:
        why += " "+split
    return motivation,why,remaining,cancel,split


def descriptive():
    """C only. No additional hypothesis, gate or false-discovery family."""
    records = []
    def add(name,headline,n,base,risk,why,assets):
        records.append(dict(topic="C18 | "+name,headline=headline,n=int(n),base_rate=base,caveat=risk,
                            assets=assets,as_of=str(END.date()),grade="C",why_rejected=why))
    events = pd.read_csv(TABLES/"gap_events.csv.gz",parse_dates=["entry","end21"])
    episodes = pd.read_csv(TABLES/"gap_closure.csv").query("family=='episodes'").set_index(["asset","sign"])
    for p,side in [("D","all"),("USDCHF","rich")]:
        selected = []
        last = pd.Timestamp.min
        panel = events[(events.asset==p)&events.entry.dt.year.between(2005,2025)&events.end21.notna()]
        for i,r in panel.sort_values("entry").iterrows():
            if r.entry>=last:
                selected.append(i)
                last = r.end21
        e = panel.loc[selected]
        if side!="all":
            e = e[e.sign==side]
        g = episodes.loc[p,side]
        assert len(e)==g.n
        path = e[["catch_"+str(h) for h in range(1,6)]].values*np.sqrt(np.arange(1,6)/5)
        risk = (f"Mean five-session compression {g.catch_5:+.3f} EM. Worst closing excursion against convergence "
                f"{path.min():+.2f} five-day EM. Median half-close {g.half_days:g} sessions among "
                f"{int(g.half_n)} hits. No separate walk-forward closure model.")
        if p=="D":
            add("D vs partners | gap closure",
                f"Only {int(g.full_n)} of {int(g.n)} gaps closed within 21 sessions. The weaker leg supplied "
                f"{g.weak_share:.0%} of closure on average when it happened.",g.n,
                f"Compression was positive on {int(e.positive_5.sum())}/{len(e)} over five sessions vs 50% under symmetry. "
                "The brief cites 55% in an earlier desk scan with different scale conventions.",risk,
                "The laggard supplied most of the move in five full closures. But 76/84 gaps missed full closure. "
                "Revisit if new, separated episodes sustain positive net compression and better than even hit rates.",
                ["D","SPX","US2","US10","Brent","Gold"])
        else:
            benchmark = episodes.loc[p,"all"]
            add("USDCHF vs D | rich USD",
                f"Five of {len(e)} rich-USD gaps closed within 21 sessions. The pair supplied most of each closure. "
                "The 24 Dec reading is +1.56 standard deviations.",g.n,
                f"Five-day compression was positive in {int(e.positive_5.sum())}/{len(e)} vs "
                f"{benchmark.positive_5:.1%} across {int(benchmark.n)} USDCHF episodes of either sign.",risk,
                f"Early compression is plausible, but {g.never21:.1%} never closed in 21 sessions. The target "
                f"contributed {g.target_share:.0%} and D {g.hedge_share:.0%} when they closed. "
                "The current label expires below +1.5. New closures led by D would challenge the attribution.",
                ["USDCHF","D"])
    nearest = pd.read_csv(TABLES/"nearest_cases.csv")
    summary = pd.read_csv(TABLES/"neighbours.csv").query("asset=='D' and requested==100").set_index("window")
    back = pd.read_csv(TABLES/"neighbour_walk.csv").dropna(subset=["p"])
    joint = pd.read_csv(TABLES/"joint.csv").query("asset=='D' and sample=='main' and family=='Y'").set_index("window")
    turns = pd.read_csv(TABLES/"turns.csv")
    for w in ["W1b","W2"]:
        a = summary.loc[w]
        z = nearest[(nearest.window==w)&(nearest.asset=="D")&(nearest["rank"]<=100)]
        q = back[back.window==w]
        add("D "+w+" | similar days",
            f"{SPAN[w]}. D fell with weighted frequency {a.p:.1%} [{a.p_l:.1%}, {a.p_u:.1%}] "
            f"across {a.n:.0f} spaced dates in {a.years:.0f} years.",a.n,
            f"Normal frequency {a.base:.1%}. Closeness uses all eight continuous values.",
            f"Weighted mean {a.mean_em:+.3f} EM. Worst against short and long USD "
            f"{z.against_short.max():.2f}% and {z.against_long.max():.2f}%. "
            f"Past-only Brier gain {q.brier_gain.mean():+.4f} and payoff gain {q.payoff_gain.mean():+.3f} EM.",
            f"Local odds differ by {100*a.delta:+.1f} points from normal, but only {len(q)} turns qualified "
            "for past-only scoring. Require sustained incremental gains on fresh turns before use.",
            ["D"]+G10)
        j = joint.loc[w]
        z = turns[(turns.window==w)&(turns.asset=="D")&(turns.entry>="2005")&(turns.spxret>0)]
        assert len(z)==j.up_n
        add("D "+w+" | equities up",
            f"{SPAN[w]}. D fell in {int(j.both_n)} of the {int(j.up_n)} equity advances, "
            f"{j.lift_if_up*100:+.1f} points versus every such turn.",j.up_n,
            f"USD down in {j.lower:.1%} of all {int(j.n)} turns. Joint rate {j.both:.1%} vs "
            f"{j['product']:.1%} under independence and {j.copula:.1%} using current correlation.",
            f"On the equity advances, mean USD move {z.em.mean():+.3f} EM. Worst against short and long USD "
            f"{z.against_short.max():.2f}% and {z.against_long.max():.2f}%. No valid entry-time score.",
            "The joint rate exceeds independence but conditions on a future equity return. It cannot be used "
            "at entry. The association would disappear if conditional frequency fell to its unconditional rate.",
            ["D","SPX"])
    return records


def build():
    grades = pd.read_csv(TABLES/"grades.csv")
    cal = pd.read_csv(TABLES/"calendar.csv").query("family=='Y'").set_index(["window","asset","sample"])
    normal = pd.read_csv(TABLES/"calendar.csv").query("family=='all' and sample=='main'").set_index(["window","asset"])
    cuts = pd.read_csv(TABLES/"drop_two.csv").query("family=='Y'").set_index(["window","asset"])
    ladder = pd.read_csv(TABLES/"ladder.csv").set_index(["window","asset","stage"])
    walk = pd.read_csv(TABLES/"walk.csv").query("family=='Y'").set_index(["window","asset","stage"])
    out,records = [],[]
    for r in grades.itertuples():
        w,p,k = r.window,r.asset,r.stage
        c = cal.loc[w,p,"main"]
        a = normal.loc[w,p]
        m = ladder.loc[w,p,k]
        kept = ladder.loc[w,p,"selected"]
        s = walk.loc[w,p,k]
        early = cal.loc[w,p,"pre"]
        why,fail,support,cancel,split = score_evidence(r,c,cuts.loc[w,p],early)
        test = ("two-sided shifted calendar lift" if k=="calendar" else "incremental Brier gain")
        subject = asset(p)
        step = LABELS[k]
        if k=="calendar":
            sentence = (f"USD fell in {int(c.down)} of {int(c.n)} turns for {subject}, "
                        f"averaging {c.mean_em:+.2f} EM ({c.mean_pct:+.2f}%).")
        else:
            sentence = (f"For {subject}, adding {step} changed the 24 Dec estimate of a USD fall "
                        f"by {m.delta*100:+.1f} points to {m.p:.1%}.")
        if p=="D":
            clock = "Basket paths use NY closes."
        elif p in NY_FX:
            clock = "NY closes. First touches use available ranges."
        elif p=="DXY":
            clock = "Daily index clock and available ranges."
        elif p=="USDTWD":
            clock = "Historical Fed noon clock. Current quote at 16:48 NY."
        else:
            clock = "ECB reference clock and available closes."
        baseline = (f"USD down on {int(a.down)}/{int(a.n)} ({a.p:.1%}) non-overlapping windows, "
                    f"versus {int(c.down)}/{int(c.n)} ({c.p:.1%}) at the turn. "
                    f"On 24 Dec the retained model gives {kept.p:.1%} ({kept.p_l:.1%}–{kept.p_u:.1%}).")
        risk = (f"Mean signed forecast payoff {s.payoff:+.3f} EM. Worst moves against short and long USD "
                f"were {c.max_against_short:.2f}% and {c.max_against_long:.2f}%.")
        if k=="calendar":
            verdict = "The calendar improved all three scores in the expected direction." if r.pass_walk else "The calendar failed the joint direction and score check."
        else:
            verdict = "The layer improved all three scores." if r.pass_walk else "The layer failed to improve all three scores."
        state = "Retained across targets." if r.retained else "Excluded across targets."
        row = dict(window=w,asset=p,stage=k,grade=r.grade,years=r.years,n=r.n,
                   observation=sentence,normal=baseline,walk=verdict+" "+score_text(r),
                   risk=risk,initial_case=why,limitation=fail,remaining_evidence=support,
                   split=split,cancel=cancel,global_decision=state,test=test,p=r.p,q=r.q,
                   brier_gain_l=s.brier_gain_l,brier_gain_u=s.brier_gain_u,
                   median_adverse_short=c.against_short,median_adverse_long=c.against_long,
                   worst_short_entry=c.worst_short_date,worst_long_entry=c.worst_long_date,
                   clock=clock)
        out.append(row)
        # All target calendars plus all D layers. The full cross-product is in statements.csv.
        if p!="D" and k!="calendar":
            continue
        topic = f"C18 | {p} {w} | {step}"
        headline = (f"{SPAN[w]}, 2005–25 starts. {sentence} {verdict} "
                    f"{state} The {test} has p {r.p:.4f}, q {r.q:.4f}.")
        caution = (f"{clock} {risk} {score_text(r)} {split} The split was seen before. "
                   "The 24 Dec state is provisional for both later windows.")
        reason = f"{why} {fail} {support} {cancel}"
        records.append(dict(topic=topic,headline=headline,n=int(r.n),base_rate=baseline,caveat=caution,
                            assets=["D"]+G10 if p=="D" else [p],as_of=str(END.date()),
                            grade=r.grade,why_rejected=reason))
    table("statements",out)
    ordering = {"W1b":0,"W2":1,"W1":2}
    records.sort(key=lambda obj:(obj["assets"][0]!="D",ordering[obj["topic"].split()[3]],obj["assets"][0]))
    assert len(records)==66 and len(set(r["topic"] for r in records))==len(records)
    records.extend(descriptive())
    text = json.dumps(records,indent=2,ensure_ascii=False,allow_nan=False)
    assert "nan%" not in text
    (ROOT/"codex_research.json").write_text(text+"\n")


if __name__=="__main__":
    build()
