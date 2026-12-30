"""D06 topic 10. Run from research/d06 after sources.py and markets.py."""
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
import pandas as pd

from common import (BRICK, CODE, END, NAVY, TEAL, chart, finish, fmt, publish,
                    record, states, table)
from t10_inputs import LAST, SERIES, cdx_pairs, inputs, market_panel, oas

ID = "10"
ASSETS = ("SPX", "VIX")
BUCKETS = list(SERIES)
H = (10, 20)
TITLE = "SPX squeezes and high-yield credit"
START = pd.Timestamp("1996-12-31")


def scan(spx, vix, alt_spx, alt_vix, generic, levels):
    """The SPX calendar owns both endpoints and all forward horizons."""
    days = spx.index.to_series()
    ix = np.flatnonzero((days.shift(3) >= START) & (spx >= 1.05 * spx.shift(3)))
    event = spx.index[ix]
    assert days.shift(3).ge(START).sum() == 7537
    assert len(event) == 74 and event[-1] == END
    check = alt_spx[(alt_spx.index.to_series().shift(3) >= START) &
                    (alt_spx >= 1.05 * alt_spx.shift(3))]
    assert event[:-1].equals(check.index)
    q = pd.DataFrame({"i": ix, "start": spx.index[ix-3], "pre": spx.index[ix-1]}, index=event)
    q.index.name = "event"
    q["spx_3_pct"] = spx.pct_change(3, fill_method=None).loc[event] * 100
    q["vix_close"] = vix.loc[event]
    q[BUCKETS] = levels.reindex(spx.index).diff(3).loc[event]
    q["buckets_wider"] = q[BUCKETS].gt(0).sum(axis=1).where(q[BUCKETS].notna().all(axis=1))
    q["ccc_less_bb"] = q.ccc - q.bb
    q = q.join(cdx_pairs(q, generic))
    # A missing test supplies no evidence either way. Keep unknown coverage visible.
    breadth = q.buckets_wider.ge(2).where(q.buckets_wider.notna()).astype("boolean")
    q["status"] = np.select(
        [(breadth | q.cdx_wider).fillna(False), breadth.eq(False).fillna(False)],
        ["diverged", "other"], default="pending")
    assert q.buckets_wider.iloc[:-1].notna().all() and q.iloc[-1].status == "pending"
    assert (q.status == "diverged").sum() == 22
    assert q.loc[END, "start"] == pd.Timestamp("2026-12-15")
    assert q.loc[END, "pre"] == LAST
    for lag in (1, 3):
        for h in (5, 21):
            q[f"prior{lag}_{h}"] = (100 * spx.pct_change(h, fill_method=None)).shift(lag).loc[event]
    q["up5_down21"] = q.prior1_5.gt(0) & q.prior1_21.lt(0)
    q["start_both_down"] = q.prior3_5.lt(0) & q.prior3_21.lt(0)
    q["nonoverlap"] = False
    last = -H[-1]
    for t, r in q.loc[q.status.eq("diverged")].iterrows():
        if r.i - last >= H[-1]:
            q.at[t, "nonoverlap"] = True
            last = r.i
    v = vix.reindex(spx.index)
    for h in H:
        q[f"end{h}"] = days.shift(-h).loc[event]
        q[f"spx{h}"] = ((spx.shift(-h) / spx - 1) * 100).loc[event]
        q[f"vix{h}"] = (v.shift(-h) - v).round(2).loc[event]
        q[f"vix{h}_pct"] = ((v.shift(-h) / v - 1) * 100).loc[event]
        assert q[f"end{h}"].notna().equals(q.index.to_series().ne(END))
        assert q[f"vix{h}"].notna().equals(q[f"end{h}"].notna())
    # OAS may be published later. Preserve the exact next-close sensitivity too.
    q["next"] = days.shift(-1).loc[event]
    for h in H:
        q[f"next_end{h}"] = days.shift(-h-1).loc[event]
        q[f"next_spx{h}"] = ((spx.shift(-h-1) / spx.shift(-1) - 1) * 100).loc[event]
        q[f"next_vix{h}"] = (v.shift(-h-1) - v.shift(-1)).round(2).loc[event]
    # Recompute closing VIX on every divergence and both outcomes against Cboe.
    take = q.loc[q.status.eq("diverged")]
    for idx in [take.index, *[take[f"end{h}"] for h in H]]:
        assert np.allclose(vix.loc[idx], alt_vix.loc[idx], rtol=0, atol=.001)
    assert len(q.loc[q.nonoverlap]) == 12
    assert q.iloc[-1].vix_close < q.iloc[:-1].vix_close.min()
    q.drop(columns="i").to_csv(CODE / "t10_dates.csv", float_format="%.10g", date_format="%Y-%m-%d")
    return q


