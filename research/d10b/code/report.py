"""Render the decision note, state tables and one machine-readable record per series."""
from pathlib import Path
import json
from math import isfinite

import pandas as pd
from inference import read
from inputs import ASIA6, CROSS, G10, PROXY

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "code"
R = read("ranking").set_index("asset")
T = read("touches")
T = T[T["sample"].eq("2005-25")].set_index(["asset", "window", "unit", "barrier"])
W = read("windows").set_index(["asset", "window", "sample"])
WALK = read("walk")
MAP = read("state_map").set_index(["asset", "state"])
NEAR = read("nearest")
DIAG = json.loads((D / "diagnostics.json").read_text())
SEP = "<br>"


def table(head, rows):
    def row(cells):
        assert len(cells) == len(head)
        return "| " + " | ".join(str(x).replace("|", "&#124;") for x in cells) + " |"
    return [row(head), row(["---"] + ["---:"] * (len(head)-1)), *[row(r) for r in rows]]


def n(x):
    return f"{int(x):,}"


def signed(x, places=1):
    if not isfinite(x):
        return "—"
    if round(x, places) == 0:
        return f"{0:.{places}f}"
    return f"{x:+.{places}f}".replace("-", "−")


def pair(p):
    return p + ("†" if p in PROXY else "‡" if p in CROSS else "§" if p == "DXY" else "")


def level(p, x):
    digits = 2 if p in ("USDKRW", "USDIDR") else 3 if p in ("USDJPY", "EURJPY", "AUDJPY",
                         "USDTWD", "DXY", "USDTHB", "USDINR") else 5 if x < 2 else 4
    return f"{x:,.{digits}f}"


def feature(r):
    return ("↑" if r.ma200 else "↓") + " " + ("H" if r.rv > 1 else "L") + " " + (
        "—" if pd.isna(r.net) else "+" if r.net > 0 else "−")


def ranking():
    rows = []
    for p, r in R.iterrows():
        resid = "—" if not r.resid_n else f"{signed(r.close_pp)} → {signed(r.resid_pp)} ({int(r.resid_n)})"
        rows.append([f"**{pair(p)}**", f"{int(r.n)} / {n(r.test_other_n)}", f"**{signed(r.floor_pp)}**",
                     signed(r.excess_pp), f"{signed(r.early)} ({int(r.early_n)}) / {signed(r.late)} ({int(r.late_n)})",
                     resid, f"{int(r.L_end)}/{int(r.n)} · {r.L_end_pct:.0f}%",
                     f"{signed(r.median_pct,2)} / {r.adverse_pct:.2f}", f"{r.p:.3f} / {r.q:.3f} **{r.grade}**",
                     signed(r.cost_pct,3), level(p,r.level), feature(r), f"{int(r.nearest_L)}/{int(r.nearest_H)}"])
    return table(["Pair", "n T / B", "Min", "Δ", "Early / late (n)", "Close → ex-DXY (n)",
                  "Ends L", "Med / adverse %", "p / q", "Cost %", "23 Dec", "State", "5 L/H"], rows)


def touches(unit):
    rows = []
    levels = ([.5, 1, 1.5, 2] if unit == "pct" else [.5, 1, 1.5])
    for p in R.index:
        entries = []
        for w in ["W1", "W2"]:
            f = T.loc[(p,w,unit,1)]
            row = [f"{w} · {int(f.turn_n)}/{n(f.other_n)}"]
            for k in levels:
                q = T.loc[(p,w,unit,k)]
                row.append(f"**{q.turn_L_pct:.1f}/{q.turn_H_pct:.1f}** · {q.other_L_pct:.1f}/{q.other_H_pct:.1f}")
            if unit == "EM":
                g = W.loc[(p,w,"2005-25")]
                row.extend([signed(f.excess_pp),
                            "/".join(str(int(g[x])) for x in ("first_L","first_H","tie","neither")),
                            f"{signed(g.mean_pct,2)}/{signed(g.median_pct,2)}/{g.adverse_pct:.2f}"])
            entries.append(row)
        rows.append([pair(p)] + [SEP.join(c) for c in zip(*entries)])
    return table(["Pair", "Window · n T/B"] + [f"{v:g}%" if unit == "pct" else f"{v:g} EM" for v in levels] +
                 ([] if unit == "pct" else ["Δ pp", "First L/H/tie/none", "Mean/med/adverse %"]), rows)


