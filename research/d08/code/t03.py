"""D08 §3. A strengthening won while foreigners sell KOSPI stocks.

Measure each FX change across successive marks on the SAME feed. Match the
five-day cash flow by date only after computing both series. Preserve delayed
entries because the Seoul cash close precedes the US currency observations.
"""
import numpy as np
import pandas as pd

from common import (BRICK, GREY, NAVY, TEAL, chart, finish, fmt, publish, record,
                    states, table)
from sources import CODE, END
from t03_inputs import acquire, marks, stocks

T = "03"
K, F = "KOSPI", "USDKRW"
LABEL = {"Fed12": "Fed noon NY", "NY17": "17:00 NY", "Yahoo12": "Yahoo noon NY", "Seoul16": "16:00 Seoul"}
HORIZONS = ["D5", "D20", "Late5", "Late20"]
PRIMARY = "KRX 1260"
DATE = "%Y-%m-%d"


def save(name, x):
    x.to_csv(CODE / f"t03_{name}.csv", index=False, float_format="%.10g", date_format=DATE)


def path(x):
    """D is a date with an actual observation. Count sessions separately by asset."""
    ds = x.index.to_series()
    q = pd.DataFrame(dict(pre=ds.shift(), level=x.shift(), signal_level=x,
                          signal_pct=(x / x.shift() - 1) * 100,
                          entry=ds.shift(-1), entry_level=x.shift(-1)), index=x.index)
    for h in [5, 20]:
        q[f"exit{h}"] = ds.shift(-h)
        q[f"mark{h}"] = x.shift(-h)
        q[f"D{h}"] = (x.shift(-h) / x - 1) * 100
        q[f"Late{h}"] = (x.shift(-h) / x.shift(-1) - 1) * 100
    return q


def flow_panel(flow, turnover):
    sale = flow < 0
    streak = sale.astype(int).groupby((~sale).cumsum()).cumsum()
    q = pd.DataFrame(dict(net_tn=flow, sale_number=streak, flow_start=flow.index.to_series().shift(4),
                          foreign_5_tn=flow.rolling(5).sum(), turnover_5_tn=turnover.rolling(5).sum()))
    q["share_pct"] = q.foreign_5_tn / q.turnover_5_tn * 100
    return q


def bounds(total, length):
    # Same-day and future values do not enter a rolling cutoff. Keep the pooled screen separate.
    if length == "pooled":
        result = pd.Series(total.quantile(.10), index=total.index)
    elif length == "prior":
        result = total.shift().expanding(min_periods=252).quantile(.10)
    else:
        result = total.shift().rolling(length).quantile(.10)
    return result


def screens(base, extension, ecos):
    yield "KRX", "KRW tn", base.foreign_5_tn, [1260, 756, 252, "prior", "pooled"]
    yield "Share", "%", base.share_pct.dropna(), [1260, 756, 252]
    yield "Earlier", "KRW tn", extension.rolling(5).sum(), [1260]
    yield "ECOS", "KRW tn", ecos.rolling(5).sum(), [1260]


def prepare(base, extension, ecos):
    cuts = {}
    recent = []
    # Sales on the oldest of the five days roll out of the next sum.
    gross_four = base.net_tn.rolling(4).sum()
    for source, unit, x, windows in screens(base, extension, ecos):
        for lookback in windows:
            name = f"{source} {lookback}"
            threshold = bounds(x, lookback)
            cuts[name] = pd.DataFrame(dict(metric=x, cutoff=threshold)).dropna()
            for date in base.index[-5:]:
                prior = x.loc[:date].iloc[:-1].dropna()
                threshold_tomorrow = None
                if isinstance(lookback, int):
                    prior = prior.iloc[-lookback:]
                    if source == "KRX":
                        threshold_tomorrow = x.loc[:date].iloc[-lookback:].quantile(.1) - gross_four.at[date]
                if lookback == "pooled":
                    prior = x.dropna()
                v = x.at[date]
                assert np.isclose(threshold.at[date], prior.quantile(.1))
                recent.append(dict(screen=name, unit=unit, date=date, window_start=base.at[date, 'flow_start'],
                                   value=v, cutoff=threshold.at[date], bottom=v <= threshold.at[date],
                                   ref_start=prior.index[0], ref_end=prior.index[-1],
                                   reference_n=len(prior), pctile=100 * prior.le(v).mean(),
                                   next_day_max_net_tn=threshold_tomorrow))
    save('ranks', pd.DataFrame(recent))
    return cuts, pd.DataFrame(recent).query('date == @END').set_index('screen')


