"""Compact, human-readable companion to the complete machine tables."""
from itertools import product
import pandas as pd
from t04_prices import OUT, UNITS, CLOSE

def matrix():
    j=pd.read_csv(OUT/"t04_joint.csv")
    lines=["# US jobs • the three numbers together","","**Up count / n and median absolute move** in the indicated units. Signs are raw prices or yields. A beat means higher payrolls, lower unemployment or higher monthly earnings than the corresponding forecast. The two flat payroll prints stay in the baselines. Totals change with observed endpoints. Treat all groups of 1–9 as THIN.",
           "","P is the last completed bar just before 08:30 New York. C0 is that session’s indicated close and C1 the next. Daily columns start at the prior close and use daily settlement proxies. They are separate estimates. A dash means no observed reaction. Ordinary means an absolute payroll gap below 50k. Each column ends with its ordinary and all-release baselines.",
           "","[Signed medians, directions, dates and Fed splits](t04_joint.csv) · [Individual paths](t04_paths.csv) · [How to read the sources and clocks](t04_notes.md)",""]
    for a in ["US2","TU","DXY","DX","USDJPY","ES","SPCFD","Gold"]:
        g=j[(j.fed=="all") & (j.asset==a)].set_index(["cell","leg"])
        names={"US2":"US two-year par yield","TU":"Two-year Treasury futures","DX":"Dollar index futures",
               "SPCFD":"S&P 500 CFD, supplementary only","ES":"E-mini S&P 500 futures",
               "Gold":"Gold, spot intraday and GC daily","DXY":"Dollar index","USDJPY":"USDJPY"}
        lines.extend([f"## {names[a]} · {UNITS[a]}", "",
                  f"January 2007 – December 2026 roster. Intraday C0 and C1 at {CLOSE[a]} New York where available. See the [coverage ledger](t04_notes.md) for shorter tapes.","",
                  "| NFP | U3 | AHE | P→09:00 | P→09:30 | P→C0 | P→C1 | Prior→C0 | Prior→C1 |",
                  "|---|---|---|---:|---:|---:|---:|---:|---:|"])
        for keys in product(["beat","miss"],["beat","inline","miss"],["beat","inline","miss"]):
            v=[]
            for leg in ("m30","m60","close","next","daily0","daily1"):
                row=g.loc[(" / ".join(keys),leg)]
                v.append(f"{row.up}/{row.n} · {row.abs_median:.3g}" if row.n else "—")
            lines.append("| "+" | ".join([*keys,*v])+" |")
        for lab in ["ordinary","all"]:
            v=[]
            for leg in ("m30","m60","close","next","daily0","daily1"):
                row=g.xs(leg,level=1).iloc[0]
                v.append(f"{int(row[lab+'_up'])}/{int(row[lab+'_n'])} · {row[lab+'_abs_median']:.3g}" if row[lab+"_n"] else "—")
            lines.append("| **"+lab+"** | any | any | "+" | ".join(v)+" |")
        lines.append("")
    (OUT/"t04_matrix.md").write_text("\n".join(lines).rstrip()+"\n")


if __name__=="__main__":
    matrix()