def ref(x):
    if x >= .1:
        return f"{x:.2f}"
    if x >= .001:
        return f"{x:.4f}"
    return f"{x:.2e}".replace("e-0", "e−").replace("e-", "e−")


def walk():
    rows = []
    for p, g in WALK.groupby("asset", sort=False):
        q = g.iloc[0]
        row = [pair(p), int(q.n), f"{q.annual_rv_pct:.3f} / {q.em_pct:.3f}"]
        for v in g.itertuples():
            row.append(f"**{v.L_pct:.1f}/{v.H_pct:.1f}** · {ref(v.walk_per_side_pct)}")
        rows.append(row)
    return table(["Pair", "n turns", "RV20 / W2 EM %", "1% barrier", "1.5% barrier", "2% barrier"], rows)


def presample(p, kind):
    k = (p, "W1", "1990-04 " + kind)
    if k not in W.index:
        return "—"
    q = W.loc[k]
    return f"{signed(q.excess_pp)} ({int(q.scaled_n)}/{n(q.scaled_other_n)})"


# Each sentence refers to W1 unless it names a separate leg. The row supplies
# its test, denominator, pre-sample, grade and deletion result.
inr = R.loc["USDINR"]
NOTES = {
    "USDCNH": "Passes. Only four early turns. All five nearest hit L at 1 EM, just one at 1%. The late gap is still +52.2 pp (n=11).",
    "USDNOK": "Largest minimum gap in G10, but q=0.109 misses. Only 9/21 end lower. L/H is 7/0 through 31 Dec and 9/9 in January (n=21 each).",
    "USDTWD": "13/17 L hits look strong. Ordinary starts already favour L by 26.6 pp (n=3,113) and q=0.109. Above the 200-day mean, Δ is −0.6 pp (n=8). Four of five neighbours hit L.",
    "USDIDR": "The +45.5 pp residual (n=16) survives the hedge. q=0.131 misses and the range screen loses five of 21 turns. Four of five neighbours hit L.",
    "USDKRW": "15/18 hit 1% lower, but p=0.117 at 1 EM. The gap is +52.4 pp through 31 Dec (n=19) and −20.5 in January (n=18). All five neighbours hit L.",
    "USDSGD": "Both halves exceed +27 pp (n=10/11), but q=0.131. Above the 200-day mean, Δ slips to −1.7 pp (n=9). Low RV still gives +52.2 (n=9).",
    "USDINR": (f"Early {signed(inr.early)} pp (n={int(inr.early_n)}) falls to {signed(inr.late)} (n={int(inr.late_n)}), "
               f"q={inr.q:.3f}. Below the 200-day mean the gap is {signed(inr.ma200_same_excess_pp)} pp "
               f"(n={int(inr.ma200_same_n)})."),
    "USDSEK": "Passes. Ex-DXY keeps +13.6 pp (n=21). The 24–31 Dec gap of +54.4 flips to −26.9 in January (n=21 each). Just 10/21 finish lower.",
    "AUDUSD": "17/21 hit 1% L. The late gap falls to +11.6 pp (n=11), q=0.131. Today’s high-RV bucket gives −10.6 (n=8), despite +43.0 ex-DXY (n=21).",
    "USDJPY": "Both halves lean L (n=10/11), but p=0.249 and both earlier samples point H. Prior DXY strength still gives +44.6 pp (n=9).",
    "EURCHF": "EUR ended lower 14/21 times. p=0.229 and the early range check turns negative. The +19.6 pp residual (n=21) favours CHF.",
    "GBPUSD": "14/21 hit 1% L. p=0.258 and deleting two years leaves little. The median still favours GBP by 0.40% (n=21).",
    "EURGBP": "EUR fell 1% in 9/21 turns, but first touches split 6/6 at 1 EM (n=21), p=0.335. EUR still ended lower in 13/21.",
    "NZDUSD": "15/21 ended L. The late gap shrinks to +2.5 pp (n=11), p=0.130. Ex-DXY retains +24.1 pp (n=21).",
    "USDMYR": "Late +41.2 pp (n=9) rests on early +0.3 (n=9), p=0.152. Today’s above-mean bucket is −10.2 (n=9), despite +38.3 ex-DXY (n=18).",
    "USDCAD": "Late +22.7 pp (n=11), but the early gap is zero (n=10), p=0.216. No L among five neighbours. The older close-only sample favours CAD.",
    "EURJPY": "EUR ended lower 13/21 times, but touches tie 7/7 (n=21) and both halves trail normal (n=10/11). Only the +14.8 pp residual (n=21) supports L.",
    "USDTHB": "Late +36.1 pp (n=11) reverses early −6.4 (n=9), p=0.189. The low-volatility bucket still gives +21.2 pp (n=11).",
    "EURUSD": "1% touches tie 13/13 (n=21). The +33.1 pp gap through 31 Dec reverses to −57.5 in January (n=21 each). Ex-DXY is negative. The earlier range gap favours EUR (n=6).",
    "USDCHF": "Late +31.5 pp (n=11) reverses early −13.1 (n=10). The 24 Dec–8 Jan gap is −4.3 pp (n=21). W1 still has 10/21 L-first outcomes.",
    "AUDNZD": "Early AUD-down +27.2 pp (n=10) flips to −16.7 (n=11). Both the residual and deletion checks fail. Six of 21 touch L first against four H.",
    "AUDJPY": "AUD ends lower just 8/21 times and the test favours H in both halves (n=10/11). The small +1.3 pp residual (n=21) offers little support.",
    "DXY": "p=0.097 before adjustment, q=0.248 after it. December gives +33.5 pp then January −43.0 (n=21 each). The index still shows the shared December move.",
}


