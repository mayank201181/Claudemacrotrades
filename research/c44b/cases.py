"""Numbered diagnostics. Nothing here selects or changes a primary claim."""
from __future__ import annotations

import numpy as np
import pandas as pd

from comparisons import attach, median, periods, rare, results
from evidence import context, tail_weather
from sources import END, features
from windows import CENTS, adverse, episodes, events, SEASONS

TODAY = pd.Timestamp("2026-12-17")


def groups(book, c, w):
    done = c.done.copy()
    done["group"] = episodes(done)
    tab = []
    for num, g in done.groupby("group"):
        tab.append(dict(episode=num, first=g.index[0], entry=g.entry.iloc[0], last=g.index[-1],
                        exit=g.exit.iloc[-1], n=len(g), dates=" ".join(g.index.strftime("%Y-%m-%d")),
                        first_gross=g.gross.iloc[0], first_cost=g.cost.iloc[0], first_net=g.net.iloc[0],
                        total_net=g.net.sum(), median_cost=g.cost.median(), mean_net=g.net.mean()))
    tab = pd.DataFrame(tab)
    for field in ("first_net", "total_net"):
        col = "best3_"+field
        leaders = tab.sort_values([field, "first"], ascending=[False, True]).head(3).episode
        tab[col] = tab.episode.isin(leaders)
        keep = done.loc[~done.group.isin(leaders)]
        book.diagnostic(c, "exclude_best3_"+field, keep.index)
    first = tab["first"]
    book.diagnostic(c, "no_2022", done.index, [2022])
    book.diagnostic(c, "first_no_2022", first, [2022])
    book.diagnostic(c, "first_no_best3", tab.loc[~tab.best3_first_net, "first"])
    book.diagnostic(c, "first_no_2022_or_best3", tab.loc[~tab.best3_first_net, "first"], [2022])
    ex = tab[tab["first"].dt.year.ne(2022)]
    remaining = ex.sort_values(["first_net", "first"], ascending=[False, True]).iloc[3:]
    book.diagnostic(c, "first_trim3_after_2022", remaining["first"], [2022])
    book.primary("T4_first", w, "M1-M6 first of overlapping windows", first=True)
    return tab


def paths(w, anchors):
    rows = []
    for d in anchors:
        i = w.f.index.get_loc(d)
        r = w.f.iloc[i]
        if pd.isna(r.entry):
            continue
        for k in range(w.horizon+1):
            day = pd.Timestamp(w.dates[i, k-1]) if k else r.entry
            if pd.isna(day):
                break
            y = w.path[i, k-1] if k else 0.
            early_rt = w.costs[i, k-1] if k else w.base
            a = w.front[i, k-1] if k else 0.
            rows.append(dict(date=d, z=r.z, entry=r.entry, day=day, session=k,
                             contract=w.contracts[i, k-1] if k else r.held,
                             status=r.reason, narrowing_cents=100*y, cost_cents=100*early_rt,
                             net_cents=100*(y-early_rt), front_effect_cents=100*a,
                             far_effect_cents=100*(y-a)))
    return pd.DataFrame(rows)


def partition(d):
    yield "all", d
    for season in SEASONS:
        yield season, d[d.season.eq(season)]
    winter = (d.month >= 10) | (d.month <= 3)
    yield "Oct-Mar", d[winter]
    yield "Apr-Sep", d[~winter]
    gas = d.delivery.isin([11, 12, 1, 2, 3])
    yield "Nov-Mar front", d[gas]
    yield "Apr-Oct front", d[~gas]


