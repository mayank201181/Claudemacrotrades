"""Format the preregistered results for review. No fitting, re-ranking or testing."""
import json

import pandas as pd
import numpy as np

from figures import FX, MANAGED
from inputs import BASE, OUT, PROXY_FX, ADDED


def read(name):
    return pd.read_csv(OUT / name, low_memory=False)


def number(v, decimals=1, sign=False):
    if pd.isna(v):
        return "—"
    if round(v, decimals) == 0:
        return f"{0.:.{decimals}f}"
    return f"{v:+.{decimals}f}" if sign else f"{v:.{decimals}f}"


def pct(v):
    return number(100*v)


def pts(v):
    return number(100*v, sign=True)


def pair(a, b, fmt=pct):
    return f"{fmt(a)} / {fmt(b)}"


def table(headers, rows):
    def row(a):
        assert len(headers) == len(a)
        return "| " + " | ".join(map(str, a)) + " |"
    return "\n".join([row(headers), row(["---"] + ["---:"]*(len(headers)-1)),
                      *(row(r) for r in rows)])


def label(s):
    return s + (" †" if s in PROXY_FX else "")


def save(name, paragraphs):
    (OUT / name).write_text("\n\n".join(paragraphs) + "\n", encoding="utf-8")


def pairs(t):
    """Print all markets and both eras, including the failures."""
    text = [
        "# One month by market",
        "[Conclusions](verdict.md) · [Training map](map.csv) · [Cost and margin grid](one_month.csv) · [Current state](snapshot.md)",
        "Each cell reads **upper / lower** in market quotation. Rising yields are upper. The two sides can both touch. "
        "All hits use high and low prints over the next 21 sessions, scaled by RV21 or 60-session yield volatility. "
        "The one-sided reflection references are **31.73%** at 1× and **4.55%** at 2×. "
        "The model gives **50%** finishes beyond conditional on a touch and **2.00** touches per digital.",
        "Use the same starts for the two directions. The date split uses the entry and the end of the window. "
        "Each n is a count of overlapping starts in a single market. A dash means no support. "
        "† includes clock proxies. SILVER is the future, XAGUSD the additional spot check. "
        "The [full grid](tests.csv) includes every horizon, scale, hit count, split, grade, probability and explanation."
    ]
    rows = t[(t.h == 21) & (t["sample"] == "overlap") & (t.vol == t.market.map(BASE))]
    hits = rows[rows.family.eq("touch")].set_index(["market", "k", "side"])
    drift = rows[rows.family.eq("residual_side")].set_index(["market", "k"])
    groups = [("FX", FX), ("Rates", ADDED["rates"]), ("Equities", ADDED["equity"]),
              ("Commodities", ADDED["commodity"] + ["XAGUSD"])]
    for group, markets in groups:
        text.append("## " + group)
        for prefix, era in (("early_", "Through 2018"), ("late_", "2019–26")):
            text.append("### " + era)
            data = []
            for s in markets:
                u = hits.loc[s, 1, "up"]
                def fmt(k, field="real", style=pct):
                    return pair(*(hits.loc[s, k, side][prefix+field] for side in ["up", "down"]), fmt=style)
                dnt = rows[rows.market.eq(s) & rows.family.eq("dnt") & rows.k.eq(1)]
                data.append([label(s), f"{u[prefix+'n']:,}", fmt(1), fmt(2),
                             fmt(1,"finish_given_touch"),
                             fmt(1,"touch_to_digital",lambda x: number(x,2)),
                             fmt(2,"touch_to_digital",lambda x: number(x,2)),
                             pct(dnt[prefix+"real"].iloc[0]) if not dnt.empty else "—"])
            text.append(table(["Market", "n", "1× hit %", "2× hit %", "Finish given 1× hit %",
                               "1× ratio", "2× ratio", "±1× DNT %"], data))
        text.append("### Separating direction from the two tails")
        text.append("**2× walls, full history with a valid drift estimate.** Points of probability. "
                    "The three fitted components add to the predicted upper minus lower probability. "
                    "The residual is observed less predicted. The last two columns compare the average of the two wall probabilities "
                    "and the two-tailed terminal frequency with their respective drift-adjusted references. "
                    "Each grade tests the residual direction only. Full fits include the carry proxy. "
                    "An available constant and trend fit supplies the remaining non-FX observations.")
        data = []
        for s in markets:
            a = drift.loc[s, 2]
            data.append([label(s), f"{int(a.carry_fit_n):,} / {a.n:,}", pts(a.real),
                         pts(a.intercept_component), pts(a.carry_component), pts(a.trend_component),
                         f"{pts(a.effect)} {a.grade}", pts(a.tail_after_drift), pts(a.terminal_tail_after_drift)])
        text.append(table(["Market","Full fits / n","Observed","Constant","Carry","Trend",
                           "Residual","Mean tail hit gap","Terminal gap"], data))
    text += ["## Yield widths in basis points",
             "Median entry width for one 21-session move. The MOVE proxy uses the US composite on every yield. "
             "Daily-fix and intraday panels each use their own complete observations. "
             "Their sampled and continuous model references differ. "
             "For exactly matched starts see [monitoring.csv.gz](monitoring.csv.gz)."]
    monitor = read("monitoring.csv.gz")
    widths = monitor[(monitor.asset_class == "rates") & (monitor.h == 21) & (monitor.k == 1) &
                     (monitor.side == "up") & (monitor["sample"] == "overlap") & (monitor["mode"] == "close") &
                     (monitor.period == "all")].set_index(["market","vol","group"])
    data = []
    for s in ADDED["rates"]:
        for vol in ("rv60", "move_iv"):
            for typ, tag in (("paired","Range"),("all_fixes","Daily")):
                v = widths.loc[s, vol, typ]
                grid = "overlap" if typ == "paired" else "close_overlap"
                block = t[(t.h == 21) & (t.vol == vol) & (t["sample"] == grid) & (t.k == 1)
                          & (t.market == s) & t.family.eq("touch")].set_index("side")
                u, d = block.loc["up"], block.loc["down"]
                assert v.n == u.n == d.n
                data.append([s, "RV60" if vol=="rv60" else "MOVE", tag, f"{v.n:,}", v["first"], v["last"],
                             number(v.median_distance,2), pct(u.model), pair(u.real,d.real),
                             pair(u.finish_given_touch,d.finish_given_touch), number(u.rt_stress_points,2)])
    text.append(table(["Yield","Scale","Grid","n","First entry","Last entry","bp","Model %","Hit %",
                       "Finish given hit %","Touch stress, pt"], data))
    text += ["## FX departures fixed by the early sample",
             "Three distinct horizon, distance and side combinations from [map.csv](map.csv), in descending order of "
             "absolute error through 2018. The later sample has no role in the order. "
             "Each line gives the sessions, barrier, single state, early → later gap in points and grade. "
             "RV21 applies unless a blend is specified. The annual blend averages **variances**. "
             "The CSV also contains n, date bounds, placebo and robustness checks for every selection. "
             "The last column is the eight-cell calibration screen for 10 and 21 sessions, 1× and 2× both ways."]
    book = read("map.csv")
    fit = read("model_fit.csv").set_index("market")
    data = []
    for s in FX:
        a = book[book.market.eq(s)].sort_values("rank")
        assert list(a["rank"]) == [1, 2, 3]
        triplet = []
        for row in a.itertuples():
            trigger = row.vol if row.feature == "all" else row.feature + " " + row.state.replace("_"," ")
            arrow = "↑" if row.side == "up" else "↓"
            triplet.append(f"{row.h}d {arrow}{row.k:g}× {trigger} · {pts(row.early_effect)} → {pts(row.late_effect)} {row.grade}")
        screen = ["yes" if fit.loc[s, era+"_fits"] else "no" for era in ("early","late")]
        data.append([label(s), *triplet, " → ".join(screen)])
    text.append(table(["Pair","1","2","3","Fits early → later"], data))
    save("markets.md",text)