def pair(cut, fx, equity, kw):
    # KRX holidays and missing FX quotes stay absent. No price forward fills.
    p = cut.join(fx.add_prefix("f_"), how="inner").join(equity.add_prefix("k_"), how="inner")
    p = p.dropna(subset=["f_signal_pct", "k_signal_pct"])
    p["won"] = p.f_signal_pct.le(-.5)
    p["heavy"] = p.metric.le(p.cutoff)
    p["prior_week"] = kw.reindex(p.index)
    p["complete"] = p.f_D20.notna() & p.k_D20.notna()
    return p


def spaced(a):
    """Keep first eligible observation, then pass both original +20 exits before another."""
    after = pd.Timestamp("1900-01-01")
    keep = []
    for d, r in a.iterrows():
        if d > after:
            keep.append(d)
            after = max(r.f_exit20, r.k_exit20)
    return a.loc[keep]


def stats(p, name, clock, subset, g):
    r = dict(screen=name, clock=clock, subset=subset, start=p.index[0], end=p.index[-1],
             common_days=len(p), first=g.index.min(), last=g.index.max(), n=len(g),
             observations_2026=(g.index.year == 2026).sum())
    for tag in ("k", "f"):
        for key in HORIZONS:
            v = g[f"{tag}_{key}"]
            assert v.notna().all()
            r[f"{tag}_{key}"] = v.median()
            r[f"{tag}_{key}_up"] = v.gt(0).sum()
            r[f"{tag}_{key}_down"] = v.lt(0).sum()
    return r


def summarize(cuts, frames, kw):
    rows = []
    signals = {}
    for name, cutoff in cuts.items():
        for clock in (LABEL if name == PRIMARY else ["Fed12"]):
            p = pair(cutoff, frames[clock], frames[K], kw)
            candidates = p[p.won & p.heavy]
            a = candidates[candidates.complete]
            if name == PRIMARY:
                signals[clock] = a
                if clock in ("Fed12", "NY17"):
                    assert candidates.index[~candidates.complete].min() == pd.Timestamp("2026-12-17")
                    assert (candidates.f_D5.notna() == candidates.complete).all()
                    assert (candidates.k_D5.notna() == candidates.complete).all()
            positive = a[a.prior_week > 0]
            groups = {"All": a, "Up week": positive, "Down week": a[a.prior_week < 0]}
            if name == PRIMARY:
                # Baseline keeps the same won and prior-stock move and varies the sales filter.
                groups["Outside decile, up week"] = p[p.complete & p.won & ~p.heavy & (p.prior_week > 0)]
                groups["Decile without won, up week"] = p[p.complete & ~p.won & p.heavy & (p.prior_week > 0)]
                groups["Spaced"] = spaced(a)
                groups["Up week, spaced"] = spaced(positive)
                groups["Up week, 2025 onwards"] = positive.loc["2025":]
                groups["Outside decile, up week, 2025 onwards"] = groups["Outside decile, up week"].loc["2025":]
            for label, g in groups.items():
                rows.append(stats(p, name, clock, label, g))
    out = pd.DataFrame(rows)
    save("comparisons", out)
    return signals, out.set_index(["screen", "clock", "subset"], verify_integrity=True)


def views(asset, x, ktb, early):
    local = states(asset, px=x, y2=ktb, local=early)
    us = states(asset, px=x, local=early)
    assert local.index.equals(us.index)
    return local, us


