"""Reformat fixed primary rows for readers. No estimation or new tests."""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
TITLES = {
    "pooled":"All names", "growth":"Growth", "inflation":"Inflation",
    "central_bank":"Central bank", "term_premium":"Term premium", "risk_aversion":"Risk aversion",
    "dollar_funding":"Dollar funding", "energy_supply":"Energy supply", "china":"China",
    "ai_chips":"AI and chips",
}


def signed(x):
    return "0.000" if abs(x) < .0005 else f"{x:+.3f}"


def paired(row, era):
    def leg(prefix):
        return f"{signed(row[era + prefix + 'net'])} ({row[era + prefix + 'cost']:.3f})"
    n = int(row[era + "_n"])
    if not n:
        return ["0", "—", "—", "—"]
    return [str(n), leg("_"), leg("_ctrl_"), signed(row[era + "_edge"])]


def build(df):
    """Reader view of all 510 continuation and receiver comparisons."""
    lines = [
        "# What followed each name",
        "",
        " · ".join(f"[{v}](#{v.lower().replace(' ', '-')})" for v in TITLES.values()),
        "",
        "Each return is **net (round trip)** in the receiving market’s initial normal days. Add the cost back to get gross. "
        "Gap subtracts the matched net from the named net. The first block is 2000–18 and the second is 2019–24 December 2026. "
        "A positive gap can coexist with a loss. Counts are matched start dates, with equal weight for each date.",
        "",
        "Leader means continuation. Other rows use the [preassigned directions](frozen.md) on both dates. "
        "For example, positive USDKRW performance on a risk-off day means the won weakened. "
        "The comparison date had a different name and a similar move in the original leader. "
        "Only a market below one normal day in absolute value could count as a laggard.",
        "",
        "**These paths start at the local mark.** Part of the move can precede the evening signal. "
        "Use [tests.csv](tests.csv) for next-close starts and Asian cash opens, [thin.csv](thin.csv) for 3–9 dates "
        "and the [verdict](verdict.md) for interpretation. A grade applies to the local mark only. "
        "The q column is the early multiple-testing adjustment across all six questions. A dash means no matched pair.",
        "",
    ]
    for kind, title in TITLES.items():
        part = df[(df.family == 3) & (df.kind == kind)]
        assert len(part) == 51
        lines.extend([f"## {title}", "",
                      "|Market|Sessions|Early n|Net (cost)|Match (cost)|Gap|Later n|Net (cost)|Match (cost)|Gap|Early q|Grade|",
                      "|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--:|"])
        for ticker, rows in part.groupby("target", sort=False):
            label = {"leader":"Leader", "Asian_FX":"Asia FX"}.get(ticker, ticker)
            for _, r in rows.sort_values("h").iterrows():
                fields = [label, str(int(r.h)), *paired(r,"early"), *paired(r,"late"),
                          f"{r.early_q:.4f}", r.grade]
                lines.append("|" + "|".join(fields) + "|")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    (HERE / "by_name.md").write_text(build(pd.read_csv(HERE / "tests.csv")))
