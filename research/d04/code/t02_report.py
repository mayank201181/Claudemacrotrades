"""Render the 18 December BoJ section from the checked nine-event panel."""
import json

import pandas as pd

from common import _groups, fmt, table
from t02_chart import PATH, chart
from t02_sources import BIS, CFTC, HTTP, INTERVENTIONS, OCT, POLL, QA, RECAP, REPO, WORK

C12_WEB = ("https://github.com/mayank201181/Claudemacrotrades/blob/"
           "ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/")
JGB = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
HORIZONS = "0 / +1 / +5 / +20"
FX_COL = f"USDJPY % · {HORIZONS}"
JGB_COL = f"JGB 2y bp · {HORIZONS}"


def path(row, keys, precision):
    return " / ".join(fmt(row[k], precision) for k in keys)


def reaction(rows, fx, yields):
    if rows.empty:
        return [0, "—", "—", "—"]
    moves = rows[fx + yields].median()
    return [len(rows), int(rows.fx_1_pct.gt(0).sum()), path(moves, fx, 2), path(moves, yields, 2)]


def report(hist, target, fx, yields):
    h, t = hist, target
    n = len(h)
    up = h.loc[h.fx_1_pct > 0]
    down = h.loc[h.fx_1_pct < 0]
    after = 100 * ((100 + h.fx_1_pct) / (100 + h.fx_0_pct) - 1)
    assert len(down) == 2 and after.gt(0).sum() == 6
    change = ((100 + up.fx_5_pct) / (100 + up.fx_1_pct) - 1) * 100
    modern = change.loc[up.date.ge("2024")]
    full = h.loc[h.tff_net.notna()]
    assert t.tff_net > full.tff_net.max() and full.tff_net.lt(0).all()
    assert t.tff_change < 0 and t.gross_short_change > 0
    summary = [
        ["All hikes incl. exit", *reaction(h, fx, yields)],
        ["USDJPY up over 21 closes", *reaction(h[h.fx_21d_pct > 0], fx, yields)],
        ["USDJPY down over 21 closes", *reaction(h[h.fx_21d_pct < 0], fx, yields)],
        ["Net JPY shorts grew", *reaction(h[h.tff_change < 0], fx, yields)],
        ["Net JPY shorts shrank", *reaction(h[h.tff_change > 0], fx, yields)],
        ["No public TFF", *reaction(h[h.tff_net.isna()], fx, yields)]
    ]
    split_rows = []
    conditions = list(_groups(h))
    for days, label in [(5, "1w"), (21, "1m")]:
        z = h[f"z_{days}d"]
        conditions.extend([(f"{label} z > 0", z.gt(0), z), (f"{label} z ≤ 0", z.le(0), z)])
    for label, select, values in conditions:
        size = "—" if values is None or not select.any() else fmt(values[select].median())
        split_rows.append([label, size, *reaction(h[select], fx, yields)])
    for label, select in [("Gross JPY shorts up", h.gross_short_change > 0),
                          ("Gross JPY shorts down", h.gross_short_change < 0)]:
        split_rows.append([label, fmt(h.loc[select, "gross_short_change"].median(), 0),
                           *reaction(h[select], fx, yields)])
    matches, pre, endpoints = [], [], []
    for _, r in h.sort_values("rank").iterrows():
        title = str(r.date) + (" †" if r.date == "2024-03-19" else "")
        matches.append([title, f"{r.distance:.2f}", f"{r.matched_fields}/{r.active_fields}",
                        path(r, fx, 2), path(r, yields, 1), "Yes" if r.bought else "No",
                        f"{r.mof_end:%Y-%m-%d}"])
        crosses = " / ".join("↑" if r[k] else "↓" for k in ("above_50", "above_200"))
        pre.append([title, path(r, ["fx_5d_pct", "fx_21d_pct"], 2), crosses, f"{r.rv_ratio:.2f}",
                    path(r, ["y2_5_bp", "y2_21_bp"], 1),
                    path(r, ["tff_net", "tff_change"], 0), fmt(r.gross_short_change, 0)])
        def endpoint(k):
            return " / ".join(str(r[f"{k}_{j}_date"]) for j in (1, 5, 20))
        endpoints.append([r.date, r.pre_date, endpoint("fx"), endpoint("post"),
                          "—" if pd.isna(r.tff_date) else f"{r.tff_date} / {r.tff_release}"])
    assert t.y2_date == pd.Timestamp(t.pre_date)
    marker = "[brief](../../astra_tasks/D04_daily_2026-12-18.md)"
    assert t.date == "2026-12-18" and t.above_50 and t.above_200
    assert h.bought.sum() == 0
    assert h.tff_age_days.max() == 16
    lead = (f"USDJPY rose in {len(up)}/{n} BoJ hikes since 2000 from the prior 17:00 NY close through the "
            f"first NY close after decision day (median {fmt(h.fx_1_pct.median())}%).")
    caveat = (f"Only {len(full)} hikes have public leveraged-fund positions. All six had larger net yen shorts "
              f"than {int(abs(t.tff_net)):,} contracts on {pd.Timestamp(t.tff_date):%d %b}.")
    title = "BoJ hikes and the yen"
    paragraphs = [
        f"## 2. {title}",
        (f"**I’d avoid buying yen on the hike alone.** {lead} "
         f"The {len(up)} gains averaged {fmt(up.fx_1_pct.mean())}%, the {len(down)} losses {fmt(down.fx_1_pct.mean())}%. "
         f"Starting at the decision-day close cuts the +1 median to {fmt(after.median())}% ({after.gt(0).sum()}/{n} up). "
         f"MoF bought yen in **0/{n}** windows from the day after the decision through FX +10. "
         "I’d drop the upside lean on a clear signal of a January hike."),
        (f"**18 Dec setup.** All [70 economists]({POLL}) in the 1–9 Dec Reuters poll expected 1.50%, and 47/65 saw 1.75% by end-March. The {marker} puts hike odds at ~98%. The [17 Dec one-month repo]({REPO}) "
         f"proxy gives {fmt(t.priced_bp, 1)} bp. [USDJPY]({HTTP}JPY=X?period1=1796169600&period2=1797552000&interval=1h) "
         f"closed at {t.fx_pre:.3f} on 17 Dec at 17:00 NY, {fmt(t.fx_5d_pct)}% over 5 closes and "
         f"{fmt(t.fx_21d_pct)}% over 21. [Leveraged funds]({CFTC}financial_lf121426.htm) added "
         f"{t.gross_short_change:,.0f} gross JPY shorts from [8 Dec]({CFTC}financial_lf120826.htm) to 14 Dec. "
         f"Their net of {fmt(t.tff_net, 0)} contracts remains less short than in all {len(full)} comparable cases."),
        ("Medians from the prior 17:00 NY close to decision day and +1, +5 and +20 observed closes in each market. "
         "JGBs start at the last Tokyo mark by that NY date. Each row’s n applies to both legs at all horizons."),
        table(["Pre-event state", "n", "FX up at +1", FX_COL, JGB_COL], summary),
        f"![USDJPY and JGB 2y changes from the prior mark to +1 and +5 for nine BoJ hikes]({PATH})",
        "<details>\n<summary>All nine hikes by proximity, pre-event splits, clocks and sources</summary>",
        (f"**Holding period.** Of the {len(up)} rallies to +1, {change.lt(0).sum()} lost ground from +1 to +5 "
         f"(median {fmt(change.median())}% across all {len(up)}), including {modern.lt(0).sum()}/{len(modern)} "
         "since the March 2024 exit. From the prior close to +20, the median across all nine hikes was "
         f"{fmt(h.fx_20_pct.median())}% and the mean was {fmt(h.fx_20_pct.mean())}%."),
        (f"**17 Dec pre-event close.** USDJPY was above its 50- and 200-close means. RV20 was {t.rv_20_pct:.2f}% "
         f"vs {t.rv_median_pct:.2f}% over the preceding 252 RV readings ({t.rv_ratio:.2f}×). "
         f"[JGB 2y]({JGB}jgbcme.csv) was {t.y2_level:.3f}% on {t.y2_date:%d %b}, "
         f"{fmt(t.y2_5_bp,1)} / {fmt(t.y2_21_bp,1)} bp over 5 / 21 prints. "
         "MoF released that observation at 09:30 JST on 18 Dec, after the NY close but before the decision. "
         f"JPY net changed by {fmt(t.tff_change, 0)} contracts. Midrank was {t.tff_pctile:.1f}/100 "
         f"among {int(t.tff_n)} positions over three years. The 14 Dec report was public on 16 Dec."),
        (f"**Closest first.** [C12 distance]({C12_WEB}code/neighbours.py) uses all {n} prior hikes, "
         "with run-up, trend, rates, positioning, risk and pricing weighted equally. USDJPY is in yen per dollar. "
         "Each missing input costs one squared standardized unit. The three pre-2010 decisions lack TFF, so a "
         "small distance can overstate the match. † March 2024 marks the change of policy instrument."),
        table(["Decision", "Distance", "Fields", FX_COL, JGB_COL, "MoF buy?", "Through FX +10"], matches),
        "All pre-states end at the prior close. ↑ above, ↓ at or below. LF means leveraged funds, futures only.",
        table(["Decision", "FX 5 / 21 %", "MA 50 / 200", "RV ×", "2y 5 / 21 bp", "LF net / Δ", "Δ gross shorts"], pre),
        ("**Medians by pre-state.** Move sizes are in % for the direction and ±1σ buckets. "
         "Additional z-sign rows show the median z. Yields are in bp, positions in contracts and "
         "percentiles on a 0–100 scale. All nonempty LF cells are net short. Missing positions are excluded."),
        table(["Into decision", "Pre median", "n", "FX up at +1", FX_COL, JGB_COL], split_rows),
        ("**Exact dates.** Day 0 is the decision date for both legs. The 2025 year-end reporting backlog left "
         "the prior position 16 calendar days old. Count intervening Tokyo holidays separately from FX."),
        table(["Day 0", "Both start", "FX +1 / +5 / +20", "JGB +1 / +5 / +20", "TFF as of / released"], endpoints),
        (f"**Data.** [Derived event file](code/t02_events.csv), [C12 decisions]({C12_WEB}code/asia_sources.md) and [BIS effective dates]({BIS}). "
         f"[C12’s FX archive]({C12_WEB}code/fx_sources.md) uses MT5 for the August 2000 window, "
         "then OANDA-labelled closes for subsequent hikes and 16:00–17:00 NY hourly bars for the December tail. "
         f"[MoF 2y history]({JGB}historical/jgbcme_all.csv) is dated by market observation and "
         f"[published the next business day]({QA}). [MoF daily purchases]({INTERVENTIONS}) cover September 2026. "
         f"[Zero interventions through 28 October]({OCT}) complete the last window."),
        (f"Use [TFF reports]({C12_WEB}code/tff_sources.md) available at each pre-close. "
         "The [CFTC calendar](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) "
         "shows the next report falls after the meeting. "
         f"A [17 Dec recap]({RECAP}) describes 25 bp as priced and flags same-day Japanese CPI. "
         f"The C12 proxy takes 17 Dec repo {t.price_quote_pct:.3f}% less [policy]({BIS}) "
         f"{t.price_base_pct:.2f}% dated {t.price_base_date:%d %b}, adjusted for a {t.price_basis_bp:.1f} bp "
         f"trailing flat-policy basis. It repriced {fmt(t.repricing_bp,1)} bp from 10 Dec to 17 Dec. "
         "Year-end collateral pressure can distort the spread. The precise odds remain unverified."),
        "</details>"
    ]
    (WORK / "section.md").write_text("\n\n".join(paragraphs) + "\n")
    digest = dict(topic=title, headline=lead, n=n, caveat=caveat, assets=["USDJPY", "JGB 2y"],
                  as_of=t.pre_date)
    (WORK / "digest.json").write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n")
    (WORK / "wanted.md").write_text(
        "- **BoJ** · A 17 Dec meeting-specific TONA OIS quote to verify the brief’s ~98% and comparable "
        "pre-2010 leveraged-fund positions. The public TFF reports began in July 2010.\n")
    chart(h, t)
