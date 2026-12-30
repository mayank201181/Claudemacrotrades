"""Brent above $2/bbl. Price screens, rolling contract P&L and spread paths."""
import numpy as np
import pandas as pd

from common import (BRICK, GREY, INK, NAVY, TEAL, chart, finish, fmt,
                    nearest, publish, record, split, states, table)
from sources import CODE, END
from t05_inputs import panel, sym

T = "05"
TITLE = "Brent backwardation above $2/bbl"
HORIZONS = (5, 20)
WINDOW = ("2 Jan 1990–21 Dec 2026. Every M1−M2 close > $2/bbl. Pre-state ends one oil close earlier. "
          "Signal close to +5 / +20 observed closes, holding one barrel and rolling at the "
          "outgoing prompt close. NYMEX Brent managed money applies to the whole curve.")


def returns(p, horizon, leg):
    """One fixed barrel. Include any switch at entry. Do not include a roll at exit."""
    s = p[f"CO{leg}"]
    c = p[f"credit{leg}"]
    raw = s.diff(horizon).shift(-horizon).round(2)
    credit = c.diff(horizon).shift(-horizon).round(2)
    return 100 * raw / s, 100 * credit / s, 100 * (raw + credit).round(2) / s


def events(p):
    # All comparisons in integer cents, including strict $2.00 and inclusive 50% tests.
    assert p.above.iloc[-1] and p.index[-1] == END
    cents = p.spread.mul(100).round().astype(int)
    dates = p.index.to_series()
    z = pd.DataFrame(index=p.index)
    z["event"] = dates
    z["source"] = p.source
    z["pair"] = p.front.astype(str) + "/" + (p.front + 1).astype(str)
    z["last_trade"] = p.last_trade
    z["at_switch"] = p.switch
    z["spread0"] = p.spread
    z["implied1"] = 100 * p.spread / p.CO2
    z["implied2"] = 100 * p.spread23 / p.CO3
    z["day"] = np.arange(len(z))
    z["fresh"] = p.above & ~p.above.shift(1, fill_value=False)
    z["run"] = z.fresh.cumsum()
    z["day_in_run"] = z.groupby("run").cumcount() + 1
    z["spaced"] = False
    next_valid = 0
    for n in np.where(p.above)[0]:
        if n >= next_valid:
            z.loc[p.index[n], "spaced"] = True
            next_valid = n + 21
    # C12 sign on unadjusted nearby prices alongside economically held returns.
    z["pre"] = dates.shift(1)
    z["week_start"] = dates.shift(6)
    z["month_start"] = dates.shift(22)
    z["week1"] = p.CO1.pct_change(5).shift(1) * 100
    z["month1"] = (p.CO1 / p.CO1.shift(21) - 1).shift(1) * 100
    z["month2"] = (p.CO2 / p.CO2.shift(21) - 1).shift(1) * 100
    z["month_spread"] = p.spread.diff(21).shift(1).round(2)
    # Start with the pair live at D−1 and look back to D−22, including across a roll.
    # When two rolls would require M4, the fixed-pair move stays missing.
    k = p.front.astype(int).diff(21).shift(1)
    prior = p.spread.shift(22).where(k.eq(0), p.spread23.shift(22).where(k.eq(1)))
    z["fixed_month_spread"] = (p.spread.shift() - prior).round(2)
    z["held_month_spread"] = (p.spread + p.credit1 - p.credit2).diff(21).shift().round(2)
    z["delayed_start"] = dates.shift(-1)
    z["generic_fill"] = p.source.eq("BZ=F / named BZ")
    fixed2_next = p.CO2.shift(-1).where(~p.switch, p.CO1.shift(-1))
    for leg in (1, 2):
        z[f"held_month{leg}"] = returns(p, 21, leg)[2].shift(22)
    for h in HORIZONS:
        z[f"exit{h}"] = dates.shift(-h)
        known = z[f"exit{h}"].notna()
        rolls = p.switch.rolling(h).sum().shift(1-h).where(known)
        z[f"rolls{h}"] = rolls
        z[f"generic_in_path{h}"] = z.generic_fill.rolling(h+1).max().shift(-h)
        # Return of the original M2 heading into prompt, if still listed at exit.
        fixed = p.CO2.shift(-h).where(rolls.eq(0), p.CO1.shift(-h).where(rolls.eq(1)))
        z[f"fixed2_{h}"] = (fixed / p.CO2 - 1) * 100
        z[f"next_fixed2_{h}"] = (fixed / fixed2_next - 1) * 100
        for leg in (1, 2):
            raw, credit, held = returns(p, h, leg)
            z[f"quoted{leg}_{h}"] = raw
            z[f"roll{leg}_{h}"] = credit
            z[f"pnl{leg}_{h}"] = held
            z[f"delayed{leg}_{h}"] = held.shift(-1)
        z[f"delayed_exit{h}"] = dates.shift(-h-1)
        floor = cents.rolling(h).min().shift(-h)
        z[f"spread_change{h}"] = p.spread.diff(h).shift(-h).round(2)
        z[f"floor{h}"] = floor / 100
        z[f"half{h}"] = (2 * floor <= cents).astype(float).where(known)
        z[f"half_at{h}"] = (2 * cents.shift(-h) <= cents).astype(float).where(known)
        z[f"under2_{h}"] = (floor <= 200).astype(float).where(known)
        z[f"under1_{h}"] = (floor <= 100).astype(float).where(known)
        z[f"flat{h}"] = (floor <= 0).astype(float).where(known)
        # A collapse in the same pair can only be seen while the starting prompt is live.
        halves = pd.DataFrame({i: (2 * cents.shift(-i) <= cents) &
                               p.front.shift(-i).eq(p.front) for i in range(1, h+1)})
        z[f"same_half{h}"] = halves.any(axis=1).astype(float).where(known)
        z[f"calendar{h}"] = (z[f"spread_change{h}"] +
                             p.credit1.diff(h).shift(-h) - p.credit2.diff(h).shift(-h)).round(2)
        assert z.loc[known, f"same_half{h}"].le(z.loc[known, f"half{h}"]).all()
        assert z.loc[known, f"rolls{h}"].isin([0, 1, 2]).all()
    assert z.loc[p.above, "month1"].notna().all()
    return z.loc[p.above & (z.index.year >= 1990)].copy()


