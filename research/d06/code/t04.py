"""D06 core PCE. Run from research/d06 after sources.py and markets.py."""
import numpy as np
import pandas as pd

from common import (BRICK, CODE, END, LIMIT, NAVY, TEAL, chart, finish, fmt,
                    price, publish, record, split, states, table)
from t04_pricing import DIR, DUE, forecast, friday, inputs, price_meetings

ASSETS = ("US2Y", "US10Y", "DXY", "USDJPY", "EURUSD", "USDCAD", "USDSGD")
ORIGINAL = {"US2Y": "US_2Y", "US10Y": "US_10Y", "DXY": "DXY"}
WINDOWS = ("D0", "D1", "D5", "D20", "DRIFT_1_5")
LABELS = {"US2Y": "2y bp", "US10Y": "10y bp"}
JOINT = "Hike >70%, 2y up"
SINGLE = "Hike >70%, 2y up, ≤25 bp"
MULTI = "Hike >70%, 2y up, >25 bp"
PAIR = SINGLE + ", two-contract strips"
SAME = "Hike ≤70%, same-date quotes"


def save(df, name):
    df.to_csv(CODE / f"t04_{name}.csv", index=False, date_format="%Y-%m-%d", float_format="%.10g")


def panel():
    fields = ["event", "release_utc", "release_local_date", "timing", "actual_basis",
              "actual", "consensus", "surprise", "sd_3y", "z", "pre_z", "unscheduled"]
    e = pd.read_csv(DIR / "events.csv", usecols=fields)
    full = e[e.event == "US_CORE_PCE"].copy()
    full.index = pd.to_datetime(full.release_utc, utc=True)
    eligible = full.loc["2012":].copy()
    assert eligible.index.is_unique and eligible.index.is_monotonic_increasing
    clocks = eligible.index.tz_convert("America/New_York")
    assert clocks.strftime("%H:%M").isin(["08:30", "10:00"]).all()
    assert np.array_equal(clocks.strftime("%Y-%m-%d"), eligible.release_local_date)
    assert np.allclose(eligible.actual - eligible.consensus, eligible.surprise)
    for t in [*eligible.index, DUE]:
        prior = full.loc[(full.index >= t - pd.DateOffset(years=3)) & (full.index < t), "surprise"]
        assert prior.count() >= 8 and prior.std() > 0
        if t < DUE:
            assert np.isclose(eligible.at[t, "sd_3y"], prior.std())
    assert np.allclose(eligible.surprise / eligible.sd_3y, eligible.z)
    eligible.index = pd.DatetimeIndex(eligible.release_local_date, name="event")
    prices = price_meetings(e, eligible.index)
    assert prices.index.equals(eligible.index) and (prices.hike_pct.gt(70) == prices.over70).all()
    lag = prices.y5_end - prices.quote_date
    assert lag.dt.days.eq(prices.source.eq("ZQ.c").astype(int)).all()
    assert prices.loc[lag.dt.days.gt(0), "over70"].sum() == 0
    p = prices.join(eligible[["release_utc", "timing", "actual_basis", "surprise", "sd_3y", "z", "pre_z"]])
    save(p.reset_index(), "pricing")
    return p, prior.std(), prior.count()


def observations(asset, p):
    """All prints precede the stated NY marks. Preserve actual endpoints by asset."""
    x = price(asset)
    is_yield = asset in LABELS
    f = states(asset, kind="yield" if is_yield else "price")
    k = x.index.searchsorted(p.index)
    assert k.min() > 0 and k.max() < len(x)
    start, day = x.index[k - 1], x.index[k]
    assert (start < p.index).all() and (day >= p.index).all()
    assert (p.index - start).days.max() <= 7 and (day - p.index).days.max() <= 7
    a = f.loc[start].set_axis(p.index)
    assert a.ydate.eq(p.y5_end).all() and np.allclose(a.y5, p.y5_bp)
    a["event"] = a.index
    a["context"] = [f"{fmt(z, 1)} pp · hike {h:.0f}%" for z, h in zip(p.surprise, p.hike_pct)]
    a = a.join(p[["release_utc", "surprise", "z", "priced_bp", "hike_pct"]])
    for n in (0, 1, 5, 20):
        valid = k + n < len(x)
        j = k[valid]
        idx = p.index[valid]
        if n:
            gap = x.index.to_series().diff().dt.days.rolling(n).max()
            assert gap.iloc[j + n].le(7).all()
        lo, hi = x.values[j - 1], x.values[j + n]
        a.loc[idx, f"end{n}"] = x.index[j + n]
        a.loc[idx, f"D{n}"] = (np.round(100 * (hi - lo), 8) if is_yield else 100 * np.log(hi / lo))
    a["DRIFT_1_5"] = a.D5 - a.D0
    assert f.index[-1] == END and a.D0.notna().all()
    clock = "CMT near 15:30 NY" if is_yield else "daily proxy assigned 21:00 UTC" if asset == "DXY" else "17:00 NY"
    units = "bp" if is_yield else "100 × log(end/start), % in quoted direction"
    text = (f"Core PCE m/m, {clock}. Last mark before release to first after it (D0), "
            f"then to the first and fifth subsequent marks from the same base. Units are {units}. "
            "Labels show surprise in pp and next-meeting hike pricing, mostly via futures. "
            "Cells show realized moves. [Per-SD slopes and shock counts](t04_slopes.csv).")
    record("04", asset, a, f.iloc[-1], ["D0", "D1", "D5"], text)
    return a, f.iloc[-1]