def add_states(signals, panels, base, frames):
    # For the pending 21 Dec Fed observation use the 18 Dec state. No proxy enters Fed history.
    nearest = {}
    for clock in ("Fed12", "NY17"):
        p = signals[clock]
        for asset, key in ((K, K), (F, clock)):
            pre = frames[key].loc[p.index, "pre"]
            trigger = frames[key].loc[p.index].drop(columns=["pre", "level"])
            for idx, state in enumerate(panels[key]):
                if idx == 1 and clock != "Fed12":
                    continue
                target = state.loc[state.index < END].iloc[-1]
                assert target.pre == pd.Timestamp("2026-12-18")
                s = state.loc[pre].set_axis(p.index)
                assert s.pre.equals(pre)
                d = s.join(trigger).join(base.loc[p.index])
                d["clock"] = clock
                d["event"] = d.index
                d["fx_move_pct"] = p.f_signal_pct
                d["fx_pre"] = p.f_pre
                d["cutoff_tn"] = p.cutoff
                d["kospi_pct"] = p.k_signal_pct
                d["kospi_pre5"] = p.prior_week
                d["context"] = [f"{fmt(v)}tn KRW · USDKRW {fmt(fx)}%" for v, fx in zip(d.foreign_5_tn, d.fx_move_pct)]
                assert (d.pre < d.event).all() and (d.event < d.entry).all()
                assert (d.entry < d.exit5).all() and (d.exit5 < d.exit20).all()
                assert (d.foreign_5_tn <= d.cutoff_tn).all() and (d.fx_move_pct <= -.5).all()
                r = "US 2y" if idx else "KTB 2y"
                mark = "Seoul cash close" if asset == K else LABEL[clock]
                label = f"{asset} · {LABEL[clock]} signal · {r}"
                text = (f"D pairs a {LABEL[clock]} USDKRW fall of at least 0.5% with five KRX sessions of net flow "
                        "in the bottom decile of the prior 1,260 five-session sums. State through D−1, "
                        f"{r} control. D5 / D20 are % returns from the {mark} on D through the fifth / twentieth "
                        "subsequent mark. Late5 / Late20 start at +1 and retain those exits. The reference is "
                        "18 Dec 2026, before the 21 Dec setup. Monday’s Fed fix is pending.")
                matches = record(T, asset, d, target, HORIZONS, text, label=label, k=7)
                if not idx and asset == K:
                    nearest[clock] = matches
    return nearest


def snapshot(base, other, ecos, fx, k, ktb, panels):
    rows = []
    for date in base.index[-5:]:
        values = dict(date=date, **base.loc[date].to_dict(), KRX_plus_NXT_tn=other.at[date],
                      KRX_plus_NXT_5_tn=other.rolling(5).sum().at[date], ECOS_tn=ecos.at[date],
                      ECOS_5_tn=ecos.rolling(5).sum().at[date], KTB2Y_pct=ktb.at[date])
        for key, x in ({K: k} | fx).items():
            values[key] = x.get(date, np.nan)
            values[f"{key}_pct"] = x.pct_change(fill_method=None).mul(100).get(date, np.nan)
            if key in panels:
                for f in ["w", "m", "mean50", "mean200", "rv"]:
                    values[f"{key}_{f}"] = panels[key][0][f].get(date, np.nan)
        rows.append(values)
    live = pd.DataFrame(rows)
    save("live", live)
    return live.iloc[-1]


def cell(row, tag="k", prefix="D"):
    return " / ".join(fmt(row[f"{tag}_{prefix}{h}"]) for h in (5, 20))


def terminal(row):
    return f"{fmt(row.k_Late20)} ({row.k_Late20_up}/{row.n})"