def condition(q, asset, panel):
    """No signal-day input enters either pre-event snapshot."""
    unit = "SPX %" if asset == "SPX" else "VIX points"
    prefix = asset.lower()
    for sample, anchor in [("Divergence", "pre"), ("All squeezes", "pre"), ("Divergence", "start")]:
        data = q.loc[q.status.eq("diverged") if sample == "Divergence" else q.index < END]
        d = panel.loc[data[anchor]].copy()
        d.index = data.index
        d["event"] = data.index
        d["start"] = data.start
        d["context"] = data.buckets_wider.astype(int).astype(str) + "/3 wider"
        assert (d.pre < d.event).all() and d.pre.equals(data[anchor])
        for h in H:
            d[f"end{h}"] = data[f"end{h}"]
            d[f"D{h}"] = data[f"{prefix}{h}"]
        target = panel.loc[q.at[END, anchor]]
        if anchor == "pre":
            clock = "the session before the signal, including two of the three rally sessions"
        else:
            clock = "the base close three sessions before the signal, before all three rally returns"
        paths = record(ID, asset, d, target, ["D10", "D20"],
                       f"{unit} from the third rally session’s close to +10 / +20 SPX sessions. "
                       f"Pre-state through {clock}. Prior asset moves in %. "
                       "Divergence requires ≥2 wider HY rating OAS or wider matched CDX HY.",
                       label=f"{asset} · {sample} · {'prior session' if anchor == 'pre' else 'rally start'}")
        assert len(paths) == 7


def point(x):
    """Round half-ticks consistently in displayed medians."""
    v = Decimal(str(round(float(x), 5))).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    return f"{v:+.2f}".replace("-", "−") if v else "0.00"


def pair(group, key):
    return " / ".join(point(group[f"{key}{h}"].median()) for h in H)


def summary(groups):
    return table(["Three-session SPX gain ≥5%", "n", "SPX % +10 / +20", "SPX up +10 / +20",
                  "VIX pts +10 / +20"],
                 [[label, len(g), pair(g, "spx"), " / ".join(str(g[f"spx{h}"].gt(0).sum()) for h in H),
                   pair(g, "vix")] for label, g in groups])


def cohorts(q):
    past = q.loc[q.index < END]
    d = past.loc[past.status.eq("diverged")]
    o = past.loc[past.status.eq("other")]
    main = [("HY diverged", d), ("Other squeezes", o),
            ("↳ 5 up, 21 down · diverged", d.loc[d.up5_down21]),
            ("↳ 5 up, 21 down · other", o.loc[o.up5_down21])]
    sensitivity = [("All prior squeezes", past), ("All three OAS wider", d.loc[d.buckets_wider.eq(3)]),
                   ("All three OAS tighter", o.loc[o[BUCKETS].max(axis=1).lt(0)]),
                   ("Diverged · no overlapping returns", d.loc[d.nonoverlap]),
                   ("Diverged · CDX available", d.loc[d.cdx_wider.notna()]),
                   ("Diverged · SPX rose over five", d.loc[d.prior1_5.gt(0)]),
                   ("Diverged · SPX fell over five", d.loc[d.prior1_5.lt(0)]),
                   ("Diverged · both down at rally start", d.loc[d.start_both_down]),
                   ("CCC minus BB widened", past.loc[past.ccc_less_bb.gt(0)])]
    assert [len(g) for _, g in main] == [22, 51, 7, 24]
    assert [len(g) for _, g in sensitivity] == [73, 16, 40, 12, 5, 14, 8, 16, 31]
    return main, sensitivity