def current():
    cards = json.loads((OUT / "today.json").read_text())["markets"]
    text = ["# FX at the 24 December 2026 close",
            "[Conclusions](verdict.md) · [Full precision, barrier levels and each single condition](today.json) · "
            "[Clocks and source exceptions](fx_sources.md)",
            "One expected move is in log percent. Hits are **upper / lower**, in percent. Use **31.73%** per side at 1× "
            "and **4.55%** at 2× as the continuous reference. Values are historical frequencies on completed overlapping paths "
            "in the current volatility state. There is no current option surface here. The near-term calendar and trend are "
            "separate cuts in the JSON. All costs are assumed normal round trips on the underlying, in notional bp.",
            "NY denotes the end of the last occupied hour in New York. † identifies a history with earlier prints or "
            "London-open observations. n counts starts, **strict** the subset with terminal-hour prints at entry and on "
            "all subsequent closes. A low strict count weakens a comparison against an NY-monitored contract."]
    for h in (10, 21):
        text.append(f"## {h} sessions")
        data = []
        for s in FX:
            c = cards[s]
            w = c["windows"][str(h)]
            obs = w["touch"]
            base = obs["up_1"]
            state = w["state"]["vol"]
            def fmt(k):
                return pair(*(obs[f"{side}_{k}"]["current"]["real"] for side in ("up","down")))
            data.append([label(s), c["clock"].split("_")[0], state,
                         number(w["expected_moves"]["rv21"]["log_pct"],2),
                         f"{base['current']['n']:,}", f"{base['strict_ny17']['n']:,}",
                         fmt(1), fmt(2), number(c["cost_rt_bp"],0)])
        text.append(table(["Pair","NY","Vol","1× move %","n","Strict","1× hit %","2× hit %","Cost bp"], data))
    save("snapshot.md", text)