def figure(comp, signals):
    title = "KOSPI rebounded even without heavy foreign selling"
    subtitle = "Prior KOSPI week up, USDKRW down ≥0.5% on D   ·   KOSPI return from D+1 to D+20, %"
    fig, left = chart(title, subtitle, height=4.90)
    left.set_position([.075, .205, .43, .49])
    right = fig.add_axes([.59, .205, .383, .49])
    left.set_title("Median by foreign net flow", fontsize=10.2, pad=32)
    sets = [("Fed12", ""), ("Fed12", ", 2025 onwards"), ("NY17", "")]
    for i, (key, lab, color) in enumerate([("Up week", "Bottom decile", TEAL),
                                           ("Outside decile, up week", "Other days", NAVY)]):
        rows = [comp.loc[(PRIMARY, clock, key + when)] for clock, when in sets]
        loc = np.arange(3) + (i - .5) * .385
        heights = [r.k_Late20 for r in rows]
        left.bar(loc, heights, width=.34, color=color, label=lab)
        for xx, h, r in zip(loc, heights, rows, strict=True):
            left.text(xx, h+.18, f"{h:.2f}", va="bottom", ha="center", fontsize=8.8,
                      weight="bold", color=color)
            left.text(xx, h*.5, f"n={r.n}", va="center", ha="center", fontsize=7.6, color="white")
    left.legend(loc="lower left", bbox_to_anchor=(-.02, 1.03), ncol=2, borderaxespad=0,
                handlelength=1, fontsize=8.6, columnspacing=1.4)
    left.set_xticks([0, 1, 2], ["Fed noon\n2010–26", "Fed noon\n2025–26", "17:00 NY\n2025–26"], fontsize=8.6)
    left.set_ylim(0, 10.65)
    left.set_yticks([0, 2, 4, 6, 8, 10])
    left.set_xlim(-.54, 2.54)
    data = signals["Fed12"].query("prior_week > 0").k_Late20
    right.set_title("Fed noon, bottom decile", fontsize=10.2, pad=32)
    right.text(0, 1.066, f"{data.gt(0).sum()}/{len(data)} gains   ·   {sum(data.index.year == 2026)} dates in 2026",
               fontsize=9, color=GREY, transform=right.transAxes)
    right.grid(axis="y")
    t = np.arange(len(data))
    right.bar(t, data, width=.74, color=[TEAL if v >= 0 else BRICK for v in data])
    right.axhline(0, color=GREY, lw=.85)
    ticks, labels = [], []
    years = data.index.year
    for year in years.unique():
        points = t[years == year]
        ticks.append(points.mean())
        labels.append(f"’{year % 100:02d}")
        if points[0]:
            right.axvline(points[0] - .5, color="#cad7dc", lw=.65)
    right.set_xticks(ticks, labels, fontsize=8.6)
    right.set_yticks([-20, -10, 0, 10, 20, 30])
    right.set_xlim(-.9, len(data)-.1)
    right.set_ylim(-30, 31)
    right.text(t[-1]+.3, data.min()-1.8, fmt(data.min(), 1), color=BRICK, va="top", ha="right",
               fontsize=8.8, weight="bold")
    finish(fig, T, "D−6 to D−1 sets the prior week. Rank five KRX sessions through D against 1,260 earlier sums. "
           "Bars at right are individual dates in order. Windows can overlap. Sources · KRX via Naver, Fed H.10, Yahoo.")


def summary_table(comp):
    rows = []
    for clock, title in [("Fed12", "Fed noon 2010–26"), ("NY17", "17:00 NY 2025–26")]:
        for sub, label in [("All", "All"), ("Up week", "Up"), ("Down week", "Down")]:
            z = comp.loc[(PRIMARY, clock, sub)]
            rows.append([title, label, z.n, cell(z, "f"), cell(z), terminal(z)])
    return table(["USD/KRW cut", "KOSPI pre-week", "n", "USDKRW %", "KOSPI %", "KOSPI +1→+20 % (up)"], rows)


