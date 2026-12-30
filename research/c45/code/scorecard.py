"""Render the fixed set of rules, including abstentions and losses."""
import pandas as pd
from design import ROOT,T,LABEL,RULES
from cascade import read

NAMES={
    "base":"Annual roll","pump":"Pump","electricity":"Power spot","fuel":"Local Brent","local":"Food / fuel",
    "official":"NBS surprise","orders":"New orders","epmi":"EPMI","franc":"EUR/CHF","rents":"Rents",
    "power":"Electricity reset","spain":"Spain","tariff":"Power tariff","states":"First three states",
    "prior_two":"Prior two","gauge":"MI + NZ","energy":"Fuel + relief","three":"Three countries",
    "available":"Wider group","prices":"Prices + rounding","bsp":"BSP centre","days":"Workdays",
    "scheduled":"Scheduled pay","bonuses":"Bonus tallies","season":"Season","earlier_us":"Earlier payrolls",
    "repeat":"Repeat","unbiased":"Zero"
}


def model(m):
    return NAMES[m.removesuffix("_revised")]+(" †" if m.endswith("_revised") else "")


def num(x,d=4):
    return "—" if pd.isna(x) else f"{x:.{d}f}".replace("-","−")


def sign(x,d=3):
    return "—" if pd.isna(x) else f"{x:+.{d}f}".replace("-","−")


def ratio(h,n):
    return f"{int(h)}/{int(n)}" if n else "—"


def date(ts):
    return "—" if pd.isna(ts) else str(ts)[:10]


def table(headers,rows):
    def line(cells):
        return "| "+" | ".join(str(c) for c in cells)+" |"
    return "\n".join([line(headers),line(["---"]*len(headers)),*(line(r) for r in rows)])


def card():
    grades=read("grades").set_index(["release","model"])
    s=read("scores").set_index(["release","model","run","part","side"])
    tests=read("placebo")
    rows=["# Every rule, including the failures",
          f"**{len(tests)} tests in one family, {tests.pass_10pct.sum()} at q ≤ 10%.** The count includes controls, component-vintage checks and overlapping subsets. The same month can enter several rows. Only each number’s **bold** reference can set the live call. A dagger marks a retrospective sensitivity.",
          """The first table for each release counts strict hits over all calls. W and T are outright errors and exact prints. Big splits right / wrong at one prior survey-error SD. MAE compares the untouched survey with the gated adjustment over every eligible observation, abstentions included. Savings by era use the same basis. Values are in the number’s own units. The last column rebuilds the whole history excluding 2020 and 2021.""",
          """The second table holds call dates fixed. Always counts how many prints were above / below. Repeat reports prior-direction hits / calls inside this subset. Its MAE treats a repeat abstention as zero. The stand-alone Repeat row in the first table uses its own eligible dates. The raw repeat diagnostic, calibration, dates and individual signs are in [scores](tables/scores.csv), [calibration](tables/calibration.csv), [annual results](tables/annual.csv) and [the panel](tables/panel.csv).""",
          """A requires two positive era savings and a passing full-rule q. B has one of the two. C includes thin evidence, an empty era or neither hurdle. D has more wrong signs than hits. A directional probability on a live call uses the earlier same-side counts with one added to each outcome. Brier loss uses only those dated, pre-release probabilities. An exact print loses the direction test. All comparisons follow [the freeze](frozen.md)."""]
    for k,name in LABEL.items():
        a,b=[],[]
        ref=RULES[k][0].name
        for m in [q.name for q in RULES[k]]+["repeat","unbiased"]+[
                x for x in grades.loc[k].index if x.endswith("_revised")]:
            grade=grades.loc[(k,m)]
            get=lambda run="all",part="full",side="both":s.loc[(k,m,run,part,side)]
            full=get()
            excl=get("ex2020_21")
            label=f"**{model(m)}**" if m==ref else model(m)
            above,below=get(side="above"),get(side="below")
            mae=num(full.mae_base)+" → "+num(full.mae_adjusted) if full.eligible else "—"
            halves=[]
            for part in ("2010-18","2019-26"):
                x=get(part=part)
                halves.append((ratio(x.hits,x.n)+" · "+sign(x.gain,4)) if x.eligible else "—")
            a.append([label,grade.grade,full.eligible,ratio(full.hits,full.n),ratio(above.hits,above.n),
                      ratio(below.hits,below.n),f"{full.wrong} / {full.ties}",f"{full.big_right} / {full.big_wrong}",
                      mae,*halves,ratio(excl.hits,excl.n)])
            why=grade.why if pd.notna(grade.why) else "passes both"
            if m!=ref and not m.endswith("_revised") and grade.grade=="A":
                why="passes both, secondary only"
            b.append([label,f"{full.always_above} / {full.always_below}" if full.n else "—",
                      ratio(full.repeat_hits,full.repeat_n),num(full.repeat_mae_on_calls),
                      num(full.mae_adjusted_called),num(full.brier),num(grade.p_shuffle),num(grade.q),why])
        rows.extend(["## "+name,
                     table(["Rule","Grade","Eligible","All","Above","Below","W / T","Big","MAE",
                            "2010–18 · saving","2019–26 · saving","Ex 20–21"],a),
                     table(["Rule","Always ↑ / ↓","Repeat","Repeat MAE","Rule MAE","Brier","p","q","Assessment"],b)])
    (ROOT/"scorecard.md").write_text("\n\n".join(rows)+"\n")


