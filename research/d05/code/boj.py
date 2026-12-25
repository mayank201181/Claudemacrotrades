"""BoJ scan. Run from research/d05 after prices.py. Optional raw checks in boj_inputs.py."""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from common import nearest, price, split, states

WORK = Path("work/boj")
C12 = Path("work/research/c12")
CUT = pd.Timestamp("2026-12-18")
OUTCOMES = ["d5", "d10", "d20"]
MARKS = pd.read_csv("code/boj_marks.csv")


def series(name):
    v = MARKS[MARKS.item == name]
    return pd.Series(v.value.to_numpy(), index=pd.to_datetime(v["at"]))


def panels():
    """C12 inventory and inputs, USDJPY quotation. Retain the 2024 transition."""
    px = price("USDJPY")
    src = pd.read_csv(C12 / "events.csv")
    h = src[(src.bank == "BoJ") & (src.action == "hike")].copy()
    decision = (series("actual_pct").iat[0] - series("previous_pct").iat[0])*100
    hikes = pd.Series([*h.delivered_bp, decision], index=pd.to_datetime([*h.date, CUT]))
    assert len(hikes) == 10 and hikes.gt(0).all()
    # D0 is observed on each Tokyo decision date. No fills, no event-day
    # return inside the subsequent +5, +10 or +20 windows.
    k = px.index.get_indexer(hikes.index)
    assert (k > 21).all() and k[-1] == len(px)-1 and (k[:-1]+20 < k[-1]).all()
    jgb = series("mof_jgb2_pct")
    z = states("USDJPY", y2=jgb).loc[px.index[k-1]].reset_index(drop=True)
    z.insert(0, "hike_bp", hikes.values)
    z.insert(0, "date", hikes.index)
    z["w_start"], z["m_start"] = px.index[k-6], px.index[k-22]
    y = jgb.index.get_indexer(z.ydate)
    assert (y >= 22).all() and z.ydate.eq(z.pre).all()
    z["y5_start"], z["y21_start"] = jgb.index[y-5], jgb.index[y-21]
    # C12 uses observation time, as above. The official MoF series is
    # published at 09:30 JST the next business day. Also show the results
    # using quotes through the previous JGB session on that convention.
    z["jgb_lag_date"] = jgb.index[y-1]
    for n in (5, 21):
        z[f"lag_y{n}_start"] = jgb.index[y-1-n]
        z[f"lag_y{n}"] = (jgb.diff(n).iloc[y-1].to_numpy()*100).round(8)
        assert (z.jgb_lag_date - z[f"lag_y{n}_start"]).dt.days.max() <= (12 if n == 5 else 40)
    z["d0_close"] = px.iloc[k].values
    z["d0"] = 100*(z.d0_close/z.level-1)
    buys = series("bought_yen_100m").index
    last = series("zero_all_intervention_from_2026-09-29_through").index.max()
    for n in [5, 10, 20]:
        j = k[:-1]+n
        assert (px.index[j] - hikes.index[:-1]).days.max() <= 2*n + 3
        z[f"d{n}_date"] = pd.Series(px.index[j])
        z[f"d{n}_close"] = pd.Series(px.iloc[j].values)
        z[f"d{n}"] = 100*(z[f"d{n}_close"]/z.d0_close-1)
    z["mof_bought_jpy_after_d0_to_d20"] = [
        "yes" if ((buys > d) & (buys <= end)).any() else "no"
        for d, end in zip(z.date[:-1], z.d20_date[:-1], strict=True)
    ] + [None]
    hist, today = z.iloc[:-1], z.iloc[-1]
    assert hist.d20_date.max() <= last and hist.d20_date.max() < today.pre
    assert not hist.date.isin(buys).any()  # also unchanged if D0 included
    assert hist.pre.dt.strftime("%Y-%m-%d").tolist() == h.fx_pre_date.tolist()
    assert hist.d5_date.dt.strftime("%Y-%m-%d").tolist() == h.fx_5_date.tolist()
    # C12 uses inverted JPYUSD and a pre-event base through +5.
    assert np.allclose(100*(hist.level/hist.d0_close-1), h.fx_0_pct, atol=1e-7)
    assert np.allclose(100*(hist.level/hist.d5_close-1), h.fx_5_pct, atol=1e-7)
    for a, b in [("y5", "y2_5_bp"), ("y21", "y2_21_bp"), ("net", "tff_net"),
                 ("pctile", "tff_pctile"), ("change", "tff_change")]:
        np.testing.assert_allclose(hist[a], h[b], rtol=1e-6, equal_nan=True)
    assert today.released == pd.Timestamp("2026-12-16")
    assert today.pre == pd.Timestamp("2026-12-17") and today[OUTCOMES].isna().all()
    ranked = nearest(hist, today, OUTCOMES, k=len(hist))
    assert len(ranked) == 9
    ranked.insert(0, "pre_rank", range(1, len(ranked)+1))
    lagged = z.assign(y5=z.lag_y5, y21=z.lag_y21)
    lag_order = nearest(lagged.iloc[:-1], lagged.iloc[-1], OUTCOMES, k=len(hist))
    ranked["lag_pre_rank"] = pd.Series(range(1, len(lag_order)+1), index=lag_order.index)
    ranked["lag_distance"] = lag_order.distance
    assert ranked.lag_pre_rank.nunique() == len(hist)
    # Last report available by the actual pre close, versus the new report on D0.
    tff = pd.read_csv("work/prices/positions.csv")
    last_net, = tff.loc[(tff.asset == "USDJPY") & (tff.released == "2026-12-18"), "net"]
    return ranked, z.tail(1), last_net