def evidence(p, e):
    """Independent day-by-day check of same-contract rolls and the first-passage convention."""
    q = p[["CO1", "CO2", "CO3"]].values
    gap = p.spread.to_numpy()
    rolled = p.switch.to_numpy()
    for row in e.itertuples():
        i = row.day
        assert p.index[i-1] == row.pre and p.index[i-22] == row.month_start
        assert gap[i] > 2
        for h in HORIZONS:
            if i + h >= len(p):
                assert pd.isna(getattr(row, f"pnl1_{h}"))
                continue
            assert p.index[i+h] == getattr(row, f"exit{h}")
            movements = sum(q[t+1, :2] - (q[t, 1:3] if rolled[t] else q[t, :2])
                            for t in range(i, i+h))
            j = 1 - int(rolled[i:i+h].sum())
            assert j in (0, 1) and p.front.iloc[i+h] + j == p.front.iloc[i] + 1
            assert abs(100*(q[i+h, j]/q[i, 1]-1) - getattr(row, f"fixed2_{h}")) < 1e-8
            next_fixed = 100 * (q[i+h, j] / q[i+1, 1 - int(rolled[i])] - 1)
            assert abs(next_fixed - getattr(row, f"next_fixed2_{h}")) < 1e-8
            for leg in (1, 2):
                expected = 100 * movements[leg-1] / q[i, leg-1]
                assert abs(expected - getattr(row, f"pnl{leg}_{h}")) < 1e-8
            assert abs(movements[0]-movements[1]-getattr(row, f"calendar{h}")) < 1e-8
            assert (min(gap[i+1:i+h+1])*2 <= gap[i]) == getattr(row, f"half{h}")


def cuts(e):
    rally = e.week1.gt(0)
    narrow = e[rally & e.month_spread.lt(0)]
    wide = e[rally & e.month_spread.gt(0)]
    return {
        "All": e,
        "M1 rose": e[e.month1.gt(0)],
        "M1 fell": e[e.month1.lt(0)],
        "M1 flat": e[e.month1.eq(0)],
        "Held M1 rose": e[e.held_month1.gt(0)],
        "Held M1 fell": e[e.held_month1.lt(0)],
        "M1 fell, held M1 rose": e[e.month1.lt(0) & e.held_month1.gt(0)],
        "M2 rose": e[e.month2.gt(0)],
        "M2 fell": e[e.month2.lt(0)],
        "Spread widened": e[e.month_spread.gt(0)],
        "Spread narrowed": e[e.month_spread.lt(0)],
        "Spread flat": e[e.month_spread.eq(0)],
        "Week up, narrower": narrow,
        "Week up, wider": wide,
        "Week up, narrower first per run": narrow.groupby("run").head(1),
        "Week up, wider first per run": wide.groupby("run").head(1),
        "Week up, narrower before 2026": narrow[narrow.index.year < 2026],
        "Week up, narrower in 2026": narrow[narrow.index.year == 2026],
        "Week up, fixed pair narrower": e[rally & e.fixed_month_spread.lt(0)],
        "Week up, fixed pair wider": e[rally & e.fixed_month_spread.gt(0)],
        "Week up, held calendar lost": e[rally & e.held_month_spread.lt(0)],
        "First close in run": e[e.fresh],
        "20 closes skipped": e[e.spaced],
        "Day two": e[e.day_in_run.eq(2)],
        "No switch at entry": e[~e.at_switch],
        "Switch at entry": e[e.at_switch],
        "1990–2004": e[e.index.year < 2005],
        "2005–2021": e[e.index.year.isin(range(2005, 2022))],
        "2022": e[e.index.year == 2022],
        "2023–25": e[e.index.year.isin(range(2023, 2026))],
        "2026": e[e.index.year == 2026],
    }


