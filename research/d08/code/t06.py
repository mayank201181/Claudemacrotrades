"""D08 §6. Cross-market timing on shared Brent dates. Every analysis unit is a day."""
import numpy as np
import pandas as pd

from common import (BRICK, GREY, NAVY, TEAL, chart, finish, fmt, publish, record,
                    states, table)
from sources import CODE, END
from t06_inputs import inputs, matches, oil_series, universe

THEMES = ["Ceasefire", "Strike"]
TITLE = "Middle East prediction markets and Brent"
MOVES = ["prev", "D0", "next"]
WINDOW = ("1 Jan 2024–23 Sep 2026. Last YES-equivalent trade before 16:00 London on adjacent oil sessions "
          "D−1 and D, contract changes aggregated by question family then day. Threshold in pp. "
          "Pre-state through D−1 on quoted Brent M1, CFTC NYMEX managed money. "
          "Brent % on one barrel with roll at expiry. D0 is D−1 close → D close. "
          "Next is D close → next oil close, a separate one-session return.")


def save(df, name):
    df.to_csv(CODE / ("t06_" + name + ".csv"), index=False, float_format="%.10g", date_format="%Y-%m-%d")


def aggregate(x, oil, method="median"):
    """Differences are within an identical contract, even when the eligible set changes."""
    if method == "highest":
        chosen = x.sort_values(["old_volume_usd", "platform_id"]).drop_duplicates("event", keep="last")
        delta = chosen.set_index("event").change
    else:
        field = "vwap_change" if method == "vwap" else "change"
        agg = "mean" if method == "mean" else "median"
        delta = x.groupby(["event", "event_key"])[field].agg(agg).groupby(level=0).agg(agg)
    out = oil.join(delta.rename("pp"), how="inner").sort_index()
    assert out[MOVES + ["pp"]].notna().all().all() and out.index.is_unique
    out["pp"] = out.pp.round(2)
    return out.rename_axis("event")


def comparisons(x, oil):
    """Alternative clocks, conditioning, terminal prints and composition. Rows overlap."""
    rows = []
    for theme in THEMES:
        pool = x[x.theme.eq(theme)]
        strict = pool[~pool.attack]
        y = pool[pool.base]
        variants = [
            ("Main", y, "median"),
            ("Iran", y[y.iran], "median"),
            ("Other", y[~y.iran], "median"),
            ("No roll", y[~y.roll], "median"),
            ("Calendar", y[y.calendar], "median"),
            ("Consecutive cuts", y[y.gap.eq(1)], "median"),
            ("Weekend or holiday", y[y.gap.gt(1)], "median"),
            ("Final-hour VWAP", y[y.age.lt(1) & y.old_age.lt(1) & y.vwap_change.notna()], "vwap"),
            ("Highest prior volume", y, "highest"),
            ("Mean", y, "mean"),
            ("No turnover floor", strict[strict.fresh & strict.open], "median"),
            ("Prior liquidity only", strict[strict.old_liquid & strict.old_live & strict.fresh
                                             & strict.lead.ge(2)], "median"),
            ("Metadata aligned", y[y.opened_at.le(y.old_last_ts) &
                                   y.end_date.dt.tz_localize(None).dt.normalize().eq(y.deadline)], "median"),
            ("All matched trades", strict, "median"),
        ]
        if theme == "Strike":
            variants.append(("Include attacks", pool[pool.eligible], "median"))
        else:
            variants.extend([("New", y[~y.extension], "median"), ("Continuity", y[y.extension], "median")])
        variants.extend((str(year), g, "median") for year, g in y.groupby(y.event.dt.year))
        for sample, sub, method in variants:
            a = aggregate(sub, oil, method)
            rise = a[a.pp.ge(5) & a.D0.lt(0)]
            row = dict(theme=theme, variant=sample, first_pre=a.pre.min(), first=a.index.min(),
                       last=a.index.max(), last_exit=a.end1.max(), days=len(a), pairs=len(sub),
                       contracts=sub.platform_id.nunique(), families=sub.event_key.nunique(),
                       rise_down_n=len(rise), rise_down_up=(rise["next"] > 0).sum(),
                       rise_down_median=rise["next"].median())
            for k in MOVES:
                row[k] = a.pp.corr(a[k])
                row["rank_" + k] = a.pp.rank().corr(a[k].rank())
            for category, sample in [("consecutive", rise[rise.gap.eq(1)]),
                                     ("long_gap", rise[rise.gap.gt(1)])]:
                row[category + "_n"] = len(sample)
                row[category + "_up"] = sample["next"].gt(0).sum()
                row[category + "_median"] = sample["next"].median()
            rows.append(row)
    summary = pd.DataFrame(rows)
    save(summary, "leadlag")
    return summary.set_index(["theme", "variant"], verify_integrity=True)


