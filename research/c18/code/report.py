"""Build the short PM note from the checked tables. No model reads this module."""
from pathlib import Path
from itertools import combinations

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT/"tables"
SHOW = ["D","USDNOK","USDSGD","USDSEK"]
STEPS = {"any":"0 · Normal","calendar":"1 · Calendar","linked":"2 · Linked",
         "regime":"3 · Regime","interaction":"All incl. interaction","selected":"Retained"}
TEXT = []
line = TEXT.append


def read(key):
    return pd.read_csv(TAB/(key+".csv"))


def m(x):
    return x.replace("-","−")


def pct(x,n=1):
    return f"{x:.{n}%}"


def signed(x,n=2):
    if not round(x,n):
        return f"{0:.{n}f}"
    return m(f"{x:+.{n}f}")


def cell(x):
    return f"{int(x.down)}/{int(x.n)}" if x.n else "—"


def mdrow(*values,bold=False):
    s = [str(v) for v in values]
    if bold:
        s = ["**"+v+"**" for v in s]
    line("| "+" | ".join(s)+" |")


def header(*values,left=1):
    line("")
    mdrow(*values)
    mdrow(*(["---"]*left+["---:"]*(len(values)-left)))


def section(t):
    line("")
    line("## "+t)
    line("")


def opening():
    line("- **28–31 Dec 2026 (W1b) • modest USD downside.** The estimated chance D ends lower is 62.2%, 12.2 points above driftless. The 95% interval spans 47.3–75.5%.")
    line("- **31 Dec–8 Jan 2027 (W2) • flat odds.** Retain 50.0% lower [47.5–52.6%]. The full model gives 30.8%, but every extra layer fails at least one forecasting check.")
    line("- **December calendar · B.** From 51.5% normally, the calendar adds 20.5 points. Linked markets take back 4.1 and regime takes back 5.7. Drop the interaction (+2.1). No test clears 10% FDR.")
    line("- **18/21 lower before the turn, 8/21 after.** Both recent Decembers went the other way. D10b had already exposed 2005–25 and the split was noticed afterwards. No clean holdout here.")
    line("- **As of 24 Dec, 17:00 New York.** Both future entries assume the state stands still. Refresh at each close. Withdraw the December lean if its retained probability falls to 50% or the calendar loses its score advantage.")


def ladders():
    a = read("ladder").set_index(["window","asset","stage"])
    section("Ladder")
    line("D is the nine-currency USD basket. All directions are for USD. Driftless means a symmetric 50% sign benchmark. No positioning or option-implied odds are assumed. Δ is the change from the previous row in percentage points, or from normal for **retained**. First hits are −1 EM / +1 EM. The rest hit neither side first. Median is signed USD change.")
    line("Counts show non-overlapping dates / annual turns. The 95% ranges come from 2,000 whole-year refits conditional on the included terms. [Full ladder](tables/ladder.csv) includes first-hit, move and Δ intervals for all 19 targets. [Chart](charts/ladder.png).")
    for w,title in [("W1b","W1b · Mon 28 Dec close to Thu 31 Dec close · 3 sessions"),("W2","W2 · Thu 31 Dec close to Fri 8 Jan close · 5 sessions")]:
        line("")
        line("### "+title)
        header("USD","Through","Lower [95%]","Δ pp","First ↓ / ↑ %","Median %","Dates / Y",left=2)
        for p in SHOW:
            for stage,name in STEPS.items():
                r = a.loc[w,p,stage]
                label = "D" if p=="D" else "USD/"+p[-3:]
                mdrow(label,name,f"{r.p:.1%} [{r.p_l*100:.1f}–{r.p_u*100:.1f}]",
                      "—" if stage=="any" else signed(100*r.delta,1),
                      f"{100*r.lo_first:.1f} / {100*r.hi_first:.1f}",signed(r.median_pct,3),
                      f"{r.dates:,} / {r.turns}",bold=stage=="selected")
    line("")
    line("- 1 EM for D is 0.613% / 0.792% in W1b / W2. D uses close hits. The pairs use observed ranges, with same-bar ties unassigned. The median shifts the empirical median by the ridge mean change. D10b supplied NOK, SGD and SEK in advance from its full-coverage ranking. All three inherit that selection.")
    line("- USD/SGD has the largest retained December tilt of the three, 10.2 points above driftless. All three intervals straddle 50%. Their W1b calendar grades are B. The W2 calendar grades are B for NOK and SEK, C for SGD, but the common gate excludes the calendar for all three.")
    line("- The model keeps missing controls neutral. D has all linked and regime inputs on 1,343 W1b dates and 835 W2 dates, including 18 turns each. The 21 annual dates are the units of year-end evidence, even when 19 targets quote. [Support by layer](tables/support.csv).")