def regimes(p):
    h, u, d = p.over70, p.y5_bp.gt(0), p.y5_bp.lt(0)
    return {
        "All": p.z.notna(), "Hike >70%": h, "Hike ≤70%": ~h, "2y up": u,
        "2y flat/down": ~u, "2y down": d, "2y flat": ~u & ~d,
        JOINT: h & u, "Hike >70%, 2y flat/down": h & ~u,
        "Hike ≤70%, 2y up": ~h & u, "Hike ≤70%, 2y flat/down": ~h & ~u,
        SINGLE: h & u & p.priced_bp.le(25), MULTI: h & u & p.priced_bp.gt(25),
        PAIR: h & u & p.priced_bp.le(25) & p.method.isin(["pre", "post"]),
        SAME: ~h & p.quote_date.eq(p.y5_end),
        "Strict calendar quotes": p.pre_z.notna(),
    }


def estimate(y, z):
    ok = y.notna() & z.notna()
    x, v = z.loc[ok], y.loc[ok]
    result = dict(n=len(x), hot=int(x.gt(0).sum()), inline=int(x.eq(0).sum()),
                  soft=int(x.lt(0).sum()), hot_median=v[x > 0].median(),
                  inline_median=v[x == 0].median(), soft_median=v[x < 0].median(),
                  slope_1sd=np.nan, max_x_weight=np.nan)
    if len(x) >= 5 and x.nunique() > 1:
        dx = x - x.mean()
        result["slope_1sd"] = dx @ (v - v.mean()) / (dx @ dx)
        result["max_x_weight"] = dx.pow(2).max() / (dx @ dx)
    return result


def subgroups(a):
    for row in split(a, ["D0"]).itertuples():
        v, key = a[row.feature], row.bucket
        c = LIMIT.get(row.feature, 0)
        mask = {">": v > c, "<=": v <= c, "<": v < 0, "=": v == 0,
                "<-1": v < -1, "-1..+1": v.between(-1, 1), ">+1": v > 1}[key]
        assert int(mask.sum()) == row.n
        yield row.feature, key, mask


def sensitivity(p, panels):
    use = ["event", "asset", "window", "regime", "n", "n_nonzero", "n_pos", "n_neg", "slope_1sd"]
    original = pd.read_csv(DIR / "reaction_table.csv", usecols=use)
    original = original[original.event.eq("US_CORE_PCE")].set_index(["asset", "window", "regime"])
    out = []
    for asset, frame in panels.items():
        groups = [(name, "", mask) for name, mask in regimes(p).items()]
        groups.extend(subgroups(frame))
        for group, bucket, take in groups:
            strict = group == "Strict calendar quotes"
            z = p.pre_z if strict else p.z
            for window in WINDOWS:
                row = estimate(frame.loc[take, window], z[take])
                source_slope = np.nan
                if asset in ORIGINAL and (group == "All" or strict):
                    ref = original.loc[ORIGINAL[asset], window, "pre_only/all" if strict else "all"]
                    assert (row["n"], row["hot"], row["soft"]) == (ref.n, ref.n_pos, ref.n_neg)
                    assert row["hot"] + row["soft"] == ref.n_nonzero
                    assert abs(row["slope_1sd"] - ref.slope_1sd) < 1e-8, (asset, window, row, ref)
                    source_slope = ref.slope_1sd
                out.append(dict(asset=asset, unit="bp" if asset in LABELS else "log %",
                                window=window, group=group, bucket=bucket,
                                threshold=LIMIT.get(group, 0) if bucket in (">", "<=") else np.nan,
                                **row, c03_published=source_slope))
    df = pd.DataFrame(out)
    assert df.c03_published.notna().sum() == len(ORIGINAL) * 2 * len(WINDOWS)
    save(df, "slopes")
    return df.loc[df.window.eq("D0") & df.bucket.eq("")].set_index(["group", "asset"])