def episodes():
    """Expose the date-weighted arithmetic behind the episode summaries."""
    a = read("level_dates.csv")
    a = a[a.market.isin(FX) & a.control.notna()]
    records = []
    for level, g in a.groupby("level"):
        for era, df in [("all",g), ("through_2018",g[g.date.lt("2019")]), ("2019_26",g[g.date.ge("2019")])]:
            for arm, prefix in [("approach", "close_"), ("control", "control_")]:
                last = df[prefix+"5_day"]
                first = df[prefix+"1_day"]
                def mean(value):
                    return value.groupby(df.date).mean().mean()
                went = mean(last.notna())
                records.append(dict(level=level, period=era, arm=arm, n_dates=df.date.nunique(),
                                    n_pairs=len(df), break_rate=went, hold1=mean(first.gt(1.e-10))/went,
                                    hold5=mean(last.gt(1.e-10))/went, run5=mean(last.ge(.5))/went,
                                    back5=mean(last.le(1.e-10))/went, rt_bp=mean(df.rt_bp)))
    pd.DataFrame(records).to_csv(OUT/"level_panel.csv",index=False,float_format="%.9g")


def corridor_panel():
    """All three registered widths by volatility state, with the same date weights."""
    p = read("paths_FX.csv.gz")
    p = p[p.h.eq(21) & p.has_hl.eq(1) &
          (p.strict_ny.eq(1) | p.market.isin(PROXY_FX))]
    days = read("dates.csv.gz")[["date", "market", "low_vol"]]
    p = p.merge(days, on=["date", "market"], validate="one_to_one")
    ref = read("panel.csv")
    ref = ref[(ref.group == "FX") & ref.side.eq("dnt") & ref.h.eq(21)
              & ref["sample"].eq("overlap") & ref["mode"].eq("hl")].set_index(["tag", "k", "period"])
    records = []
    for k in [1., 1.5, 2.]:
        p["survived"] = (p.up_em < k) & (p.down_em < k)
        for tag, v in (("all",p), ("vol_low",p[p.low_vol.eq(1)]), ("vol_high",p[p.low_vol.eq(0)])):
            for era, g in (("all",v), ("through_2018",v[v.date.lt("2019")]), ("2019_26",v[v.date.ge("2019")])):
                by = g.groupby("date").survived.mean()
                rate = by.mean()
                model = ref.loc[("all",k,era),"model"]
                if (tag,k,era) in ref.index:
                    other = ref.loc[(tag,k,era)]
                    assert np.isclose(rate, other.real) and len(by)==other.n_dates
                records.append(dict(tag=tag, k=k, period=era, n_dates=len(by), n_windows=len(g),
                                    real=rate, model=model, gap=rate-model))
    pd.DataFrame(records).to_csv(OUT/"corridor_panel.csv",index=False,float_format="%.9g")


def calm_panel():
    """Reassemble the four five-session trials on the original matched dates."""
    a = read("calm_dates.csv").dropna(subset=["matched"])
    days = read("dates.csv.gz")
    paths = read("paths_FX.csv.gz")
    paths = paths[paths.h.eq(5) & paths.has_hl.eq(1)]
    data = []
    for s in MANAGED:
        offsets = days.loc[days.market.eq(s), "date"].reset_index(drop=True)
        widths = paths[paths.market.eq(s)].set_index("date")[["up_em","down_em"]]
        prepared = widths.max(axis=1, skipna=False).reindex(offsets)
        starts = {day: i for i,day in offsets.items()}
        for row in a[a.market.eq(s)].itertuples():
            for arm, stamp in [("long", row.date), ("short", row.matched)]:
                excursions = prepared.iloc[starts[stamp] + np.arange(4)*5].to_numpy()
                assert np.isfinite(excursions).all()
                for k in [1,2]:
                    hits = excursions >= k
                    if arm == "long":
                        assert int(hits.sum() >= 2) == getattr(row, f"two_or_more_{k}")
                    data.append(dict(date=row.date, market=s, arm=arm, k=k, first=hits[0],
                                     first_repeat=hits[0] and hits[1:].any(), repeat=hits.sum()>=2,
                                     any_hit=hits.any(), marginal=hits.mean(), rt_bp=row.rt_bp))
    rows = []
    t = read("tests.csv")
    t = t[(t.family == "calm") & (t.state == "two_or_more")].set_index(["market","k"])
    for (s,arm,k), g in pd.DataFrame(data).groupby(["market","arm","k"]):
        m = t.loc[s,k]
        assert m.n == len(g)
        assert np.isclose(g.repeat.mean(), m.real if arm == "long" else m.model)
    for (arm,k), g in pd.DataFrame(data).groupby(["arm","k"]):
        for era, df in [("all",g), ("through_2018",g[g.date.lt("2019")]), ("2019_26",g[g.date.ge("2019")])]:
            u = df.groupby("date").mean(numeric_only=True).mean()
            q = u.marginal
            rows.append(dict(arm=arm, k=k, period=era, n_dates=df.date.nunique(),
                             matched_cases=len(df), hit_first=u["first"], any_hit=u.any_hit,
                             two_or_more=u["repeat"], later_if_first=u.first_repeat/u["first"],
                             trial_rate=q, iid_two_or_more=1-(1-q)**4-4*q*(1-q)**3, rt_bp=u.rt_bp))
    pd.DataFrame(rows).to_csv(OUT/"calm_panel.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    pairs(read("tests.csv"))
    current()
    episodes()
    corridor_panel()
    calm_panel()
