"""Regenerate the numerical appendices at the end of verdict.md."""
from pathlib import Path

import numpy as np
import pandas as pd

from lean_engine import KEY
from update_week import SPECS

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
START = "<!-- generated evidence tables -->"
LABELS = {
    "jp_ip": ("JP IP", "Plans", "Exports", "Flash"),
    "jp_retail": ("JP sales", "Households", "Confidence", "Chains"),
    "cn_mfg": ("CN mfg", "Activity", "Transport + Korea", "Calendar"),
    "cn_nonmfg": ("CN non-mfg", "Activity", "Transport + Korea", "Calendar"),
    "us_chicago": ("Chicago", "NY + Philly", "Changes", "Levels, late"),
    "us_claims": ("Claims", "Week", "State breadth", "ADP"),
    "kr_exports": ("KR exports", "Day 20", "Workdays", "Export prices"),
    "kr_cpi": ("KR CPI", "Base roll", "KRW Brent", "Won"),
    "in_iip": ("IN IIP", "Core", "Momentum", "Diwali"),
    "us_dallas": ("Dallas", "NY + Philly", "Levels", "Changes"),
    "us_goods": ("US goods", "Import prices", "Retail", "Broad trade"),
}
ASSETS = {
    "jp":[("JPY","60m"),("JGB","close")],
    "cn":[("AUD","60m"),("CNH","60m"),("Copper CFD","60m"),("Copper","close"),("HSCEI","close")],
    "us":[("TY","60m"),("DX","60m"),("US10Y","close"),("DXY","close")],
    "kr":[("KRW","60m"),("KRW","close"),("KRW","noon NY"),("KOSPI","close")],
    "in":[("INR","15:30 IST"),("INR","noon NY"),("Nifty","close")],
}


def fmt(x, digits=3, sign=False):
    if pd.isna(x):
        return "—"
    if round(x,digits)==0:
        return "0"
    f = format(x, ("+" if sign else "")+f".{digits}f")
    if "." in f:
        f = f.rstrip("0").rstrip(".")
    return f.replace("-","−")


def ratio(hits, n):
    return f"{int(hits)}/{int(n)}" if n else "—"


def reason(x):
    if x.grade=="A":
        return "**Pass**"
    if x.grade=="D":
        return "More wrong than right"
    if not x.n:
        return "Too little history"
    reasons = []
    if x.n<20 or min(x.early_n,x.late_n)<5:
        reasons.append("Thin")
    missed = [label for label,k in (("early","early_gain"),("late","late_gain"))
              if pd.notna(x[k]) and x[k]<=0]
    if missed:
        reasons.append("MAE "+("both" if len(missed)==2 else missed[0]))
    if x.q>.1:
        reasons.append("q")
    return ", ".join(reasons)


def rules():
    df = pd.read_csv(TABLES / "scorecard.csv").set_index(KEY)
    text = """
## The 33 survey rules

Each group begins with its fixed reference. **Now** is the mechanical direction at the frozen gate. A dash means no usable input, scale or current survey. **MAE** compares the survey with the corrected survey on identical eligible dates. The two halves show hits and calls in chronological order. **Big** counts correct and wrong signs on surprises at least one trailing SD from the survey. **Ex** reruns training and scoring without 2020–21. All counts include exact outcomes as non-hits.

An A needs lower MAE in both halves and q ≤ 0.10. B fails one hurdle. C is descriptive, including fewer than 20 calls or fewer than five in either half. D has more wrong signs than correct ones. “MAE early” or “MAE late” flags the failed half. “q” flags rejection at the single pooled threshold. A historical pass still has to clear today's gate and the reference rule.

| Release · input | Now | Grade | Right | MAE before → after | Early · later | Big R/W | Ex | q | Decision |
|---|---|:---:|---:|---:|---:|---:|---:|---:|---|
"""
    for rid, spec in SPECS.items():
        label, *rules = LABELS[rid]
        for i,(model,rule) in enumerate(zip(spec,rules,strict=True)):
            x = df.loc[(rid,"consensus",model["name"])]
            name = f"{label} · {rule}" if i else f"**{label} · {rule}**"
            call = x.direction if x.direction!="not tested" else "—"
            mae = f"{fmt(x.mae_before)} → {fmt(x.mae_after)}" if x.eligible else "—"
            halves = ratio(x.early_hits,x.early_n)+" · "+ratio(x.late_hits,x.late_n)
            big = f"{int(x.big_right)}/{int(x.big_wrong)}" if x.n else "—"
            row = [name,call,x.grade,ratio(x.hits,x.n),mae,halves,big,ratio(x.ex_hits,x.ex_n),
                   fmt(x.q,4),reason(x)]
            text += "| " + " | ".join(row) + " |\n"
    return text