def displayed_slopes(stats, groups):
    """Each displayed D0 row shares the same dates across all seven markets."""
    rows = []
    for label, group in groups:
        data = stats.loc[group].reindex(ASSETS)
        assert data[["n", "hot", "soft", "inline"]].drop_duplicates().shape[0] == 1
        r = data.iloc[0]
        rows.append([label, int(r.n), f"{int(r.hot)}/{int(r.inline)}/{int(r.soft)}",
                     *(fmt(data.at[a, "slope_1sd"], 2 if a in LABELS else 3) for a in ASSETS)])
    return table(["Pre-state", "n", "+/0/−", *(LABELS.get(a, a) for a in ASSETS)], rows)


def plot(j):
    fig, ax = chart("Core PCE   ·   One hot print accounts for most of the 2y slope",
                    "Hike priced above 70% and 2y up over five prior marks. Last mark before release to first after, 2015–23.",
                    height=4.75)
    ax.remove()
    small = j.priced_bp.le(25)
    for x, c, label in [(.085, TEAL, f"17.5 < priced bp ≤ 25  (n={small.sum()})"),
                        (.567, BRICK, f"More than 25 bp priced  (n={(~small).sum()})")]:
        fig.text(x, .80, "●", color=c, fontsize=11, va="center")
        fig.text(x + .021, .80, label, fontsize=9.2, va="center")
    bins = sorted(j.surprise.unique())
    for x0, name, title, limits in [(.085, "US2Y", "US 2y change, bp", (-4, 15)),
                                    (.567, "DXY", "DXY change, log %", (-.68, .83))]:
        ax = fig.add_axes([x0, .221, .392, .46])
        ax.set_title(title, color=NAVY, fontsize=10.5, pad=10)
        ax.grid(axis="y")
        ax.axhline(0, color="#8192a2", linewidth=.9)
        ticks = []
        for i, shock in enumerate(bins):
            block = j[j.surprise.eq(shock)].sort_index()
            ticks.append(f"{fmt(shock, 1)} pp\nn={len(block)}")
            # Display offsets distinguish identical observations in each category.
            pos = i + (np.arange(len(block)) - (len(block) - 1) / 2) * .088
            ax.scatter(pos, block[name], s=41, edgecolors="white", linewidths=.7,
                       c=np.where(block.priced_bp.le(25), TEAL, BRICK), zorder=3)
        ax.set_xticks(range(len(bins)), ticks, fontsize=8.5)
        ax.set_xlim(-.52, len(bins) - .48)
        ax.set_ylim(*limits)
        ax.tick_params(axis="y", labelsize=8.5)
        ax.tick_params(axis="x", pad=7)
        obs = j.loc["2023-02-24"]
        ax.annotate("24 Feb 2023", (bins.index(obs.surprise), obs[name]), xytext=(-6, 6),
                    textcoords="offset points", ha="right", color=BRICK, weight="bold", fontsize=8.5)
    finish(fig, "04", "Each dot is a release. Actual less survey in pp. C03 core PCE, Treasury CMT, Yahoo DXY and ZQ contracts via pyfedwatch.")