def evidence(comp, ranks, signals, live, fx, panels, base, k, nearest):
    h = comp.loc[(PRIMARY, "Fed12", "Up week")]
    n = comp.loc[(PRIMARY, "NY17", "Up week")]
    older = signals["Fed12"]
    a = older[older.prior_week > 0]
    latest = ranks.loc[PRIMARY]
    pre = panels[K][0].loc["2026-12-18"]
    burst = panels[K][0].loc[a.k_pre]
    controls = []
    for clock, scope, add in [("Fed12", "2010–26", ""), ("Fed12", "2025–26", ", 2025 onwards"),
                              ("Yahoo12", "2025–26", ""), ("NY17", "2025–26", ""),
                              ("Seoul16", "2025–26", "")]:
        r = comp.loc[(PRIMARY, clock, "Up week" + add)]
        b = comp.loc[(PRIMARY, clock, "Outside decile, up week" + add)]
        controls.append([f"{LABEL[clock]} · {scope}", terminal(r), terminal(b),
                         f"{fmt(r.f_Late20)} ({r.f_Late20_down}/{r.n})",
                         f"{fmt(b.f_Late20)} ({b.f_Late20_down}/{b.n})"])
    baseline = table(["FX signal", "KOSPI · heavy", "KOSPI · other", "USDKRW · heavy", "USDKRW · other"], controls)
    checks = []
    for name in ranks.index:
        c = comp.loc[(name, "Fed12", "All")]
        w = comp.loc[(name, "Fed12", "Up week")]
        b = ranks.loc[name]
        checks.append([name, f"{b.pctile:.1f} ({b.reference_n})", fmt(b.cutoff, 3),
                       c.start.strftime(DATE), c.n, cell(c, "f"), cell(c), terminal(w)])
    alternatives = table(["Definition", "21 Dec p (n)", "Decile cut", "History from", "Matches",
                          "USDKRW %", "KOSPI %", "Up week · KOSPI +1→+20 % (up)"], checks)
    delayed = []
    for clock in ["Fed12", "NY17"]:
        for sub in ["All", "Spaced", "Up week", "Up week, spaced", "Down week"]:
            c = comp.loc[(PRIMARY, clock, sub)]
            delayed.append([LABEL[clock], sub, c.n, cell(c, "f", "Late"), cell(c, "k", "Late"),
                            f"{c.k_Late20_up}/{c.n}", f"{c.f_Late20_down}/{c.n}"])
    entry = table(["FX signal", "Prior KOSPI", "n", "USDKRW %", "KOSPI %", "KOSPI up at +20",
                   "USDKRW down at +20"], delayed)
    clocks = [
        [LABEL[c], len(x), f"{x.iloc[-1]:,.2f}", x.index[-1].strftime(DATE),
         fmt(100 * (x.iloc[-1] / x.iloc[-2] - 1), 3)] for c, x in fx.items()]
    timed = table(["Time", "Marks", "USDKRW", "Latest", "One mark %"], clocks)
    disparity = ((fx["Yahoo12"] / fx["Fed12"] - 1).abs() * 1e4).dropna()
    wrong = 100 * (fx["Yahoo12"].iat[-1] / fx["Fed12"].iat[-1] - 1)
    same_fix = (100 * (fx["NY17"].iat[-1] / fx["Seoul16"].iat[-1] - 1))
    split = ((100 * (fx["Seoul16"].iat[-1] / fx["NY17"].iat[-2] - 1)))
    assert len(disparity) == 484 and wrong > -.5 and live.Yahoo12_pct <= -.5
    t = pd.Timestamp("2026-12-21")
    assert (pre.w > 0 and pre.m > 0 and pre.ma50 == pre.ma200 == 0)
    assert len(burst[burst.ma50.eq(0) & burst.ma200.eq(0)]) == 2
    assert not (burst.ma50.eq(0) & burst.ma200.eq(0) & burst.m.gt(0)).any()
    assert live.date == t and live.sale_number == 12
    checks = []
    for clock in ["Fed12", "NY17"]:
        g = signals[clock]
        trend = panels[K][0].loc[g.k_pre]
        assert not (trend.w.gt(0) & trend.m.gt(0) & trend.ma50.eq(0) & trend.ma200.eq(0)).any()
        active = base.loc[g.index, "net_tn"].lt(0)
        strict = g[active & g.prior_week.gt(0)]
        close = nearest[clock]
        checks.append([LABEL[clock], f"{active.sum()}/{len(g)}",
                       f"{fmt(strict.k_Late20.median())} ({strict.k_Late20.gt(0).sum()}/{len(strict)})",
                       f"{fmt(close.Late20.median())} ({close.Late20.gt(0).sum()}/{len(close)})"])
    extra = table(["FX signal", "Selling on D", "Selling on D and up week", "Nearest seven"], checks)
    text = f"""# 03 · Won strength on heavy foreign equity selling

[Scan](../stands_out.md) · [Event rows](t03_events.csv) · [States and neighbours](t03_states.md) · [Screens](t03_comparisons.csv) · [Live marks](t03_live.csv) · [Ranks](t03_ranks.csv) · [Receipts](t03_sources.csv)

## The live trigger

- **Decile.** KRX investor codes 9000 and 9001, net purchases of KOSPI stocks in KRW tn. Sum D−4 through D and compare with the 10th percentile of the previous 1,260 such sums, excluding D. The rolling window spans about five trading years. The turnover comparison below addresses changing market size. Adjacent windows share four sessions. On 15–21 Dec, net was {fmt(live.foreign_5_tn,3)}tn against turnover of {live.turnover_5_tn:.2f}tn. KRX plus NXT gave {fmt(live.KRX_plus_NXT_5_tn,3)}tn and ECOS {fmt(live.ECOS_5_tn,3)}tn. The KRX streak reached 12 sale days, {fmt(base.net_tn.loc['2026-12-04':].sum(),2)}tn from 4 to 21 Dec.
- **Tuesday’s hurdle.** The 15 Dec net of {fmt(base.net_tn.at[pd.Timestamp('2026-12-15')],3)}tn drops out, leaving {fmt(base.net_tn.iloc[-4:].sum(),3)}tn for 16–21 Dec. To remain in the bottom decile on 22 Dec, five-day flow must be at or below {fmt(base.foreign_5_tn.tail(1260).quantile(.10),3)}tn. New net selling of at least {abs(latest.next_day_max_net_tn):.4f}tn would be needed, assuming no revisions. A decile exit alone could be mechanical.
- **Pre-event trend.** From 11 to 18 Dec KOSPI gained {pre.w:.2f}%, and from {pre.m_start:%d %b} to 18 Dec it gained {pre.m:.2f}%. It was below both simple averages. Of {h.n} Fed-noon matches with a positive pre-week, only two started below both means, and neither also had a positive prior month. No such four-way match occurred among the {n.n} NY-close cases. The 21 Dec KOSPI close of {live.KOSPI:,.2f} was still below its current 50/200-day means of {live.KOSPI_mean50:,.2f} / {live.KOSPI_mean200:,.2f}.
- **Mechanism.** The [FinancialJuice archive](t03_sources.csv) on 22 Jul 2026 at 08:00:02 SGT, ID 9687899, reports that Korea’s vice finance minister urged exporters to repatriate overseas dollars. Conversion could offset dollar demand from equity sellers. Net selling alone says little about immediate FX conversion, settlement timing or hedges. No exporter tickets are observed. From 18 Dec 17:00 NY to 21 Dec 16:00 Seoul, USDKRW changed {fmt(split)}%, then {fmt(same_fix)}% to 17:00 NY. That timing is compatible with several local flows.

## Keep the clocks separate

Marks from 2 Jan 1998 for Fed H.10 and 2 Jan 2025 for the three indicative Yahoo cuts through 21 Dec 2026. Each daily change is against the prior available mark on that clock. The last full hourly bar ends at the stated local time. The 16:00 Seoul cut is indicative.

{timed}

Monday qualifies at 17:00 NY and narrowly at Yahoo noon. Mixing Friday’s Fed fix with Monday’s Yahoo noon gives {fmt(wrong,3)}%, which fails. The Yahoo noon and Fed cuts differ by a median {disparity.median():.2f} bp in {len(disparity)} overlapping observations. The Fed published only through 18 Dec on Monday. No provisional FX close is appended to the Fed series. Yahoo’s 17:00 series misses {len(k.loc["2025":].index.difference(fx["NY17"].index))} of {len(k.loc["2025":])} Seoul sessions. Missing FX on D removes a signal, and the next available mark can span multiple calendar days.

## What changes with entry and overlap

D requires USDKRW down at least 0.5% and bottom-decile foreign net. D−6 to D−1 defines the prior KOSPI week. Seoul closes before both NY cuts, and H.10 publishes after its fixing date. The delayed entry uses the next close in each market. The weekly H.10 release can still arrive later. The original +5 and +20 exits stay fixed, leaving four and 19 intervals. Medians in %. “Spaced” accepts the first match in that row then skips through the later of the two +20 dates.

{entry}

The two negative KOSPI outcomes from +1 to +20 among the {h.n} Fed-noon up-week cases were {fmt(a.k_Late20.nsmallest(2).iloc[0])}% and {fmt(a.k_Late20.nsmallest(2).iloc[1])}%. The 17 and 21 Dec NY-close signals overlap and both await +5. The 17 Dec signal had a negative prior KOSPI week. The reference state is from 18 Dec for the 21 Dec trigger.

## What the closest setups imply

The five-session screen permits purchases on D. The second column counts outright sale days among all matches. The last two columns show median KOSPI returns from D+1 to D+20 in % (up / n). One requires a sale on D and a rising prior week. The other takes the seven closest pre-event KOSPI setups including the local two-year yield, without either extra restriction. The [state table](t03_states.md) identifies the individual dates.

{extra}

## Comparing the same won move with lighter sales

Keep USDKRW down at least 0.5% and KOSPI up from D−6 to D−1. Compare the same 1,260-window bottom decile with every other value of KRX flow. Each cell is median % from D+1 to D+20 and the count of KOSPI rises or USDKRW declines over n. The 2025–26 rows start in January 2025. These overlap the longer sample and can select different dates across FX feeds.

{baseline}

## Rank horizon and market size

Fed noon observations through 18 Dec and Seoul closes through 21 Dec. Same FX and sales conditions, varying only the flow history and scale. USDKRW and KOSPI columns give median % from D to the fifth / twentieth subsequent observed mark. The last column uses just the positive prior-week subset and the delayed entry. The live percentile is the share of reference windows at or below 21 Dec. No future day enters a rolling rank.

{alternatives}

- **KRX.** The number is the preceding count of rolling five-day sums. “Prior” uses all previous sums after 252 become available. “Pooled” uses the entire period through 21 Dec 2026 including the current value. This last comparison is retrospective. Nominal cutoffs are KRW tn.
- **Share.** Five-day KRX net / same five days’ KOSPI turnover in percent. Turnover begins 2 Jan 2015. This comparison changes both scale and history.
- **Earlier.** Separate sensitivity adds a workbook from 4 May 2000 to the first KRX record on 3 Jan 2005. Its foreign-investor category may differ. In 5,139 overlapping sessions the index matches exactly, and the 99th percentile absolute net-flow difference is under KRW 1bn. **ECOS** uses BoK’s foreign KOSPI series from 2 Jan 2020.
- **Coverage.** The [source list](t03_sources.csv) identifies public archive revisions, definitions and feed clocks. The [shared list](market_sources.csv) covers the broader KOSPI index, H.10 and CFTC. The KRX investor file has one row for every KOSPI session from 3 Jan 2005. Revisions and first-publication times for individual daily flows are unavailable. KTB 2y starts 10 Mar 2021, so earlier event rows have no Korean two-year change. The Fed-noon panel also reports separate US 2y conditioning, lagged to avoid using the same-day US yield. No direct KRW or KOSPI leveraged-fund contract appears in the TFF inventory.
"""
    (CODE / 't03_seoul.md').write_text(text)


