"""Run item 1. Inputs and replay instructions in README.md."""
from decimal import Decimal, ROUND_HALF_UP
import json

import numpy as np
import pandas as pd

from inputs import HERE, END, brent, wti, d08, receipts, costs
from analysis import LABEL, PRIMARY, COMPARISON, run, write_csv
from headlines import classify
from inference import stats
from plot import plot


def robust(ledger, news):
    rows = []
    groups = ledger[(ledger.horizon == 20) & ledger.screen.isin([PRIMARY, COMPARISON])]
    for label, frame in groups.groupby("variant"):
        full = frame[frame.split.isin(["fit", "holdout"])]
        holdout = full[full.split.eq("holdout")]
        splits = {"full": full, "fit": full[full.split.eq("fit")], "holdout": holdout,
                  "pre": frame[frame.split.eq("pre")],
                  "drop best": full.drop(full.pnl.idxmax()),
                  "holdout drop best": holdout.drop(holdout.pnl.idxmax())}
        for year in range(1990, 2030, 10):
            splits[f"{year}s"] = full[full.signal.dt.year.between(year, year+9)]
        splits["week ≤0%"] = full[full.week_pct.le(0)]
        splits["week (0,5]%"] = full[full.week_pct.gt(0) & full.week_pct.le(5)]
        splits["week >5%"] = full[full.week_pct.gt(5)]
        for trend in ["above/above", "above/below", "below/above", "below/below"]:
            splits[trend] = full[full.trend.eq(trend)]
        splits["missing trend"] = full[full.trend.isna()]
        if label == LABEL:
            flagged = full.merge(news[["signal", "wire", "eia", "expanded"]], on="signal", validate="one_to_one")
            for src in ["wire", "eia", "expanded"]:
                for flag in ["yes", "none detected", "unknown"]:
                    splits[f"{src} {flag}"] = flagged[flagged[src].eq(flag)]
        for name, cut in splits.items():
            rows.append(dict(variant=label, subset=name, **stats(cut),
                             mean_cost_scenario=cut.cost_scenario.mean()))
    result = pd.DataFrame(rows)
    write_csv(result, "robustness.csv")
    return result.set_index(["variant", "subset"])


def fmt(value, places=2, signed=True):
    if pd.isna(value):
        return "—"
    x = Decimal(str(round(value, 10))).quantize(Decimal(10)**(-places), rounding=ROUND_HALF_UP)
    return (f"{x:+.{places}f}" if signed else f"{x:.{places}f}").replace("-", "−")