def ledger(x, oil):
    """Keep IDs for inspection but no downloaded price panels or individual transactions."""
    c = x[x.base].copy()
    c["id"] = c.platform_id.str[:10]
    keys = ["theme", "id", "platform_id", "event_key", "title", "iran", "extension", "deadline"]
    contracts = c.groupby(keys, as_index=False).event.agg(["min", "max", "size"])
    assert len(contracts) == c.platform_id.nunique() and contracts.id.is_unique
    save(contracts.rename(columns={"min": "first_D", "max": "last_D", "size": "n"}), "contracts")
    parts = []
    for theme in THEMES:
        u = c[c.theme.eq(theme)]
        g = u.groupby("event")
        days = aggregate(u, oil)
        days.insert(0, "theme", theme)
        days["ids"] = g.id.agg(" ".join)
        days["contracts"] = g.size()
        days["families"] = g.event_key.nunique()
        days["max_age_h"] = pd.concat([g.age.max(), g.old_age.max()], axis=1).max(axis=1)
        days["min_days_left"] = g.lead.min()
        days["iran_present"] = g.iran.any()
        days["large"] = days.pp.abs().ge(5)
        days["oil_sign"] = np.sign(days.pp) * (-1 if theme == "Ceasefire" else 1)
        days["opposite"] = days.oil_sign.mul(days.D0).lt(0)
        days["signed_next"] = days.oil_sign.mul(days["next"]).where(days.oil_sign.ne(0))
        parts.append(days.reset_index())
    d = pd.concat(parts, ignore_index=True)
    assert d.groupby("theme").size().tolist() == [364, 355] and d.event.nunique() == 503
    assert d["max_age_h"].lt(6).all() and d.min_days_left.ge(2).all()
    assert not d.duplicated(["event", "theme"]).any()
    assert d.prev2.lt(d.pre).all() and d.pre.lt(d.event).all() and d.event.lt(d.end1).all()
    save(d, "daily")
    return d


def condition(d, front):
    st = states("Brent", px=front, local=True)
    assert st.index[-1] == END
    target = st.iloc[-1]
    big = d[d.large].merge(st.reset_index(drop=True), on="pre", validate="many_to_one")
    big["context"] = big.apply(lambda r: f'{r.theme} {fmt(r.pp)} pp', axis=1)
    for theme in THEMES:
        for op in [1, -1]:
            w = big[big.theme.eq(theme) & big.pp.mul(op).ge(5)]
            phrase = "rose ≥5 pp" if op == 1 else "fell ≥5 pp"
            record("06", "Brent", w, target, ["D0", "next"], WINDOW,
                   label=f"{theme} odds {phrase}")
    bounce = big[big.theme.eq("Ceasefire") & big.pp.ge(5) & big.D0.lt(0)]
    record("06", "Brent", bounce, target, ["next"], WINDOW, label="Ceasefire odds rose ≥5 pp and Brent fell")
    assert len(bounce) == 39 and bounce["next"].gt(0).sum() == 26
    one, gap = bounce[bounce.gap.eq(1)], bounce[bounce.gap.gt(1)]
    assert (len(one), one["next"].gt(0).sum()) == (28, 23)
    assert (len(gap), gap["next"].gt(0).sum()) == (11, 3)
    assert gap.pre.dt.weekday.eq(4).all() and gap.gap.eq(3).all()
    for group, label in [(one, "Consecutive calendar dates"), (gap, "Friday to Monday")]:
        record("06", "Brent", group, target, ["next"], WINDOW,
               label=label + " · ceasefire rose ≥5 pp and Brent fell")
    return big, bounce