def plot(groups):
    """Show medians alongside the central half, with identical axes within each panel."""
    fig, blank = chart("A rally inside a down month changes the credit comparison",
                       "SPX up ≥5% over 3 sessions   •   Signal close to +20 SPX sessions   •   Median and middle half of moves",
                       height=4.5)
    blank.remove()
    ypos = [3.25, 2.48, 1.20, .43]
    ymin, ymax = -.15, 4.05
    box = (.24, .205, .335, .555)
    for i, (key, title, limit) in enumerate([("spx20", "SPX return (%)", 17),
                                             ("vix20", "VIX change (points)", 20)]):
        ax = fig.add_axes([box[0] + i * .39, *box[1:]])
        ax.set_ylim(ymin, ymax)
        ax.set_xlim(-limit, limit)
        ax.set_title(title, fontsize=10.5, pad=3)
        ax.set_yticks([])
        ax.set_xticks([-15, -10, -5, 0, 5, 10, 15])
        ax.tick_params(axis="x", labelsize=8.5)
        ax.grid(axis="x")
        ax.axvline(0, color="#9eafb8", linewidth=.95)
        ax.axhline(1.83, color="#dfe7ea", linewidth=.8)
        for j, (_, group) in enumerate(groups):
            lo, median, hi = group[key].quantile([.25, .5, .75])
            y = ypos[j]
            color = BRICK if j % 2 == 0 else TEAL
            ax.plot([lo, hi], [y, y], color=color, linewidth=7, alpha=.27, solid_capstyle="round")
            ax.scatter([median], [y], color=color, s=53, zorder=4, edgecolor="white", linewidth=.8)
            right = hi + 3.6 < limit
            ax.text(hi + 1.2 if right else lo - 1.2, y, point(median), fontsize=9.4, color=color,
                    ha="left" if right else "right", va="center", weight="bold")
            if i == 0:
                descr = "Diverged" if j % 2 == 0 else "Other"
                ax.text(-.59, y, f"{descr}   n={len(group)}", transform=ax.get_yaxis_transform(),
                        va="center", color=color, fontsize=9.3, weight="bold")
        if i == 0:
            for y, label in [(3.81, "All prior rallies"), (1.78, "5 up, 21 down")]:
                ax.text(-.59, y, label, transform=ax.get_yaxis_transform(), va="center",
                        color=NAVY, fontsize=10.1, weight="bold")
    finish(fig, ID, "ICE BofA, Markit, Yahoo. 73 prior squeezes since 1997. "
           "5 / 21 end one session before the signal. Windows overlap.")