def risk(book, c, w, include_evidence=True):
    done = c.done
    group = episodes(done)
    rows = []
    for d, r in done.iterrows():
        i = w.f.index.get_loc(d)
        stats = adverse(w.path[i])
        j = stats["worst_day"]
        peak = pd.Timestamp(w.dates[i, j-1]) if j else r.entry
        rows.append(dict(date=d, z=r.z, episode=group.at[d], season=r.season, entry=r.entry,
                         peak=peak, exit=r.exit, cost_cents=100*r.cost, net_cents=100*r.net,
                         **stats))
    table = pd.DataFrame(rows).set_index("date")
    table["rank_mae"] = table.mae.rank(method="first", ascending=False).astype(int)
    table["rank_terminal"] = table.gross.rank(method="first").astype(int)
    out = []
    for sample, norm in periods(c.f):
        for name, f in partition(norm):
            a = f[f.index.isin(done.index)]
            s = table.loc[a.index]
            record = dict(sample=sample, season=name, n=len(s), cost=median(s.cost_cents),
                          median=median(s.gross), mean=s.gross.mean(), worst=s.gross.min(),
                          median_net=median(s.net_cents), mean_net=s.net_cents.mean(),
                          worst_net=s.net_cents.min(), worst_mae=s.mae.max(), median_mae=median(s.mae),
                          max_to_day20=s.mae_through_20.max())
            for t in CENTS:
                for p in ("touch", "first", "before_gain"):
                    field = f"{p}_{t}"
                    record[field] = s[field].sum()
                    record[field+"_pct"] = 100*s[field].mean()
                record[f"recovered_{t}"] = int((s[f"touch_{t}"].eq(1) & s.net_cents.gt(0)).sum())
            out.append(record)
            if name != "all":
                book.thin.extend(rare(c.label, sample, f, a, np.nan, c.unit, name))
    tails = table[table.rank_mae.le(10) | table.rank_terminal.le(10)].sort_values("rank_mae")
    out = dict(risk=table.reset_index(), seasons=pd.DataFrame(out),
               paths=paths(w, c.dates))
    if include_evidence:
        out.update(tail_weather(tails))
    return out


def fraction(x, y):
    return x/y if np.isfinite(y) and y != 0 else None


def december(book, c, w, m, path, asof=END, trigger=TODAY, get_context=context):
    if trigger not in c.dates or m.f.index[-1] != asof:
        raise ValueError("The stated trigger or last close did not reproduce")
    f = c.f
    r = f.loc[trigger]
    dates = c.active[c.active.month == 12].index
    sample = path[path.date.isin(dates)].copy()
    cur = sample[sample.date.eq(trigger)]
    if cur.empty or cur.day.iloc[-1] != asof or cur.narrowing_cents.isna().any():
        raise ValueError("Incompletely observed live path")
    age = int(cur.session.iloc[-1])
    observed = cur.narrowing_cents.iloc[-1]
    early = sample[sample.session.eq(age)].set_index("date")
    settled = c.done[c.done.month == 12]
    ix = settled.index.intersection(early.index)
    prefix = early.loc[ix, "narrowing_cents"]
    later = 100*settled.loc[ix, "gross"]-prefix
    terminal_dec = 100*median(settled.gross)
    terminal = 100*median(c.done.gross)
    entry = r.entry
    hist = m.f
    anchors = [("trigger", trigger), ("entry", entry), ("latest", asof)]
    snapshots = []
    for d in dates:
        row = f.loc[d]
        for kind, t in (("trigger", d), ("entry", row.entry),
                        ("same_age", early.loc[d, "day"] if d in early.index else pd.NaT),
                        ("exit", row.exit if pd.notna(row.gross) else pd.NaT)):
            if pd.isna(t):
                continue
            snapshots.append(dict(date=d, z=row.z, stage=kind, as_of=t, **get_context(t)))
    states = {}
    for kind, d in anchors:
        rank = features.seasonal(hist.close.loc[:d], hist.known.loc[:d]).loc[d]
        states[kind] = dict(as_of=d, pair=hist.at[d, "contract"], spread_cents=100*hist.at[d, "close"],
                            move_cents=100*hist.at[d, "move"], scale_cents=100*hist.at[d, "normal"],
                            z=hist.at[d, "z"], seasonal_percentile=100*rank.rank5, seasonal_n=rank.peers,
                            **get_context(d))
    book.diagnostic(c, "December", dates, sample_filter=f.index[f.month.eq(12)])
    current = dict(as_of=asof, market="NYMEX Henry Hub M1 minus M6", unit="cents per MMBtu",
                   clock="Completed NY session. Settlement normally 14:30 ET, earlier on short days.",
                   source="See receipts.csv.gz, sources.md and december_context.csv",
                   prior_date=hist.index[hist.index.get_loc(trigger)-1],
                   prior_premium_cents=100*r.prior, **states, sessions_after_entry=age,
                   gross_narrowing_cents=observed, assumed_cost_if_closed_cents=cur.cost_cents.iloc[-1],
                   net_if_closed_cents=cur.net_cents.iloc[-1],
                   all_complete=dict(n=len(c.done), at_20=terminal,
                                     median_cost=100*median(c.done.cost),
                                     at_same_age=median(path[path.session.eq(age)
                                                        & path.date.isin(c.done.index)].narrowing_cents),
                                     fraction_of_20=fraction(observed, terminal)),
                   december=dict(n_triggers=len(dates), n_complete=len(settled), n_other=len(dates)-1,
                                 trigger_dates=list(dates), complete_dates=list(settled.index),
                                 at_20=terminal_dec, median_cost=100*median(settled.cost),
                                 at_same_age=median(prefix), fraction_of_20=fraction(observed, terminal_dec),
                                 median_remaining_on_pairs=median(later), remaining_positive=int(later.gt(0).sum()),
                                 remaining_worst=later.min(), remaining_best=later.max()),
                   note="Fractions compare gross changes from entry. No time scaling. COT covers outright and spread traders together. Later reports are not known on the trigger date.")
    return dict(december_paths=sample, december_context=pd.DataFrame(snapshots)), current