def num(x):
    return fmt(x, 3)


def corr_table(z, groups):
    rows = []
    for name in groups:
        for theme in THEMES:
            if (theme, name) in z.index:
                r = z.loc[theme, name]
                rows.append([theme, name, f"{r['first']:%d %b %y}–{r['last']:%d %b %y}",
                             r.contracts, r.days, *[num(r[k]) for k in MOVES]])
    return table(["YES", "Sample", "First–last D", "IDs", "Dates", "Prior", "Same", "Next"], rows)


def jump_table(big):
    rows = []
    for (theme, up), h in big.groupby(["theme", big.pp.gt(0)]):
        bad = h[h.opposite]
        rows.append([theme + (" ↑" if up else " ↓"), len(h), fmt(h.D0.median()), fmt(h["next"].median()),
                     int(h["next"].gt(0).sum()), f"{bad.signed_next.gt(0).sum()}/{len(bad)}",
                     fmt(bad.signed_next.median())])
    return table(["Move ≥5 pp", "Dates", "D0 %", "Next %", "Next up", "Catch-up", "Signed next %"], rows)


def bounce_table(d, bounce):
    a = d[d.theme.eq("Ceasefire") & d.D0.lt(0)]
    rows = []
    other = a[a.pp.lt(5)]
    for name, x in [("All", bounce), ("Consecutive cuts", bounce[bounce.gap.eq(1)]),
                    ("Friday to Monday", bounce[bounce.gap.gt(1)]),
                    ("Loss ≤2%", bounce[bounce.D0.ge(-2)]),
                    ("Loss >2%", bounce[bounce.D0.lt(-2)]), ("Other down days", other),
                    ("Other · consecutive", other[other.gap.eq(1)]),
                    ("Other · longer gap", other[other.gap.gt(1)])]:
        r = x["next"]
        rows.append([name, len(x), fmt(x.D0.median()), int((r > 0).sum()),
                     *[fmt(q) for q in [r.median(), r.mean(), r.min(), r.max()]]])
    return table(["Brent fell", "Dates", "D0 %", "Next up", "Next median", "Mean", "Min", "Max"], rows)


