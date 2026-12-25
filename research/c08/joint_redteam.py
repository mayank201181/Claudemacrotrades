"""DESCRIPTIVE. Attack the full-precision C08 addendum before formatting.

Run python joint_redteam.py in research/c08 after the five staging tables
have finished. Extra arguments run only the named checks without publishing.
Inputs stay in the same frozen workspace. No vendor levels are exported.
"""
from __future__ import annotations

import hashlib
import json
from functools import cache
from itertools import product
import sys

import numpy as np
import pandas as pd

import audit_confirmation as ledger
import confirmation
import panel
from joint_freeze import verify_v2
from snapshots import CACHE, ROOT, END, STUDY, git

TMP = CACHE / "joint"
TENORS = (21, 63)
SIGNS = (1, -1)
SIDES = tuple(product(SIGNS, repeat=2))
CHECKS = []


def record(check, count, passed, units):
    result = "PASS" if np.all(passed) else "FAIL"
    CHECKS.append(dict(status=STUDY, check=check, result=result, n=int(count), units=units))
    print(result, check, count, units, flush=True)


def same(a, b):
    return np.allclose(a, b, rtol=1e-11, atol=1e-11, equal_nan=True)


def read(path, **kw):
    return pd.read_csv(path, float_precision="round_trip", low_memory=False, **kw)


def receipts():
    manifest = verify_v2()
    rec = json.loads((ROOT / "analysis_start_v2.json").read_text())
    pristine = all(git("show", rec["freeze_commit"]+":research/c08/"+f) == (ROOT/f).read_bytes()
                   for f in ("manifest_v2.json", "definitions_v2.md"))
    record("opening", 1, pristine and manifest["sealed_utc"] < rec["opened_utc"] and
           manifest["bootstrap_draws"] == 199 and manifest["seed"] == 20261217 and
           manifest["asof"] == "2026-12-16", "sealed protocols")


def grid(z, base, keys, extra, mult):
    meta = base.loc[z.rho_id, keys].reset_index(drop=True)
    ok = (len(z) == len(base) * mult and z.rho_id.nunique() == len(base) and
          not z.duplicated(["rho_id", *extra]).any() and set(z.tenor) == set(TENORS))
    return ok and z[keys].reset_index(drop=True).equals(meta)


