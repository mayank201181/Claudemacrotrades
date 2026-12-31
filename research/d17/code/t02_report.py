"""Build the setup-by-setup reading table from the matched tests."""
from pathlib import Path
import pandas as pd

D = Path(__file__).resolve().parents[1]
CASES = D / "cases"


def data(key):
    return pd.read_csv(CASES / f"t02_{key}.csv")


def number(x):
    if pd.isna(x):
        return "—"
    return f"{x:+.1f}".replace("-0.0", "0.0").replace("-", "−")


def pair(r):
    return f"{number(r.net_bp)} / {number(r.base_net_bp)}"


def counts(r):
    return f"{r.n:,} / {r.base_n:,}"


def main():
    tests, pool, split = map(data, ["tests", "pools", "splits"])
    variants = len(tests) + len(pool)
    empty = int((tests.n == 0).sum() + (pool.n == 0).sum())
    ledgers = data("coverage").market.unique()
    rows = sum(len(data("events_" + k)) for k in ledgers)
    body = [f"""# Chart rules | the opening mark matters

**Grade C overall.** Four individual cells clear the 5% family threshold, all on the published Nikkei open. None of the two- to 63-session signals earns a mechanical allocation once the execution clock and evidence outside the discovery market are considered.

| Setup | Grade | 2–63-session interpretation |
|---|---|---|
| First pullback or rally | C | The five-session lift after a fresh 20-day high is small in equities and disappears in the transfer pool. The S&P result depends on trend. |
| Strong closes, including final-hour agreement | D | Following two bottom-decile closes short lags ordinary shorts over ten sessions across all six indices. The last-hour equity window is THIN. |
| Gaps | C | The largest lift comes from the reported cash open. Require evidence at a tradable price after the auction before taking risk. |
| NR7 then break | C for size, D for direction | Upside breaks precede smaller two-session absolute moves in every primary market. No automatic long-gamma inference. Direction barely differs from trend controls. |
| Intraday record and weak finish | D | A short on that close loses more over five sessions than a short on other new-high days. The high can occur at any point in the day under this rule. |

## Reading the comparison

The terminal date is 30 December 2026. T denotes the day containing the signal, +h its h-th subsequent session. Each result below gives the **mean net bp for signal / benchmark** and **n for signal / benchmark**. Each market has equal weight. Counts are summed market-days, which can overlap and cluster. The table shows the key next-day, same-day, one-week and two-week readings. Every requested horizon, direction and neighbour is in [market results](../cases/t02_tests.csv) and [equal-market results](../cases/t02_pools.csv).

All entries use T close unless tagged open. For TY, gold and crude outside the gap tests the entry is T+1 open, once the full-day range is known. All exits use the T+h close. A zero horizon is opening print to the same close. The gap denominator is the previous 14 sessions’ simple mean true range. Positive numbers favour the specified direction. The absolute rows show magnitude less the stated round-trip friction. They have no option premium deduction. The share of positive absolute observations only counts moves larger than friction.

| Setup and side | Exit | Equity bp | n / base n | Transfer bp | n / base n |
|---|---:|---:|---:|---:|---:|"""]
    setups = [
        ("a20x2", "First two-day pullback, 20", 5),
        ("a252x2", "First two-day pullback, 252", 5),
        ("b2x10", "Two outer-decile closes", 1),
        ("b2x10", "Two outer-decile closes", 10),
        ("b3x10", "Three outer-decile closes", 1),
        ("b3x10", "Three outer-decile closes", 5),
        ("b60", "Final hour aligns", 1),
        ("c0.5", "Open ≥0.5 ATR", 0), ("c0.5", "Open ≥0.5 ATR", 5),
        ("c1", "Open ≥1 ATR", 0), ("c1", "Open ≥1 ATR", 5),
        ("c1.5", "Open ≥1.5 ATR", 0), ("c1.5", "Open ≥1.5 ATR", 5),
        ("d7", "NR7 break", 2), ("d7", "NR7 break", 5),
        ("e25", "20-day high, weak close", 5),
    ]
    for rule, desc, h in setups:
        frame = pool[(pool.rule == rule) & (pool.h == h)]
        for (side, question), cells in frame.groupby(["side", "question"]):
            r, q = cells.sort_values("universe").itertuples(index=False)
            assert r.universe == "index" and q.universe == "transfer"
            suffix = " absolute" if question == "abs" else ""
            tag = lambda z: " THIN" if z.thin_markets > 0 else ""
            body.append(f"| {desc}, {side}{suffix} | T+{h} | {pair(r)} | {counts(r)}{tag(r)} "
                        f"| {pair(q)} | {counts(q)}{tag(q)} |")
    body.append("""
THIN on a pooled row means at least one constituent has fewer than ten disjoint windows or ten signal-bearing calendar half-years. Empty component cells receive no weight. Market counts, positive excess breadth, raw and adjusted p-values are explicit in the pooled CSV. Transfer covers EURUSD, USDJPY, AUDUSD, US ten-year note futures, gold and WTI. Primary markets are the S&P 500, Nasdaq 100, Nikkei 225, KOSPI, Hang Seng and DAX.

## Qualification and negative controls

- **First pullback.** Each side arms independently at a strict closing record versus the previous 19 or 251 closes. It fires once, on the first subsequent strict breach of the previous two bars’ lows or highs. Another extreme refreshes the arm. Missing required bars clear the arm. The three-bar threshold is the neighbour.
- **Closes.** Each of two or three consecutive valid closes lies in the top or bottom 10% of its own high–low range. The 15% band is the neighbour. Runs overlap. Final-hour agreement is a separate test, with the last hour moving in the same nonzero direction as open to close.
- **Opening gaps.** Size equals the absolute open versus previous close divided by prior ATR. Only prior information conditions the comparison. Use ES and NQ in place of asynchronous US opening levels. Other cash gaps use published index opens. Non-US index prints can also reflect staggered constituent opens. For FX use listed 6E, reciprocal 6J and 6A front series. Reciprocal 6J preserves the USDJPY quote direction, an approximation to the underlying contract return. TY, gold and crude use ZN, GC and CL fronts. Continuous front series can include roll jumps. Size thresholds nest.
- **NR7.** The prior bar must be strictly narrower than its six predecessors. Only a close outside that prior range on the very next session qualifies. NR6 uses five predecessors. Record signed continuation and absolute moves separately. The signed direction does not determine the sign of the absolute effect.
- **Weak finish.** A strict intraday high versus the preceding 19 highs, then a close in the bottom 25% of that day’s range. The short comparator is the other new-high days. The neighbour is 20%. No inference about the timestamp of that high.
- **Base.** Within each market, setup and horizon, benchmark dates are eligible non-signals of either direction. Reweight their means and net hit rates to the signal’s joint 50/200-day trend frequencies. For the weak finish these dates must themselves make a new high. A group with no matched control cannot enter the estimate. Recompute weights inside every [split](../cases/t02_splits.csv). The n column counts matched events. The trigger, unpriced, unknown trend and unmatched columns reconcile missing cases. A return must have all intervening closes. A positive hit means net bp strictly above zero.
- **Costs.** Round trip in bp is 5 for equities and gold, 2 for FX and rates, 10 for WTI. These assumptions apply to ordinary dates too. They cancel in mean excess within a setup. The sign and absolute tables use simple percentage moves. There is no financing, roll repair, option carry or impact model.
- **Timing.** Cash and FX use the signal close, with the opening gap measured from its reported open for the requested same-day test. The latter is an idealised mark at which a gap becomes observable. Full-range ZN, GC and CL enter at the next open because settlement can precede the end of the measured range. This is the timing exception to the freeze. Every exit is the close h sessions after the signal date. A close-triggered rule ends at that same offset. The prior US VIX close and the lagged policy proxy follow the [shared clock](common.md). Gaps shift the trend and other state variables to the preceding session.
- **Year-end.** A crossing window runs entry → last trading close by 31 December, then that close → scheduled exit. [Gross underlying legs](../cases/t02_turns.csv) join to events on market, symbol, clock, signal and h. Compound those raw legs before applying a side, absolute value or whole-window cost. [Leg comparisons](../cases/t02_yearlegs.csv) re-match crossing windows among themselves and charge half the round trip on each leg. Each leg uses its own starting mark. Their signed or absolute performances need not add to the full move.

## Nikkei execution audit

The cash-open result can reflect constituent timing, overnight information and an idealised opening fill. The following extra checks were **added after seeing the cash result** and included in multiplicity. Hold the half-ATR cash gap signal fixed and delay until the cash close, or use the first positive-volume hourly CME Nikkei bar starting at 10:00 Tokyo for entry and the 14:00–15:00 bar for exit on the designated Tokyo date. The latter check spans five signal-bearing half-years at most and loses days to missing holiday marks. Separately test the CME contract’s own Globex gap, a different session. Each proxy has its own controls.

| Long ≥0.5 ATR up gap, entry → T+h | h | n / base n | Net bp / base | Raw p | Adjusted p |
|---|---:|---:|---:|---:|---:|""")
    for rule, title in [("c0.5", "Cash open → cash close"), ("c0.5_close", "Cash close → cash close"),
                        ("c0.5_Tokyo", "CME 10:00 → 15:00 Tokyo, THIN"),
                        ("c0.5_globex", "Globex open → daily mark")]:
        for r in tests[(tests.market == "NKY") & (tests.rule == rule) &
                       (tests.side == "long") & tests.h.isin([0, 2, 5])].itertuples():
            body.append(f"| {title} | {r.h} | {counts(r)} | {pair(r)} | {r.p:.3g} | {r.p_adj:.3g} |")
    body.append("""
### Regime breakdown

Long Nikkei ≥0.5 ATR up gap from published open to T+2 close. All buckets are descriptive. The 50-day state precedes the 200-day state. A means above, B means at or below. Prior changes run through the prior close. Unknown trend observations cannot be matched.

| Split | Bucket | Triggers | n / base n | Net bp / base | Positive after cost / base |
|---|---|---:|---:|---:|---:|""")
    for r in split[(split.market == "NKY") & (split.rule == "c0.5") &
                   (split.side == "long") & (split.h == 2)].itertuples():
        positive = f"{r.win_pct:.1f}% / {r.base_win_pct:.1f}%" if r.n else "—"
        body.append(f"| {r.split} | {r.bucket}{' THIN' if 0 < r.n < 10 else ''} | {r.triggers} "
                    f"| {counts(r)} | {pair(r)} | {positive} |")
    body.append(f"""
## Statistical checks and failure modes

- The family contains **{variants:,} attempts**, including {len(tests):,} market and {len(pool):,} equal-market contrasts. This includes both NR questions and both individual directions, pooled absolute direction, all horizons and neighbours, the initial short-window FX hour check and 102 supplemental Nikkei execution comparisons plus 24 cash-hour archive comparisons. Keep the {empty} unestimable cells in the denominator. Empty cells include +63 on the short exact-hour index tape, no qualifying matched long ≥1.5 ATR EUR gap, and no matched WTI three-day bottom-decile short. The splits, leg diagnostics and ordinary hit rates are descriptive.
- Two-sided wild block bootstrap of the matched mean difference. Center observations on pooled trend-state means, weight the control contribution by each event-to-control count ratio, sum by calendar half-year and flip block signs. All markets share a sign for the same block, including in equal-weighted pools. Windows may still overlap across block boundaries. The method assumes approximate symmetry of block scores and weak dependence across blocks. It is unreliable for very few event-bearing blocks.
- Enumerate global-sign-equivalent draws for at most 16 nonzero blocks. Else use 65,535 draws, seed 17123102. For p ≤ .001 refine with 4,194,303 independent draws, seed 17123103, using a one-count correction. The CSV’s 95% exact binomial bounds measure Monte Carlo uncertainty only. Bonferroni uses all {variants:,} attempts. Nikkei open → same close had no two-sided exceedances in that fine run for either half-ATR direction, with an adjusted p estimate of .00070 and upper simulation bound about .00257. No pool meets .05. For NR7 upside → T+2 absolute moves the adjusted p is .0995, with a simulation interval of about .083–.116.
- **THIN.** Five WTI ≥1.5 ATR gap-down shorts earned positive net bp from open to T+21, versus 50.5% among 3,255 matched ordinary dates. They started 24 Sep 2001, 23 Sep 2008, 23 Jul and 21 Aug 2014, and 9 Mar 2020. The net mean was +1,697.8 bp vs +80.3. For that mean the block p is .000058 and adjusts to .168. Only four signal-bearing half-years, six unknown trends and one incomplete path out of 12 triggers, plus potential roll gaps, make this unusable.

## Source coverage and exceptions

- [Daily coverage](../cases/t02_coverage.csv), [eligibility by rule](../cases/t02_rule_coverage.csv) and [current signals](../cases/t02_latest.csv) complement the [daily input audit](../cases/common_close_audit.csv) and [URL receipts](../cases/common_sources.csv). All daily series and the latest usable final-hour input end 30 Dec 2026. The 30 December futures observation is an hourly session proxy. Missing live quotes were never substituted for a completed close. No raw Yahoo daily FX bars are used.
- The range must be positive with the close inside it. Early index histories include close-only periods. S&P ranges start on 2 Jan 1962. GC has 5,428 valid ranges among 6,628 sessions. Stale or malformed bars and thin historical prints limit the transfer test. Nonpositive percentage inputs break the WTI path on 20 Apr 2020. A 6J close on 17 Dec 2001 is a tenth of its reported range and is marked missing. Unclassified required closes interrupt horizons and rolling states.
- [Exact hour windows](../cases/t02_last_hour.csv) and [receipts](../cases/t02_hour_sources.csv) show 59 available equity sessions from 6 Oct 2026 for Tokyo and 7 Oct elsewhere. The last full vendor hourly bar can end 30 minutes early. Use the quarter-hour open exactly 60 minutes before the scheduled close through the daily close, including auctions. The end is 16:00 New York, 15:30 Tokyo or Seoul, 16:00 Hong Kong or 17:30 Frankfurt. US shortened days on 27 Nov and 24 Dec end at 13:00, Hong Kong on 24 Dec at noon and Frankfurt on 30 Dec at 14:00. The KOSPI intraday feed can stop at 15:00, so the final endpoint uses the separately checked daily close. Auction differences remain possible.
- **Longer cash-hour checks, THIN.** The [supplemental archives](../cases/t02_earlier_hour.csv) and [receipts](../cases/t02_earlier_hour_sources.csv) cover 156 S&P sessions from 19 May to 30 Dec 2026 (five-minute prices, both early closes, 59 overlaps agree within 0.001 bp) and 204 Nikkei sessions from 5 Jan to 1 Nov 2024 (14:00–15:00 Tokyo, before the close moved). For longs after aligned up days, close to +1 / +63 net bp vs same-trend controls were S&P +4.1 vs −21.5 (45/68) and +79.6 vs −118.6 (25/38), Nikkei +1.9 vs +3.2 (60/79) and +51.0 vs +42.5 (60/79). Two calendar half-years per market. Both signs and all horizons count under b60_archive. No duplicate contribution to the common pool.
- For futures the last hour is 16:00–17:00 New York, aligned to the 18:00 prior-evening open. Usable coverage begins 12 Aug 2024. Shortened or incomplete days without these stamps stay unknown, including 24 Dec 2026 for TY, gold and WTI. The [extra Tokyo tape](../cases/t02_tokyo_source.csv) has both marks from 13 Aug 2024, with 24–25 Dec 2026 unavailable.
- For FX, use the exact 16:00 New York minute in [pinned OANDA archives](../cases/t02_fx_hour_sources.csv) starting 3 Jan 2005 through the last usable minute on 27 Nov 2026, against the shared daily NY17 endpoint. [Missing timestamps](../cases/t02_fx_hour.csv) stay unknown. December uses the Yahoo hour ending at 17:00 on the session date. The earlier shorter Yahoo-only hour-start check from 18 Mar 2024 is retained as b60recent. Both use shared daily FX opening and closing marks. Source splices can disturb small signals.
- **Sources wanted.** A longer archive of closing-hour cash-index prices, historical executable bids and offers immediately after opening auctions, and individual deliverable futures with dated rolls. There was no additional blocked topic-specific download.

## Event files

{rows:,} trigger rows across setups, directions, neighbours and explicitly labelled execution checks. A repeated calendar date can be a distinct rule. Each file gives the signal, entry, exit dates, costs, available states and net bp. An empty return means the horizon is inapplicable, censored or interrupted. The exact denominators and failure counts appear in the tests CSV.
""")
    body.append(" · ".join(f"[{k}](../cases/t02_events_{k}.csv)" for k in ledgers))
    body.append("""
The code names use a for record window × pullback depth, b for run length × outer band or b60 for the final hour, c for the ATR threshold, d for the narrow-range window, and e for the bottom percentage. The three execution suffixes are close, Tokyo and globex. Generate the archived hour data via `t02_hour.py`, `t02_minute.py` and `t02_earlier_hour.py` if needed, then run `t02_run.py`, `t02_chart.py`, `t02_report.py` and `t02_verify.py` in the shared research environment. Rolling public intraday endpoints change with time. The dated derived hour ledgers preserve the event classifications.
""")
    (D / "notes/t02_evidence.md").write_text("\n".join(body))


if __name__ == "__main__":
    main()