def gaps():
    section("Who is out of line on 24 December?")
    line("**USD/CHF alone crosses ±1.5.** Positive z means USD has run ahead of the hedge. The table uses historical non-overlapping 21-session episodes of the same sign, including sub-threshold names only as references. Shares are signed averages at full closure.")
    current = read("current_gaps").set_index("asset")
    tab = read("gap_closure").query("family=='episodes'").set_index(["asset","sign"])
    header("USD vs hedge","z","Half / n","Days to half","Full / n","Never","Target / hedge share","Target did most")
    for p in SHOW+["USDCHF"]:
        z = current.at[p,"z"]
        a = tab.loc[p,"rich" if z>0 else "cheap"]
        label = "D vs partners" if p=="D" else f"USD/{p[3:]} vs D"
        mdrow(label,signed(z,2),f"{int(a.half_n)}/{int(a.n)}",f"{a.half_days:g}",f"{int(a.full_n)}/{int(a.n)}",
              pct(a.never21),m(f"{a.target_share:.0%} / {a.hedge_share:.0%}"),
              f"{round(a.target_majority*a.full_n)}/{int(a.full_n)}")
    line("")
    line("- **C · Rich USD/CHF gaps seldom closed.** Five-day compression averaged +0.31 EM and was positive in 25/33. Yet only five fully closed in 21 sessions. In all five the pair accounted for most of the convergence. D moved against closure on average. The worst five-session excursion was −1.93 EM. The current label expires below +1.5.")
    line("- **C · D gaps failed to confirm the older +0.13 SD / 55% desk result.** In 84 episodes, five-day compression was −0.017 EM [−0.226, +0.221], positive 41/84. At 21 days it was −0.103 EM. The worst five-session excursion was −3.01 EM. Only 32 halved (median 9½ sessions) and eight closed. On those eight the laggard supplied 66% on average, the leader 34%, and the laggard contributed most in five.")
    line("- W1b compression averaged −0.082 EM across 201 eligible gap starts and −0.118 at 24 month-ends. W2 gave +0.027 on 118 and +0.094 at 32. Only one and two year-end gaps respectively. With the curve flattening, five-day compression was positive in 19/46 spaced episodes against 22/38 otherwise. This does not establish a calendar or regime exception.")
    line("- [Current residuals](tables/current_gaps.csv) · [Every gap and both legs](tables/gap_events.csv.gz) · [Closures](tables/gap_closure.csv) · [Episode splits](tables/gap_regime.csv) · [Window odds](tables/gap_calendar.csv). Closure is a first crossing, distinct from positive compression or ending closed. New independent episodes with reliable net compression would change this assessment.")