def diagnostics(z, mode):
    ok = z.status.eq(STUDY).all()
    ref = "ref" if "J_ref" in z else "full"
    for suffix in ("full", "cond", "ref") if ref == "ref" else ("full", "cond"):
        j, i, x = (z[k+"_"+suffix] for k in "JIX")
        ok &= same(j, i+x) and j.dropna().between(0, 1).all() and i.dropna().between(0, 1).all()
        ok &= x.dropna().abs().le(.25 + 1e-12).all()
    ok &= same(z.dJ, z.J_cond-z["J_"+ref])
    ok &= same(z.legs_pp, 100*(z.I_cond-z["I_"+ref]))
    ok &= same(z.correl_pp, 100*(z.X_cond-z["X_"+ref]))
    ok &= same(100*z.dJ, z.legs_pp+z.correl_pp)
    for name in ("placebo_pctl", "placebo_x_pctl"):
        if name in z:
            v = z[name].dropna()
            ok &= v.between(0, 100).all() and same(v*20, (v*20).round())
    record(mode+"_identity", len(z), ok, "rows")
    if mode == "paths":
        return
    width = np.where(z.freq.eq("W"), (z.tenor+4)//5, z.tenor) if mode == "regime" else z.tenor
    ok = True
    for cohort, ncol, ecol in (("full", "n_full", "neff_full"), ("cond", "n_windows", "neff")):
        a, b, j = (z[k+"_"+cohort] for k in "abj")
        n, eff = z[ncol], z[ecol]
        ok &= same(j/n, z["J_"+cohort]) and same((a/n)*(b/n), z["I_"+cohort])
        ok &= (np.minimum(np.minimum(j, a-j), np.minimum(b-j, n-a-b+j)).dropna() >= 0).all()
        defined = (n >= 2*width) & (j > 0) & (j < n)
        ok &= (eff.notna() == defined).all() and ((eff > 0) & (eff <= n) | ~defined).all()
    record(mode+"_counts", len(z)*2, ok, "cohorts")
    if mode not in ("tail", "regime"):
        return
    if mode == "tail":
        nr = z.n_full-z.n_windows
        a, b, j = (z[k+"_full"] - z[k+"_cond"] for k in "abj")
        ok = same(nr, z.n_ref) and same(j/nr, z.J_ref) and same((a/nr)*(b/nr), z.I_ref)
    else:
        ok = all(same(z[k+"_ref"], z[k+"_full"]) for k in ("n", "J", "X", "I", "neff"))
    enough = (z.n_windows >= 2*width) & ((z.n_full-z.n_windows) >= 2*width)
    fixed = (z.n_windows == z.n_full) & (z.n_full > 0) & (mode == "regime")
    for p in (z.p, z.p_j):
        v = p.dropna()
        ok &= p.notna().eq(enough | fixed).all() and v.between(2/1001, 1).all()
        ok &= same(v*1001, (v*1001).round()) and p[fixed].eq(1).all()
    intervals = enough & z.a_cond.gt(0) & z.b_cond.gt(0)
    for name in ("joint", "correl"):
        lo, hi = z[name+"_lo"], z[name+"_hi"]
        ok &= lo.notna().eq(hi.notna()).all() and (lo.isna() | (intervals & (lo <= hi))).all()
    ok &= z.n_null.eq(1000 * z.n_windows.gt(0)).all()
    record(mode+"_reference_and_support", len(z), ok, "rows")


def days(ix):
    return np.asarray(ix, dtype="datetime64[D]").astype(np.int64)


def intervals(d, t, *prices):
    """Recompute observation gaps, weekday density and endpoints before selection."""
    if len(d) <= t:
        return np.array([], dtype=int)
    gaps = np.lib.stride_tricks.sliding_window_view(np.diff(d), t)
    start, stop = d[:-t].astype("datetime64[D]"), (d[t:]+1).astype("datetime64[D]")
    ok = (gaps.max(axis=1) <= 7) & (np.busday_count(start, stop) <= (5*(t+1))//4)
    for p in prices:
        ok &= (p[:-t] != 0) & (p[t:] != 0)
    return np.flatnonzero(ok)


def change(p, t, rate):
    x, y = p[:-t], p[t:]
    if not rate:
        assert (p > 0).all()
        return (y-x)/x*100
    xt, yt = np.round(x*1e4), np.round(y*1e4)
    ticks = np.maximum(abs(x-xt/1e4), abs(y-yt/1e4)) <= np.spacing(1.)*8
    return np.where(ticks, (yt-xt)/100/100, y-x)


def eff(hits, width):
    """Overlap penalty from a zero-padded filter on centred joint hits."""
    n = len(hits)
    if n < 2*width or hits.min() == hits.max():
        return np.nan
    p = hits.mean()
    windows = np.convolve(hits-p, np.ones(width))
    return min(n, p*(1-p)*n*n*width/np.dot(windows, windows))


def appointments(tape, t, rate):
    d, pub, x = days(tape.index), days(tape.available), tape.close.to_numpy()
    ix = intervals(d, t, x)
    valid = (pub >= d) & (pub <= d+7)
    usable = pd.Series(valid).rolling(t+1).sum().to_numpy()[ix+t] == t+1
    ix = ix[usable]
    mature = pd.Series(pub).rolling(t+1).max().to_numpy()[ix+t].astype(int)
    return d[ix], d[ix+t], mature, change(x, t, rate)[ix]


def history(windows, reports, t, sign, direction, rate):
    """Construct the whole appointment ledger independently of any desk action."""
    start, end, pub, move = windows
    def prints(stamps):
        return np.searchsorted(stamps, end+1)-np.searchsorted(stamps, start+1)
    count = prints(reports[0])
    valid = count >= (1 if t == 21 else 2)
    a = direction*move[valid] >= (.25 if rate else 5)
    b = prints(reports[1][sign])[valid] > 0
    prefix = np.vstack([np.zeros(4, int), np.cumsum(np.c_[a|~a, a, b, a&b], axis=0)])
    return start[valid], np.maximum.accumulate(pub[valid]), prefix, a&b


def choose(history_, opportunities, anniv, t):
    start, public, counts, _ = history_
    last = np.searchsorted(public, opportunities)
    split = np.searchsorted(start, anniv)
    supported = (split >= 2*t) & (last >= split + 2*t)
    # A rise is excess-led precisely when ΔJ > 0 and ΔJ > 2 ΔI.
    n, a, b, j = counts[last].T
    m, u, v, k = (counts[last]-counts[split]).T
    rise = (k*n-j*m)*n*m
    twice = 2*((u*n)*(v*n) - (a*m)*(b*m))
    vote = (rise > 0) * np.sign(rise-twice)
    return supported, vote, split, last


def covered(fires, known):
    return fires.searchsorted(known) != fires.searchsorted(known-63)


def desk_control(groups, success, pool, selected, observed):
    """Exact stratum counts and finite population variance of matched precision."""
    n = np.bincount(groups[pool])
    k = np.bincount(groups[selected], minlength=len(n))
    good = np.bincount(groups[success & pool], minlength=len(n))
    p = good/np.maximum(n, 1)
    variance = np.sum(k*(n-k)*p*(1-p)/np.maximum(n-1, 1))
    deviation = abs(observed*k.sum() - k@p)
    return k[k < n].sum(), deviation <= 8*np.sqrt(variance/1000)+1e-11


def audit_desk():
    z = read(TMP / "desk.csv")
    old = read(CACHE / "confirmation.csv")
    keys = [*ledger.FIRE, "series", "period"]
    twin = z.groupby(["rho_id", "tenor"])
    ok = grid(z, old, keys, ["tenor", "arm"], 4) and set(z.arm) == {"excess", "legs"}
    ok &= (twin.n_plus.sum() <= twin.n.first()).all() and (twin.n_plus_hit.sum() <= twin.n_hit.first()).all()
    ok &= same(z.n + z.n_joint_gap.fillna(0), old.n.to_numpy()[z.rho_id])
    ok &= z.n.gt(0).eq(z["asof"].notna()).all() and z.n_plus.gt(0).eq(z.p.notna()).all()
    ok &= same((z.p*1001).round(), z.p*1001) and z.p[z.n_free.eq(0)].dropna().eq(1).all()
    for suffix in ("", "_plus"):
        n, hit = z["n"+suffix], z["n"+suffix+"_hit"]
        ok &= same(hit/n, z["precision"+suffix]) and same((n-hit)/n, z["false_alarm"+suffix])
    record("desk_v1", len(z), ok, "rows")
    diagnostics(z, "desk")

    phase, reports = ledger.prior_calendar()
    timing = read(ROOT / "confirmation_timing.csv.gz", dtype={"all_known_d": "string"},
                  parse_dates=["known"])
    events = {k: r for k, r in timing[timing.eligible.eq(1)].groupby(ledger.FIRE)}
    tapes = confirmation.read_prices()
    clock_ok = hits_ok = shot_ok = control_ok = True
    counts = shots = repeats = audited = 0
    active = z[z.desk.isin(confirmation.MKT_NAMES) & z.series.ne("*")]
    indexed = {}
    for row in active.itertuples(index=False):
        key = tuple(getattr(row, field) for field in ledger.FIRE)
        cells = indexed.setdefault(row.proxy, {}).setdefault(key, {})
        cells.setdefault((row.series, row.tenor), []).append(row)
    for proxy, part in indexed.items():
        streams = confirmation.price_turns(tapes[proxy])
        windows = {t: appointments(tapes[proxy], t, proxy.endswith("2Y")) for t in TENORS}
        tables = {}
        for key, group in part.items():
            eco, family, symbol, event, _, direction, desk = key
            sign = panel.activity_sign(symbol, event)
            clock_ok &= sign == direction * (-1 if len(proxy) == 6 and proxy.startswith("USD") else 1)
            left, right = panel.span(eco, family, symbol, known=True)
            target = panel.support(*key[:4], known=True)
            # Inclusive 64 calendar days, with the prior day's phase.
            all_days = streams[desk]
            when = days(all_days.index)
            changed, state = phase[eco]
            p = changed.searchsorted(when)-1
            valid = (p >= 0) & (state[p] != "")
            endings = target.rolling(64).sum().reindex(all_days.index+pd.Timedelta(days=63))
            valid &= endings.to_numpy() == 64
            action = all_days.to_numpy()[valid] == direction
            when = when[valid]
            anniv = days(pd.DatetimeIndex(when.astype("datetime64[D]"))-pd.DateOffset(years=1))
            if key in events:
                q = events[key]
                known = days(q.known)
                # Recover pre-recognition fire dates and event IDs from v1, before any new filters.
                pairs = [(i, d+h) for i, (d, raw) in enumerate(zip(known, q.all_known_d))
                         for h in ledger.offsets(raw) if -63 <= h < 0]
                ids, candidate = np.asarray(pairs, int).reshape(-1, 2).T
            else:
                known = ids = candidate = np.array([], dtype=int)
            ordered = np.sort(known)
            success = ordered.searchsorted(when+64) > ordered.searchsorted(when+1)
            months = when.astype("datetime64[D]").astype("datetime64[M]").astype(int) % 12
            groups = np.unique(state[p][valid], return_inverse=True)[1]*12 + months
            for (series, t), block in group.items():
                hkey = (series, sign, t)
                if hkey not in tables:
                    tables[hkey] = history(windows[t], reports[series], t, sign, direction, proxy.endswith("2Y"))
                book = tables[hkey]
                supported, vote, split, last = choose(book, when, anniv, t)
                valid_lead = ledger.count_prior(reports[series][0], when) >= 7
                for row in block:
                    a, b = ledger.PERIODS[row.period]
                    lo, hi = days([max(left, a), min(right, b)])
                    available = valid_lead & supported & (when >= lo) & (when+63 <= hi)
                    match = available & action
                    take = match & (vote == (1 if row.arm == "excess" else -1))
                    eligible = covered(when[available], known)
                    clock_ok &= (available.sum(), match.sum(), take.sum()) == (row.n_eligible, row.n, row.n_plus)
                    clock_ok &= (eligible.sum(), len(np.unique(known[eligible]))) == (row.n_events, row.n_days)
                    audited += 1
                    if row.arm == "excess":
                        counts += row.n
                    for mask, hit, rate in ((match, row.n_hit, row.hit_rate), (take, row.n_plus_hit, row.hit_rate_plus)):
                        days_in = when[mask]
                        both = np.isin(candidate, days_in)
                        n_hit = len(np.unique(candidate[both]))
                        touched = len(np.unique(ids[both]))
                        hits_ok &= n_hit == hit and touched == covered(days_in, known).sum()
                        hits_ok &= (abs(rate*row.n_events-touched) < 1e-8 if row.n_events else np.isnan(rate))
                    if row.n_plus_hit > touched:
                        repeats += 1
                    if row.n == 0:
                        continue
                    if row.arm == "excess":
                        _, valid_null = desk_control(groups, success, available, match, row.desk_null_precision)
                        control_ok &= valid_null
                    if row.n_plus:
                        nfree, valid_null = desk_control(groups, success, match, take, row.placebo_precision)
                        control_ok &= valid_null and nfree == row.n_free
                    at = np.flatnonzero(take if row.n_plus else match)[-1]
                    cut, stop = split[at], last[at]
                    _, ready, prefix, joint = book
                    expect = (row.n_full, row.a_full, row.b_full, row.j_full,
                              row.n_windows, row.a_cond, row.b_cond, row.j_cond)
                    shot_ok &= ready[stop-1] < when[at] and when[at] == days([row.asof])[0]
                    shot_ok &= np.array_equal(np.r_[prefix[stop], prefix[stop]-prefix[cut]], expect)
                    shot_ok &= same([eff(joint[:stop], t), eff(joint[cut:stop], t)], [row.neff_full, row.neff])
                    shots += 1
    record("desk_prior_only", counts, clock_ok and len(active) == audited, "eligible fires counted once per twin")
    record("desk_timing_ledger", audited, hits_ok, "nonstructural rows")
    record("desk_asof", shots, shot_ok and shots == z.n.gt(0).sum(), "as-of diagnostics")
    record("desk_matched_controls", z.n_plus.gt(0).sum()+shots//2, control_ok, "matched precision means")
    print("Desk rows with more retained successes than distinct covered events", repeats, flush=True)


@cache
def quotes(symbol, weekdays=True):
    if symbol == "unavailable":
        return pd.Series(index=pd.DatetimeIndex([]), dtype=float)
    if symbol.endswith("-US2Y"):
        x = quotes(symbol.split("-")[0], weekdays)-quotes("US2Y", weekdays)
    else:
        x = next(df[symbol] for df in map(panel.wide, ("fx", "markets", "fx_other")) if symbol in df)
    x = x.dropna().sort_index()
    assert x.index.is_unique and x.index.max() <= END
    return x[x.index.dayofweek < 5] if weekdays else x


def partner(move, target, rate):
    """Signed hit-count bisection, without reading the fitted contract."""
    if len(move) == 0 or np.isnan(target):
        return np.nan, np.nan
    divisor = 100 if rate else 1
    side = 1 if (move >= .01/divisor).sum() >= (move <= -.01/divisor).sum() else -1
    z = side*move
    if np.mean(z >= .01/divisor) <= target:
        return side, .01
    lo, hi = 0., 200. if rate else 30.
    for _ in range(20):
        q = (lo+hi)/2
        err = np.mean(z >= q/divisor)-target
        if err > 0:
            lo = q
        else:
            hi = q
        if abs(err) < .01:
            break
    return side, int((lo+hi)*5+.5)/10


def contracts(symbol, other, t):
    """Native target, shared calendar, terminal hits, and shared one-session changes."""
    left, right = quotes(symbol), quotes(other)
    native = left.to_numpy()
    target = change(native, t, False)[intervals(days(left.index), t, native)]
    common = left.index.intersection(right.index)
    x, y = left.loc[common].to_numpy(), right.loc[common].to_numpy()
    ix = intervals(days(common), t, x, y)
    ix = ix if len(ix) >= 50 else ix[:0]
    rate = other.endswith("2Y")
    a, b = change(x, t, False)[ix], change(y, t, rate)[ix]
    fits, hits = [], []
    for da in SIGNS:
        prior = np.mean(da*target >= 5) if len(target) else np.nan
        side, k = partner(b, prior, rate)
        for db in SIGNS:
            aa, bb = da*a >= 5, db*b >= k/(100 if rate else 1)
            fits.append([prior, side, k])
            hits.extend((aa, bb, aa&bb))
    return common, ix, np.column_stack(hits), np.asarray(fits), (change(x, 1, False), change(y, 1, rate))


def audit_paths():
    from regimes import CURRENCIES
    from turning import groups

    z = read(TMP / "paths.csv")
    diagnostics(z, "paths")
    tables = {k: g for k, g in groups() if k[1] in ("fx", "policy", "equity10", "equity15")}
    keys = ["pair", "driver", "tenor", *panel.KEY, "dir_a", "dir_b"]
    order = []
    for pair, eco in CURRENCIES.items():
        labels = [k for k in tables if (k[1] == "fx" and k[0] == eco and k[2] == pair)
                  or (k[1] != "fx" and (k[0] == eco or k[2] in ("Fed", "SPX")))]
        for driver in ("US2Y", "SPX", "local_equity", "BRENT", "GOLD"):
            if driver == "local_equity" and eco == "USA":
                continue
            order.extend((pair, driver, t, *k, *side) for t in TENORS for k in sorted(labels) for side in SIDES)
    ok = z[keys].equals(pd.DataFrame(order, columns=keys)) and z.path_id.eq(z.index).all()
    ok &= z.p.notna().eq((z.n_years >= 5) & (z.n_events >= 5) & (z.n_free >= 5)).all()
    ok &= z.n_events.gt(0).eq(z.J_cond.notna()).all() and z.n_events.le(z.n_calendar).all()
    for col in ("joint_lo", "correl_lo"):
        ok &= z.loc[z[col].notna(), "n_boot"].ge(160).all()
    record("path_keys_and_support", len(z), ok, "rows")

    phase = ledger.prior_calendar()[0]
    first, last = days([panel.CALENDAR[0], END])
    endpoints, actual = {}, {}
    for k, table in tables.items():
        # Recover each dated event from all labels, including unreleased historical turns.
        d, regime = phase[k[0]]
        event = days(table.date)
        p = d.searchsorted(event)-1
        eligible = (p >= 0) & (regime[p] != "")
        event = event[eligible]
        dates = pd.DatetimeIndex(event.astype("datetime64[D]"))
        grid = np.column_stack([days(dates+pd.DateOffset(months=m)) for m in range(-6, 7)])
        start = days(pd.DatetimeIndex(grid.ravel().astype("datetime64[D]"))-pd.DateOffset(years=1))
        endpoints[k] = start.reshape(grid.shape), grid
        actual[k] = event-first
    with np.load(TMP / "paths" / "curves.npz") as bundle:
        events, counts, curves = (bundle[s] for s in ("events", "counts", "curves"))
    n = c = overlaps = 0
    support = archive = depth = True
    for (pair, driver, t), group in z.groupby(keys[:3], sort=False):
        b = panel.LOCAL[CURRENCIES[pair]][1] if driver == "local_equity" else driver
        cal, ix, hits, _, _ = contracts(pair, b, t)
        start, finish = days(cal[ix]), days(cal[ix+t])
        prefix = np.vstack([np.zeros(12, int), hits.cumsum(axis=0)])
        for row in group.iloc[::4].itertuples(index=False):
            key = (row.economy, row.family, row.instrument, row.event)
            begin, end = endpoints[key]
            j, h = start.searchsorted(begin), finish.searchsorted(end+1)
            complete = (end <= last) & (h-j >= 2*t)
            if len(ix):
                complete &= end-finish[h-1] <= 7
            good = complete.all(axis=1)
            ids = actual[key][good]
            support &= row.n_calendar == len(tables[key]) and len(ids) == row.n_events
            if not len(ids):
                continue
            j, h = j[good], h[good]
            sl = slice(n, n+len(ids))
            history = counts[sl]
            archive &= (events[sl, 0] == row.path_id//4).all() and np.array_equal(events[sl, 1], ids)
            archive &= np.array_equal(history[:, :, 0], h-j)
            archive &= np.array_equal(history[:, :, 1:], prefix[h]-prefix[j])
            rates = (prefix[h]-prefix[j])/(h-j)[:, :, None]
            joint = rates[:, :, 2::3]
            excess = joint-rates[:, :, 0::3]*rates[:, :, 1::3]
            archive &= same(joint.mean(axis=0), curves[c, :, :, 0]) and same(excess.mean(axis=0), curves[c, :, :, 1])
            arms = z.iloc[row.path_id:row.path_id+4]
            archive &= same(arms.placebo_dJ, curves[c, 6, :, 2]-curves[c, 0, :, 2])
            archive &= same(arms.placebo_dX, curves[c, 6, :, 3]-curves[c, 0, :, 3])
            for idx, suffix, J, X in ((0, "_full", arms.J_full, arms.X_full), (6, "", arms.J_cond, arms.X_cond)):
                use = np.zeros(len(ix), bool)
                for l, r in zip(j[:, idx], h[:, idx]):
                    use[l:r] = True
                total = (h[:, idx]-j[:, idx]).sum()
                overlaps += total > use.sum()
                depth &= arms["n_windows"+suffix].eq(total).all() and arms["n_unique"+suffix].eq(use.sum()).all()
                depth &= same(arms["neff"+suffix], [eff(v, t) for v in hits[use, 2::3].T])
                archive &= same(J, joint[:, idx].mean(axis=0)) and same(X, excess[:, idx].mean(axis=0))
            n += len(ids)
            c += 1
    record("path_event_clock", len(z)//4, support and n == len(events), "event groups")
    record("path_13_points", n*13, archive and c == len(curves), "dated observations across four signs")
    record("path_overlap", c*2, depth, "supported endpoints across four signs")
    print("Supported endpoints with repeat memberships", overlaps, flush=True)


def generator(*labels):
    key = "|".join(map(str, [20261217, *labels])).encode()
    return np.random.default_rng(int.from_bytes(hashlib.sha256(key).digest()[:8], "little"))


def midrank(v, point):
    return ((v < point-1e-12).sum()+.5*(abs(v-point) <= 1e-12).sum())/10


def audit_recovery():
    import stabilisation

    z = read(TMP / "recovery.csv")
    diagnostics(z, "recovery")
    b = read(ROOT / "stabilisation.csv")
    keys = ["pair", "equity", "comparison", "scope", "economy"]
    src = b[b.pair.str.contains("USD") | b.pair.eq("DXY")][keys].drop_duplicates()
    expected = set((*q, t) for q in src.itertuples(index=False, name=None) for t in TENORS)
    ok = set(z[keys+["tenor"]].itertuples(index=False, name=None)) == expected and len(z) == len(expected)
    ok &= z.dir_a.eq(1).all() and z.dir_b.eq(np.where(z.pair.str.endswith("USD"), 1, -1)).all()
    ok &= z.p.notna().eq(z.n_windows.ge(5)).all() and z.loc[z.n_windows.eq(1), ["X_ref", "X_cond"]].eq(0).all().all()
    ok &= (z.n_no_phase+z.n_overlap+z.n_unmatched+z.n_windows == z.n_raw).all()
    record("recovery_keys", len(z), ok, "USD-linked comparisons")

    # Use filed report dates and publication dates to reconstruct USD7 availability.
    phases = ledger.prior_calendar()[0]
    reports = read(CACHE / "positions.csv", parse_dates=["report_date", "release_date", "available"])
    usd = reports[reports.asset.eq("USD7") & reports.group.eq("lev")].sort_values("available")
    assert (usd.available > usd.release_date).all()
    business = pd.bdate_range(panel.wide("fx").index.min(), END)
    u = usd.set_index("available").reindex(business, method="ffill")
    rank = u.percentile.where((business-u.report_date).dt.days <= 14)

    def usd7(dates):
        return rank.reindex(dates, method="ffill", tolerance=pd.Timedelta(days=3)).to_numpy()

    eq = read(ROOT / "events" / "equity.csv", parse_dates=["date"])
    eq = eq[eq.family.eq("equity10") & eq.event.eq("stabilisation") & eq.peak_to_trough_sessions.between(21, 42)]
    eq = eq[np.isfinite(usd7(eq.date))]
    joint = read(ROOT / "events" / "crowded.csv", parse_dates=["date"])
    assert set(joint.episode) == set(eq.episode[usd7(eq.date) > .80])
    selection = replay = True
    for (pair, index, t), group in z.groupby(["pair", "equity", "tenor"]):
        cal, ix, matrix, fits, _ = contracts(index, pair, t)
        dates = cal[ix]
        changed, labels = phases[group.economy.iloc[0]]
        phase = labels[changed.searchsorted(days(dates))-1]
        q = usd7(dates)
        avail = np.isfinite(q)
        phase_ok = phase != ""
        month = dates.month.to_numpy()
        side = 0 if pair.endswith("USD") else 1
        hits = matrix[:, side*3:side*3+3]
        universe = hits[phase_ok & avail]
        all_dates = eq.loc[eq.instrument.eq(index), "date"]
        joint_dates = joint.loc[joint.instrument.eq(index), "date"]
        for row in group.itertuples(index=False):
            selection &= same(fits[side], [row.target_a, row.preferred_b, row.strike_b])
            selection &= same([row.a_full, row.b_full, row.j_full], universe.sum(axis=0))
            selection &= row.n_full == len(universe) and same(eff(universe[:, 2], t), row.neff_full)
            cases = all_dates if row.comparison == "all_stabilisations" else joint_dates
            raw = np.flatnonzero(avail & dates.isin(cases))
            pool = avail & phase_ok
            if row.comparison == "joint_vs_unstretched":
                pool &= dates.isin(all_dates) & (q <= .80)
            accepted = {}
            prev = -t
            for i in raw:
                # Remove every overlapping control, even around an excluded case.
                pool[(ix > ix[i]-t) & (ix < ix[i]+t)] = False
                if phase_ok[i] and ix[i]-prev >= t:
                    accepted.setdefault((month[i], phase[i]), []).append(i)
                    prev = ix[i]
            pairs, selected = [], []
            for (m, s), loc in sorted(accepted.items()):
                possible = ix[pool & (month == m) & (phase == s)]
                if len(possible) >= len(loc):
                    pairs.append((possible, len(loc)))
                    selected += loc
            selection &= len(cases) == row.n_calendar and len(raw) == row.n_raw
            selection &= len(raw) - phase_ok[raw].sum() == row.n_no_phase
            selection &= phase_ok[raw].sum()-sum(map(len, accepted.values())) == row.n_overlap
            selection &= sum(len(x) for x, _ in pairs) == row.controls
            if not selected:
                selection &= row.n_windows == 0
                continue
            rng = generator("joint_recovery", pair, index, row.comparison, t)
            batch, exact, error = stabilisation.assignments(pairs, t, rng)
            if error:
                selection &= row.n_windows == 0 and row.reason == error
                continue
            chosen = sorted(selected)
            selection &= "|".join(dates[chosen].strftime("%Y-%m-%d")) == row.matched_dates
            selection &= same([row.a_cond, row.b_cond, row.j_cond], hits[chosen].sum(axis=0))
            replay &= row.draws == 1000 and len(chosen) == row.n_windows
            replay &= np.all(np.diff(ix[chosen]) >= t) and np.all(np.diff(batch, axis=1) >= t)
            controls = ix.searchsorted(batch)
            replay &= pool[controls].all() and np.array_equal(ix[controls], batch)
            for candidate, k in pairs:
                replay &= np.all(np.isin(batch, candidate).sum(axis=1) == k)
            ra, rb, rj = hits[controls].mean(axis=1).T
            rx = rj-ra*rb
            replay &= same([rj.mean(), (ra*rb).mean(), rx.mean()], [row.J_ref, row.I_ref, row.X_ref])
            replay &= same([midrank(rj, row.J_cond), midrank(rx, row.X_cond)], [row.placebo_pctl, row.placebo_x_pctl])
            if row.n_windows >= 5:
                ref = rj if exact is None else hits[ix.searchsorted(exact), 2].mean(axis=1)
                tail = min((ref >= row.J_cond-1e-12).sum(), (ref <= row.J_cond+1e-12).sum())
                replay &= same(row.p, min(1., 2*(tail+1)/(1+len(ref))))
    record("recovery_clock", len(z), selection, "case pools")
    record("recovery_matches", z.draws.sum(), replay, "draws checked for disjointness and attribution")


TAILS = {"lo10": (10, -1), "lo20": (20, -1), "hi80": (80, 1), "hi90": (90, 1)}
BANDS = [f"{s}_{h}" for s in ("policy", "fx", "macro", "equity10", "equity15") for h in (3, 6)]


def release_flags(q, start, end, minimum, inverse=False):
    """Count distinct print days and mark any qualifying release on (s,e]."""
    date = days(q.available)
    assert (np.diff(date) > 0).all() and (q.available <= END).all()

    def number(times):
        return times.searchsorted(end+1)-times.searchsorted(start+1)

    x = q.value.to_numpy()*(-1 if inverse else 1)
    flags = {}
    for key, (percent, side) in TAILS.items():
        cutoff = np.percentile(x, percent) if len(x) else np.nan
        flags[key] = number(date[side*(x-cutoff) > 0]) > 0
    if "direction" in q:
        for side in SIGNS:
            flags[side] = number(date[q.direction.eq(side)]) > 0
    return number(date) >= minimum, number(date[q.eligible.eq(0)]) == 0, flags


@cache
def session_windows(symbol, t):
    raw = quotes(symbol or "SPX", False)
    d = days(raw.index)
    data = raw.to_numpy()
    ix = intervals(d, t, data) if symbol else intervals(d, t)
    values = {}
    if symbol:
        rate = symbol.endswith("2Y")
        move = change(data, t, rate)[ix]
        values = {sign: sign*move >= (.25 if rate else 5) for sign in SIGNS}
    return d[ix], d[ix+t], values


def shifted_weights(mask):
    """Inclusion multiplicity over all 1,000 shifts, independent of observed hits."""
    n = len(mask)
    if n < 2 or mask.all() or not mask.any():
        return mask.astype(int)*1000
    shifts = generator("joint_shift", n).integers(1, n, 1000)
    hist = np.bincount(shifts, minlength=n)
    w = np.fft.irfft(np.fft.rfft(hist)*np.fft.rfft(mask), n=n)
    weight = np.rint(w).astype(int)
    assert weight.sum() == 1000*mask.sum() and weight.min() >= 0 and weight.max() <= 1000
    return weight


def audit_tail():
    z = read(TMP / "tail.csv")
    diagnostics(z, "tail")
    base = read(ROOT / "tail_corr.csv", keep_default_na=False)
    keys = ["series", "economy", "kind", "target", "freq"]
    z = z.join(base[keys + ["window"]], on="rho_id")
    expected = np.where(base.window.isin(TAILS), 20, 8)
    ok = np.array_equal(z.groupby("rho_id").size(), expected)
    ok &= not z.duplicated(["rho_id", "event_window", "tenor", "dir_a", "dir_b"]).any()
    ok &= set(z.tenor) == set(TENORS) and set(z.event_window) == set(BANDS)
    for name, (_, sign) in TAILS.items():
        ok &= z.loc[z.window.eq(name), ["dir_a", "dir_b"]].eq(sign).all().all()
    ok &= z.window.isin(TAILS).where(z.window != z.event_window, True).all()
    record("tail_keys", len(z), ok, "turn and quantile rows")

    releases = panel.lead_frame()
    leads = {s: q.sort_values("available") for s, q in releases[releases.usable.eq(1)].groupby("series")}
    public = {}
    for name in ("official", "macro", "china_orders"):
        raw = pd.read_csv(CACHE / (name+".csv"), parse_dates=["date", "available"])
        raw = raw[raw.available.le(END) & raw.date.lt(END.replace(day=1))]
        raw = raw.sort_values(["available", "date"]).drop_duplicates(["series", "available"], keep="last")
        public.update(dict(list(raw.groupby("series"))))
    events = panel.read_all()
    masks = {}
    calendar_ok = depth_ok = shift_ok = True
    overlaps = 0
    for (series, eco, kind, target, freq, t), block in z.groupby([*keys, "tenor"]):
        official = kind == "official"
        start, end, b = session_windows(None if official else target, t)
        minimum = 1 if t == 21 else 2
        use, valid, a = release_flags(leads[series], start, end, minimum)
        if official:
            off, strict, b = release_flags(public[target], start, end, 1 if freq == "Q" else minimum,
                                            target.endswith(("_UNE", "_UNRATE")))
            use &= off
            valid &= strict
        month = start[use].astype("datetime64[D]").astype("datetime64[M]").astype(int)
        valid = valid[use]
        membership = {}
        for label in BANDS:
            fam, radius = label.split("_")
            key = eco, series, fam
            if key not in masks:
                q = events[events.economy.eq(eco) & events.family.eq(fam) & events.instrument.ne(series)]
                masks[key] = np.sort(q.date.to_numpy("datetime64[M]").astype(int))
            m = masks[key]
            multiplicity = m.searchsorted(month+int(radius)+1)-m.searchsorted(month-int(radius))
            inside = multiplicity > 0
            overlaps += np.count_nonzero(multiplicity > 1)
            membership[label] = inside, shifted_weights(inside)
        flags = {}
        for row in block.itertuples(index=False):
            name = row.window if row.window in TAILS else row.dir_a
            bkey = (row.window if row.window in TAILS else ("lo20" if row.dir_b < 0 else "hi80")) if official else row.dir_b
            if (name, bkey) not in flags:
                left, right = a[name][use], b[bkey][use]
                flags[name, bkey] = (left, right, left & right)
            left, right, hits = flags[name, bkey]
            inside, w = membership[row.event_window]
            calendar_ok &= (row.n_full, row.n_windows, row.n_eligible_cond, row.n_eligible_ref) == (
                len(inside), inside.sum(), (valid & inside).sum(), (valid & ~inside).sum())
            calendar_ok &= (row.a_full, row.b_full, row.j_full) == (left.sum(), right.sum(), hits.sum())
            calendar_ok &= (row.a_cond, row.b_cond, row.j_cond) == (
                (left & inside).sum(), (right & inside).sum(), (hits & inside).sum())
            depth_ok &= same([eff(hits, t), eff(hits[inside], t), eff(hits[~inside], t)],
                             [row.neff_full, row.neff, row.neff_ref])
            if row.n_windows:
                shift_ok &= abs(np.sum(w[hits])/(1000*row.n_windows)-row.placebo_J) < 1e-11
    record("tail_print_and_event_clock", len(z), calendar_ok, "entry masks with distinct release dates")
    record("tail_overlap", 3*len(z), depth_ok, "full, inside and outside effective counts")
    record("tail_shifts", z.n_windows.gt(0).sum(), shift_ok, "placebo means from shift inclusion weights")
    print("Entry memberships containing multiple event dates, across source series and bands", overlaps, flush=True)


def vol_population(vol, hits):
    """A and B sample SDs map jointly to 25 strata, lower bin owns a boundary."""
    code = np.zeros(len(hits), dtype=int)
    for v in vol:
        breaks = np.percentile(v, [20, 40, 60, 80])
        code = code*5+(v[:, None] > breaks).sum(axis=1)
    n = np.bincount(code, minlength=25)
    count = np.stack([np.bincount(code, weights=v, minlength=25) for v in hits.T], axis=1)
    prob = (count/np.maximum(n[:, None], 1)).reshape(25, 4, 3)
    return code, n, prob


def vol_expected(pop, selected):
    """Finite-population control expectation, independently of simulated subsets."""
    code, n, prob = pop
    k = np.bincount(code[selected], minlength=25)
    size = k.sum()
    mean = (k @ prob.reshape(25, -1)).reshape(4, 3)/size
    correction = k*(n-k)/np.maximum(n-1, 1)
    # E[AB] includes the covariance of the two marginal counts within each stratum.
    cov = correction @ (prob[:, :, 2]-prob[:, :, 0]*prob[:, :, 1])/size**2
    joint = mean[:, 2]
    excess = joint-mean[:, 0]*mean[:, 1]-cov
    # Bound the SD of X via sd(J) + sd(A) + sd(B), since A,B are in [0,1].
    var = (prob*(1-prob)).reshape(25, -1)
    sd = np.sqrt((correction @ var).reshape(4, 3))/size
    return k[k < n].sum(), np.c_[joint, excess], np.c_[sd[:, 2], sd.sum(axis=1)]/np.sqrt(1000)


def audit_regime():
    z = read(TMP / "regime.csv")
    base = read(ROOT / "fx_regime_corr.csv")
    z = z.join(base[["pair", "freq", "driver", "instrument", "regime"]], on="rho_id")
    diagnostics(z, "regime")
    ok = grid(z, base, ["pair", "freq", "driver", "instrument", "regime"], ["tenor", "dir_a", "dir_b"], 8)
    ok &= set(z.dir_a) == set(z.dir_b) == set(SIGNS) and z.strike_a.eq(5).all()
    ok &= z.unit_b.eq(np.where(z.driver.isin(("US2Y", "spread")), "bp", "%")).all()
    record("regime_keys", len(z), ok, "v1 expansions")
    lines = ["target_a", "preferred_b", "strike_b"]
    full = ["a_full", "b_full", "j_full"]
    cond = ["a_cond", "b_cond", "j_cond"]
    key = ["pair", "instrument", "tenor", "freq"]
    z = z.sort_values([*key, "rho_id", "dir_a", "dir_b"], ascending=[True]*5+[False]*2)
    high = np.zeros(2)
    v1 = clock = counts = depth = fit = free = moments = True
    size = scored = 0
    for pair, subset in z.groupby("pair", sort=False):
        labels = {f: read(CACHE / "states" / f"{pair}_{f}.csv", index_col="date", parse_dates=["date"])
                  for f in ("D", "W")}
        for (symbol, t), group in subset.groupby(["instrument", "tenor"], sort=False):
            cal, ix, hits, fits, one = contracts(pair, symbol, t)
            d = days(cal)
            vols = []
            for leg in one:
                if len(ix):
                    w = np.lib.stride_tricks.sliding_window_view(leg, t)[ix]
                    vols.append(np.sqrt(np.sum((w-w.mean(axis=1)[:, None])**2, axis=1)/(t-1)))
                else:
                    vols.append(np.array([]))
            for freq, block in group.groupby("freq", sort=False):
                # A v1 paired return needs the immediately preceding weekday or Friday.
                weekly = freq == "W"
                width = (t+4)//5 if weekly else t
                previous = d-(7 if weekly else np.where(cal.weekday == 0, 3, 1))
                paired = np.isin(previous, d)
                if weekly:
                    paired &= cal.weekday == 4
                rho = block.rho_id.to_numpy()[::4]
                fields = base.regime.to_numpy()[rho]
                marks = labels[freq].reindex(cal)[fields].to_numpy(dtype=float)
                marks[~paired, :] = np.nan
                v1 &= np.array_equal(base.n_full.to_numpy()[rho], np.isfinite(marks).sum(axis=0))
                v1 &= np.array_equal(base.n.to_numpy()[rho], (marks == 1).sum(axis=0))
                states = marks[ix]
                valid = np.isfinite(states)
                taken = states == 1
                clock &= np.array_equal(np.repeat(valid.sum(axis=0), 4), block.n_full)
                clock &= np.array_equal(np.repeat(taken.sum(axis=0), 4), block.n_windows)
                fit &= same(block[lines].to_numpy().reshape(-1, 4, 3), fits)
                expected = block[full+cond].to_numpy().reshape(-1, 4, 6)
                effective = block[["neff_full", "neff"]].to_numpy().reshape(-1, 4, 2)
                sims = block[["placebo_J", "placebo_X"]].to_numpy().reshape(-1, 4, 2)
                changeable = block.n_free.to_numpy().reshape(-1, 4)
                populations = {}
                for r, (possible, selected) in enumerate(zip(valid.T, taken.T)):
                    size += 4
                    if not possible.any():
                        counts &= not np.any(expected[r])
                        continue
                    mask = np.packbits(possible).tobytes()
                    if mask not in populations:
                        whole = hits[possible]
                        pop = vol_population([v[possible] for v in vols], whole)
                        nf = whole.sum(axis=0).reshape(4, 3)
                        ef = [eff(series, width) for series in whole[:, 2::3].T]
                        populations[mask] = pop, nf, ef
                    pop, nf, ef = populations[mask]
                    inside = hits[selected]
                    counts &= np.array_equal(nf, expected[r, :, :3])
                    counts &= np.array_equal(inside.sum(axis=0).reshape(4, 3), expected[r, :, 3:])
                    ec = [eff(series, width) for series in inside[:, 2::3].T]
                    depth &= same(np.c_[ef, ec], effective[r])
                    if not len(inside):
                        continue
                    scored += 4
                    k, mean, error = vol_expected(pop, selected[possible])
                    free &= (changeable[r] == k).all()
                    diff = np.abs(sims[r]-mean)
                    moments &= (diff <= 8*error+1e-11).all()
                    ratio = np.divide(diff, error, where=error > 0, out=np.zeros_like(diff))
                    high = np.maximum(high, ratio.max(axis=0))
        print("Rebuilt", pair, size, "regime rows", flush=True)
    record("regime_v1_support", len(base), v1, "v1 paired masks")
    record("regime_entry_clock", size, clock and size == len(z), "observed state and terminal masks")
    record("regime_strikes", size, fit, "native targets and mirror strikes")
    record("regime_counts_by_sign", size, counts, "paired daily contracts including weekly starts")
    record("regime_overlap", size*2, depth, "selected and full effective counts")
    record("regime_strata", scored, free, "nonempty selections with both volatility ranks")
    record("regime_control_expectation", scored*2, moments and scored == z.n_windows.gt(0).sum(),
           "draw means within eight simulation standard errors or bounds")
    print("Largest standardized discrepancies in J and X", high, flush=True)


def adversarial():
    from fractions import Fraction
    from itertools import combinations, combinations_with_replacement

    import joint_common as common
    from joint_confirmation import History, Market, classify

    def cells(n):
        for x in combinations_with_replacement(range(4), n):
            yield np.array([n, x.count(1)+x.count(3), x.count(2)+x.count(3), x.count(3)])

    def independence(x):
        n, a, b, j = map(int, x)
        return Fraction(j, n), Fraction(a*b, n*n)

    # All feasible 2x2 tables of four earlier and three recent observations.
    full, recent, expected = [], [], []
    for old, new in product(cells(4), cells(3)):
        j, i = independence(new)
        f, g = independence(old+new)
        delta = j-f
        twice = 2*(i-g)
        expected.append(0 if delta <= 0 else int(delta > twice)-int(delta < twice))
        full.append(old+new)
        recent.append(new)
    record("attack_exact_ties", len(expected), np.array_equal(classify(full, recent), expected),
           "fraction-based classifications")

    # A report exactly at entry is ineligible. One late close delays the next three cohorts.
    tape = Market(np.arange(5), np.arange(21, 26), np.array([21, 29, 23, 24, 25]),
                  np.array([0, 5, 6, 5, 1]), 5)
    reports = {0: np.array([0, 2, 22, 25]), 1: np.array([0, 22])}
    history_ = History(tape, reports, 21, 1, 1)
    _, _, stop = history_.bounds(np.array([21, 22, 29, 30]), np.full(4, -365))
    ok = np.array_equal(history_.b, [0, 1, 1, 1, 1]) and np.array_equal(history_.a, [0, 1, 1, 1, 0])
    record("attack_future_close", 4, ok and np.array_equal(stop, [0, 1, 1, 5]), "publication cutoffs")

    a = np.array([1, 1, 0, 0, 0, 1], bool)
    b = np.array([0, 1, 0, 1, 1, 1], bool)
    chosen = np.array([0, 1, 0, 1, 0, 0], bool)
    hits = np.tile(np.c_[a, b, a&b], 4)
    constant = np.ones(len(a))
    pop = vol_population([constant, constant], hits)
    _, mean, _ = vol_expected(pop, chosen)
    ix = np.array(list(combinations(range(len(a)), 2)))
    u, v, j = hits[ix, :3].mean(axis=1).T
    ok = same(mean, [j.mean(), (j-u*v).mean()])
    ok &= np.all(common.volatility_bins(constant, constant) == 0)
    # Exhaust the feasible control sets. Products of pooled means would fail this.
    draw, free = common.matched_draws(a, b, chosen, pop[0])
    feasible = set(map(tuple, hits[ix, :3].sum(axis=1)))
    ok &= free == 2 and set(map(tuple, draw.T)) == feasible
    record("attack_volatility_ties", len(ix), ok, "equal-volatility subsets")

    offsets = generator("joint_shift", len(a)).integers(1, len(a), 1000)
    actual = np.stack([np.roll(chosen, n) for n in offsets])
    shifted = common.shift_draws(a, b, chosen)
    ok = np.array_equal(shifted.T, actual.astype(int) @ hits[:, :3])
    ok &= np.array_equal(shifted_weights(chosen), actual.sum(axis=0))
    empty = common.compare(a, b, np.zeros_like(a), 21)
    fixed = common.compare(a, b, np.ones_like(a), 21, mode="full")
    ok &= np.isnan(empty["J_cond"]) and np.isnan(empty["p"]) and empty["n_windows"] == 0
    ok &= fixed["placebo_pctl"] == 50 and fixed["dJ"] == 0 and fixed["p"] == 1
    record("attack_shifts_and_boundaries", len(offsets), ok, "literal rolls plus empty and fixed masks")


def audit_path_controls():
    """Check the mean matched changes from complete calendar pools, without resampling."""
    from regimes import CURRENCIES
    from turning import candidates, groups

    z = read(TMP / "paths.csv")
    z = z[z.n_events > 0].copy()
    tables = dict(groups())
    phases = ledger.prior_calendar()[0]
    calendar = panel.CALENDAR
    axis = days(calendar)
    year_ago = days(calendar-pd.DateOffset(years=1))
    month_ix = np.column_stack([days(calendar+pd.DateOffset(months=m))-axis[0] for m in range(-6, 7)])
    month_ix[(month_ix < 0) | (month_ix >= len(axis))] = -1

    @cache
    def candidates_for(key):
        d = candidates(key, False)[0]
        dates = days(d)
        shifts, state = phases[key[0]]
        prior = shifts.searchsorted(dates)-1
        available = (prior >= 0) & (state[prior] != "") & (dates >= axis[0]) & (dates <= axis[-1])
        strata = np.unique(state[prior], return_inverse=True)[1]*12 + d.month.to_numpy()
        return (dates[available]-axis[0], strata[available], d.year.to_numpy()[available],
                d.isin(tables[key].date)[available])

    cols = ["placebo_dJ", "placebo_dX"]
    support = expectation = True
    for (pair, driver, t), block in z.groupby(["pair", "driver", "tenor"]):
        b = panel.LOCAL[CURRENCIES[pair]][1] if driver == "local_equity" else driver
        cal, ix, hits, _, _ = contracts(pair, b, t)
        start, end = days(cal[ix]), days(cal[ix+t])
        left, right = start.searchsorted(year_ago), end.searchsorted(axis+1)
        enough = ((right-left) >= 2*t) & ((axis-end[right-1]) <= 7)
        complete = np.r_[enough, False][month_ix].all(axis=1)
        prefix = np.vstack([np.zeros(12, int), hits.cumsum(axis=0)])
        h, l = right[enough], left[enough]
        prob = (prefix[h]-prefix[l])/(h-l)[:, None]
        j = prob[:, 2::3]
        x = j-prob[:, 0::3]*prob[:, 1::3]
        scores = np.full((len(axis), 4, 2), np.nan)
        scores[enough] = np.stack((j, x), axis=2)
        for i, row in enumerate(block.iloc[::4].itertuples(index=False)):
            key = (row.economy, row.family, row.instrument, row.event)
            d, label, year, event = candidates_for(key)
            take = complete[d]
            d, label, year, event = d[take], label[take], year[take], event[take]
            free = multiyear = controls = 0
            expectation_sum, variance = np.zeros((4, 2)), np.zeros((4, 2))
            for code in np.unique(label[event]):
                use = label == code
                k = (use & event).sum()
                pool = d[use]
                n = len(pool)
                free += k if k < n else 0
                multiyear += k if k < n and np.ptp(year[use]) > 0 else 0
                controls += n-k
                dx = scores[pool]-scores[month_ix[pool, 0]]
                expectation_sum += k*dx.mean(axis=0)
                variance += k*(n-k)/max(n-1, 1)*dx.var(axis=0)
            support &= (event.sum(), free, multiyear, controls) == (
                row.n_events, row.n_free, row.n_years, row.n_controls)
            observed = block.iloc[4*i:4*i+4][cols].to_numpy()
            error = abs(observed*row.n_events-expectation_sum)
            expectation &= (error <= 8*np.sqrt(variance/1000)+1e-10).all()
    record("path_month_phase", len(z)//4, support, "complete event and control pools")
    record("path_control_expectation", len(z)*2, expectation, "matched changes in J and X")


def audit_screen():
    """Collapse ties before ranking. An unsupported slot contributes p = 1."""
    old = ("turning_point_table", "tail_corr", "fx_regime_corr", "confirmation", "stabilisation")
    new = dict(regime="X", tail="X", desk="precision", paths="change_X", recovery="J")
    summary = read(ROOT / "joint_screen.csv").set_index(["grid", "statistic"])
    samples = {}
    for name in (*old, *new):
        root = CACHE if name in old else TMP
        data = read(root / (name+".csv"), usecols=lambda s: s in ("p", "p_j"))
        for col in ("p", "p_j") if name in ("tail", "regime") else ("p",):
            values = data[col].to_numpy(float)
            if name in ("regime", "tail", "paths", "desk"):
                exact = np.rint(values*1001)/1001
                assert same(exact, values)
                values = exact
            samples[name, col] = values
    values = np.nan_to_num(np.concatenate(list(samples.values())), nan=1.)
    assert np.all((values >= 0) & (values <= 1))
    cut, sizes = np.unique(values, return_counts=True)
    eligible = sizes.cumsum()
    steps = cut*len(values)/eligible
    monotone = np.minimum.accumulate(steps[::-1])[::-1]
    cutoff = cut[steps <= .10].max(initial=-1)
    ok = len(summary) == len(samples)
    flags = 0
    for (name, col), p in samples.items():
        key = "J" if col == "p_j" else new.get(name, "v1")
        row = summary.loc[(name, key)]
        suffix = col[1:]
        with np.load(TMP / (name+"_screen.npz")) as results:
            q = monotone[cut.searchsorted(np.nan_to_num(p, nan=1.))]
            ok &= same(results[col], p) and same(results["q"+suffix], q)
            ok &= np.array_equal(results["bh10"+suffix], p <= cutoff)
            ok &= (row.cells, row.tested, row.p_below_05, row.bh10) == (
                len(p), np.isfinite(p).sum(), (p < .05).sum(), (p <= cutoff).sum())
            ok &= abs(row.min_q - q.min()) < 5.1e-10
            flags += (p <= cutoff).sum()
    record("combined_BH", len(values), ok, "original and new slots including unsupported")
    print("Flagged slots and limiting p", flags, cutoff, flush=True)
    cols = ["n_windows", "n_full", "p", "p_j", "dJ", "placebo_pctl", "placebo_x_pctl"]
    regimes = read(TMP / "regime.csv", usecols=cols)
    fixed = regimes[regimes.n_windows.gt(0) & regimes.n_windows.eq(regimes.n_full)]
    ok = fixed[["p", "p_j"]].eq(1).all().all() and fixed.dJ.eq(0).all()
    ok &= fixed[["placebo_pctl", "placebo_x_pctl"]].eq(50).all().all()
    record("all_selected", len(fixed), ok, "fixed regime rows with p at one and midranks at fifty")
    recovery = read(TMP / "recovery.csv")
    print(recovery.groupby("comparison").n_windows.agg(["size", "max"]), flush=True)


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization so source assertions are active")
    parts = dict(attacks=adversarial, desk=audit_desk, paths=audit_paths, recovery=audit_recovery,
                 tail=audit_tail, regime=audit_regime, path_control=audit_path_controls, screen=audit_screen)
    receipts()
    for name in sys.argv[1:] or parts:
        parts[name]()
    results = pd.DataFrame(CHECKS)
    if not sys.argv[1:]:
        results.to_csv(ROOT / "joint_redteam.csv", index=False)
    if not results.result.eq("PASS").all():
        raise SystemExit("At least one joint audit failed")


if __name__ == "__main__":
    main()