def summary(e):
    stats = []
    for h in HORIZONS:
        groups = cuts(e)
        groups["Same prompt to exit"] = e[e[f"rolls{h}"].eq(0)]
        groups["Switched by exit"] = e[e[f"rolls{h}"].gt(0)]
        groups["Halved before roll (ex post)"] = e[e[f"same_half{h}"].eq(1)]
        groups["Halved after roll only (ex post)"] = e[e[f"half{h}"].gt(e[f"same_half{h}"])]
        groups["Did not halve (ex post)"] = e[e[f"half{h}"].eq(0)]
        groups["No BZ=F fill"] = e[e[f"generic_in_path{h}"].eq(0)]
        groups["M1 fell, same prompt"] = e[e.month1.lt(0) & e[f"rolls{h}"].eq(0)]
        groups["Week up, narrower, same prompt"] = e[
            e.week1.gt(0) & e.month_spread.lt(0) & e[f"rolls{h}"].eq(0)]
        groups["Through CO history only"] = e[e[f"exit{h}"].le("2026-09-08")]
        groups["Named BZ period"] = e[e.index > "2026-09-08"]
        groups["Spans CO-BZ seam"] = e[(e.index <= "2026-09-08") & e[f"exit{h}"].gt("2026-09-08")]
        for name, frame in groups.items():
            s = frame[frame[f"exit{h}"].notna()]
            rec = dict(group=name, horizon=h, n=len(s), runs=s.run.nunique(),
                       implied1=s.implied1.median(), implied2=s.implied2.median())
            for field in ("pnl1_", "pnl2_", "roll1_", "roll2_", "quoted1_", "quoted2_",
                          "calendar", "spread_change", "delayed1_", "delayed2_", "fixed2_",
                          "next_fixed2_"):
                y = s[f"{field}{h}"].dropna()
                key = field.rstrip("_")
                rec[key] = y.median()
                rec[key + "_up"] = int(y.gt(0).sum())
                rec[key + "_down"] = int(y.lt(0).sum())
                if field.startswith("delayed"):
                    rec["delayed_n"] = len(y)
            for f in ("half", "half_at", "same_half", "flat", "under1_", "under2_"):
                rec[f.rstrip("_")] = int(s[f"{f}{h}"].sum())
            stats.append(rec)
    return pd.DataFrame(stats).set_index(["group", "horizon"])


def register(p, e):
    items = [("M1", "CO1", "price", "pnl1_", "One-barrel M1 P&L as % of initial M1."),
             ("M2", "CO2", "price", "pnl2_", "One-barrel M2 P&L as % of initial M2."),
             ("M1−M2", "spread", "spread", "calendar",
              "Long M1, short M2 in $/bbl. Pre-moves in $/bbl and RV on daily changes.")]
    matches, extra, unique = {}, [], {}
    for label, col, kind, key, units in items:
        panel0 = states("Brent", px=p[col], local=True, kind=kind)
        history = e.loc[e.event.lt(END), ["event", "pair", "spread0", "exit5", "exit20", "run"]]
        history = history.join(panel0.shift(1))
        if col == "CO1":
            assert np.allclose(history.m, e.loc[history.index, "month1"])
        history["context"] = history.spread0.map(lambda v: f"${v:.2f}")
        for h in HORIZONS:
            history[f"+{h}"] = e[f"{key}{h}"]
        ref = panel0.loc[e.at[END, "pre"]].copy()
        assert ref.pre == e.at[END, "pre"]
        matches[label] = record(T, "Brent", history, ref, ["+5", "+20"],
                                f"{units} {WINDOW}", label=f"Brent {label}")
        ranked = nearest(history, ref, ["+5", "+20"], k=len(history))
        unique[label] = ranked.drop_duplicates("run").head(7).assign(series=label)
        fields = {"CO1": ["roll1_", "quoted1_"], "CO2": ["roll2_", "quoted2_", "fixed2_"],
                  "spread": ["half", "same_half", "flat"]}[col]
        keys = [f"{f}{h}" for f in fields for h in HORIZONS]
        extra.append(split(history.join(e[keys]), keys).assign(series=label))
    pd.concat(extra, ignore_index=True).to_csv(CODE / "t05_aux_splits.csv", index=False,
                                              float_format="%.8g")
    pd.concat(unique.values(), ignore_index=True).to_csv(CODE / "t05_unique.csv", index=False,
                                                        float_format="%.8g", date_format="%Y-%m-%d")
    return matches, unique