def calendar():
    section("December is stronger than the ordinary boundary")
    cal = read("calendar").set_index(["window","asset","sample","family"])
    drops = read("drop_two").query("asset=='D' & family=='Y'").set_index("window")
    line("D down / observed. Months include quarters and quarters include December. The two exclusion columns remove that nesting. Earlier D is limited to six 1999–2004 turns on a separate Fed noon clock. W1 has already started.")
    header("D","All","Month","M ex Q","Quarter","Q ex Y","Year","2005–14","2015–25","Pre-2005","Best two out")
    for w in ["W1","W1b","W2"]:
        mdrow(w,*[cell(cal.loc[w,"D","main",f]) for f in ("all","M","M_ex_Q","Q","Q_ex_Y","Y")],
              *[cell(cal.loc[w,"D",s,"Y"]) for s in ("early","late","pre")],cell(drops.loc[w]))
    header("2005–25","Mean / median %","Mean / median EM","First ↓ / ↑","Neither","Median adverse short / long %","Worst short / long %")
    for w in ["W1","W1b","W2"]:
        r = cal.loc[w,"D","main","Y"]
        mdrow(w,f"{signed(r.mean_pct,3)} / {signed(r.median_pct,3)}",
              f"{signed(r.mean_em,3)} / {signed(r.median_em,3)}",
              f"{round(r.lo_first*r.n)} / {round(r.hi_first*r.n)}",int(r.neither_n),
              f"{r.against_short:.3f} / {r.against_long:.3f}",f"{r.max_against_short:.3f} / {r.max_against_long:.3f}")
    line("")
    line("The W1b calendar adds 2.0 points from the month, 2.8 from the quarter and 15.7 from December. D rose 0.26% and 0.50% in 2024 and 2025. USD/SEK’s largest W1b adverse move for long USD was 7.52% in the 2008 broker range, 2.74% on closes. [Turn paths](charts/turns.png) · [Cases](tables/turns.csv) · [All clocks and families](tables/calendar.csv).")
    line("The [BIS year-end study](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) documents reporting-date balance-sheet pressure. [BIS WP 287](https://www.bis.org/publications/working-paper-287-international-portfolio-rebalancing-and-exchange-rate-fluctuations-thailand) documents portfolio rebalancing in Thailand. Neither establishes directional G10 flows here. **Spot mechanism unknown.**")


def controls():
    section("What was known at the close")
    line("- On 24 Dec 2026, S&P 7,430.93 vs 7,405.69, DXY 106.053 vs 103.689 and US 10y 5.04% vs 4.9944% all cleared their 50-day means. US 2y was 4.85%. The slope was 19 bp vs 50 and 32 bp 63 sessions earlier. VIX 14.82 was below 17.505. MOVE 82.73 vs 75.115 and D daily risk 0.354% vs 0.325% were above trailing one-year medians.")
    line("- The two-year US spread was +171.92 bp. Its foreign leg used ECB AAA as a German proxy (3.027%) and Japan MoF (1.883%), both 23 Dec, plus BoE nominal spot 4.483% from 17 Dec, **stale by 7 days**. Brent Feb was $90.80 and nearby COMEX gold $3,646.70. [Yield and quote receipts](tables/state_inputs.csv) give each date, source and clock.")
    line("- The table conditions on one input at a time at its own historical entry. Rates use bp, prices log %. The eight flags use the side seen today. Odds show D down / valid observations. Δ is against that window’s all-month normal. The year columns are descriptive.")
    header("Current sign or flag","W1b all","Δ pp","W1b Y","W2 all","Δ pp","W2 Y")
    a = read("directions")
    b = read("flags")
    data = pd.concat([a,b],ignore_index=True)
    data = data[(data.asset=="D")&(data.positive==(data.current>0).astype(int))].set_index(["window","family","feature"])
    labels = {"SPX":"S&P","front":"US spread","US10":"US 10y","Brent":"Brent","Gold":"Gold"}
    items = {}
    for h in [5,21]:
        for name,label in labels.items():
            f = name+str(h)
            current = data.loc["W1b","all",f].current
            items[f] = f"{label} {h}d {signed(current)}"+(" bp" if name in ("front","US10") else "%")
    items.update(SPXabove="S&P above mean",DXYabove="DXY above mean",US10above="10y above mean",
                 flat="Slope below 50 bp",flatter="Flatter over 63 days",lowVIX="Low VIX",
                 lowBond="MOVE at/above median",lowFX="FX vol at/above median")
    for f,title in items.items():
        vals = [title]
        for w in ["W1b","W2"]:
            z = data.loc[w,"all",f]
            vals.extend([cell(z),signed(100*z.delta,1),cell(data.loc[w,"Y",f])])
        mdrow(*vals)
    line("")
    line("- In the joint W1b fit, the 21-day spread move takes off 1.6 points, flattening 2.1, low VIX 1.4 and elevated FX vol 1.3. Conditional and one-input effects differ. Every incremental year-end effect in the separate single-flag fits spans zero at 95% for both windows. [Attribution](tables/contributions.csv) · [Signs](tables/directions.csv) · [Flags](tables/flags.csv) · [Pooled interactions](tables/interactions.csv).")
    line("- **C · Similar states alone say little before the turn.** Across 100 nearest days in 17 years, W1b gives 52.3% lower [42.8–60.5%], W2 63.0% [56.0–70.0%]. The latter contradicts the full model. Their annual Brier gains are −0.099 on nine eligible W1b turns and +0.025 on ten W2 turns. Require repeat gains on fresh turns before giving this any weight.")
    line("- At 50 / 200 neighbours the estimates are 56.1 / 53.4% and 62.1 / 59.3%. W1b retained odds are 61.6 / 61.4% using 40 / 100 days, 61.3 / 63.6% at the 40th / 60th vol cuts and 60.5% excluding 2019 and 2017. W2 stays at 50.0%. [Matches](tables/nearest_cases.csv) · [Walk](tables/neighbour_walk.csv) · [Sensitivity](tables/sensitivity.csv).")
    line("- **C · Equity gains are known only afterwards.** W1b S&P up and D down occurred 8/21 (38.1%) vs 32.7% under independence and 34.4% with current 63-day correlation −0.205. Given an S&P rise, D fell 8/8, +14.3 points. W2 gave 7/21 (33.3%) vs 27.2% and 29.8%, or 7/15 given a rise (+8.6). The driftless joint benchmark is 28.3%. [Ex-post diagnostic](tables/joint.csv) only.")