def strata(h):
    d = h.d0
    masks = {
        "all": {"all": d.notna()},
        "decision_pct": {"up": d > 0, "flat": d == 0, "down": d < 0},
        "absolute_decision_pct": {"<0.5": d.abs() < .5, ">=0.5": d.abs() >= .5},
        "signed_decision_pct": {"<=-0.5": d <= -.5, "(-0.5,0)": (d > -.5) & (d < 0),
                                "(0,0.5)": (d > 0) & (d < .5), ">=0.5": d >= .5},
        "jgb_d0": {"both up": (h.y5 > 0) & (d > 0),
                   "other": ~((h.y5 > 0) & (d > 0))},
        "pre_jpy_net": {"short": h.net < 0, "long": h.net > 0,
                        "zero": h.net == 0, "unavailable": h.net.isna()},
    }
    rows = []
    for label, bins in masks.items():
        assert sum(m.astype(int) for m in bins.values()).eq(1).all()
        for bucket, mask in bins.items():
            for name in OUTCOMES:
                rr = h.loc[mask, name]
                rows.append(dict(outcome=name, feature=label, bucket=bucket, n=len(rr),
                                 mean=rr.mean(), median=rr.median(), up=(rr > 0).sum(),
                                 down=(rr < 0).sum(), flat=(rr == 0).sum()))
    lagged = split(h.assign(y5=h.lag_y5, y21=h.lag_y21), OUTCOMES)
    lagged = lagged[lagged.feature.isin(["y5", "y21"])].copy()
    lagged["feature"] = "lag_" + lagged.feature
    result = pd.concat([pd.DataFrame(rows), split(h, OUTCOMES), lagged], ignore_index=True)
    result["window"] = "D0 17 NY to +" + result.outcome.str[1:] + " observed USDJPY closes (%)"
    assert result.n.eq(result.up+result.down+result.flat).all()
    return result