def plot(s):
    """Same events in both panels. Show timing of first halving separately."""
    order = ["All", "M1 rose", "M1 fell"]
    g = s.xs(20, level="horizon").loc[order]
    x = np.arange(len(g))[::-1]
    fig, ax = chart("Brent’s 20-session median turns positive after rolls",
                    "Every M1−M2 close above $2/bbl  •  D to D+20  •  Groups use the M1 quote from D−22 to D−1",
                    height=4.3)
    ax.remove()
    left = fig.add_axes([.169, .195, .366, .47])
    right = fig.add_axes([.588, .195, .378, .47])
    fig.text(.169, .744, "Median M1 return  (%)", color=NAVY, weight="bold", size=11)
    fig.text(.588, .744, "Spread halved by +20  (% of dates)", color=NAVY, weight="bold", size=11)
    for a in [left, right]:
        a.set_ylim(-.53, 2.53)
        a.grid(axis="x")
        a.tick_params(axis="x", pad=7, labelsize=8)
        a.spines["bottom"].set_visible(False)
    left.axvline(0, color=INK, lw=.8)
    for field, name, offset, color in [("quoted1", "Quoted front", .165, BRICK),
                                        ("pnl1", "Held and rolled", -.165, TEAL)]:
        y = g[field].to_numpy()
        left.barh(x+offset, y, height=.245, color=color, label=name)
        for i, v in zip(x+offset, y):
            left.text(v + np.sign(v) * .14, i, fmt(v), color=color, va="center",
                      ha="left" if v >= 0 else "right", weight="bold", size=8.6)
    left.set_xlim(-7.8, 3.7)
    left.set_xticks([-6, -4, -2, 0, 2])
    left.set_yticks(x, [f"{label}\n{n} dates" for label, n in zip(order, g.n)])
    total = (g.half / g.n * 100).to_numpy()
    same = (g.same_half / g.n * 100).to_numpy()
    right.barh(x, same, height=.39, label="Original pair", color=NAVY)
    right.barh(x, total-same, height=.39, left=same, label="Only after a roll", color="#a5c8cf")
    for idx, a, b in zip(x, same, total):
        right.text(a/2, idx, f"{a:.1f}", ha="center", va="center", size=9, color="white", weight="bold")
        right.text((a+b)/2, idx, f"{b-a:.1f}", ha="center", va="center", size=9, color=NAVY, weight="bold")
        right.text(b+1.6, idx, f"{b:.1f}%", ha="left", va="center", size=9, color=NAVY, weight="bold")
    right.set_yticks([])
    right.set_xlim(0, 69)
    right.set_xticks([0, 20, 40, 60])
    for a in [left, right]:
        a.legend(loc="lower left", bbox_to_anchor=(0, 1.015), ncol=2, fontsize=8.5,
                 handlelength=1.1, borderaxespad=0, labelspacing=.35, columnspacing=1.45)
    recent = s.loc[("2022", 20), "n"] + s.loc[("2026", 20), "n"]
    finish(fig, T, f"2 Jan 1990–21 Dec 2026  •  {recent}/{g.n.iloc[0]} in 2022 or 2026. "
           "Any close D+1 to D+20. Brent archives and NYMEX BZ proxy. Rounded.")


def paired(s, name, key, count=False):
    values = [s.loc[(name, h), key] for h in HORIZONS]
    return " / ".join(str(int(v)) if count else fmt(v) for v in values)


def core_table(s):
    keys = ["n", "pnl1", "pnl2", "roll1", "roll2", "half"]
    rows = [[name] + [paired(s, name, k, k in {"n", "half"}) for k in keys]
            for name in ("All", "M1 rose", "M1 fell")]
    return table(["D−22 → D−1", "n", "M1 %", "M2 %", "M1 roll pp", "M2 roll pp", "Halved, n"], rows)