def validation():
    section("Which layers earned their place?")
    line("Annual past-only refits, 21 turns. Gains over the preceding layer are positive when better. **Retain** requires improvement in Brier, log loss and mean payoff for both D and the date-weighted pool, then a recheck after exclusions. Grades separately require walk success, adjusted placebo survival and both halves. A passes all three. B passes two. C is descriptive. D reverses.")
    a = read("walk").query("asset=='D' and family=='Y'").set_index(["window","stage"])
    grades = read("grades").query("asset=='D'").set_index(["window","stage"])
    header("D","Layer","Grade","Brier gain [95%]","Log gain","Payoff Δ EM","p / q","Keep",left=2)
    for w in ["W1b","W2"]:
        for k in list(STEPS)[1:5]:
            g = grades.loc[w,k]
            v = a.loc[w,k]
            mdrow(w,k.title(),g.grade,f"{signed(v.brier_gain,4)} [{signed(v.brier_gain_l,4)}, {signed(v.brier_gain_u,4)}]",
                  signed(v.logloss_gain,4),signed(v.payoff_gain,4),f"{g.p:.3f} / {g.q:.3f}","Yes" if g.retained else "No")
    line("")
    line("- **No A.** Across 300 model and 3,249 marginal tests the smallest BH q was 0.127. Calendar grades use two-sided shifts of the raw down-rate lift. Other grades test incremental Brier gain. W1b’s calendar Brier p was 0.0005, q 0.127. The best of 300 model gains matched or beat the retained W1b gain in about 1% of draws. That narrower comparison omits the marginal search. Each of 2,000 draws per rule shifts dates, shuffles intact linked and regime rows and repeats the entire model search.")
    line("- **W1b.** Linked markets barely helped payoff and lost 0.00006 in early Brier. Regime gained 0.0049 early then lost 0.0023 late. Both pass the aggregate gate. The interaction lifted payoff but hurt both scoring rules. Calendar alone has the clearer support. W1 also retains only calendar (B, 67.4% lower).")
    line("- **W2.** The higher-USD calendar sign held in both halves but the six earlier fixes lean the other way. Calendar and links cost payoff. Regime and interaction recovered in 2015–25 but lost across all years. Require fresh improvement in all three scores before treating January as directional.")
    line("- Full-sample selection is retrospective. A gate using only earlier completed folds improves W1b Brier by 0.0764 [0.0065, 0.1354] vs normal and loses 0.0075 in W2. [Chart](charts/walk.png) · [All scores, ridge and intervals](tables/walk.csv) · [Placebos](tables/placebo.csv) · [Marginal tests](tables/marginal_null.csv) · [228 graded claims, failure points and cancellation tests](tables/statements.csv).")