def figure(z, bounce):
    fig, left = chart("The link between odds and Brent faded by the next close",
                      "Polymarket YES change at 16:00 London, D−1 to D. Brent returns in % over adjacent oil closes.",
                      height=5.1)
    left.set_position([.086, .25, .375, .445])
    right = fig.add_axes([.582, .25, .375, .445])
    for x, title, detail in [
            (.056, "Correlation with Brent", "Brent close ending D−1, D or D+1"),
            (.546, "Brent from D to D+1", "Ceasefire odds rose ≥5 pp and Brent fell on D")]:
        fig.text(x, .775, title, fontsize=11.5, weight="bold")
        fig.text(x, .718, detail, fontsize=9, color=GREY)
    left.axhline(0, color=GREY, lw=.8)
    for theme, color, offset in [("Ceasefire", TEAL, -.20), ("Strike", BRICK, .20)]:
        row = z.loc[theme, "Main"]
        values = row[MOVES].values.astype(float)
        xx = np.arange(3) + offset
        left.bar(xx, values, width=.265, color=color)
        for x, y in zip(xx, values):
            rise = y > 0
            left.text(x + .055 * np.sign(offset), y + (.014 if rise else -.014), num(y), ha="center", fontsize=8.2,
                      va="bottom" if rise else "top", color=color, weight="bold")
    left.set_xticks([0, 1, 2], ["Prior", "Same", "Next"])
    left.set_xlim(-.59, 2.59)
    left.set_yticks([-.3, -.15, 0, .15, .3])
    left.set_ylim(-.345, .36)
    for j, (theme, color) in enumerate(zip(THEMES, [TEAL, BRICK])):
        n = z.loc[(theme, "Main"), "days"]
        fig.text(.091 + j * .19, .134, f"■  {theme}  n={n}", weight="bold", fontsize=9, color=color)
    right.axhline(0, color=GREY, lw=.8)
    right.grid(axis="y")
    labels = []
    for j, (group, name, color) in enumerate([(bounce[bounce.gap.eq(1)], "Consecutive dates", TEAL),
                                              (bounce[bounce.gap.gt(1)], "Friday to Monday", BRICK)]):
        y = group["next"].sort_values().to_numpy()
        offsets = np.resize(np.array([0., -.12, .12, -.21, .21]), len(y))
        right.scatter(j + offsets, y, s=31, linewidth=.6, edgecolor="white", color=color, zorder=3)
        mid = np.median(y)
        right.hlines(mid, j - .3, j + .3, color=NAVY, lw=1.7, zorder=4)
        labels.append(f"{name}\n{(y > 0).sum()}/{len(y)} up  ·  {fmt(mid)}%")
    right.set_ylim(-6.15, 6.3)
    right.set_xlim(-.55, 1.55)
    right.set_xticks([0, 1], labels, fontsize=8.8)
    right.set_yticks([-6, -3, 0, 3, 6], ["−6%", "−3%", "0%", "+3%", "+6%"])
    finish(fig, "06",
           "Almeida et al. public trade snapshots and T05 prompt Brent. Dates screened 1 Jan 2024–23 Sep 2026. "
           "Dots are one-session moves. Bars on the right mark medians. No gap longer than a weekend in the 39 cases.")