def details(p, fixed, checks, e, s, matches, unique):
    d = e.iloc[-1]
    start = d.month_start
    dates = [start, pd.Timestamp("2026-11-30"), d.week_start, d.pre, END]
    feb = fixed[sym(p.front.iloc[-1])]
    mar = fixed[sym(p.front.iloc[-1] + 1)]
    price_table = table(
        ["New York close", "M1/M2", "M1", "M2", "M3", "M1−M2", "M2−M3", "Feb−Mar"],
        [[str(t.date()), f"{r.front}/{r.front+1}"] +
         [f"{v:.2f}" for v in (r.CO1, r.CO2, r.CO3, r.spread, r.spread23, feb.at[t]-mar.at[t])]
         for t, r in p.loc[dates].iterrows()])
    held_feb = 100*(feb.at[d.pre]/feb.at[start] - 1)
    pos = states("Brent", px=p.CO1, local=True).iloc[-2:]
    last, now = pos.iloc[0], pos.iloc[1]
    sample = p.loc["1990":]
    a, b = s.loc[("All", 5)], s.loc[("All", 20)]
    assert p.loc[:"1989", "above"].sum() == 0
    assert all(len(g) == 7 for g in matches.values())
    # Rolling P&L and implied roll. The medians are marginal.
    groups = ["All", "M1 rose", "M1 fell", "Held M1 rose", "Held M1 fell", "M1 fell, held M1 rose",
              "M2 rose", "M2 fell", "Spread widened", "Spread narrowed", "Same prompt to exit",
              "Switched by exit", "First close in run", "20 closes skipped", "No switch at entry",
              "Switch at entry", "Day two"]
    movement = table(
        ["Condition", "n", "Runs", "M1 %", "M2 %", "Fixed M2 %", "Calendar $", "Halved, n"],
        [[name] + [paired(s, name, k, k in {"n", "runs", "half"})
                   for k in ("n", "runs", "pnl1", "pnl2", "fixed2", "calendar", "half")]
         for name in groups])
    roll = table(
        ["Prior M1 quote", "Exit", "n", "Implied M1 / M2 %", "Quoted Δ %", "Roll pp", "Held %"],
        [[name, f"+{h}", int(r.n)] +
         [f"{fmt(r[k+'1'])} / {fmt(r[k+'2'])}" for k in ("implied", "quoted", "roll", "pnl")]
         for name in groups[:3] for h in HORIZONS for r in [s.loc[(name,h)]]])
    halving = table(
        ["Prior M1 quote", "Exit", "n", "≤$2", "≤$1", "≤$0", "Halved", "Same pair", "After roll only", "Half at exit"],
        [[name, f"+{h}", int(r.n)] +
         [int(v) for v in (r.under2, r.under1, r.flat, r.half, r.same_half, r.half-r.same_half, r.half_at)]
         for name in groups[:3] for h in HORIZONS for r in [s.loc[(name,h)]]])
    timing = table(
        ["First halving", "n", "Calendar $", "Long calendar up, n", "M1 %", "M2 %"],
        [[name.split(" (")[0]] + [paired(s, name, k, k in {"n", "calendar_up"})
                                 for k in ("n", "calendar", "calendar_up", "pnl1", "pnl2")]
         for name in ("Halved before roll (ex post)", "Halved after roll only (ex post)",
                      "Did not halve (ex post)")])
    # Separate clustered repetitions and lag-entry price risk.
    rally_groups = ["Week up, narrower", "Week up, wider", "Week up, narrower first per run",
                    "Week up, wider first per run", "Week up, narrower before 2026",
                    "Week up, narrower in 2026", "Week up, fixed pair narrower",
                    "Week up, fixed pair wider", "Week up, held calendar lost"]
    divergence = table(
        ["Prior state", "n", "Runs", "M1 %", "M2 %", "Fixed M2 %", "Fixed M2 down, n", "Calendar $"],
        [[name] + [paired(s, name, k, k in {"n", "runs", "fixed2_down"})
                   for k in ("n", "runs", "pnl1", "pnl2", "fixed2", "fixed2_down", "calendar")]
         for name in rally_groups])
    all_first = cuts(e)[rally_groups[2]]
    live = all_first.iloc[-1]
    inception = e[e.run.eq(live.run)].iloc[0]
    first = all_first.dropna(subset=["exit20"])
    assert live.event == END and live.day_in_run == 2
    assert inception.event == d.pre and inception.week1 < 0 < d.week1
    assert (first.event.iloc[1:].values > first.exit20.iloc[:-1].values).all()
    episodes = table(
        ["First D", "D+5", "D+20", "Week %", "Month Δ $", "Spread $", "M1 %", "Fixed M2 %"],
        [[str(t.date()) for t in (r.event, r.exit5, r.exit20)] +
         [fmt(r.week1), fmt(r.month_spread), f"{r.spread0:.2f}",
          f"{fmt(r.pnl1_5)} / {fmt(r.pnl1_20)}", f"{fmt(r.fixed2_5)} / {fmt(r.fixed2_20)}"]
         for r in first.itertuples()])
    stability = table(
        ["Period or check", "n", "Runs", "M1 %", "M2 %", "Calendar $", "Delayed n", "Delayed M1 %"],
        [[name] + [paired(s, name, k, k in {"n", "runs", "delayed_n"})
                   for k in ("n", "runs", "pnl1", "pnl2", "calendar", "delayed_n", "delayed1")]
         for name in ("All", "1990–2004", "2005–2021", "2022", "2023–25", "2026",
                      "Through CO history only", "Spans CO-BZ seam", "Named BZ period",
                      "No BZ=F fill", "First close in run", "20 closes skipped", *rally_groups[:3])])
    pre_match, by_run = matches["M1−M2"], unique["M1−M2"]
    check = s.loc[("Week up, narrower first per run", 20)]
    other = s.loc[("Week up, wider first per run", 20)]
    same = s.loc[("Same prompt to exit", 5)]
    prior_down = s.loc[("M1 fell, same prompt", 5)]
    parts = [
        "# 05 · The Brent roll and the cost of fading the front",
        "[Scan](../stands_out.md) · [Pre-event states](t05_states.md) · [All paths](t05_paths.csv) · "
        "[Summary](t05_summary.csv) · [Curve receipts](t05_sources.csv) · [Shared receipts](market_sources.csv)",
        "## Mark the February contract through expiry",
        f"21 Dec 2026 New York close. The active BZ=F quote of {p.CO2.iloc[-1]:.2f} matches March, "
        f"while February remains listed through {d.last_trade:%-d %b}. The NYMEX Last Day proxy puts February–March "
        f"at **{d.spread0:.2f}** per barrel. March–April at {p.spread23.iloc[-1]:.2f} would miss the strict $2 screen. "
        f"This is day {int(d.day_in_run)} of the new run. All prices below are USD/bbl.",
        price_table,
        f"- **18 Nov → 18 Dec, 21 closes.** The M1 quote moved {fmt(d.month1)}% while one rolled barrel "
        f"earned {fmt(d.held_month1)}% and February alone moved {fmt(held_feb)}%. The generic Jan–Feb to Feb–Mar "
        f"comparison gives {fmt(d.month_spread)} dollars. February–March itself moved only "
        f"{fmt(d.fixed_month_spread)} dollars. Rolling a long calendar earned {fmt(d.held_month_spread)} dollars "
        "because the 30 Nov outgoing premium exceeded the incoming premium. This comparison uses a BZ=F fill on 30 Nov.\n"
        f"- **11 → 18 Dec, five closes.** M1 gained {fmt(d.week1)}% but ended below both moving averages. "
        f"At that pre-event close the latest usable NYMEX managed-money net was {last.net:+,.0f} contracts "
        f"({last.report:%-d %b} report available {last.released:%-d %b}). The next report dated {now.report:%-d %b}, "
        f"available after the oil close on {now.released:%-d %b}, was {now.net:+,.0f} at the {now.pctile:.0f}th percentile "
        "over three years. The low net leaves scope for a squeeze. This is the CFTC futures-only 06765T market. "
        "It covers all expiries and says little about positioning in the ICE calendar.",
        "## Returns and carry",
        f"From {sample.index[0]:%-d %b %Y} through {END:%-d %b %Y}, {len(e)} of {len(sample):,} observed daily "
        f"closes have M1−M2 strictly above $2/bbl, in {e.run.nunique()} contiguous runs. "
        f"Exclude {int(sample.spread.eq(2).sum())} exact $2 closes. The first hit is {e.index[0]:%-d %b %Y}. "
        f"Only complete windows count, leaving {int(a.n)} through the {e.dropna(subset=['exit5']).index[-1]:%-d %b %Y} "
        f"signal at +5 and {int(b.n)} through {e.dropna(subset=['exit20']).index[-1]:%-d %b %Y} at +20. "
        "Many windows overlap. The live signal has no outcome.",
        "**D close → D+5 / D+20 observed closes** throughout unless labelled. Pre-moves use D−6 → D−1 "
        "for a week and D−22 → D−1 for a month. The prior M1 quote rose or fell on every completed observation. "
        "Pairs of results within each row below are M1 / M2. Each column is a separate median.",
        roll,
        f"- **Implied at D.** 100 × (outgoing / incoming − 1), one hypothetical switch on an unchanged curve. "
        f"On 21 Dec the rates were {fmt(d.implied1)}% and {fmt(d.implied2)}%. Neither is cash received at the roll.\n"
        "- **Roll contribution.** Sum outgoing minus incoming prices at switches in [D, exit) and divide by the "
        "initial quote, in percentage points. Roll M1 to M2 and M2 to M3 at the outgoing prompt close. "
        "A last-day signal switches immediately. Exit uses the old contract if the exit itself is a roll day.\n"
        "- **Held return.** For each signal add the roll contribution to the percentage change in the generic quote. "
        "Equivalently sum the daily dollar moves in the same delivery, divided by its initial notional. One barrel "
        "throughout, no interest, spread costs or slippage. Closing marks are estimates, especially at expiry. "
        "The median components need not sum to the median return.\n"
        "- **Calendar.** Long one M1 and short one M2, both rolling. P&L in dollars per barrel. "
        "**Fixed M2** instead keeps the delivery that stood second at entry, even as it moves to the front. "
        "Every completed signal still has that delivery quoted at exit.",
        "## Collapse and expiry",
        "Count any close from D+1 through the named exit at or below the threshold. **Halved** means at most half "
        "the starting premium. **Same pair** stops at expiry of the starting M1, giving some observations less "
        "time. **After roll only** counts a first halving in a later pair. **Half at exit** checks just the last mark.",
        halving,
        "The next pair can start flatter, so a shrinking generic premium can coexist with a profitable long "
        "calendar. These are outcomes grouped by the subsequent path, unavailable as entry signals. Medians and counts "
        "are in +5 / +20 order.",
        timing,
        f"With the same prompt still live through D+5, {int(same.same_half)}/{int(same.n)} spreads halved. "
        f"After a falling monthly M1 quote, {int(prior_down.calendar_up)}/{int(prior_down.n)} such spreads widened "
        f"over D → D+5, median {fmt(prior_down.calendar)} dollars across {int(prior_down.runs)} runs. "
        f"All {len(pre_match)} [nearest calendar dates](t05_states.md) come from one run and "
        f"{int(pre_match['+5'].gt(0).sum())} widened on a rolled basis to D+5. Keeping one nearest date per run "
        f"gives {int(by_run['+5'].gt(0).sum())}/{len(by_run)} positive calendar returns instead "
        "([distinct runs](t05_unique.csv)).",
        "## Conditioning on the prior month",
        "Each cell gives **+5 / +20**, with medians except for counts. The split uses unadjusted nearby prices "
        "unless marked held. A run starts above $2 and lasts until the first close at or below $2. "
        "A single day qualifies and rolls do not reset the count. To remove overlap, "
        "keep the first signal, skip the next 20 closes and repeat. Long runs can then contribute more than once. "
        "Switch rows use the roll calendar.",
        movement,
        "## Does the weekly rally conflict with the monthly curve move?",
        f"**Live first match on {live.event:%-d %b %Y}.** The run above $2 began on {inception.event:%-d %b}, "
        f"but its prior M1 move from {inception.week_start:%-d} to {inception.pre:%-d %b} was "
        f"{fmt(inception.week1)}%. Only the second close met both conditions. The most recent completed first "
        f"match was {first.event.iloc[-1]:%-d %b %Y}. March is the live second contract. The next-close entry "
        "would be 22 Dec, still unobserved at cutoff. January-expiry March protection is a current hedge idea.",
        "An exploratory comparison adds a rising M1 quote from D−6 to D−1 and signs the change in the M1−M2 "
        "premium from D−22 to D−1. The current combination is a rally with a narrower premium. **First per run** "
        "takes the first day meeting both conditions within each run above $2. **Fixed pair** compares the D−1 "
        f"delivery pair at both endpoints. {e.fixed_month_spread.isna().sum()} signals lack the necessary fourth "
        "contract at D−22. **Held calendar lost** uses rolled dollar P&L instead of a quote change. "
        "Outcomes are D → +5 / +20.",
        divergence,
        "The fixed-pair version reverses the near-term sign. A March put spread is worth pricing as cover "
        "only. The +20 horizon runs beyond 8 Jan. The option cost and implied skew are unobserved. "
        "The first qualifying dates below have non-overlapping D → D+20 windows. Week is the M1 percentage "
        "move, month Δ is the generic premium change in dollars, spread is the premium at D.",
        episodes,
        "**Wait one close.** Keep the same delivery that was M2 on D, enter on D+1 and retain D+20 "
        "as the exit, giving 19 close-to-close intervals. When D is a switch day this delivery starts "
        f"as M1 on D+1. The first narrowing match per run still falls in {int(check.next_fixed2_down)} "
        f"of {int(check.n)} windows, median {fmt(check.next_fixed2)}%. First widening matches fall "
        f"in {int(other.next_fixed2_down)} of {int(other.n)}, median {fmt(other.next_fixed2)}%. "
        "The two groups may share runs. The next_fixed2 fields keep this fixed exit.",
        "## Timing, clusters and sources",
        "Year groups condition on D. Normal returns are from D → D+5 / D+20. **Delayed** enters on D+1, "
        "even if the condition lapses, and holds for the same duration to D+6 / D+21. Sample counts use "
        "the corresponding exit. Through CO history includes the older archive and ends by 8 Sep 2026. "
        "Named BZ period includes all entries after that date. No BZ=F fill drops paths with any generic "
        "fallback from D through the usual exit inclusive.",
        stability,
        f"- **11 Aug 1989–31 Dec 2004.** Shared BRENT_W weekday marks at 23:00 use the observed carry, price "
        "and forward deliveries. After the expired leg became stale on 17–27 Dec 2002 and 15–18 Aug 2003, "
        "advance the first two legs and leave the third missing. No signal in those gaps. "
        f"Against a separate front export, {checks['early_match']:,}/{checks['early_check']:,} common prices "
        f"are within a cent and {checks['early_equal']}/{checks['early_events']} signal prices match exactly. "
        "The six-cent difference on 15 Oct 1990 leaves both premiums above $2.\n"
        "- **4 Jan 2005–8 Sep 2026.** Use the Aaryan Gandhi CO1–3 daily export, dropping unchanged triplets "
        "on 26 Sep 2014 and 2 Jan 2023 as possible stale marks. Use the BRENT_W roll file through Jun 2023, "
        "adding 29 Jan 2016 from the observed March carry leg for the shift to two expiries that month. "
        "Jul 2023–Dec 2025 uses the final observed close of the month, penultimate in December. "
        "Older inferred roll dates can be off by a session. In 2026 take the dated CO strip’s last-trade dates "
        "inclusive.\n"
        f"- The second generic export matches all three prices on {checks['generic_check']:,} dates through "
        f"29 Apr 2026. Discard its {checks['generic_late']} differing rows on 30 Apr and 5, 7 and 8 May. "
        f"The dated CO strip reproduces the primary three quotes on all {checks['dated_check']} shared dates "
        "from 2 Jan through 1 Jun 2026, including those disputed observations.\n"
        f"- **9 Sep–21 Dec 2026.** NYMEX BZ Last Day proxy, {checks['recent']} observed closes. "
        "Use dated November–January contracts from the archived Axel Cohen dashboard before each snapshot day "
        "and Yahoo’s named February–April histories. "
        f"All {checks['seam_check']} available named prices from 31 Aug through 8 Sep match the CO archive. "
        f"Use BZ=F for {checks['generic_fallback']} missing M1 marks on 30 Sep, 30 Oct, 27 and 30 Nov. "
        "These are close to expiry and particularly sensitive to which month the vendor chooses. "
        "On 21 Dec take the previous-close field of the following session for BZG27.NYM, BZH27.NYM and "
        "BZJ27.NYM, excluding overnight ticks. BZ=F agrees with all shared dated M1 marks in this segment "
        "through 18 Dec, then matches M2. Observed NYMEX sessions may omit ICE holiday marks.\n"
        "- [Prices and clocks](market_sources.csv) cover BRENT_W, BZ=F, US rates, DXY and the CFTC inputs. "
        "The shared release calendar applies a conservative lag to US controls at the oil close. "
        "[Curve sources](t05_sources.csv) give pinned archives and dated queries. Public exports may share "
        "an underlying vendor. Direct exchange settlements would improve the roll check.",
        "[Companion splits](t05_aux_splits.csv) use the relevant leg’s pre-state for raw quotes, roll "
        "contributions and fixed M2. The calendar pre-state covers halving and flat curves, where the mean "
        "is the fraction and up counts hits. [Paths](t05_paths.csv) include the live signal, unlike the "
        "historical state ledger. Blank outcomes are incomplete. The input panel SHA-256 is "
        f"`{checks['sha256']}`.",
    ]
    (CODE / "t05_audit.md").write_text("\n\n".join(parts)+"\n")