def checks():
    rows = []
    for p,r in R.iterrows():
        dropped = "/".join(r.removed.split(","))
        rows.append([pair(p), f"{dropped} → {signed(r.drop_pp)} ({int(r.drop_n)})",
                     presample(p, "range"), presample(p, "close"), NOTES[p]])
    t = table(["Pair", "Removed → Δ (n)", "1990–04 ranges (T/B)", "1990–04 closes (T/B)",
               "What held up and what failed"], rows)
    t[1] = "| --- | ---: | ---: | ---: | --- |"
    return t


def records():
    out = []
    for p, r in R.iterrows():
        f = T.loc[(p,"W1","EM",1)]
        alias = "base" if p in CROSS else "USD"
        caveat = "Some 2005–25 turns were seen in D10. Overlapping controls. "
        if p in PROXY:
            caveat += ("Fed noon" if p == "USDTWD" else "ECB reference") + " marks and asynchronous Yahoo ranges. "
        if p == "DXY":
            caveat += "Index daily proxy, no self-hedge. "
        elif p in CROSS:
            caveat += "Cross control, no direct USD direction. "
        else:
            caveat += f"Closing residual gap {signed(r.resid_pp)} pp on {int(r.resid_n)} turns. "
        caveat += f"After two best years removed {signed(r.drop_pp)} pp (n={int(r.drop_n)})."
        out.append(dict(topic=f"D10b | {p} year-turn touches",
                        headline=(f"{p}, 23 Dec close to 8 Jan close, 2005–25 starts. {alias} lower/higher "
                                  f"at 1 EM in {int(r.L_n)}/{int(r.n)} and {int(r.H_n)}/{int(r.n)}. "
                                  f"Excess gap {signed(r.excess_pp)} pp, p={r.p:.3f}, BH q={r.q:.3f}."),
                        n=int(r.n), base_rate=(f"All {int(f.other_n):,} other starts of equal length in eligible years. "
                                               f"L {f.other_L_pct:.1f}%, H {f.other_H_pct:.1f}%."),
                        caveat=caveat, assets=[p], as_of="2026-12-23", grade=r.grade,
                        why_rejected=NOTES[p] if r.grade != "A" else "Passed all three frozen checks. " + NOTES[p][8:]))
    (ROOT / "codex_research.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")