def comparisons_fixed(book, base, fixed_cells):
    """Distinguish effects of contract identity from effects of sample selection."""
    out = []
    for c in fixed_cells:
        for name, f in periods(c.f):
            valid = f.index.intersection(c.done.index).intersection(base.done.index)
            a = f.loc[valid]
            b = base.f.loc[valid]
            out.append(dict(id=c.label, sample=name, n=len(a), unit=c.unit,
                            fixed_gross=median(a.gross), fixed_cost=median(a.cost),
                            fixed_net=median(a.net), fixed_mean_net=a.net.mean(), fixed_worst=a.net.min(),
                            fixed_sessions=median(a.planned), rolling_gross=median(b.gross),
                            rolling_cost=median(b.cost), rolling_net=median(b.net),
                            gross_delta=median(a.gross-b.gross), net_delta=median(a.net-b.net)))
            book.thin.extend(rare(c.label, name, f, a, np.nan, c.unit, "common_with_C44"))
    return pd.DataFrame(out)


def date_clusters(book):
    """Per calendar date list members. Units of gross and costs are market base RTs."""
    members = []
    for c in book.cases.values():
        if c.label != "T2_fall" and (not c.label.startswith("T7_") or c.label == "T7_pool"):
            continue
        obs = c.done
        members.append(pd.DataFrame(dict(market=c.asset, gross=obs.gross/c.base,
                                          cost=obs.cost/c.base, net=obs.net/c.base,
                                          after=obs.after/c.base)))
    all_ = pd.concat(members)
    def aggregate(df, panel):
        group = df.groupby(level=0)
        return pd.DataFrame(dict(panel=panel, markets=group.market.agg(" ".join),
                                 n_markets=group.size(), gross=group.gross.mean(),
                                 cost=group.cost.mean(), net=group.net.mean(), after=group.after.mean()))
    return pd.concat([aggregate(all_, "all"), aggregate(all_[all_.market.ne("NG")], "peers")]).reset_index()


def winter_response(book, base, target, name):
    """Same autumn/winter signal applied to each unexpired delivery vs April."""
    active = events(target.f)
    dates = target.f.index[active]
    f, _ = attach(target.f, candidates=dates)
    slices = []
    for sample, normal in periods(f):
        a = normal[normal.index.isin(dates)]
        record = dict(id="M1-M6 to "+name+"-Apr", sample=sample, unit=base.unit,
                      **results(normal, a))
        slices.append(record)
        book.thin.extend(rare(record["id"], sample, normal, a, np.nan, base.unit, "winter"))
    selected = f.loc[dates, ["z", "contract", "entry", "held", "exit", "expiry", "planned",
                             "reason", "gross", "cost", "net", "control", "after"]].copy()
    selected["pair"] = name+"-Apr"
    return slices, selected.reset_index()


def attrition(book):
    rows = []
    for c in book.cases.values():
        if c.asset == "peers":
            continue
        for sample, f in periods(c.f):
            a = f[f.index.isin(c.dates)]
            for reason, x in a.groupby("reason"):
                rows.append(dict(id=c.label, sample=sample, anchors=len(a), reason=reason,
                                 n=len(x), with_five_controls=x.control.count(),
                                 first=x.index.min(), last=x.index.max()))
    return pd.DataFrame(rows)