def audit(q, groups, sensitivity, snapshots, levels):
    past = q.iloc[:-1]
    d = groups[0][1]
    now = q.loc[END]
    current = snapshots["SPX"].loc[END]
    prior = snapshots["SPX"].loc[LAST]
    opening = snapshots["SPX"].loc[now.start]
    lagged = past.copy()
    for key in ["spx10", "spx20", "vix10", "vix20"]:
        lagged[key] = lagged["next_" + key]
    after = [(name, lagged.loc[frame.index]) for name, frame in groups]
    lines = []
    for event, r in d.iterrows():
        dates = [str(t.date()) for t in [r.start, event, r.end10, r.end20]]
        bucket = " / ".join(fmt(r[col], 0) for col in BUCKETS)
        lines.append([f"{dates[0]} → {dates[1]}", point(r.spx_3_pct), bucket,
                      "Tighter" if pd.notna(r.cdx_wider) else "—",
                      f"{point(r.prior1_5)} / {point(r.prior1_21)}",
                      f"{dates[2]} · {point(r.spx10)} / {point(r.vix10)}",
                      f"{dates[3]} · {point(r.spx20)} / {point(r.vix20)}"])
    dated = table(["Base → signal", "SPX %", "BB / B / CCC bp", "CDX HY", "Prior 5 / 21 %",
                   "+10 · SPX % / VIX pts", "+20 · SPX % / VIX pts"], lines)
    # The smallest whole-bp Friday increases that would clear Tuesday's marks.
    thresholds = (levels.loc[now.start] - levels.loc[LAST] + 1).astype(int)
    assert list(thresholds) == [20, 22, 17]
    detail = f"""# SPX squeezes · Credit coverage, dates and follow-through

[Scan](../stands_out.md) · [All squeeze dates](t10_dates.csv) · [C12 states and nearest dates](t10_states.md) · [Credit sources](t10_sources.csv) · [Market sources](market_sources.csv)

## Friday’s credit test remains open

- **15 → 18 Dec 2026, three SPX sessions.** SPX went from {opening.level:,.2f} to {current.level:,.2f} ({point(now.spx_3_pct)}%). VIX finished at {now.vix_close:.2f}. The lowest VIX at the 73 preceding signal closes was {past.vix_close.min():.2f} on {past.vix_close.idxmin().date()}. This is a poor volatility match.
- **15 → 17 Dec only.** The last ratings are stale by 1 day. BB / B / CCC-or-lower OAS fell 19 / 21 / 16 bp. All tightened even as the CCC-minus-BB differential rose 3 bp. To clear Tuesday's levels in whole bp, at least two Friday changes from Thursday would need to reach +{thresholds.bb} / +{thresholds.b} / +{thresholds.ccc} bp in that order. The last generic CDX HY quote here is 6 Feb 2026, stale by 315 days.
- **Through 17 Dec, before the signal.** SPX rose {prior.w:.2f}% from 10 Dec but fell {abs(prior.m):.2f}% from 17 Nov. It was below both moving averages. Its 20-day RV stood at {prior.rv:.2f}× its preceding one-year median. The US 2y yield rose {prior.y5:.0f} bp from 10 Dec. CFTC leveraged funds held {abs(int(prior.net)):,} E-mini contracts net short on 14 Dec, published 16 Dec.
- **Known by Friday's close.** The 16 Dec net short was {abs(int(current.net)):,} contracts, published 18 Dec, at the {current.pctile:.1f}th percentile of three-year signed net. The outright short was small relative to history. The report is too late for Thursday’s comparison. Only four divergence dates have usable E-mini and VIX positioning.

## The 22 dates with observed divergence

Each signal requires an SPX cash close at least 5% above the close three SPX sessions earlier. Compare credit on those same two dates. Flag a signal when at least two of the three high-yield OAS indices widen, or CDX HY widens. A flat bucket contributes zero. The rating count gives equal weight to market-cap-weighted BB, B and CCC-or-lower indices. An issuer count could give a different result.

Outcomes run from the signal close to the 10th and 20th subsequent SPX closes, using the VIX close on the same dates. SPX uses price returns. VIX uses point changes. Prior 5 / 21 are percentage changes through the session immediately preceding the signal. An em dash means no comparable CDX pair. All five available pairs here tightened.

{dated}

## Sensitivity to the comparison and entry

Medians, signal close to +10 / +20 SPX sessions. Counts are strictly positive SPX returns. The all-wider and all-tighter rows require every bucket to move in the same direction. The CCC-minus-BB line is a separate credit-quality spread comparison. It can widen even as both indices tighten.

{summary(groups + sensitivity)}

- **Overlaps.** The non-overlap row takes the first divergence, then the first one at least 20 SPX sessions later, and repeats. This leaves 12 return windows. Of the 22 raw dates, 17 predate 2009.
- **Pre-state clock.** The previous close already captures the first two rally sessions. In the 5-up / 21-down row, three of the seven divergences came in 2008. Move the state back to the rally base of 15 Dec, when SPX was {point(opening.w)}% from 8 Dec and {point(opening.m)}% from 13 Nov. The historical match switches to two negative moves, with a +20 SPX median of {point(sensitivity[7][1].spx20.median())}% on {len(sensitivity[7][1])} dates. All returns still start at the signal close.
- **Publication lag.** The historical rating files date the marks but do not timestamp their first availability. Same-close moves are descriptive. As a timing check, the next table enters one SPX close later and counts 10 / 20 further sessions from that later close. Publication by that entry is unverified. The two 5-up / 21-down groups still use pre-signal states.

{summary(after)}

## Coverage and reproducibility

- **SPX / VIX.** The first eligible window runs from 31 Dec 1996 to 6 Jan 1997. There are 7,537 windows through 18 Dec 2026. The 73 completed squeeze dates run from 15 Sep 1998 to 24 Apr 2025. A separate raw SPX archive through 6 Feb 2026 reproduces all 73 threshold dates. Yahoo closes from 1998 use cents. The other archive and a Cboe history supply earlier observations, including the 1995–96 warm-up. Archived Cboe and VIXCLS closes match on 9,154 common dates. Cboe confirms every VIX entry and +10 / +20 close for the 22 divergences. We count the SPX calendar for forward horizons even when VIX has an extra holiday mark. C12 states use each series' own past closes. VIX prior moves are percentages.
- **Rating breadth.** BAMLH0A1HYBB, BAMLH0A2HYB and BAMLH0A3HYC come from dated FRED / ICE BofA archives. All 73 historical squeezes have three observed changes. The first panel runs through 6 Jul 2022, the next supplies 7 Jul 2022–18 Dec 2023, and the last starts 19 Dec 2023. No forward fills or weekend month-end substitutions. All three indices match on 4,630 and 635 complete overlap dates across the joins. The early and recent archives also match other snapshots on 5,229 and 775 complete dates. A second file verifies 16 and 17 Dec 2026.
- **CDX HY.** Markit IBOXHYAE CBIN generic price rose on all 38 matched raw pairs. A falling price would indicate wider credit. Generic five-year spread changes agreed on all 20 common observations. Same-series five-year mid prices agreed on nine. For windows touching 20–27 March or September, require the newest named series with both closes. Series 33 covers 25, 26 and 30 Mar 2020. Dropping 25 Mar 2009 without that check leaves 37 comparable pairs, none wider. There is no CDX test for the 36 other historical dates, including every 2008 observation. Additional CDX-only cases may be missing.
- **Ledger.** The [74-window ledger](t10_dates.csv) includes Friday, still pending. Columns `bb`, `b`, `ccc`, `ccc_less_bb` and `generic_spread_bp` are changes in bp over the rally. CDX price changes use price points. A blank CDX flag means unobserved. “Other” requires fewer than two wider ratings and no observed CDX widening. `prior1` ends one session before the signal and `prior3` ends at the base. `next_` uses the delayed entry. The ledger also gives percentage VIX changes for reference.
"""
    (CODE / "t10_credit.md").write_text(detail)