def context():
    lines = ["# Entry state and five nearest setups | 23 December 2026",
             "",
             "## W1 · 23 Dec close to 8 Jan close · 2005–25 starts",
             "",
             "17:00 New York, weekends back to Friday. † KRW, INR, IDR and MYR use ECB fix proxies. TWD uses Fed noon history and a 16:58 NY mark on 23 Dec. All five use indicative Yahoo daily ranges. § DXY is a daily index proxy. ‡ L means base lower on crosses and USD lower otherwise.",
             "",
             "Each cell shows **the current state**, then the same-state excess lower-minus-higher touch gap at one expected move in pp and **turns / ordinary starts**. Compare each split separately. The four conditions have different histories and do not define a joint forecast. [Both sides of every split](splits.csv) · [Exact current mapping](state_map.csv).",
             "",
             "USD month uses 21-session DXY, with the prior US close at early fixes. The 200-session comparison uses the printed quote. RV20 is the ratio to the preceding 252 readings’ median. CFTC shows net leveraged contracts for the non-USD currency, the cross base or DXY itself. Each available snapshot is dated 21 Dec and released 23 Dec. A dash means no timely contract.",
             ""]
    rows, setups = [], []
    for p,r in R.iterrows():
        cells = []
        for k in ["usd21","ma200","rv","net"]:
            m = MAP.loc[(p,k)]
            if m.bucket == "unavailable":
                cells.append("—")
                continue
            v = {"usd21": signed(r.usd21,2)+"%", "ma200": ("Above " if r.ma200 else "Below ")+level(p,r.mean200),
                 "rv":f"{r.rv:.3f}×", "net":f"{r.net:+,.0f}" if pd.notna(r.net) else ""}[k]
            cells.append(f"{v}<br>**{signed(m.same_excess_pp)}** ({int(m.same_n)}/{n(m.same_scaled_other_n)})")
        rows.append([pair(p), f"{level(p,r.level)}<br>{r.clock}", *cells])
        near = NEAR[NEAR.asset.eq(p)].sort_values("rank")
        row = [pair(p)]
        for v in near.itertuples():
            hits = ("L" if v.L >= v.em-1e-10 else "") + ("H" if v.H >= v.em-1e-10 else "")
            row.append(f"**{v.start_year}** · {v.distance:.2f}<br>{hits or '—'} · {signed(v.ret,2)}%")
        setups.append(row)
    lines += table(["Pair","Mark (n=1)","USD month","200-day mean","RV20 / median","Leveraged net"], rows)
    lines += ["", "## Five closest W1 starts to 23 Dec 2026 · 23 Dec close to 8 Jan close", "",
              "Each cell gives the start year, D10 distance, 1 EM touch side(s) and signed end return. Positive means USD up or cross base up. A dash means neither touched. n=5 per row. Matches can overlap across pairs. [Dates, states, distances and paths](nearest.csv) · [All entry marks](targets.csv).",
              "",
              "Distance uses D10’s five equally weighted groups of price momentum, moving averages, US two-year yield changes, released positioning and volatility/DXY. Within each group use the mean squared standardized gap, then take the square root of the average across groups. A missing observation costs one squared unit. Omit unavailable target fields and constants. Require at least three groups. Break ties in favour of the more recent setup.",
              ""]
    lines += table(["Pair", "1", "2", "3", "4", "5"], setups)
    lines += ["", "## Carry proxy · 24 Dec 2026 close to 8 Jan 2027 close", "",
              "Each cost uses one public annualized rate per currency and 15/365. Positive means paying to be short USD, or short the base for a cross. No holiday value-date adjustment, turn premium, basis, NDF points or dealing spread. DXY has no single funding pair. [Rate observations and source URLs](rates.csv).",
              "", "Rates are the last observed inputs by 23 Dec, with staleness in calendar days. CNH uses the onshore policy series. Singapore and Taiwan use unsecured overnight rates. A stale observation need not imply a rate change.", ""]
    rates = read("rates")
    lines += table(["Currency","Observation", "Stale by (days)", "Annual rate %", "Public source · n=1 each"],
                   [[q.currency,q.date,q.age_days_at_23_dec,f"{q.annual_pct:.4f}",f"[{q.description}]({q.source_url})"]
                    for q in rates.itertuples()])
    (D / "context.md").write_text("\n".join(lines)+"\n")