def thin():
    # Read the owner's appendix only after every modelling and selection result is final.
    section("Thin but interesting")
    line("**No five-flag December** at either entry. The original four flags, excluding VIX, occurred once at W1b entry (26 Dec 2024) and never at W2 entry. These overlapping examples play no role in ranking, estimates, tests, retention or grades.")
    line("S = S&P above its 50-day mean, X = DXY above its 50-day mean, F = 2s10s below 50 bp, H = 10y above its 50-day mean, V = VIX below its one-year median. Other flags are free here. Read **D down / observed · two-sided fair-sign chance** of a run at least this uneven. A dash means zero observations. Each window uses its own entry state.")
    keys = ["SPXabove","DXYabove","flat","US10above","lowVIX"]
    a = read("thin_cases").query("mode=='required'").drop_duplicates(["flags","anchor","family"]).set_index(["flags","anchor","family"])
    header("Flags","W1b Year","Quarter","Month","W2 Year","Quarter","Month")
    for k in (2,3,5):
        for c in combinations(range(5),k):
            v = ["".join("SXFHV"[j] for j in c)]
            for w in ["W1b","W2"]:
                for f in ["Y","Q","M"]:
                    r = a.loc[" + ".join(keys[i] for i in c),w,f]
                    tag = "†" if r.n!=r.D_n else ""
                    pct_chance = f"{r.D_coin:.1%}" if r.D_n else ""
                    v.append(f"{r.D_down}/{r.D_n}{tag} · {pct_chance}" if r.D_n else "—")
            mdrow(*v,bold=k==5)
    line("")
    line("- **All five.** D fell into 9/12 month-ends. Fair signs do that well either way 14.6% of the time, calendar-preserving shuffles 18.4%. The two quarters split, down 0.58% from 28 Mar 2006 and up 0.14% from 26 Mar 2024. For W2 the 8/13 months are unexceptional.")
    line("- **S&P high and VIX low.** The 11/12 December declines look rare against a coin (0.6%). Randomizing years while keeping December’s usual tendency gives as uneven a result 38.5% of the time. **Flat curve and high 10y.** All four Januaries saw D rise. Four fair signs line up either way 12.5% of the time.")
    line("- [Every dated case and standalone takeaway](tables/thin_cases.csv) includes both legs for D, USD/NOK, USD/SGD and USD/SEK, each series’ chance figures, counts, zero cells and the stricter version with other flags off. A W1b result beside a W2 signal is retrospective. † Each marked cell lacks one NY return (Jan 2005 W1b or Jul 2008 W2). Separate Fed noon marks are excluded from counts. No multiple-test claims here.")


def closing():
    section("Measurement and replay")
    line("- D fixes inverse 20-day risk weights at entry, one unit gross, and includes covariance in EM. EUR, GBP, AUD and NZD returns are sign-flipped. W1 is 24–31 Dec. Weekends roll back. W1b begins after the first full broker session. W2 ends on 8 Jan. The windows stay separate. [Definitions](frozen.md) · [Replay](code/README.md) · [Coverage and limitations](completeness.md).")
    line("- Broker closes use 17:00 New York and Yahoo’s last eligible minute at the cut. DXY closed early at 13:00. KRW, INR, IDR and MYR use ECB crosses and have only 7 W1b turns each. TWD is primarily Fed noon. Earlier fixings use lagged predictors. Daily vintages may be revised. [Dated inputs](tables/sources.csv) · [Coverage](tables/coverage.csv) · [Source checks](tables/reconciliation.csv).")


if __name__=="__main__":
    for fn in (opening,ladders,gaps,calendar,validation,controls,thin,closing):
        fn()
    print("Verdict lines",len(TEXT))
    assert len(TEXT)<=200
    (ROOT/"verdict.md").write_text("\n".join(TEXT)+"\n")
