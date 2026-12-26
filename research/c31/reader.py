"""Render already exported values as a Markdown index and per-line tables. No price inputs."""
from __future__ import annotations

import argparse
from pathlib import Path
import json

import pandas as pd

from .verify_inputs import HERE

LABEL = {
    "kr_foreign_kospi":"Foreign investors in KOSPI",
    "kr_foreign_kosdaq":"Foreign investors in KOSDAQ",
    "kr_retail_kospi":"Korean individuals in KOSPI",
    "kr_res_us_equity":"Korean settlements in US equities",
    "kr_inst_kospi":"Korean institutions in KOSPI",
    "tw_foreign":"Foreign investors on TWSE",
    "hk_southbound":"Mainland purchases in Hong Kong",
    "vn_foreign":"Foreign investors on HOSE",
    "ph_foreign":"Foreign investors on the PSE",
    "in_fpi_equity":"Indian FPI equity",
    "in_fpi_debt":"Indian FPI debt",
    "jp_nonres_equity":"Nonresident purchases of Japanese equities",
    "jp_nonres_bonds":"Nonresident purchases of Japanese long debt",
    "jp_res_equity":"Japanese residents buying foreign equities",
    "jp_res_bonds":"Japanese residents buying foreign long debt",
    "kr_bok_hh":"BOK overseas equity purchases by households and nonfinancial firms",
    "tw_foreign_monthly":"TWSE monthly foreign equity purchases",
    "in_fpi_equity_monthly":"NSDL monthly FPI equity",
    "in_fpi_debt_monthly":"NSDL monthly FPI debt",
    "in_rbi_fpi":"RBI monthly inward FPI",
}
NOTES = {
    "kr_foreign_kospi":"See the [paired dates](audit/matched_dates.csv) and [other side](audit/korean_accounts.csv). KRX and Nextrade are combined from 4 March 2025.",
    "kr_foreign_kosdaq":"The smaller board uses its own index. Retail and institutional buckets in the state start in 2019. The earlier foreign history extends to 2005.",
    "kr_retail_kospi":"The domestic individual bucket can identify equity absorption. It does not establish an FX conversion.",
    "kr_res_us_equity":"KSD dates are settlements. The measure narrows to 50 names from 17 November 2026. A November balancing entry is excluded from research. SPX is the reference.",
    "kr_inst_kospi":"This group includes pensions, banks and funds. Other corporations are separate. [See the four-way reconciliation](audit/korean_accounts.csv).",
    "tw_foreign":"The combined foreign series includes dealers. The available local investment trust figure explains only part of the other side. TW10 is sparse in 2026.",
    "hk_southbound":"Southbound is an equity demand measure under a peg. Some low-rank windows contain net purchases. The available HK 10-year history ends in 2023.",
    "vn_foreign":"Only six dong marks have a fresh terminal hour. No five-session FX path is continuously fresh. A flat VND quote carries little evidence of absorption.",
    "ph_foreign":"Friday publication batches several trade dates. Counts reflect distinct releases. The peso has particularly few continuously fresh 20-session windows.",
    "in_fpi_equity":"The report covers confirmed transactions, including primary issuance. Entry follows the report day. Earlier labels use the preceding NSE session.",
    "in_fpi_debt":"The matching move is the Indian 10-year yield. Verified daily debt coverage starts in 2021 and leaves no earlier-era comparison.",
    "jp_nonres_equity":"Equity and fund shares are reported together. The generic home equity measure is the Nikkei 225.",
    "jp_nonres_bonds":"The reported long debt includes more than JGBs. The reference is the Japanese government 10-year yield.",
    "jp_res_equity":"SPX represents world equity exposure imperfectly. The MOF survey does not disclose this week's destination or hedge ratio.",
    "jp_res_bonds":"US 10Y supplies the reference for all five legs. FR10 is the French TEC10 during this sample. For USD/JPY reverse the displayed yen signs.",
    "kr_bok_hh":"Allow 60 days after month-end. The category includes nonfinancial companies and destinations beyond the US. This cannot extend the daily KSD series.",
    "tw_foreign_monthly":"Allow seven days after month-end. Official turnover categories include foreign dealers. USD conversion at month-end need not equal the sum at daily FX rates.",
    "in_fpi_equity_monthly":"Group by printed custodian month, then allow seven days. Transactions near the boundary can belong to another trade month.",
    "in_fpi_debt_monthly":"The long table combines official debt categories and allows seven days. The split before 2005 is less certain. The first 23 months lack a conversion.",
    "in_rbi_fpi":"Allow 120 days. The broader inward investment series differs from NSDL equity. Nifty supplies an imperfect reference for this cross-instrument total.",
}