def chart(prior, current):
    os.environ.setdefault("MPLCONFIGDIR", str((WORK/"mpl").resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.colors import to_rgb

    navy, teal, red, muted, line = "#16324f", "#007f79", "#b34727", "#425d70", "#dce5eb"
    rows = pd.concat([current, prior], ignore_index=True)
    fig, ax = plt.subplots(figsize=(10.6, 5.5))
    fig.subplots_adjust(left=.035, right=.965, bottom=.02, top=.98)
    ax.set(xlim=(0, 10.6), ylim=(0, 14.6))
    ax.set_axis_off()

    def label(x, y, s, weight="normal", size=10, color=navy, ha="center"):
        ax.text(x, y, s, va="center", ha=ha, color=color, weight=weight, fontsize=size)

    def fill(x, y, width, height, color):
        ax.add_patch(Rectangle((x, y), width, height, facecolor=color, lw=0))

    x = [.32, 1.35, 2.68, 3.83, 5.04, 6.25, 7.44, 8.68, 9.92]
    label(0, 14.06, "When 2y JGB yields rose before a hike, USDJPY fell in 5 of 6 cases by day 5",
          "bold", 14.3, ha="left")
    label(0, 13.3, "Ranked by similarity to 17 Dec  •  Yields use Tokyo observation dates  •  Positive FX returns mean a weaker yen",
          size=10, color=muted, ha="left")
    for xa, xb, title in [(0, 2.1, "BOJ DECISION"), (2.14, 5.66, "BEFORE THE HIKE"),
                           (5.70, 6.82, "DAY OF"), (6.86, 10.54, "FROM THE D0 CLOSE")]:
        fill(xa, 12.13, xb-xa, .74, navy if xa < 6.86 else teal)
        label((xa+xb)/2, 12.51, title, "bold", 9, "white")
    for xp, v in zip(x, ["Rank", "Date", "FX 5d %", "2y 5d bp", "JPY net k", "D0 %", "+5 %", "+10 %", "+20 %"]):
        label(xp, 11.69, v, "bold", 9.4)
    for i, row in enumerate(rows.itertuples()):
        y = 10.8 - i*.92
        fill(0, y-.44, 10.54, .89, "#dfeef6" if i == 0 else ("#f2f6f9" if i % 2 else "white"))
        label(x[0], y, str(i) if i else "Now", "bold", 9.2, teal if i == 0 else muted)
        label(x[1], y, row.date.strftime("%d %b %Y"), "bold" if i == 0 else "normal", 9.5)
        label(x[2], y, f"{row.w:+.2f}")
        label(x[3], y, f"{row.y5:+.1f}")
        label(x[4], y, "—" if pd.isna(row.net) else f"{row.net/1000:+.1f}")
        for j, v in enumerate((row.d0, row.d5, row.d10, row.d20), 5):
            if pd.isna(v):
                label(x[j], y, "—", color=muted)
                continue
            color = teal if v > 0 else red
            tint = min(.93, .10+.22*abs(v))
            rgb = 1 - tint*(1-np.array(to_rgb(color)))
            fill(x[j]-.56, y-.43, 1.12, .86, rgb)
            label(x[j], y, f"{v:+.2f}", "bold", 10, "white" if tint >= .75 else navy)
    ax.plot([0, 10.54], [2.01, 2.01], color=line, lw=1)
    for y, t in [(1.57, "5d moves end at the prior close. D0 runs from that close to the first 17:00 NY close after the decision."),
                 (.98, "+5, +10 and +20 count subsequent NY sessions. JPY net = CFTC leveraged funds, thousands of futures, as published."),
                 (.39, "MoF publishes the JGB curve the next business day. Using one earlier observation, 9–16 Dec was flat. Sources include C12 and CFTC.")]:
        label(0, y, t, size=9.1, color=muted, ha="left")
    fig.savefig("charts/boj.png", dpi=175, facecolor="white")
    plt.close(fig)


def brief(prior, today, latest_net, cuts):
    """All outcome cells describe unhedged USDJPY in the quoted direction."""
    now = today.iloc[0]
    first, last = series("bondwire_jgb2_pct").values
    votes = (series("votes_for").iat[0], series("votes_against").iat[0])
    poll = int(series("economists_at_1.5_pct").iat[0])
    repo = 100*(series("tokyo_repo_1m_pct").iat[0]-series("previous_pct").iat[0])
    net = prior.net.dropna()
    assert net.lt(now.net).all() and now.net < 0
    assert prior["mof_bought_jpy_after_d0_to_d20"].eq("no").all()
    assert prior.y5.ne(0).all() and now.y5 > 0
    assert now.d0 > 0 and now.d0 < .5
    assert (prior.y5.gt(0) & prior.d5.lt(0)).sum() == 5
    assert prior.y5.gt(0).sum() == 6
    assert now.lag_y5 == 0 and now.jgb_lag_date == pd.Timestamp("2026-12-16")
    assert (prior.lag_y5.gt(0) & prior.d5.lt(0)).sum() == 4
    assert prior.lag_y5.gt(0).sum() == 6
    assert (prior.d0.gt(0) & prior.d0.lt(.5)).sum() == 1
    assert len(prior) == 9 and len(net) == 6
    summary = [
        ("All hikes", "all", "all"),
        ("JGB 2y up in prior 5 closes", "y5", ">"),
        ("JGB 2y down in prior 5 closes", "y5", "<="),
        ("USDJPY up on D0", "decision_pct", "up"),
        ("↳ JGB 2y also up in prior 5", "jgb_d0", "both up"),
        ("↳ Up less than 0.50%", "signed_decision_pct", "(0,0.5)"),
        ("USDJPY down on D0", "decision_pct", "down"),
        ("Funds net short JPY before D0", "pre_jpy_net", "short"),
    ]
    lines = []
    for name, key, bucket in summary:
        cells = cuts[(cuts.feature == key) & (cuts.bucket == bucket)].set_index("outcome")
        assert cells.n.nunique() == 1
        medians = " | ".join(f"{cells.loc[v, 'median']:+.2f}" for v in OUTCOMES)
        lines.append(f"| {name} | {cells.at['d5','n']} | {cells.at['d5','down']} | {medians} |")
    table = "\n".join(lines).replace(" -", " −")
    topic = "BoJ follow-through"
    headline = (f"USDJPY fell in 5/6 cases from the first NY close after a BoJ hike to +5 "
                f"(median −{abs(prior.loc[prior.y5.gt(0),'d5'].median()):.2f}%) when the JGB 2y "
                f"yield rose over the five pre-hike closes ({now.y5:+.1f} bp this time).")
    caveat = ("MoF publishes the following morning. The last five-session move already published "
              "by the 17 Dec NY close was flat. Only one prior USDJPY gain on D0 was under 0.50%.")
    digest = dict(topic=topic, headline=headline, n=6, caveat=caveat,
                  assets=["USDJPY", "JGB2Y"], as_of="2026-12-18")
    md = f"""## 2. BoJ follow-through

**Wait for USDJPY to close below {now.level:.3f} at 17:00 NY before leaning long yen.** The 18 Dec hike of {now.hike_bp:.0f} bp to {series('actual_pct').iat[0]:.2f}% ({votes[0]:.0f}–{votes[1]:.0f}) matched {poll}/{poll} economists. Tokyo one-month repo sat {repo:.1f} bp above policy on 17 Dec, a proxy exposed to year-end funding. USDJPY rose {now.d0:.2f}% to {now.d0_close:.3f} from the 17 Dec close. Japan CPI also landed in that window.

All three hikes with both a rising 2y and higher D0 USDJPY had D0 gains above 0.50%. Friday’s smaller move has no exact match. A close back above the 18 Dec mark would cancel a break lower.

Indicative [Bondwire](code/boj_sources.csv) JGB 2y snapshots moved {first:.3f}% → {last:.3f}% ({100*(last-first):+.1f} bp, 17 Dec 19:05 → 18 Dec 21:13 UTC). MoF’s 15:00 JST curve was stale by 1 day at {series('mof_jgb2_pct').iat[-1]:.3f}% on 17 Dec, up {now.y5:.1f} bp from the 10th. **MoF publishes the next business day.** At the 17 Dec NY close, the published 9–16 Dec change was flat. Lagging the curve one session cuts the rising-yield count to 4/6 lower at +5.

Median USDJPY % changes from the first 17:00 NY close after the hike (D0) to the fifth, tenth and twentieth subsequent closes. D0 sign uses the preceding close as base.

| Condition | n | Lower at +5 | +5 | +10 | +20 |
|---|---:|---:|---:|---:|---:|
{table}

CFTC leveraged JPY net was {now.net:+,.0f} contracts (14 Dec, released 16th), a smaller short than before any of six covered hikes. The {latest_net:+,} print (16 Dec, released 18th) came after the decision. **MoF bought yen in 0/9** windows from D0 exclusive through +20. The nine prior hikes since 2000 include the March 2024 exit. [Earlier discount-rate changes](code/boj_excluded.csv) predate both histories.

![All nine BoJ hikes ranked by pre-decision state and their subsequent USDJPY moves](charts/boj.png)

[Ranked hikes and exact dates](code/boj_events.csv) · [All pre-event and D0 splits](code/boj_splits.csv) · [Public sources](code/boj_sources.csv)
"""
    wanted = ("- **BoJ** — The official statement and meeting OIS strip were unavailable on allowed hosts. "
              "The [MoF](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) "
              "publishes Friday’s 2y curve the next business day at 09:30 JST. "
              "Bondwire retains capture times only. Stooq’s JGB request returned 404.\n")
    (WORK / "section.md").write_text(md.replace(" -", " −"))
    (WORK / "digest.json").write_text(json.dumps(digest, indent=2, ensure_ascii=False)+"\n")
    (WORK / "wanted.md").write_text(wanted)


def save(frame, filename):
    frame.to_csv("code/" + filename, index=False, float_format="%.12g", date_format="%Y-%m-%d")


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    h, t, last = panels()
    save(pd.concat([t, h], ignore_index=True)[["pre_rank", "date", "hike_bp", "pre", "level",
        "w_start", "w", "zw", "m_start", "m", "zm", "ma50", "ma200", "ydate", "y5_start", "y5",
        "y21_start", "y21", "jgb_lag_date", "lag_y5_start", "lag_y5", "lag_y21_start", "lag_y21",
        "lag_pre_rank", "lag_distance", "rv", "report", "released", "net", "pctile", "change", "dxy5", "distance",
        "blocks", "matched", "possible", "d0_close", "d0", "d5_date", "d5_close", "d5", "d10_date",
        "d10_close", "d10", "d20_date", "d20_close", "d20", "mof_bought_jpy_after_d0_to_d20"]],
        "boj_events.csv")
    cuts = strata(h)
    save(cuts, "boj_splits.csv")
    chart(h, t)
    brief(h, t, last, cuts)
    print(f"BoJ: {len(h)} prior hikes, {len(cuts)} split cells")