def timing(z, d, big, bounce):
    weekend = bounce[bounce.gap.gt(1)]
    rows = [[r.pre.strftime("%d %b %y"), r.event.strftime("%d %b %y"), r.end1.strftime("%d %b %y"),
             fmt(r.pp), fmt(r.D0), fmt(r.next)] for r in weekend.itertuples()]
    gaps = table(["Pre", "D", "Exit", "YES pp", "D0 %", "Next %"], rows)
    shock = d[d.event.eq(pd.Timestamp("2026-04-08")) & d.theme.eq("Ceasefire")].iloc[0]
    assert shock.ids == "0xc7140ddb" and shock.pp == 28.1 and round(shock.D0, 2) == -13.29
    assert len(big[big.opposite].event.unique()) == 75
    body = f"""# Middle East odds and Brent · timing and coverage

[Scan](../stands_out.md) · [Dated observations](t06_daily.csv) · [Contract IDs and titles](t06_contracts.csv) · [Alternative samples](t06_leadlag.csv) · [Pre-event states](t06_states.md) · [Receipts](t06_sources.csv)

## Lead and lag

Screened 1 Jan 2024–23 Sep 2026. Each row uses one observation per date D. Take the change in the YES price in percentage points between the 16:00 London snapshots on adjacent oil sessions D−1 and D. The columns give Pearson correlation with the one-barrel Brent return **D−2 → D−1**, **D−1 → D** or **D → D+1**, all close to close. The final column starts after the second odds snapshot under the usual settlement clock. The prior return can overlap the first few hours of the odds window. Daily marks cannot establish which market moved first.

{corr_table(z, ["Main", "Iran", "Other", "New", "Continuity"])}

There are 503 distinct days, including 216 in both groups. Iran includes titles mentioning Iran, Tehran or Fordow. Other uses the remaining contracts. New excludes continuations and extensions. Subsets are aggregated again, so many dates overlap. Continuity has the strongest next-close association, concentrated in one conflict period starting April 2026. A broad ceasefire label can still proxy a different shock. On 8 Apr 2026, Brent fell 13.29% from the preceding close while the only eligible ceasefire contract, Israel–Hezbollah, gained 28.10 pp. Several US–Iran questions had already resolved by the cutoff.

## When the oil move disagreed

Require a move of at least 5 pp in either direction from D−1 to D. D0 and Next are median Brent returns over the same and following oil session, in %. The catch-up denominator counts days with the **opposite** D0 sign to that implied by the odds. Higher strike or lower ceasefire odds imply higher oil for this comparison. The numerator counts those that moved as implied on the next session. The last column gives the median next return signed in that direction within the denominator.

{jump_table(big)}

Brent caught up in 30/57 ceasefire cases and 10/19 strike cases. Respective signed medians were +0.08% and +0.03% over D → D+1. One day belonged to both groups, leaving 75 distinct dates. The [daily file](t06_daily.csv) identifies these rows with both `large` and `opposite` true. It gives each entry and exit, contributing IDs, contract counts and the Brent response.

## When ceasefire odds rose and oil fell

Require a ≥5 pp ceasefire rise **and** a lower prompt Brent close over D−1 → D. The 39 observations run from 26 Sep 2024 to 22 Sep 2026. Other down days have a matched ceasefire change below +5 pp. All next returns are D close → next observed oil close, in %. Rows overlap.

{bounce_table(d, bounce)}

The gap is **before entry**. Brent fell further on the initial Friday–Monday leg, and six of the eleven Mondays came in 2026. Only two of the eleven started at or below the 50-session mean. Larger initial losses also had weaker rebounds. This descriptive split cannot isolate a calendar effect. Using the last-hour YES VWAP at both endpoints leaves 18/21 next closes higher after consecutive dates (median +1.22%) and 3/10 after longer breaks (−1.05%). No matched move in the main sample crossed a break longer than a weekend.

{gaps}

## Clocks, filters and sensitivity

- **Independent public archive.** Almeida, Pelosi, Wirachapong and Claudel's [MFE 230GB study](https://github.com/Romain-Alm/230gb-pm-fx/blob/ccaa2211657fa37e917887ba79306e8b7816bbf4/README.md) publishes processed trade snapshots from Probalytics. Its broad macro prefilter covers 124,626 questions and 1,873,553 sparse daily rows on two venues. Both end partway through 24 Sep 2026, so 23 Sep is the final full day. The 21 Dec Brent state is current. There is no accompanying December odds observation. No order books or bid–ask quotes entered this scan.
- **Positive YES wording.** The [screen](t06_inputs.py) finds dated, binary ceasefire or strike questions naming a regional participant or target. It excludes races, negations, numerical count markets, odds-on-odds, vague deadlines and exact-day lotteries. A deadline comes from the question itself, using its first unexpired occurrence after listing when the year is absent. “Before” ends on the prior date. The 157 ceasefire and 413 strike candidates were all on Polymarket. After matching and filters 89 and 237 respectively contributed. No Kalshi question qualified in this prefiltered archive.
- **Active contracts.** Require the same contract on consecutive Brent dates. Use the last trade strictly before each cut, expressed as a YES price. Both prints must be less than six hours old, between 1% and 99% inclusive and backed by at least five trades and USD 1,000 during each snapshot day. Exclude contracts resolved by either cut. The study measures volume as the sum of absolute price × size. The named deadline must be at least two calendar dates beyond D. Changes are rounded to 0.01 pp, aggregated by median within each event key and then by median across keys for the day, again rounded to 0.01 pp. There is no price fill and no subtraction across different contracts.
- **Oil.** The [T05 curve](t05_audit.md) uses quoted M1 for pre-state and rolls one barrel at the outgoing prompt close. Return equals the new close less the same delivery's previous price, divided by the previous M1 quote. This removes the price jump at the switch. Roll dates in 2024–25 are approximate. The series switches to named NYMEX BZ contracts on 9 Sep 2026. D−1 is the last close before the new odds snapshot. CFTC data are NYMEX managed money. The [state tables](t06_states.md) use 21 Dec M1 for comparison, with no assumed odds signal.

{corr_table(z, ["Calendar", "No roll", "Final-hour VWAP", "Prior liquidity only", "Metadata aligned", "All matched trades", "Include attacks"])}

Calendar requires all four oil dates D−2 through D+1 to be consecutive calendar dates. No roll excludes switches in any of those three returns. The VWAP uses only trades in 15:00–16:00 London on both dates, weighted by the study's USD turnover. Prior liquidity only keeps the age and deadline filters and applies price, unresolved and liquidity conditions only on D−1. Metadata aligned adds a check that the opening stamp predates the prior print and the recorded end date matches the title. All matched trades drops all activity, expiry and resolution filters. Include attacks also admits titles explicitly using “attack”. Further rows in [the ledger](t06_leadlag.csv) vary aggregation, liquidity and years. These are overlapping descriptions of a changing set of contracts.
"""
    (CODE / "t06_timing.md").write_text(body)