def brief(p, e, s):
    current, prior = p.iloc[-1], p.iloc[-2]
    status = states("Brent", px=p.CO1, local=True).iloc[-1]
    d = e.iloc[-1]
    u = s.loc[("All", 20)]
    x = s.loc[("Week up, narrower", 20)]
    first = s.loc[("Week up, narrower first per run", 20)]
    recent = s.loc[("Week up, narrower in 2026", 20)]
    body = (
        f"**Skip a Feb–Mar fade.** The 21 Dec NYMEX proxy closed at USD {current.CO1:.2f} / {current.CO2:.2f}, "
        f"a ${current.spread:.2f} premium. February expires {d.last_trade:%-d %b} but BZ=F already matches March. "
        f"Of {int(u.half)} halvings by +20, {int(u.half-u.same_half)} first occurred after the pair switched.\n\n"
        "2 Jan 1990–21 Dec 2026. Every M1−M2 close D above $2/bbl → +5 / +20 oil closes. "
        "Median one-barrel returns include the roll at prompt expiry. Halved counts any intervening or exit "
        "close ≤50% of D. Group by the M1 quote.\n\n"
        + core_table(s) + "\n\n"
        f"18 Nov → 18 Dec, M1 quoted {fmt(d.month1)}%, held {fmt(d.held_month1)}%. The generic premium narrowed "
        f"{abs(d.month_spread)*100:.0f}¢, Feb–Mar only {abs(d.fixed_month_spread)*100:.0f}¢. M1 rallied {fmt(d.week1)}% "
        "on 11–18 Dec. The 21 Dec close was this run’s first weekly rally with monthly spread narrowing. "
        f"From that first match to +20, the original M2 fell in {int(first.fixed2_down)}/{int(first.n)} runs "
        f"({fmt(first.fixed2)}% median). "
        f"NYMEX managed money ranked at the {status.pctile:.0f}th percentile over three years on {status.report:%-d %b}. "
        "Price a January-expiry March put spread as cover only. At ⅓ width, maximum net gain is 2× debit "
        f"(unquoted). Drop it if Feb–Mar and Mar–Apr regain 18 Dec’s USD {prior.spread:.2f} / {prior.spread23:.2f}. "
        "[Roll checks and dates](code/t05_audit.md)"
    )
    headline = (
        f"Brent’s original M2 fell {int(first.fixed2_down)}/{int(first.n)} times ({fmt(first.fixed2)}% median) "
        "from D to +20 closes. D is the first close per run above $2 backwardation with M1 up over five sessions "
        "and the spread down over 21 through D−1. A new match came on 21 Dec."
    )
    caveat = (
        f"Counting repeat signals gives {int(x.fixed2_down)}/{int(x.n)} down, but {int(recent.n)} dates "
        f"come from {int(recent.runs)} runs in 2026. "
        "NYMEX BZ proxy since 9 Sep 2026."
    )
    wanted = [
        "Direct ICE Brent settlements, historical last-trade calendars and ICE option premiums are outside "
        "the allowlist. Expired Yahoo BZF27.NYM, BZV26.NYM and BZM22.NYM chart requests returned HTTP 404. "
        "See [contract sources](code/t05_audit.md) for the four front-month fills."
    ]
    publish(T, TITLE, body, headline, int(first.n), caveat, ["Brent M1", "Brent M2", "Brent M1−M2"], wanted)


if __name__ == "__main__":
    p, fixed, audit = panel()
    e = events(p)
    evidence(p, e)
    matches, unique = register(p, e)
    stats = summary(e)
    e.drop(columns=["day"]).to_csv(CODE / "t05_paths.csv", index=False, float_format="%.8g",
                                    date_format="%Y-%m-%d")
    stats.to_csv(CODE / "t05_summary.csv", float_format="%.8g")
    details(p, fixed, audit, e, stats, matches, unique)
    plot(stats)
    brief(p, e, stats)