def exceptions():
    t=read("breaks")
    u=t[t.broke].copy()
    records=[]
    for x in u.itertuples():
        flags=", ".join(name for name,flag in [
            ("majority",x.loss_majority),("right > wrong",x.loss_sign),("MAE",x.loss_mae)] if flag)
        records.append([x.release.upper(),model(x.model),x.side,date(x.early_start)+" to "+date(x.early_end),
                        ratio(x.early_hits,x.early_n)+f" ({x.early_wrong})",date(x.late_start)+" to "+date(x.late_end),
                        ratio(x.late_hits,x.late_n)+f" ({x.late_wrong})",
                        sign(x.early_gain,4)+" → "+sign(x.late_gain,4),flags])
    text=["# Where it broke and where the sample runs out",
          f"**{len(u)} declines** meet the prespecified definition, including {u.side.eq('both').sum()} whole-rule declines. Rows overlap across directions. Each line compares 2010–18 to 2019–26. Dates are first and last calls in UTC. Parentheses give outright wrong signs. A lost majority means a drop from above 50% to 50% or less. Losing the right-over-wrong advantage also counts when exact prints make a majority impossible. MAE means a positive saving became zero or negative. This is a fixed split, with no fitted change date.",
          table(["ID","Rule","Side","Early dates","Right / n (wrong)","Late dates","Right / n (wrong)",
                 "MAE saving","Lost"],records),
          "The [full comparison](tables/breaks.csv) includes rules that held up. The [date ledger](tables/break_dates.csv) gives every individual call in the table. A dagger marks retrospective data.",
          "## Small samples",
          """These dates were selected by the calendar, input magnitude, component agreement or side. R means right, W wrong and E exact. The [complete small-case index](tables/thin_summary.csv) retains every case up to ten calls, including overlapping rows and one- or two-print fragments. [Every observation](tables/thin_cases.csv) includes the survey, first release, timestamp and direction. The table below shows every 3–10 case with no outright error, no hit, or at least 80% hits. This display filter has no role in the test family or live choice.""",
          """The one-sided shuffle p counts at least as many hits as observed, including the plus-one adjustment. The q column is the single pooled adjustment. A total loss therefore gets p = 1. For perfect one-way runs, the final column also gives the exact probability mass of drawing that sequence without replacement within each calendar year. It is a description of the same randomisation, never an inverse-rule test. The donor pool includes all surveyed prints in a year. No streak gets promoted."""]
    small=read("thin_summary")
    shown=small[(small.n>=3)&((small.hits==0)|(small.wrong==0)|(small.hits>=.8*small.n))]
    out=[]
    for r in shown.itertuples():
        out.append([r.release.upper(),model(r.model),r.case.replace("_"," "),ratio(r.hits,r.n),
                    f"{r.wrong} / {r.ties}",num(r.p_shuffle),num(r.q),r.dates,num(r.perfect_sequence_mass,5)])
    text.append(table(["ID","Rule","Case","Right","W / E","p","q","Release dates UTC","Sequence mass"],out))
    (ROOT/"exceptions.md").write_text("\n\n".join(text).rstrip()+"\n")


if __name__=="__main__":
    card()
    exceptions()