def main():
    paths = inputs()
    u = universe(paths)
    front, oil = oil_series()
    x = matches(paths, u, oil)
    d = ledger(x, oil)
    z = comparisons(x, oil)
    big, bounce = condition(d, front)
    figure(z, bounce)
    timing(z, d, big, bounce)
    short = corr_table(z, ["Main", "Iran"])
    body = f"""**Skip the next-day Brent trade on odds alone.** Among these contracts, Iran ceasefire odds had the strongest same-day link. When Brent defied a ≥5 pp odds shift on D, it moved in the implied direction from D to the next close in 30/57 ceasefire cases and 10/19 strike cases.

Polymarket YES changes between 16:00 London snapshots on oil dates D−1 and D, aggregated within each theme. Correlation with prompt Brent % over D−2 → D−1, D−1 → D and D → D+1 closes. Brent normally settles later. Rows overlap.

{short}

After a ≥5 pp rise in ceasefire odds, median D → D+1 Brent was +0.56% if M1 started at or below its 50-day mean (n=33) vs +0.21% above (34). When Brent also fell on D, it rebounded over the next session in 23/28 cases with consecutive calendar dates vs 3/11 Friday–Monday cases. Monday losses were larger. No break exceeded a weekend. The study has no December 2026 odds.

**Mechanism.** The weekend reversal story is unknown. [Clocks, alternative prices and every gap](code/t06_timing.md)"""
    publish("06", TITLE, body,
            "Polymarket YES changes at 16:00 London on adjacent oil dates D−1 to D correlated with "
            "Brent close returns D−1 to D / D to D+1 at −0.237 / +0.016 for ceasefires (364 dates) "
            "and +0.292 / +0.002 for strikes (355).",
            d.event.nunique(),
            "503 distinct days, 216 shared. Brent normally settles later. Ceasefire matches ended 23 Sep "
            "2026, strikes 26 Jun 2026. None of the 39 rebound setups crossed a break longer than a weekend.",
            ["Brent M1", "Polymarket ceasefire", "Polymarket strike"],
            ["Polymarket CLOB and price history, Kalshi order books and trade history through 21 Dec. "
             "Both direct venues are outside the allowlist. The independent study ends with a partial 24 Sep. "
             "No matching Kalshi titles passed the screen."])
    print("T06", len(d), "theme dates,", d.event.nunique(), "unique oil sessions,", len(bounce), "reversals screened")


if __name__ == "__main__":
    main()