def write(comp, ranks, live, pre):
    h = comp.loc[(PRIMARY, "Fed12", "Up week")]
    a = comp.loc[(PRIMARY, "NY17", "Up week")]
    b = comp.loc[(PRIMARY, "NY17", "Outside decile, up week")]
    r = ranks.loc[PRIMARY]
    first = ranks.loc["KRX 252"]
    body = f"""**Prefer capped KOSPI upside to chasing the won.** USDKRW fell {abs(live.NY17_pct):.2f}% to {live.NY17:,.2f} on 21 Dec at 17:00 NY. Foreigners sold ₩{abs(live.foreign_5_tn):.2f}tn on KRX over 15–21 Dec. That ranks p{r.pctile:.1f} against 1,260 prior five-session sums, p{first.pctile:.1f} against 252. Tuesday needs roughly ₩{abs(r.next_day_max_net_tn):.2f}tn sold to stay in the longer bottom decile.

D pairs a USDKRW fall ≥0.5% with that longer decile. Medians from D to the fifth / twentieth later mark. KOSPI pre-week runs D−6 to D−1 ({fmt(pre.w)}% on 11–18 Dec). The last column delays entry one session because Seoul closed before the FX signal. Monday’s Fed fix is pending.

{summary_table(comp)}

Of the {h.n} Fed-noon up-week cases, {h.observations_2026} were in 2026. With the same rising week and won gain at 17:00 NY, KOSPI gained {fmt(b.k_Late20)}% from +1 to +20 **outside** the sales decile ({b.k_Late20_up}/{b.n} up). Wait for a reclaim of {live.KOSPI_mean50:,.0f}, Monday’s 50-day mean, before pricing a one-month KOSPI 200 call spread at ≤⅓ of width. Exit on a break back below.

**Mechanism.** Exporter conversion could absorb portfolio outflows. [July’s repatriation plea and the intraday marks](code/t03_seoul.md) cannot identify Monday’s dollar sellers."""
    headline = (f"With KOSPI up over D−6 to D−1 and USDKRW down ≥0.5% at 17:00 NY, KOSPI gained a median "
                f"{a.k_Late20:.2f}% from D+1 to D+20 on bottom-decile five-day foreign flow vs "
                f"{b.k_Late20:.2f}% on {b.n} other dates.")
    caveat = (f"2025–26 only, with overlaps. Sales on 15–21 Dec rank p{r.pctile:.1f} over 1,260 prior sums "
              f"but p{first.pctile:.1f} over 252. No prior match also had a positive month below both moving averages.")
    publish(T, "Won strength and foreign KOSPI sales", body, headline, a.n, caveat, [F, K],
            ["Longer 17:00 NY USDKRW, official KRX release timestamps, hedges and daily exporter conversion. "
             "Direct KRX and BoK hosts are outside the allowlist. The ECB KRW cross-check returned HTTP 504."])


def main():
    acquire()
    fx = marks()
    k, ktb, flow, other, ecos, turnover, extension = stocks()
    base = flow_panel(flow, turnover)
    cuts, ranks = prepare(base, extension, ecos)
    paths = {name: path(x) for name, x in ({K: k} | fx).items()}
    panels = {name: views(K if name == K else F, x, ktb, name != "NY17")
              for name, x in {K: k, "Fed12": fx["Fed12"], "NY17": fx["NY17"]}.items()}
    signals, comp = summarize(cuts, paths, panels[K][0].w.shift())
    nearest = add_states(signals, panels, base, paths)
    live = snapshot(base, other, ecos, fx, k, ktb, panels)
    evidence(comp, ranks, signals, live, fx, panels, base, k, nearest)
    figure(comp, signals)
    write(comp, ranks, live, panels[K][0].loc["2026-12-18"])
    print("Korea · complete signals by clock", {c: len(x) for c, x in signals.items()})


if __name__ == "__main__":
    main()