def make():
    assert list(R.index[:3]) == ["USDCNH", "USDNOK", "USDTWD"]
    assert set(R.index) == set(NOTES)
    assert set(R.index[R.BH10]) == {"USDCNH","USDSEK"}
    def pooled(names):
        cells = [T.loc[(p,"W1","pct",1)] for p in names]
        return {k: int(sum(getattr(v, k) for v in cells)) for k in
                ("turn_L","turn_H","turn_n","other_L","other_H","other_n")}
    g, a = pooled(G10), pooled(ASIA6)
    # Keep the five headline findings tied to the saved counts and session calendar.
    one_pct = T.xs(("W1","pct",1),level=("window","unit","barrier")).loc[G10]
    assert (one_pct.turn_L > one_pct.turn_H).sum() == 8
    assert one_pct.at["EURUSD","turn_L"] == one_pct.at["EURUSD","turn_H"]
    assert all(W.loc[(p,"Dec24","2005-25"),"excess_pp"] > 0 for p in G10)
    assert sum(W.loc[(p,"Jan","2005-25"),"excess_pp"] < 0 for p in G10) == 5
    for w, lower, higher in [("W1",11,2), ("W2",10,2)]:
        row = T.loc[("USDCNH",w,"EM",1)]
        assert (row.turn_n,row.turn_L,row.turn_H) == (15,lower,higher)
    assert T.at[("USDCNH","W2","pct",1),"turn_L"] == 5
    assert (NEAR.loc[NEAR.asset=="USDCNH","L"] >= 1-1e-10).sum() == 1
    assert round(1/WALK.at[0,"em_pct"],2) == 3.52
    assert [R.at[p,"net"] for p in ("DXY","EURUSD")] == [5893,-80125]
    q, fact = DIAG["null"], DIAG["factor"]
    survivors = R.groupby("region").survives.sum()
    lines = [
        "# D10b · The dollar over the year turn | 24 Dec 2026",
        f"- **Yes for eight of nine G10 pairs. EUR tied.** From 23 Dec close to 8 Jan close, 2005–25 starts, USD touched 1% lower in {g['turn_L']}/{g['turn_n']} pair-years and higher in {g['turn_H']}/{g['turn_n']} ({100*g['turn_L']/g['turn_n']:.1f}% vs {100*g['turn_H']/g['turn_n']:.1f}%). Ordinary starts ran {100*g['other_L']/g['other_n']:.1f}% vs {100*g['other_H']/g['other_n']:.1f}% (n={g['other_n']:,}).",
        f"- **The original six Asian pairs show more asymmetry.** On 23 Dec–8 Jan, 1% lower/higher hits were {a['turn_L']}/{a['turn_H']} in {a['turn_n']} pair-years. At one expected move (EM) their median excess gap was {R.loc[ASIA6,'excess_pp'].median():.1f} pp across six pairs vs {R.loc[G10,'excess_pp'].median():.1f} across nine G10.",
        f"- **The pattern extends beyond Asia. CNH retains almost all its gap after DXY.** On 23 Dec–8 Jan, DXY’s 1 EM excess gap is +19.8 pp (n=21). The first component of turn returns explains {fact['pc1_pct']:.1f}% across {fact['n_pairs']} pairs, with an effective count of {fact['effective']:.2f} over only {fact['n_years']} common years. CNH’s closing gap moves from +41.2 to +40.1 pp after DXY (n=14).",
        "- **USDCNH is cleanest.** At 1 EM, 11 lower vs 2 higher in 15 turns from 23 Dec, 10 vs 2 from 24 Dec, both to 8 Jan. The best-of-23 p is 0.006. Just 5/15 reached 1% lower from 24 Dec.",
        "- **USDNOK ranks first in G10. Only USDSEK clears BH among G10.** USD ended lower just 9/21 and 10/21 times respectively on 23 Dec–8 Jan. All nine G10 gaps favour USD lower on 24–31 Dec. Five reverse on 31 Dec–8 Jan (21 turns each).",
        "",
        "## Suitability · W1, 23 Dec close → 8 Jan close · 2005–25 starts",
        "17:00 New York. Roll weekends back to Friday. Count subsequent sessions through exit. **L/H** means USD lower/higher. A rise in EURUSD, GBPUSD, AUDUSD or NZDUSD counts as L. ‡ Cross controls use base lower/higher. Positive returns mean USD or cross base up. † ECB fixes for KRW/IDR/INR/MYR and Fed noon history for TWD, all with asynchronous Yahoo ranges. § Daily index proxy.",
        "",
        "**Δ** is L minus H at 1 expected move (EM), less the same gap on all other complete starts in those years with that session count, in pp. T/B = turns / other starts. **Min** ranks the smallest of full Δ, early (2005–14), late (2015–25) and ex-DXY. Close → ex-DXY compares matched closing paths before and after the hedge. DXY cannot hedge itself.",
        "",
        "Med / adverse gives median end return and median worst move against short USD. **Cost** approximates 24 Dec 2026 → 8 Jan 2027 carry for short USD or short the cross base, positive paid. [Public rates, dates and staleness](code/rates.csv) use 15/365 without basis. CNH uses onshore policy. INR is stale by 65 days.",
        "",
        "**23 Dec 2026** shows one mark per row. **State** gives quote above/below its 200-day mean (↑/↓), RV20 above/below its prior-year median (H/L) and released leveraged net sign (+/−/— unavailable). DXY was up over the prior month at all cuts. **5 L/H** counts 1 EM hits in the five nearest turns. [Current state, split outcomes and five setups per pair](code/context.md) · [Full ranking](code/ranking.csv).",
        f"- **All four gaps are positive** for {survivors['G10']}/9 G10, {survivors['Asia']}/8 Asian pairs and {survivors['cross']}/5 crosses. Only CNH and SEK also clear the 10% Benjamini–Hochberg (BH) cutoff across 23 series.",
        "",
        *ranking(), "",
        "![W1 excess directional gaps across 17 bilaterals](charts/checks.png)", "",
        "## Touch probabilities · W1 (23 Dec → 8 Jan) and W2 (24 Dec → 8 Jan) · 2005–25 starts",
        "**Close to close, NY 17:00 except † and §. W1 on top, W2 below.** W1 has 8–11 following sessions and W2 has 8–10. Weekend rolls make the starts identical in 7/21 calendar years. Cells show **turn L/H** · ordinary L/H in %. Both sides may hit. Each row gives the two denominators per window. Controls overlap. [Integer counts at every barrier](code/touches.csv) · [Entry and exit dates, exclusions](code/coverage.csv).",
        "",
        "### Fixed distance from entry in the printed quote",
        *touches("pct"), "",
        "### Volatility scaled · W1 (23 Dec → 8 Jan) and W2 (24 Dec → 8 Jan)",
        "EM = sample SD of 20 daily log returns through entry × √sessions. Each control uses its own EM. Δ and first side refer to 1 EM. A tie means both first hit on the same bar. Mean/median/adverse are percentages. [All windows and end returns](code/windows.csv) · [Individual paths](code/events.csv).",
        "", *touches("EM"), "",
        "### W2, 24 Dec close → 8 Jan close · historical vs driftless walk",
        "**Historical L/H %** · continuous arithmetic walk % per side. History uses 2005–25 starts. The 24 Dec 2026 → 8 Jan 2027 reference holds 23 Dec RV20 (20 returns) fixed for nine sessions. The first-passage probability is 2Φ(−distance/EM). [Inputs and full precision](code/walk.csv).",
        "", *walk(), "",
        "For 24 Dec 2026 → 8 Jan 2027, CNH’s 1% barrier is 3.52 expected moves at 23 Dec RV20. The historical pool includes very different vol regimes. All five nearest **23 Dec → 8 Jan** setups touched 1 EM lower. Only one reached 1% lower. The walk omits jumps and volatility changes. TWD’s range feed also shows a large ordinary downside bias.",
        "",
        "### Timing · 23 or 24 Dec close → 31 Dec close, then first January session → 8 Jan close",
        "January includes the first session from the final December close. Reset both the starting level and EM on each leg. Different samples and barriers make the gaps non-additive. [All splits](code/splits.csv) · [One-EM state comparisons](code/state_map.csv).",
        "",
        "![December and January excess gaps on all 23 series with sample sizes](charts/timing.png)", "",
        "## Null and common factor · W1, 23 Dec close → 8 Jan close · 2005–25 starts",
        f"- [Frozen rules](rules.md) preceded the run. In each of {q['draws']:,} draws, all eligible pairs share one shifted date per year ({q['common_min']}–{q['common_max']} common dates). Reassign all other dates to the comparator. {q['max_ge']:,} maxima matched or beat {q['best']}’s +{q['observed_max_pp']:.1f} pp. With the plus-one correction, {q['max_ge']+1}/{q['draws']+1:,} gives **p={q['selection_p']:.3f}**. [Yearly support](code/null_support.csv) · [Scores](code/w1_scores.csv).",
        "- One-sided p and BH q across 23 series are in the ranking. **A** passes p≤0.10, q≤0.10 and both positive halves. **B** passes two, **C** is a positive scan only, **D** fails. NOK and TWD miss the cutoff at q=0.109. These grades test W1 alone. [Tests and control counts](code/tests.csv).",
        f"- The {fact['n_cross']} G10–Asia correlations average {fact['region_corr']:.2f} on the same {fact['n_years']} years. The 17-pair correlation matrix has rank at most six in that sample. PC1 can capture other factors alongside USD. Treat the PC share and effective count as imprecise. [Pairwise correlations with n](code/correlations.csv) · [Common years](code/diagnostics.json) · [PC1 loadings](code/loadings.csv).",
        "- Freeze the prior 250 matched daily log-return beta at entry. Strip the DXY move and scale by the hedge’s own 20-return volatility. Only common closes can be matched. Daily extremes need not coincide. CNH lacks a 250-day beta in 2011. [W1 residuals by pair and year](code/hedge.csv).",
        "- Leveraged funds held +5,893 DXY and −80,125 EUR futures (one CFTC snapshot per contract, 21 Dec 2026, public 23 Dec). No timely direct signal for CNH, SEK or NOK. Positioning alone cannot identify how much of this turn is priced.",
        "",
        "## Where the pattern breaks · W1, 23 Dec close → 8 Jan close",
        "D10 had already seen part of 2005–25. Treat this sample as in-sample evidence. In the first column after each pair, remove the two most favourable years and their controls. The cleaner **1990–2004** check separates actual ranges from Fed H.10 noon close-only paths. Nordic close-only gaps are small and offer little confirmation. A dash means no observations. No euro backcast. EURJPY lacks RV for one of five early range paths. All figures are 1 EM excess gaps in pp. December runs 23–31 Dec unless specified. January runs 31 Dec close → 8 Jan.",
        "", *checks(), "",
        "## Mechanisms",
        "- **Funding.** [Five published studies and episodes](prior_research.csv) document funding pressure or thin liquidity around the turn. Prefunding can move the pressure into September. None establishes a persistent USD-down sign.",
        "- **Corporate and exporter flows.** Conversion of receipts could fit the pre-31 Dec direction. No dated flow attribution here. **Story unknown.**",
        "- **Rebalancing.** [Gyntelberg et al. (2009)](https://www.bis.org/publications/working-paper-287-international-portfolio-rebalancing-and-exchange-rate-fluctuations-thailand) document equity-flow effects on THB in 2005–06 (two years). The sign depends on prior performance. For this window, **story unknown**.",
        "## Sources wanted",
        "[NBER w23170](https://www.nber.org/system/files/working_papers/w23170/w23170.pdf) returned HTTP 403. The [Fed notes index](https://www.federalreserve.gov/econres/notes/feds-notes/index.htm) returned 404. Synchronous † spot ranges, exact historical 17:00 DXY bars, early Nordic ranges and executable turn forwards remain unavailable. D10 has no PHP series. [Dated receipts](code/sources.csv) · [Reproduction, clocks and limitations](code/README.md).",
    ]
    # Headings interrupt paragraphs in GFM. Preserve spaces before tables.
    lines = [line for i, line in enumerate(lines) if line or not (
        lines[i+1].startswith("#") or
        lines[i+1].startswith(("**Δ**", "Med / adverse", "**23 Dec 2026**")))]
    for i in range(7,11):
        lines[i] = "- " + lines[i]
    assert len(lines) <= 150, len(lines)
    (ROOT / "verdict.md").write_text("\n".join(lines) + "\n")
    context()
    records()
    print(len(lines), "verdict lines")


if __name__ == "__main__":
    make()