def controls():
    d = pd.read_csv(TABLES / "scores.csv")
    s = d[(d.run=="all")&(d.part=="full")].set_index(KEY)
    text = """
### Controls and small samples

The unbiased control issues no call. Its three counts are actuals above, below and exactly on forecast. Repetition requires an adjacent surprise and passes through the same half-SD gate. The MAEs in the last column use the repeat rule's eligible set. [Same-date comparisons](tables/comparisons.csv) additionally match each model to constant directions and the repeat rule on its own call dates.

| Release | Above / below / exact | Survey MAE | Repeat correct | Survey → repeat MAE |
|---|---:|---:|---:|---:|
"""
    for rid in SPECS:
        x = s.loc[(rid,"consensus","unbiased")]
        r = s.loc[(rid,"consensus","repeat")]
        text += (f"| {LABELS[rid][0]} | {int(x.above)} / {int(x.below)} / {int(x.exact)} | "
                 f"{fmt(x.mae_base)} | {ratio(r.hits,r.n)} | {fmt(r.mae_base)} → {fmt(r.mae_adjusted)} |\n")
    text += """
- [All calls and abstentions](tables/walk.csv) include past-only probabilities, headroom and surprise scales on eligible dates. [Detailed scores](tables/scores.csv) include both halves, split years, calls-only MAE and the full non-pandemic replay. [Same calendar windows](tables/calendar_splits.csv) also hold the 2018 cutoff fixed across releases.
- [Every small subset](tables/thin_cases.csv) includes date, direction, outcome, n, hits, shuffle p and pooled q. Overlapping subsets can contain the same dates. No small survey subset passes. The two small passes are conditional on a seasonal baseline, large downside calls in Korean CPI and Dallas. Neither is a survey result.
- [All shuffle tests](tables/placebo.csv) include repeat, seasonal and revised-vintage exercises in one family. A missing test means no directional observations. [Scores by year](tables/by_year.csv) reveal concentration that two half-sample counts can hide.
"""
    return text


def markets():
    data = pd.read_csv(TABLES/"market_summary.csv")
    s = data[data.benchmark.eq("consensus")].set_index(["release","asset","horizon"])
    a = pd.read_csv(TABLES/"market_holiday.csv").set_index(["release","asset","horizon"])
    text = """
## Which releases moved markets?

**Claims moves ten-year futures. China manufacturing has a clearer first-hour signal in AUD than CNH. Japan IP and retail do not reliably move the yen on this clock.** Even on 120 IP dates without retail nearby, the yen rose 0.021% on 24 beats and 0.018% on 45 misses. All 72 AUD hours with a non-manufacturing survey also contained manufacturing. Attribution to services alone is impossible.

The first four columns of returns below are **raw signed market moves**, with counts in parentheses. Above and below require more than half a trailing SD. Near is the middle band. The matched event and ordinary columns compare **median absolute** moves at the same clock. The last column gives absolute holiday versus other moves on **all** releases, adding unquoted dates once. Holiday means 24 December through 2 January on the publisher's calendar.

Currencies are local appreciation against USD. TY ticks are 1/64, JGB ticks 0.01 point, cash US ten-year changes basis points, all others percent. DX is the dollar index future. Closes use the last completed close through the first eligible close on release day or the following calendar day. Noon NY is a separate Fed fixing. A missing window is never zero.

| Release · market | Above (n) | Below (n) | Near (n) | Ordinary (n) | Matched abs · ordinary abs | Holiday abs (n) · other abs (n) |
|---|---:|---:|---:|---:|---:|---:|
"""
    for rid in SPECS:
        for asset,horizon in ASSETS[rid[:2]]:
            key=(rid,asset,horizon)
            g = s.loc[key]
            h = a.loc[key]
            dg = 1 if asset in ("JGB","TY") else 2 if asset=="US10Y" else 3
            def value(x,n,sign=True):
                return f"{fmt(x,dg,sign)} ({int(n)})" if n else "—"
            row = [f"{LABELS[rid][0]} · {asset} {horizon}"]
            row += [value(g[tag+"_med"], g[tag+"_n"]) for tag in ("above","below","near","ordinary")]
            row += [fmt(g.matched_abs,dg)+" · "+fmt(g.ordinary_abs,dg),
                    value(h.holiday_abs,h.holiday_n,False)+" · "+value(h.other_abs,h.other_n,False)]
            text += "| " + " | ".join(row) + " |\n"
    return text


if __name__=="__main__":
    path = ROOT / "verdict.md"
    old = path.read_text()
    start = old.split(START)[0].rstrip()
    finish = old.split("<!-- end generated evidence -->")[-1].strip() if START in old else ""
    body = rules() + controls() + markets()
    out = start + "\n\n" + START + "\n" + body + "\n<!-- end generated evidence -->\n"
    path.write_text(out + ("\n"+finish+"\n" if finish else ""))
