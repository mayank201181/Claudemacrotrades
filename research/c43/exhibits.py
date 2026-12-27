"""Price-free exhibits. These summaries do not select the primary hypotheses."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from capture import CUT, HERE
from features import PERIODS, SPLIT, era_ok, period, scheduled_last
from indices import CONFIG, COUP, CURRENCIES, RELATIVE
from inference import conditional_cost, cost_info, under
from markets import costs, emit


def groups(x):
    for era in PERIODS:
        yield era, x.loc[period(x.index, era)]


def clean_record(data):
    """Convert all unavailable numbers to true JSON nulls."""
    if isinstance(data, dict):
        return {key: clean_record(v) for key, v in data.items()}
    if isinstance(data, list):
        return [clean_record(v) for v in data]
    if isinstance(data, (np.integer, np.bool_)):
        return data.item()
    if pd.isna(data):
        return None
    if isinstance(data, pd.Timestamp):
        return data.strftime("%Y-%m-%d")
    if isinstance(data, (float, np.floating)):
        return round(float(data), 6) if np.isfinite(data) else None
    return data


def dump(name, data):
    (HERE / name).write_text(
        json.dumps(clean_record(data), indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def ratio(n, d):
    return n / d if d else np.nan


def share(x):
    return x.mean() if len(x) else np.nan


def premium_row(key, era, x, tag, rt):
    g = x.premium.dropna()
    rec = dict(index=key, cash=under(key), sample=tag, period=str(era), n=len(g), rt=rt)
    if not len(g):
        return rec
    month = g.groupby(g.index.to_period("M")).agg(["size", "median"])
    use = month.loc[month["size"].ge(10), "median"]
    rec.update(
        first=g.index.min(),
        last=g.index.max(),
        mean_gap=g.mean(),
        median_gap=g.median(),
        positive=share(g > 0),
        q10=g.quantile(0.10),
        q90=g.quantile(0.90),
        worst_start=g.idxmin(),
        worst_start_gap=g.min(),
        worst_z=x.loc[g.idxmin(), "z"],
        median_forward_rv=x.fv.median(),
        one_point_buffer=share(g > 1.0),
        months=len(use),
    )
    if len(use):
        rec.update(
            worst_month=str(use.idxmin()),
            worst_month_gap=use.min(),
            worst_month_n=month.loc[use.idxmin(), "size"],
        )
    return rec


def premiums(frames, members, fees):
    normal, yearly, shocks, months = [], [], [], []
    panels = {key: frames[key].loc[members["T1.positive." + key].spec.mask()] for key in CONFIG}
    live = [key for key in CONFIG if key not in ("iVX", "QVIX50")]
    dates = panels[live[0]].index
    for key in live[1:]:
        dates = dates.intersection(panels[key].index)
    for key, f in panels.items():
        rt = cost_info(fees, key)
        for era, block in groups(f):
            normal.append(premium_row(key, era, block, "own", rt))
            if key in live:
                normal.append(premium_row(key, era, block.loc[block.index.isin(dates)], "joint9", rt))
        for year, block in f.groupby(f.index.year):
            yearly.append(premium_row(key, year, block, "own", rt))
        for month, b in f.groupby(f.index.to_period("M")):
            if len(b) >= 10:
                months.append(
                    dict(
                        index=key,
                        month=str(month),
                        n=len(b),
                        median_gap=b.premium.median(),
                        share_positive=share(b.premium.gt(0)),
                        mean_gap=b.premium.mean(),
                        worst_start=b.premium.idxmin(),
                        worst_z=b.loc[b.premium.idxmin(), "z"],
                        rt=rt,
                    )
                )
        # No after-the-fact shock-day selection. Get the last published close
        # immediately before each fixed window, even when its 21 days are pending.
        raw = frames[key].dropna(subset=["iv"])
        for when in ["2015-08", "2020-03", "2024-08", "2026"] + [f"2026-{m:02}" for m in range(1, 13)]:
            start = pd.Timestamp(when)
            ix = raw.index.searchsorted(start) - 1
            block = f.loc[f.index.strftime("%Y" if len(when) == 4 else "%Y-%m") == when]
            q = premium_row(key, when, block, "named", rt)
            if ix >= 0 and start - raw.index[ix] <= pd.Timedelta(days=8):
                row = raw.iloc[ix]
                q.update(
                    before=raw.index[ix],
                    before_z=row.z,
                    before_gap=row.premium,
                    before_rv21=row.fv,
                    before_ret21=row.ret21,
                    end=row.end21,
                )
            first = raw.loc[raw.index.strftime("%Y" if len(when) == 4 else "%Y-%m") == when]
            q["inside_marks"] = len(first)
            q["pending_21"] = int(first.end21.isna().sum())
            if len(first):
                q.update(first_mark=first.index[0], first_gap=first.iloc[0].premium)
            shocks.append(q)
    emit("premium", normal)
    emit("by_year", yearly)
    emit("by_month", months)
    emit("shocks", shocks)


def state_dates(frames, specs, fees):
    out, scheduled = [], []
    for key in CONFIG:
        f = frames[key]
        valid = f.premium.notna() & f.z.notna() & f.rv.notna() & era_ok(f.index, f.end21)
        x = f.loc[valid, ["end21", "z", "v_z", "five_z", "cell", "premium", "ret21", "div21"]].copy()
        x["index"] = key
        x["rt"] = cost_info(fees, key)
        active = pd.Series("", index=x.index)
        for s in specs:
            if s.key != key or s.group != "T2" or s.name.startswith("like_"):
                continue
            take = s.mask().reindex(x.index)
            active.loc[take] += "|" + s.name
            if s.name in {"policy", "us_vote", "budget", "lunar", "election"}:
                scheduled.append(x.loc[take].assign(event=s.name).reset_index())
        out.append(x.assign(states=active.str.lstrip("|")).reset_index())
    emit("state_dates", pd.concat(out, ignore_index=True))
    emit("event_outcomes", pd.concat(scheduled, ignore_index=True))


def spot_vol(frames, fees):
    table = []
    for key in ("KOSPI", *COUP):
        f = frames[key]
        f = f.loc[f.iv_change.notna() & f.z.notna() & f.rv.notna()].copy()
        for era, a in groups(f):
            up = a.loc[a.up]
            states = {
                "all_up": up,
                "co_up": up.loc[up.co_up],
                "not_co_up": up.loc[~up.co_up],
                "surge": up.loc[up.v_z.ge(2)],
            }
            for label, s in states.items():
                for h in (1, 5, 21):
                    x = s.loc[era_ok(s.index, s[f"end{h}"])]
                    r = x[f"ret{h}"].dropna()
                    v = x[f"div{h}"].dropna()
                    both = pd.concat([r, v], axis=1, keys=["r", "v"]).dropna()
                    cost = conditional_cost(fees.loc[under(key), "cost"], r.index)
                    rec = dict(
                        index=key,
                        cash=under(key),
                        period=era,
                        state=label,
                        observed=len(a),
                        up=len(up),
                        signals=len(s),
                        share_all=ratio(len(s), len(a)),
                        share_up=ratio(len(s), len(up)),
                        h=h,
                        n_cash=len(r),
                        n_iv=len(v),
                        n_both=len(both),
                        median_ret_pct=r.median(),
                        mean_ret_pct=r.mean(),
                        down=share(r.lt(0)),
                        median_div=v.median(),
                        mean_div=v.mean(),
                        higher=share(v.gt(0)),
                        down_and_higher=share(both.r.lt(0) & both.v.gt(0)),
                        median_ret_less_rt=(r - cost).median(),
                        rt=cost_info(fees, key),
                    )
                    if h == 21:
                        delayed = x.loc[era_ok(x.index, x.end22)]
                        rec.update(
                            big_fall=share(x.big_fall21.dropna()),
                            median_next_open_pct=x.next_open.median(),
                            delayed_ret=delayed.delayed.median(),
                            delayed_div=delayed.iv_delayed.median(),
                            delayed_ret_less_rt=(
                                delayed.delayed
                                - conditional_cost(fees.loc[under(key), "cost"], delayed.index)
                            ).median(),
                        )
                    table.append(rec)
    emit("spot_vol", table)


def relative_path(f, i, side):
    """A touch is observed at the next local close. Missing paired marks censor the path."""
    x = f.iloc[i : i + 22]
    a = x.iloc[0]
    initial = side * (a.spread - a.target)
    signed = side * (a.spread - x.spread.to_numpy())
    local = side * (a.iv - x.iv.to_numpy())
    us = side * (x.us.to_numpy() - a.us)
    row = dict(
        date=x.index[0],
        us_date=a.us_date,
        z=a.z,
        excess=initial,
        rank=a.relative_rank,
        observed_steps=int(np.isfinite(signed[1:]).sum()),
        end=x.index[-1],
        gradeable=int(np.isfinite(signed).all()),
    )
    for h in (5, 10, 21):
        row.update({f"closure{h}": signed[h], f"local{h}": local[h], f"us{h}": us[h]})
    if row["gradeable"]:
        for frac, prefix in [(0.5, "half"), (1.0, "full")]:
            hits = np.flatnonzero(signed[1:] >= frac * initial)
            end = hits[0] + 1 if len(hits) else 21
            worst = int(np.argmin(signed[: end + 1]))
            row[prefix + "_time"] = end if len(hits) else np.nan
            row[prefix + "_adverse"] = -signed[worst]
            row[prefix + "_adverse_day"] = worst
            row[prefix + "_local"] = local[end] if len(hits) else np.nan
            row[prefix + "_us"] = us[end] if len(hits) else np.nan
            row[prefix + "_touch"] = x.index[end] if len(hits) else pd.NaT
    return row


def paths(frames, members):
    detail, rows = [], []
    for key in RELATIVE:
        for tail, sign in (("wide", 1), ("cheap", -1)):
            m = members["T4." + tail + "." + key]
            f = frames[key]
            x = pd.DataFrame([relative_path(f, i, sign) for i in m.loc])
            if not len(x):
                continue
            detail.append(x.assign(index=key, tail=tail, rt=m.label))
            for era, a in groups(x.set_index("date")):
                clean = a.loc[a.gradeable.eq(1)]
                row = dict(
                    index=key,
                    tail=tail,
                    period=era,
                    n=len(a),
                    paths=len(clean),
                    first=a.index.min(),
                    last=a.index.max(),
                    median_excess=a.excess.median(),
                    mean_closure=a.closure21.mean(),
                    median_closure=a.closure21.median(),
                    local_mean=a.local21.mean(),
                    us_mean=a.us21.mean(),
                    local_median=a.local21.median(),
                    us_median=a.us21.median(),
                    narrow=share(a.closure21.gt(0)),
                    local_larger=share(a.local21.gt(a.us21)),
                    rt=m.label,
                )
                for k in ("half", "full"):
                    if k + "_time" not in clean:
                        continue
                    t = clean[k + "_time"]
                    adverse = clean[k + "_adverse"]
                    row.update(
                        {
                            k + "_touch_n": t.count(),
                            k + "_hit": share(t.notna()),
                            k + "_hit_median_days": t.median(),
                            k + "_adverse": adverse.median(),
                            k + "_adverse_p90": adverse.quantile(0.90),
                            k + "_adverse_max": adverse.max(),
                            k + "_local_at_hit": clean[k + "_local"].mean(),
                            k + "_us_at_hit": clean[k + "_us"].mean(),
                        }
                    )
                rows.append(row)
    emit("relative_paths", pd.concat(detail, ignore_index=True))
    emit("relative", rows)


def overnight(frames, fees):
    rows = []
    for key, f in frames.items():
        for era, x in groups(f):
            for universe in ("all_cash", "paired"):
                rt = cost_info(fees, key)
                a = x if universe == "all_cash" else x[x.iv.notna()]
                usable = a.dropna(subset=["day", "gap", "r"])
                d, g, cc = (usable[c].pow(2).sum() for c in ("day", "gap", "r"))
                if not len(usable):
                    rows.append(dict(index=key, cash=under(key), period=era, sample=universe, n=0, rt=rt))
                    continue
                np.testing.assert_allclose(usable.day + usable.gap, usable.r, atol=1e-9)
                y = usable.loc[~usable.same_open.astype(bool)]
                u = y.gap.pow(2).sum()
                rec = dict(
                    index=key,
                    cash=under(key),
                    period=era,
                    sample=universe,
                    n=len(usable),
                    missing_open=len(a) - len(usable),
                    same_open=int(usable.same_open.sum()),
                    first=usable.index.min(),
                    last=usable.index.max(),
                    gap_share=ratio(g, g + d),
                    gap_over_cc=ratio(g, cc),
                    cross_over_cc=ratio(cc - d - g, cc),
                    gap_share_ex_equal=ratio(u, u + y.day.pow(2).sum()),
                    rt=rt,
                )
                if universe == "paired":
                    p = x.loc[era_ok(x.index, x.end21)].dropna(subset=["iv", "fg2", "fd2", "fv", "z", "rv"])
                    budget = p.iv.pow(2)
                    both = p.fg2 + p.fd2
                    breach = both.gt(budget) & p.fd2.le(budget)
                    rec.update(
                        n_windows=len(p),
                        cover_cc=share(p.fv.pow(2).le(budget)),
                        cover_day=share(p.fd2.le(budget)),
                        cover_day_plus_gap=share(both.le(budget)),
                        gap_alone_above=share(p.fg2.gt(budget)),
                        gap_tips_over=share(breach),
                        conditional_tip=ratio(breach.sum(), p.fd2.le(budget).sum()),
                        median_day_gap=(p.iv - np.sqrt(p.fd2)).median(),
                        median_split_gap=(p.iv - np.sqrt(both)).median(),
                        median_cc_gap=p.premium.median(),
                        median_gap_load=(np.sqrt(both) - np.sqrt(p.fd2)).median(),
                    )
                rows.append(rec)
    emit("overnight", rows)


def currency(frames, members):
    rows, events = [], []
    for key, pair in CURRENCIES.items():
        f = frames[key]
        for label, col in (("fx_leads", "div"), ("iv_leads", "fx_move")):
            m = members["T6." + label + "." + key]
            use = f.loc[m.spec.mask()]
            ref = f.loc[m.spec.mask(False)]
            for era, x in groups(use):
                y = ref.loc[period(ref.index, era)]
                row = dict(
                    index=key,
                    fx=pair,
                    direction=label,
                    period=era,
                    n=len(x),
                    reference=len(y),
                    first=x.index.min(),
                    last=x.index.max(),
                    rt=m.label,
                )
                for h in (5, 21):
                    stop = "end" if col == "div" else "fx_end"

                    def take(a):
                        return a.loc[era_ok(a.index, a[stop + str(h)]), col + str(h)].dropna()

                    v, usual = take(x), take(y)
                    row.update(
                        {
                            f"n_{h}": len(v),
                            f"mean_{h}": v.mean(),
                            f"median_{h}": v.median(),
                            f"higher_{h}": share(v.gt(0)),
                            f"normal_mean_{h}": usual.mean(),
                            f"normal_median_{h}": usual.median(),
                            f"normal_higher_{h}": share(usual.gt(0)),
                        }
                    )
                rows.append(row)
            for dt, z in use.iterrows():
                end = z.end21 if col == "div" else z.fx_end21
                eligible = pd.notna(end) and (dt >= SPLIT or end < SPLIT)
                events.append(
                    dict(
                        index=key,
                        fx=pair,
                        date=dt,
                        z=z.z,
                        direction=label,
                        known_fx=z.fx_date,
                        fx_ratio=z.fx_jump + 1,
                        iv_ratio=z.iv_jump + 1,
                        start=dt if col == "div" else z.fx_start,
                        end5=z.end5 if col == "div" else z.fx_end5,
                        follower5=z[col + "5"],
                        follower21=z[col + "21"] if eligible else None,
                        rt=m.label,
                    )
                )
    emit("currency", rows)
    emit("currency_dates", events)


def term(frames, fees):
    rows = []
    for key in ("VIX", "VSTOXX"):
        f = frames[key]
        ok = f.iv.notna() & f.z.notna() & f.rv.notna() & f.slope.notna()
        for era, x in groups(f.loc[ok]):
            for tag, bucket in (
                ("inversion", x.slope < 0),
                ("flat_to_one", x.slope.between(0, 1, inclusive="left")),
                ("over_one", x.slope >= 1),
                ("nonnegative", x.slope >= 0),
            ):
                y = x[bucket]
                a = y.loc[era_ok(y.index, y.end21)]
                b = y.loc[era_ok(y.index, y.end5)]
                rows.append(
                    dict(
                        index=key,
                        period=era,
                        state=tag,
                        first=y.index.min(),
                        last=y.index.max(),
                        n=len(y),
                        slope_median=y.slope.median(),
                        n_gap=a.premium.count(),
                        gap_median=a.premium.median(),
                        gap_mean=a.premium.mean(),
                        n_iv=a.div21.count(),
                        div21_median=a.div21.median(),
                        div21_mean=a.div21.mean(),
                        div5_median=b.div5.median(),
                        div21_up=share(a.div21.dropna().gt(0)),
                        ret21_median=a.ret21.median(),
                        median_rv_change=(a.fv - a.rv).median(),
                        rt=cost_info(fees, key),
                    )
                )
    emit("term", rows)


def state_object(key, f, tests, expected):
    """Suppress the whole state on staleness, inadequate rank history or no analogues."""
    q = f.dropna(subset=["iv"])
    stamp = q.index[-1]
    obj = dict(last_date=stamp, state={})
    a = q.iloc[-1]
    if stamp < expected or pd.isna(a.p10) or pd.isna(a.p3) or pd.isna(a.p1) or pd.isna(a.carry):
        return obj
    t = tests.loc["T2.like_" + a.cell + "." + key]
    if not t.n:
        return obj
    sentence = (
        f"In {int(t.n):,} comparable sessions, implied less the next 21 sessions’ realised "
        f"volatility had a median of {t['median']:+.2f} points versus {t.normal_median:+.2f} normally."
    )
    norm = f.loc[f.cell.notna() & f.z.notna() & f.fv.notna() & era_ok(f.index, f.end21)]
    like = norm[norm.cell.eq(a.cell)]
    if len(like) != t.n:
        raise ValueError("Inconsistent state population")
    obj["state"] = dict(
        close=round(a.iv, 4),
        percentile_1y=a.p1 * 100,
        percentile_3y=a.p3 * 100,
        percentile_10y=a.p10 * 100,
        implied_less_recent_rv21=a.carry,
        like=a.cell,
        n=int(t.n),
        median_iv_less_next_rv21=t["median"],
        normal_median=t.normal_median,
        normal_n=int(t.normal_n),
        grade=t.grade,
        median_next_rv21=like.fv.median(),
        normal_next_rv21=norm.fv.median(),
        sentence=sentence,
    )
    return obj


def snapshots(frames, tests, fees):
    states, quality = {}, {}
    for key in CONFIG:
        f = frames[key]
        last = f.iv.last_valid_index()
        expected = scheduled_last(key)
        obj = state_object(key, f, tests, expected)
        states[key] = obj
        stale = max(0, (expected - last).days)
        status = (
            "stale by " + str(stale) + " days"
            if stale
            else "available"
            if obj["state"]
            else "short history or no mature analogues"
        )
        item = dict(
            cash=under(key),
            reference_close=expected,
            last_iv_date=last,
            last_cash_date=f.index.max(),
            status=status,
            state=obj["state"],
        )
        if obj["state"]:
            record = f.loc[last]
            item.update(
                test="T2.like_" + record.cell + "." + key,
                spot_z=record.z,
                iv_change_z=record.v_z,
                rt=cost_info(fees, key),
                scheduled_cut=CONFIG[key][2],
                source=CONFIG[key][3],
            )
        quality[key] = item
    dump("vol_state.json", states)
    dump(
        "today.json",
        dict(
            as_of=CUT,
            study="C43",
            units="annualised volatility points",
            statistic="IV at t less realised over the following 21 local cash returns",
            status="last scheduled local session through the data cutoff",
            indices=quality,
        ),
    )


def publish(frames, specs, members, tests):
    fees = costs()
    premiums(frames, members, fees)
    state_dates(frames, specs, fees)
    spot_vol(frames, fees)
    paths(frames, members)
    overnight(frames, fees)
    currency(frames, members)
    term(frames, fees)
    snapshots(frames, tests, fees)