def report(ledger, v, cuts, curve, fees, audit):
    v = v.set_index("variant")
    o = v.loc[LABEL]
    wti_key = "WTI_rally_narrow_20"
    comparator = "Brent_rally_flat_or_wider_20"
    w = v.loc[wti_key]
    current = ledger[ledger.variant.eq(LABEL)]
    actual = current[current.status.eq("complete")]
    today, = current[current.status.eq("pending entry")].itertuples()
    prior, start, old = curve.iloc[-2], curve.iloc[-7], curve.iloc[-23]
    assert today.signal == END and today.delivery == "2027-03" and today.run_day == 2
    assert today.trend == "below/below" and cuts.loc[(LABEL, today.trend), "n"] == 0
    assert today.expiry == pd.Timestamp("2027-01-29")
    # Show why Friday began the run and Monday was its first qualifying date.
    keys = ["front", "source", "CO1", "CO2", "CO3", "spread", "spread23"]
    check = curve[keys].copy()
    for j in range(3):
        check[f"M{j+1}_delivery"] = (check.front+j).astype(str)
    check = check.drop(columns="front")
    check["prior_week_USD"] = curve.CO1.shift(1)-curve.CO1.shift(6)
    check["prior_spread_change_USD"] = curve.spread.shift(1)-curve.spread.shift(22)
    for n in [50, 200]:
        check[f"M1_ma{n}"] = curve.CO1.rolling(n).mean()
    check = check.iloc[[-24, -23, -8, -7, -3, -2, -1]].copy()
    assert check.spread.iloc[-3] <= 2 < min(check.spread.iloc[-2:])
    assert check.prior_week_USD.iloc[-2] <= 0 < check.prior_week_USD.iloc[-1]
    assert check.prior_spread_change_USD.iloc[-1] < 0
    assert np.isclose(check.spread23.iloc[-1], 1.83)
    write_csv(check.rename_axis("date").reset_index(), "clock.csv")
    assert (start.CO1, prior.CO1, old.spread, prior.spread) == (84.77, 90.02, 2.78, 2.22)
    assert (old.name, prior.name, start.name) == tuple(pd.to_datetime(["2026-11-18", "2026-12-18", "2026-12-11"]))
    assert (o.n, w.n, v.loc[comparator, "n"]) == (9, 6, 16)
    assert len(v) == 56 and v.p_selected.notna().sum() == 48
    assert round(o.max_adverse, 2) == 27.93 and o.p_selected > .1
    assert fees["BRENT_W"]["round_trip"] == .0221
    hold = cuts.loc[(LABEL, "holdout")]
    assert np.isclose(hold["mean"], 4.73/3)
    def row(text, variant, subset):
        r = cuts.loc[(variant, subset)]
        return (f"| {text} | {int(r.n)} | {fmt(r.hit_pct, 0, False)}% | {fmt(r['median'])} | "
                f"{fmt(r['mean'])} | {fmt(r.t)} | {fmt(r.max_adverse, signed=False)} |")
    table = "\n".join(row(name, key, part) for name, key, part in [
        ("Brent fit", LABEL, "fit"), ("Brent holdout · 2026", LABEL, "holdout"),
        ("Brent full", LABEL, "full"), ("Brent less best", LABEL, "drop best"),
        ("Flat/wider · fit", comparator, "fit"), ("Flat/wider · holdout", comparator, "holdout"),
        ("Flat/wider · full", comparator, "full"),
        ("WTI · 1989", wti_key, "pre"), ("WTI fit", wti_key, "fit"),
        ("WTI holdout", wti_key, "holdout"), ("WTI full since 1990", wti_key, "full")])
    nulls = "\n".join(
        f"| {name} | {r.shuffled_rank:.1f}% | {r.p_shuffled:.3f} | {r.p_matched:.3f} | "
        f"{fmt(r.p_selected, 3, False)} |"
        for name, r in [("Brent", o), ("Brent holdout", v.loc["holdout_"+LABEL]),
                        ("Flat/wider", v.loc[comparator]), ("WTI", w)])
    text = f"""## 1. Brent · pass on the March short

**C · Two wins in three mask a USD 27.93/bbl squeeze.** April lost 19.21 at exit and June made 19.06. Exclude June and the other two holdout trades averaged −7.17. None of the nine completed Brent signals had M1 below both its 50- and 200-session means on D−1. This one does.

- **21 Dec 2026 New York close** on the NYMEX Brent Last Day proxy put February at {curve.CO1.iloc[-1]:.2f}, March at {curve.CO2.iloc[-1]:.2f} and Feb–Mar at {today.spread:.2f}, just two cents through the hurdle. The active generic already showed March. Shifting the pair to March–April gives {check.spread23.iloc[-1]:.2f} and misses the signal.
- **[Why Monday](code/i1/clock.csv).** The spread moved from {check.spread.iloc[-3]:.2f} to {prior.spread:.2f} on 18 Dec. That first day failed the lagged rally test by {abs(check.prior_week_USD.iloc[-2]):.2f}. On 21 Dec the test used the 11–18 Dec M1 rally from {start.CO1:.2f} to {prior.CO1:.2f} (+{today.week_pct:.2f}%) and a quoted spread down from {old.spread:.2f} on 18 Nov to {prior.spread:.2f} on 18 Dec. The 50- and 200-session M1 means on 18 Dec were {check.M1_ma50.iloc[-2]:.2f} and {check.M1_ma200.iloc[-2]:.2f}.
- **Execution** would mean selling March at the 22 Dec ICE settlement and covering at D+20, before its 29 Jan expiry. {curve.CO2.iloc[-1]:.2f} is the prior close. Stand down without verified ICE prices, dates and a fill, or if the official record puts the spread at 2.00 or below or changes either prior test. A subsequent recross does not stop the trade.
- **Positioning** adds squeeze risk. CFTC NYMEX Brent managed money was net +{audit['net_contracts']:,} contracts, {audit['net_pctile']:.0f}th percentile over three years, on 16 Dec (released 18 Dec, five days stale against the cutoff). Light outright longs leave room to chase a supply shock. This report covers all expiries and cannot establish ICE calendar positioning.

| Short, USD/bbl gross | n | Hit | Median | Mean | t | Worst adverse close |
|---|---:|---:|---:|---:|---:|---:|
{table}

![Brent positions from worst mark to exit, with separate paths for the three 2026 holdout trades](charts/i1.png)

**No fully executable observations.** The [ledger](code/i1/events.csv) holds D’s original M2 through any roll, using 19 close-to-close changes. One Brent signal awaits entry. Four flat/wider controls and one WTI signal overlapped an open trade in their own series. [Maximum adverse moves](code/i1/paths.csv) omit intraday extremes. The 1989 Brent history begins in August with no qualifying event. The WTI pre-sample starts in 1985. Four of its six later trades share 2026 with the Brent holdout.

| Date null | Shuffled percentile | Shuffled p | Matched p | Reselected p |
|---|---:|---:|---:|---:|
{nulls}

The nine-event mean beats both simple nulls at 10%. Repeating the choice among 48 populated oil screens and horizons removes that distinction. The 2026 holdout was already visible when the rule was chosen. [All variants and exclusions](code/i1/README.md) include the four empty cells and four separate holdout checks.

- **[Decade means](code/i1/robustness.csv)** ran +4.54 in the 1990s (1), −4.38 in the 2010s (2) and +4.29 in the 2020s (6). No trades in the 2000s. Prior weekly rallies up to 5% averaged +3.25 (7), larger ones −0.64 (2). The two rallies below the 50-session mean but above the 200 averaged +16.42. Above both means averaged −1.22 (6), above 50 only −4.00 (1).
- **[Middle East supply headlines](code/i1/headlines.csv)** appeared in all five wire-covered windows, which averaged +4.17. Separate [13 Oct 2026 metadata](https://raw.githubusercontent.com/qweeqw231/macro-news/c8fd729e81c9467f81239b790a384a9bf2165774/data/archive/2026-10-13.json) adds the October trade. The six confirmed cases (+4.29 mean) are exactly the six trades in the 2020s. The other three (−1.41) have incomplete coverage. There is no verified quiet group. EIA titles alone find one case (+19.06) and seven without a match (−0.30 mean), missing five known positives.
- **Costs** use the [2 Nov 2026 public configuration](code/i1/sources.csv) of 1¢ per side for Brent execution plus USD 1.05 per 1,000 barrels per side. At 2.21¢ round trip, the holdout mean falls to +1.55. The gross break-even is +1.58. WTI and NYMEX Brent each model 1.2¢ and USD 2.37 per side, 2.874¢ round trip. Fixed delivery incurs zero rolls. Curve convergence is in the marks. Margin funding and live settlement slippage remain unobserved.
- **[Prior research](prior_research.csv)** shows large spot–futures gaps sometimes improve forecasts. Those studies leave the timing of a short in the second delivery open. Upgrade only with fresh ICE trades that survive reselection, multiplicity and removal of the best outcome.
- **Sources wanted.** Direct ICE settlements, historical expiry and holiday files, executable quotes and fees, intraday paths and continuous supply news. The D08 reconstruction infers older rolls and uses NYMEX from 9 Sep 2026, which can miss ICE sessions. NBER papers w13249, w16974, w12076, w10595 and w15002 returned HTTP 403.
"""
    summary = dict(topic="Brent · original second delivery after a narrowing rally",
                   headline="Pass on the March Brent short. The 2026 holdout gained USD 1.58/bbl on average, with a USD 27.93 adverse close.",
                   n=int(o.n), caveat="Nine public proxy trades, no verified ICE fills. All three holdout trades were in 2026 and the selection-adjusted p was 0.855.",
                   assets=["Brent M1", "Brent M2", "WTI M2"], as_of=str(END.date()), grade="C",
                   holdout="2/3 · mean +1.58 USD/bbl gross",
                   null_rank=f"{o.shuffled_rank:.1f}% · selection p {o.p_selected:.3f}",
                   state="Proxy on · Feb–Mar 2.02, Mar 88.59 · ICE unverified",
                   pm="Pass. Worst adverse close 27.93/bbl, no prior match below both averages.")
    (HERE / "section.md").write_text(text)
    (HERE / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n")
    plot(actual)


def main():
    markets, t05_inputs, t05 = d08()
    receipts()
    fees = costs()
    p, e, b = brent(markets, t05_inputs, t05)
    q, u = wti(markets)
    ledger, results = run(p, q, e, fees)
    news = classify(ledger[ledger.variant.eq(LABEL) & ledger.status.eq("complete")])
    write_csv(news, "headlines.csv")
    write_csv(ledger, "events.csv")
    cuts = robust(ledger, news)
    report(ledger, results, cuts, p, fees, b)
    meta = {"Brent": b, "WTI": u, "cost_scenarios": fees}
    (HERE / "checks.json").write_text(json.dumps(meta, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