def notes(p, j, stats, live, scale, scale_n, share):
    """Show all of the sparse cell, along with exact clocks and pricing assumptions."""
    paths = []
    for day, r in j.iterrows():
        paths.append([day.date(), fmt(r.priced_bp, 1), fmt(r.y5_bp, 0), fmt(r.surprise, 1),
                      fmt(r.z), *(fmt(r[a], 0 if a in LABELS else 2) for a in ASSETS)])
    groups = [(k, k) for k in ("Hike >70%, 2y up", "Hike >70%, 2y flat/down",
                               "Hike ≤70%, 2y up", "Hike ≤70%, 2y flat/down",
                               SINGLE, MULTI, PAIR, SAME, "2y down", "2y flat", "Strict calendar quotes")]
    small = j.loc[j.priced_bp.le(25)]
    hot, = small.loc[small.z.gt(0)].itertuples()
    pair = stats.loc[PAIR].loc["US2Y"]
    assert pair.n == 4 and pair.hot == 0 and np.isnan(pair.slope_1sd)
    assert hot.method == "EFFR" and small.timing.eq("retrospective").sum() == 6
    matched = j[np.isclose(j.priced_bp, live.at["last", "priced_bp"]) & j.y5_bp.eq(7)]
    assert len(matched) == 1
    m = matched.iloc[0]
    rows = []
    for source, sub in p.groupby("source", sort=False):
        rows.append([source, sub.index.min().date(), sub.index.max().date(), len(sub), int(sub.over70.sum())])
    total = p.timing.eq("pre_release").sum()
    strict = p.pre_z.notna().sum()
    out = [
        "# Core PCE · pricing, sensitivities and event dates",
        "[Scan](../stands_out.md) · [C12 splits and nearest dates](t04_states.md) · "
        "[All slopes](t04_slopes.csv) · [Pricing](t04_pricing.csv) · [Friday strip](t04_friday.csv) · "
        "[Source receipts](t04_sources.csv)",
        "## The 2y sensitivity is concentrated",
        f"**{len(j)} releases, {j.meeting.nunique()} distinct next meetings.** The condition is more than 70% "
        "priced for a hike at the next FOMC and the Treasury 2y higher over five marks ending before release. "
        "D0 runs from the last mark before the announcement to the first after it. "
        "The 24 Feb 2023 print contributed "
        f"{fmt(j.at[pd.Timestamp('2023-02-24'), 'contribution'])} bp of the "
        f"{fmt(stats.at[(JOINT, 'US2Y'), 'slope_1sd'])} bp/SD slope ({share:.0%}). "
        "Each contribution is the centered surprise times the centered move divided by total squared centered surprises. "
        "The large response came when more than a full quarter-point was priced.",
        f"**Just one hot print with 17.5 to 25 bp priced.** On {hot.Index:%d %b %Y}, "
        f"the {fmt(hot.surprise, 1)} pp surprise coincided with a {fmt(hot.US2Y, 0)} bp 2y move. "
        f"The {hot.priced_bp:.2f} bp hike estimate relies on extrapolating the effective rate. "
        "Requiring two contract prices leaves four of the seven dates and no hot prints. Six of the seven "
        "surveys are retrospective. The split also compares different stages of the tightening cycle.",
        f"**Closest on the two headline inputs alone.** On {matched.index[0]:%d %b %Y}, "
        f"{m.hike_pct:.1f}% was priced and the 2y had risen {m.y5_bp:.0f} bp over five marks. "
        f"On a {fmt(m.surprise, 1)} pp miss, the 2y move was {fmt(m.US2Y, 0)} bp and DXY moved "
        f"{fmt(m.DXY)}% on D0. One observation. The full C12 ranking considers more variables.",
        "Price is the implied next decision in bp. Run-up is the preceding five-mark US 2y move in bp. "
        "Surprise is m/m actual less survey in pp. Rate changes are bp and currencies use 100 × log(end/start).",
        table(["Release", "Price", "Run-up", "Surprise", "SD", *(LABELS.get(a, a) for a in ASSETS)], paths),
        "## D0 per one positive surprise SD",
        "From the last mark before release to the first after it. Counts give hotter, in-line and softer releases. "
        "The 25 bp cut separates a partial or full quarter-point hike from pricing for more. Small samples make "
        "even the signs unreliable. The same-date row excludes the eleven lagged ZQ.c quotes.",
        displayed_slopes(stats, groups),
        "The [C03 ledger](https://github.com/mayank201181/Claudemacrotrades/tree/"
        "9d8052a742960f610468e3fbab950ae261984177/research/c03) supplies monthly prints and calendar surveys. "
        f"Of {len(p)} releases, {total} have a qualifying pre-release survey and {len(p) - total} use retrospective "
        f"estimates. The joint group has {j.timing.eq('pre_release').sum()} pre-release surveys. "
        f"Only {strict} observations overall have a strict survey and enough earlier strict surveys to form an SD. "
        f"That leaves {j.pre_z.notna().sum()} in the joint group. "
        f"{p.actual_basis.eq('calendar_first_proxy').sum()} actuals use a first-print calendar proxy.",
        "For each print at time t, divide the raw miss by the sample SD of all prior misses in the three calendar "
        "years ending just before t. Include zero misses and require eight observations. The 2009–11 history seeds the scale. "
        "For 23 Dec 2026 the window starts 23 Dec 2023 at 13:30 UTC and ends just before 23 Dec 2026 at 13:30 UTC, "
        f"giving {scale:.4f} pp (n={scale_n}). Fit each slope with an intercept, including in-line prints, "
        "only for n ≥5 with variation in the regressor. No surprise is known when defining the market state.",
        "Treasury CMT is around 15:30 New York, DXY uses a vendor daily mark assigned 21:00 UTC, and the four "
        "bilateral pairs extend C03 using the 17:00 New York bar in quoted orientation. [C12 states](t04_states.md) "
        "use each instrument’s own previous mark. The pricing date is anchored to the last US 2y session. "
        "Market closures can postpone D0. Each endpoint is dated in the [ledger](t04_events.csv). "
        "D1, D5 and D20 end one, five and twenty observed sessions after D0, retaining the pre-print base. "
        "DRIFT_1_5 runs from D0 to D5. Incomplete windows are left empty. Intervening events matter most at longer horizons. "
        "The code checks both all-survey and strict-survey slopes against C03 for both Treasury yields and DXY "
        "over all five windows. The four bilateral pairs have no published C03 core PCE cells.",
        "## What the meeting filter measures",
        table(["Source", "First PCE", "Last PCE", "n", "Hike >70%"], rows),
        "Use the next scheduled FOMC, including the originally scheduled 18 Mar 2020 decision ahead of the emergency "
        "actions. For July–November 2026 sum the public FedWatch archive’s probability mass above the current range. "
        "July and August use settlement exports. September–November use US trade-day snapshots during the post-close "
        "market break. For other dates estimate a signed step from monthly ZQ prices. With adjacent 25 bp outcomes "
        "the implied probability of any hike is the step divided by 25 bp, bounded to [0, 1]. Thus a step strictly "
        "above 17.5 bp enters the high group, even when 50 or 75 bp is in play. This is a proxy. A futures mean alone "
        "cannot identify a general probability distribution. Term premia, the effective-rate basis and month ends matter.",
        "For a decision on day d in a D-day month, assume the new rate applies the next day. Use rate = 100 less "
        "contract price. For a clean following month (post), multiply following less meeting-month rate by D/d. "
        "For a clean unexpired preceding month (pre), multiply meeting less preceding rate by D/(D−d). "
        "Only a month free of scheduled decisions qualifies. Prefer the less amplified pair and require at least "
        "four days in the denominator. When neither qualifies use C12’s current-month EFFR strip (MTD) or, "
        "for a future month, project the most recent H.15 EFFR strictly before the quote through decision day (EFFR) "
        "and scale the rate difference by D/(D−d). No subsequent Fed action or post-release contract price is used.",
        "Data span several public archives. The early history uses named ZQ contracts with positive volume. "
        "The ZQ.c series maps the current calendar month to the nearby contract and later months to successive contracts. "
        "Its UTC day bars can contain "
        "trades after 17:00 New York, so all eleven use the preceding completed UTC day, one date earlier than "
        "the 2y mark. No bridge date enters the high group. The aistatcharts delivery-month series uses settlement "
        "or close. These methods may disagree around 70%. A single official timestamped archive would improve this split.",
        f"On 18 Dec 2026 the January and February 2027 Yahoo ZQ last-trade stamps were {live.at['last', 'jan_et']} "
        f"and {live.at['last', 'feb_et']} New York. The {live.at['last', 'feb_less_jan_rate_bp']:.1f} bp implied "
        "spread × 31/27 isolates the 27 Jan step because February has no decision. "
        f"C12 gives {live.at['last', 'priced_bp']:.2f} bp ({live.at['last', 'hike_pct']:.1f}%). "
        f"The vendor daily close field gives {live.at['daily', 'priced_bp']:.2f} bp ({live.at['daily', 'hike_pct']:.1f}%). "
        "Both clear 70%. The [derived spread receipt](t04_friday.csv) preserves the snapshot after the vendor’s "
        "last-trade metadata rolls. The provisional state can change before the 22 Dec close.",
    ]
    (CODE / "t04_note.md").write_text("\n\n".join(out) + "\n")