def fmt(v,precision=2):
    if pd.isna(v):
        return "—"
    return f"{v:+.{precision}f}".replace("-","−") if abs(v)>=.5*10**(-precision) else f"{0:.{precision}f}"


def pair(r,prior=False):
    if prior:
        a,b = r.before,r.during
    else:
        a,b = r["median"],r.normal_median
    return f"{fmt(a)} / {fmt(b)}"


def render(out):
    data=json.loads((out/"flows_stats.json").read_bytes())
    x=pd.read_csv(out/"tests.csv",low_memory=False)
    x=x[x.family.isin(["tail","monthly"]) & (x.screen=="p10")]
    cov=pd.read_csv(out/"coverage.csv").query("window==1").set_index("line")
    assert set(x.line)==set(LABEL)==set(NOTES)
    md=["# What followed on each line","",
        "**No forward comparison passed the joint 10% cut.** "
        "The median paths show what accompanied the flow and what followed it. "
        "Use [the verdict](verdict.md) for the mean differences, stability and costs.","",
        "## Latest reported flows","",
        "State built 26 December 2026 at 16:28 UTC. Each cell is **net USD bn / prior percentile**. "
        "The daily columns span 1, 5, 20 and 60 sessions. For Japan they span 1, 4, 12 and 13 reporting weeks. "
        "The [tab payload](flows_stats.json) also gives the exact signed counts, dates, case medians, ordinary medians and fractions up.",""]
    for freq,labels in [("daily","1 day | 5 days | 20 days | 60 days"),("weekly","1 week | 4 weeks | 12 weeks | 13 weeks")]:
        md += ["| Line | Through | "+labels+" |","|---|---|---:|---:|---:|---:|"]
        for key,r in data["lines"].items():
            if freq!=r["frequency"]:
                continue
            cols=[]
            for w in ([1,5,20,60] if freq=="daily" else [1,4,12,13]):
                v=r["windows"][str(w)]
                cols.append("—" if v["sum"] is None else f"{fmt(v['sum']/1000)} / {v['pct']:.1f}")
            md.append(f"| [{LABEL[key]}](#{key}) | {r['as_of']} | "+" | ".join(cols)+" |")
        md.append("")
    md += ["## Matched histories","",
        "Use the top and bottom deciles of one reporting week, or one month for the five slower sources. "
        "The history includes [validated prefixes](monthly/EXTENSIONS.md). Its ranks can differ from those in the state above. "
        "A lower tail can still contain positive amounts.","",
        "- **Before / during** are successive median moves over the flow window length, using the +5 paired sample. "
        "The two entries in this column are consecutive periods.",
        "- **+5 and +20** each show median event move / median on earlier ordinary-flow dates with similar normalized price action. "
        "Count from the first close strictly after release. The entry gap is excluded.",
        "- **Dates** gives paired release counts at +5 / +20. Fewer than ten is descriptive only. A dash means no measurement.",
        "- Prices are log %. Positive FX is local appreciation. Yields are bp, positive higher. Fees are assumed round trips in the same unit. "
        "Grades are for mean gaps at +5 / +20. The ID locates +5 in [tests.csv](tests.csv), which also holds the other windows, sides, cutoffs and horizons.","",
        "The [dated ledger](history.csv.gz) includes the currency, equity, yield and extra legs on individual dates. "
        "See [thin observations](thin.csv), [clock coverage](markets/coverage.csv) and [domestic curve coverage](rates/coverage.csv).",""]
    for key,label in LABEL.items():
        row = cov.loc[key]
        w = 5 if row.frequency=="daily" else 1
        unit = {"daily":"sessions","weekly":"reports","monthly":"months"}[row.frequency]
        md += [f'<a id="{key}"></a>',f"### {label}","",f"{row['first']} to {row['last']} · {row.sums:,} valid {unit} · "
               f"{row.gaps:,} gaps · reference **{row.reference}**","",NOTES[key],"",
               "| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |",
               "|---|---|---:|---:|---:|---:|---:|---|---|"]
        lines=x[(x.line==key)&(x.window==w)]
        for side in ["sell","buy"]:
            tail="Low" if side=="sell" else "High"
            for k,z in lines[lines.side==side].groupby("market",sort=False):
                group = z.set_index("h")
                a,b=group.loc[5],group.loc[20]
                name = k[3:] if a.asset_class=="FX" else k
                md.append(f"| {tail} | {name} {a.unit} | {a.n} / {b.n} | {pair(a,True)} | "
                          f"{pair(a)} | {pair(b)} | {a.cost:.2f} | {a.grade} / {b.grade} | {a.test_id} |")
        md += [""]
    return "\n".join(md)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=HERE)
    path=p.parse_args().out
    (path/"lines.md").write_text(render(path),encoding="utf-8")