def main():
    inputs()
    market = market_panel()
    levels = oas()
    q = scan(*market, levels)
    snapshots = {k: states(k, px=x) for k, x in zip(ASSETS, market[:2])}
    for asset, panel in snapshots.items():
        condition(q, asset, panel)
    groups, sensitivity = cohorts(q)
    audit(q, groups, sensitivity, snapshots, levels)
    plot(groups)
    for snap in snapshots.values():
        assert snap.loc[q.loc[q.status.eq("diverged"), "pre"], "net"].count() == 4
    assert (levels.loc[LAST] - levels.loc[q.at[END, "start"]]).tolist() == [-19, -21, -16]
    d, o, match, _ = [g for _, g in groups]
    now = q.loc[END]
    assert now.up5_down21 and now.start_both_down
    assert match.index.year.tolist().count(2008) == 3
    assert (d.index.year < 2009).sum() == 17
    body = f"""**Wait for Friday’s credit marks before fading SPX.** SPX gained {now.spx_3_pct:.2f}% from 15 to 18 Dec. VIX closed at {now.vix_close:.2f}, below all {len(d)+len(o)} prior squeeze closes. BB / B / CCC spreads tightened 19 / 21 / 16 bp from 15 to 17 Dec, stale by 1 day. Friday CDX HY is missing.

For SPX gains ≥5% in three sessions since 1997, divergence requires ≥2 wider HY rating spreads or wider CDX HY over the same closes. Only 37/73 prior rallies have comparable CDX prices. None widened, so rating breadth drives the split. Medians run from the squeeze close to +10 / +20 SPX sessions. Counts show SPX gains.

{summary(groups)}

Through 17 Dec, one session before the signal, SPX rose over five sessions and fell over 21. Three of seven matching divergences came in 2008. At the 15 Dec rally base both moves were negative. Matching that earlier state gives a median SPX return of {point(sensitivity[7][1].spx20.median())}% from signal close to +20 (n=16). [All 22 dates, positioning and sources](code/t10_credit.md)"""
    publish(ID, title=TITLE, body=body, assets=list(ASSETS), n=len(d),
            headline=f"SPX rose {d.spx10.gt(0).sum()}/{len(d)} times from a ≥5% three-session squeeze close "
                     f"to +10 sessions with ≥2 HY rating spreads wider. Friday credit is unconfirmed.",
            caveat="Rating breadth, overlapping dates and delayed credit marks. Only 37 of 73 prior squeezes "
                   "have matched CDX. VIX on 18 Dec closed below all 73 prior signal closes.",
            wanted=["US credit · Friday 18 Dec BB, B and CCC OAS, issuer-level breadth, historical publication "
                    "times and a continuous roll-matched CDX HY history. Direct FRED requests returned HTTP 503. "
                    "Supplemental pre-1998 Yahoo SPX and VIX requests returned HTTP 429."])


if __name__ == "__main__":
    main()