def main():
    inputs()
    poll, provider = forecast()
    live = friday()
    p, sd, sd_n = panel()
    panels, targets = {}, {}
    for a in ASSETS:
        panels[a], targets[a] = observations(a, p)
    stats = sensitivity(p, panels)
    j = p.loc[regimes(p)[JOINT]].copy()
    for name, frame in panels.items():
        j[name] = frame.D0
    zc = j.z - j.z.mean()
    j["contribution"] = zc * (j.US2Y - j.US2Y.mean()) / (zc @ zc)
    coefficient = stats.at[(JOINT, "US2Y"), "slope_1sd"]
    assert np.isclose(j.contribution.sum(), coefficient)
    share = j.at[pd.Timestamp("2023-02-24"), "contribution"] / coefficient
    y, eur = targets["US2Y"], targets["EURUSD"]
    assert y.w_start == pd.Timestamp("2026-12-11") and y.w == 7
    assert eur.report == pd.Timestamp("2026-12-16") and eur.released == END
    assert eur.net < 0 and eur.pctile < 1
    assert (j.loc[j.z.lt(0), "US2Y"].values == [0, 0, 2]).all()
    assert 17.5 < live.at["last", "priced_bp"] <= 25
    assert (len(j), j.z.gt(0).sum(), j.z.lt(0).sum()) == (15, 3, 3)
    assert (stats.loc[(SINGLE, "US2Y"), ["n", "hot", "soft"]].to_numpy() == [7, 1, 2]).all()
    plot(j)
    notes(p, j, stats, live, sd, sd_n, share)
    rows = [("All", "All"), (">70% hike", "Hike >70%"), ("≤70% hike", "Hike ≤70%"),
            ("2y rose", "2y up"), ("2y flat/fell", "2y flat/down"), (">70% + rose", JOINT),
            ("↳ ≤25 bp", SINGLE), ("↳ >25 bp", MULTI)]
    slim = fmt(stats.at[(SINGLE, "US2Y"), "slope_1sd"])
    body = (
        "**The 2y response to hot prints is fragile.** With >70% priced for a hike at the next FOMC "
        "and the 2y up over five prior marks, "
        f"24 Feb 2023 accounts for {share:.0%} of the {fmt(coefficient)} bp/SD D0 slope (n=15). "
        f"Cap pricing at 25 bp and the slope flips to {slim} bp/SD (n=7, one hot). "
        "On the three soft prints among all 15, the 2y moved 0, 0 and +2 bp.\n\n"
        f"**Consensus is +{poll} m/m** across three calendars. "
        f"Trading Economics separately forecasts +{provider}. GDP and durable goods arrive at the same time. "
        f"At 16:59 NY on 18 Dec, Jan–Feb ZQ implied {live.at['last', 'priced_bp']:.1f} bp "
        f"for 27 Jan ({live.at['last', 'hike_pct']:.1f}% of 25 bp). The 2y rose {y.w:.0f} bp "
        "over five marks from 11 to 18 Dec. Refresh both on 22 Dec.\n\n"
        "**D0 per +1 SD.** Last mark before release to first after, Jan 2012–Nov 2026. "
        "CMT near 15:30 NY, DXY daily proxy, bilateral FX at 17:00 NY. FX in log %. "
        f"Surprise SD uses the preceding three years ({sd:.3f} pp now, n={sd_n}). "
        "Counts are hot / in line / soft. The final two rows split the joint group by bp priced.\n\n"
        + displayed_slopes(stats, rows) + "\n\n"
        f"Leveraged funds were net short {abs(eur.net) / 1e3:.1f}k EUR futures on 16 Dec "
        "(bottom 1% over three years, released 18 Dec). A soft print could squeeze them, "
        f"but EURUSD rose on only {j.loc[j.z.lt(0), 'EURUSD'].gt(0).sum()}/3 soft joint cases. "
        f"Hike odds mostly use futures proxies. {j.timing.eq('retrospective').sum()} of 15 polls are retrospective. "
        "[Pricing, dates and source audit](code/t04_note.md) · [All slopes](code/t04_slopes.csv)"
    )
    publish("04", title="US core PCE · Wednesday 23 Dec, 21:30 SGT", body=body,
            headline=f"With >70% hike pricing and 2y up over five marks, the 2y moved {fmt(coefficient)} bp per "
                     f"core PCE surprise SD from last mark before to first after (n=15). "
                     f"At ≤25 bp priced the slope was {slim} bp/SD (n=7).",
            n=len(j), caveat=f"Only one hot print in the seven. One date supplies {share:.0%} of the broader "
                            "slope. Hike probabilities use futures proxies and surveys include retrospective quotes.",
            assets=list(ASSETS),
            wanted=["A single timestamped FedWatch next-meeting probability archive and complete pre-release core "
                    "PCE polls. The scan uses four pricing sources and retrospective survey fields where necessary."])


if __name__ == "__main__":
    main()
