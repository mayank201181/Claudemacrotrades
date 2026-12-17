"""C08 addendum. Strictly prior changes in joint hit rates at desk turns.

Start from every original confirmation identity. Compare an excess-driven
increase and a marginal-driven increase on identical opportunity dates.
The as-of decomposition illustrates the last eligible decision retained in
a cell. Each individual decision uses its own strictly earlier cohort.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import sys

import numpy as np
import pandas as pd

import confirmation as desk
from snapshots import CACHE, DRAWS, REPO, ROOT, SEED, STUDY, sha

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from hybrid import evolving, scanner

TENORS = (21, 63)
ARMS = {"excess": 1, "legs": -1}
KEYS = ["economy", "family", "instrument", "event", "proxy", "direction", "period", "desk", "series"]
METRICS = [
    "n_eligible", "n_target_gap", "n_phase_gap", "n_release_gap", "n_joint_gap",
    "n_events", "n_days", "n", "n_hit", "n_plus", "n_plus_hit", "hit_rate", "hit_rate_plus",
    "precision", "precision_plus", "false_alarm", "false_alarm_plus",
    "desk_null_precision", "desk_null_hit", "placebo_precision", "placebo_hit",
    "placebo_false_alarm", "n_free", "placebo_pctl", "p", "reason",
]
DIAGNOSTIC = [
    "asof", "n_full", "a_full", "b_full", "j_full", "n_windows", "a_cond", "b_cond", "j_cond",
    "neff_full", "neff", "J_full", "J_cond", "I_full", "I_cond", "X_full", "X_cond",
    "dJ", "legs_pp", "correl_pp", "dJ_lo", "dJ_hi", "dX_lo", "dX_hi",
]


@dataclass(frozen=True)
class Market:
    start: np.ndarray
    end: np.ndarray
    maturity: np.ndarray
    move: np.ndarray
    threshold: float


def market(tape, tenor, is_rate):
    """Native, unfilled sessions. An unavailable observation breaks every window through it."""
    d = pd.DatetimeIndex(tape.index)
    if not d.is_monotonic_increasing or not d.is_unique or d.hasnans or not d.equals(d.normalize()):
        raise ValueError("A single ordered close per session is required")
    close = tape.close.to_numpy(dtype=np.float64)
    vals = desk.dayno(d)
    pub = desk.dayno(tape.available)
    timely = (pub >= vals) & (pub <= vals + 7)
    valid = timely & np.isfinite(close)
    segment = np.r_[0, np.cumsum(np.diff(vals) > 7)]
    gaps = np.r_[0, np.cumsum(~valid)]
    s, e = vals[:-tenor], vals[tenor:]
    density = np.busday_count(s.astype("datetime64[D]"), (e + 1).astype("datetime64[D]"))
    keep = ((gaps[tenor + 1:] == gaps[:len(s)]) & (segment[tenor:] == segment[:-tenor])
            & (5 * (tenor + 1) >= 4 * density)
            & (close[:-tenor] != 0) & (close[tenor:] != 0))
    # For retained observations, invalid release dates cannot enter a window.
    ready = np.lib.stride_tricks.sliding_window_view(pub, tenor + 1).max(axis=1)[keep] if len(s) else pub[:0]
    move = scanner._changes(close, tenor, is_rate)[keep]
    threshold = scanner._sizes(is_rate)[0 if is_rate else 1] / (100 if is_rate else 1)
    return Market(s[keep], e[keep], ready, move, float(threshold))


def appointment(days):
    """Previous calendar anniversary, with leap-day dates clipped to month end."""
    index = pd.DatetimeIndex(days.astype("datetime64[D]"))
    return desk.dayno(index - pd.DateOffset(years=1))


def contributions(total, recent):
    """Integer numerators of ΔJ, ΔI and ΔX over one common denominator."""
    n, a, b, j = np.asarray(total, dtype=np.int64).T
    m, u, v, k = np.asarray(recent, dtype=np.int64).T
    if np.any(n < m) or np.any(m <= 0) or np.any(n * m > 1_000_000_000):
        raise ValueError("Unsupported cohort counts")
    denominator = (n*m)**2
    legs = (u*v)*n**2 - (a*b)*m**2
    excess = (k*m-u*v)*n**2 - (j*n-a*b)*m**2
    joint = (k*n-j*m) * (n*m)
    if not np.array_equal(legs + excess, joint):
        raise ArithmeticError("Inconsistent joint attribution")
    return denominator, joint, legs, excess


def classify(total, recent):
    _, _, legs, excess = contributions(total, recent)
    return np.where(excess > np.abs(legs), 1, np.where(legs > np.abs(excess), -1, 0)).astype("int8")


def decomposition(full, recent):
    """As-of diagnostic. Changes in probability units except explicitly labelled points."""
    nf, af, bf, jf = f = full[:4].astype(np.int64)
    nr, ar, br, jr = r = recent[:4].astype(np.int64)
    den, djoint, legs, excess = contributions(f, r)
    return dict(n_full=nf, a_full=af, b_full=bf, j_full=jf, n_windows=nr, a_cond=ar, b_cond=br, j_cond=jr,
                neff_full=full[4], neff=recent[4], J_full=jf/nf, J_cond=jr/nr,
                I_full=af*bf/nf**2, I_cond=ar*br/nr**2,
                X_full=evolving._excess(nf, af, bf, jf), X_cond=evolving._excess(nr, ar, br, jr),
                dJ=djoint/den, legs_pp=100*(legs/den), correl_pp=100*(excess/den),
                dJ_lo=recent[12], dJ_hi=recent[13], dX_lo=recent[10], dX_hi=recent[11])


class History:
    """A new assessment inside the window is necessary even for a negative lead hit."""

    def __init__(self, tape, reports, tenor, direction, lead_sign):
        def number(stamps):
            return (np.searchsorted(stamps, tape.end, side="right")
                    - np.searchsorted(stamps, tape.start, side="right"))
        if tenor not in TENORS or direction not in (-1, 1) or lead_sign not in (-1, 1):
            raise ValueError("Unknown final direction or tenor")
        take = number(reports[0]) >= (1 if tenor == 21 else 2)
        self.start = tape.start[take]
        self.ready = np.maximum.accumulate(tape.maturity[take])
        self.a = (direction * tape.move[take] >= tape.threshold).astype(np.uint8)
        self.b = (number(reports[lead_sign])[take] > 0).astype(np.uint8)
        indicators = np.column_stack((np.ones(len(self.a), dtype=np.uint8), self.a, self.b, self.a * self.b))
        self.prefix = np.vstack((np.zeros(4, dtype=np.int64), indicators.cumsum(axis=0, dtype=np.int64)))
        self.tenor = tenor
        self.snapshots = {}

    def bounds(self, days, anniversaries):
        end = np.searchsorted(self.ready, days, side="left")
        split = np.minimum(np.searchsorted(self.start, anniversaries, side="left"), end)
        supported = (split >= 2*self.tenor) & (end - split >= 2*self.tenor)
        return supported, split, end

    def changes(self, split, end):
        total = self.prefix[end]
        return classify(total, total - self.prefix[split])

    def snapshot(self, split, end):
        key = int(split), int(end)
        if key not in self.snapshots:
            if split < 2*self.tenor or end-split < 2*self.tenor:
                raise ValueError("Insufficient support for an as-of cohort")
            full, recent = evolving.cohort_stats(self.a[:end], self.b[:end], [0, split], self.tenor, seed=SEED)
            np.testing.assert_array_equal(full[:4], self.prefix[end])
            np.testing.assert_array_equal(recent[:4], self.prefix[end] - self.prefix[split])
            self.snapshots[key] = decomposition(full, recent)
        return self.snapshots[key]


def matched(days, known, strata, selected, rng):
    """The v1 grouped date sampler with the success-count midrank retained."""
    if not selected.any():
        return np.nan, 0.0 if len(known) else np.nan, np.nan, 0, np.nan
    lo = np.searchsorted(known, days, side="right")
    hi = np.searchsorted(known, days + desk.HORIZON, side="right")
    width = len(known) + 1
    ids = np.where(hi > lo, 1 + lo*width + hi, 0)
    observed = int(np.count_nonzero(ids[selected]))
    hits = np.zeros(DRAWS, dtype=np.int32)
    seen = np.zeros((DRAWS, len(known)), dtype=bool)
    free = 0
    for label in np.unique(strata[selected]):
        group = strata == label
        k = int(selected[group].sum())
        codes, freq = np.unique(ids[group], return_counts=True)
        if k < group.sum():
            free += k
        if len(codes) == 1 or k == group.sum():
            fixed = [k] if len(codes) == 1 else freq
            simulated = np.broadcast_to(fixed, (DRAWS, len(codes)))
        else:
            simulated = rng.multivariate_hypergeometric(freq, k, size=DRAWS, method="marginals")
        for code, counts in zip(codes, simulated.T, strict=True):
            if code:
                a, b = divmod(code - 1, width)
                hits += counts.astype(np.int32)
                seen[:, a:b] |= counts[:, None] > 0
    p = (1 + np.count_nonzero(hits >= observed))/(DRAWS + 1)
    rank = (100*np.count_nonzero(hits < observed) + 50*np.count_nonzero(hits == observed))/DRAWS
    return hits.mean()/selected.sum(), seen.mean() if seen.size else np.nan, p, free, rank



@dataclass(frozen=True)
class Session:
    days: np.ndarray
    anniversaries: np.ndarray
    fired: np.ndarray
    phase: np.ndarray
    known: np.ndarray


def session(panel, frame, actions, phase, group, period, direction):
    """Reconstruct the v1 paired support from the event recognition calendar."""
    economy, family, symbol, label = group
    calendar = panel.support(economy, family, symbol, label, known=True)
    lo, hi = panel.span(economy, family, symbol, known=True)
    a, b = desk.ERAS[period]
    start, stop = max(a, lo), min(b, hi)
    last = stop - pd.Timedelta(days=desk.HORIZON)
    known = desk.dayno(frame.loc[frame.eligible.eq(1) & (frame.known > start)
                                 & (frame.known <= stop), "known"].sort_values())
    i, j = actions.index.searchsorted([start, last + pd.Timedelta(days=1)])
    days = actions.index[i:j]
    complete = panel.complete(calendar, days, days + pd.Timedelta(days=desk.HORIZON))
    fired = actions.to_numpy()[i:j] == direction
    selected = desk.dayno(days[complete])
    censored = int(np.count_nonzero(fired & ~complete))
    return Session(selected, appointment(selected), fired[complete], phase[i:j][complete], known), censored


def score(base, sess, reports, lead_sign, history, check_v1=True):
    """Recalculate the baseline on the subset with prior joint history, then apply each arm."""
    phase_ok = sess.phase != ""
    enough, _ = desk.lead_match(sess.days, reports, lead_sign)
    old = phase_ok & enough
    if check_v1:
        assert int(old.sum()) == base.n_eligible
        assert int((sess.fired & old).sum()) == base.n
        assert int(np.count_nonzero(desk.successes(sess.days[old & sess.fired], sess.known))) == base.n_hit
        assert int(np.count_nonzero(desk.covered(sess.days[old], sess.known))) == base.n_events
    supported, split, end = history.bounds(sess.days, sess.anniversaries)
    take = old & supported
    dates = sess.days[take]
    fired = sess.fired[take]
    times = dates[fired]
    n = len(times)
    accepted = take & sess.fired
    seen = sess.known[desk.covered(dates, sess.known)]
    events = len(seen)
    success = desk.successes(times, seen)
    n_hit = int(success.sum())
    n_cov = int(desk.covered(times, seen).sum())
    common = dict(n_target_gap=base.n_target_gap, n_phase_gap=base.n_phase_gap,
                  n_release_gap=base.n_release_gap, n_joint_gap=int(np.count_nonzero(old & ~supported & sess.fired)),
                  n_eligible=len(dates), n_events=events, n_days=len(np.unique(seen)),
                  n=n, n_hit=n_hit, hit_rate=n_cov/events if events else np.nan,
                  precision=n_hit/n if n else np.nan, false_alarm=(n-n_hit)/n if n else np.nan)
    if not n:
        why = ("phase_gap" if not phase_ok.any() else "release_gap" if not old.any()
               else "joint_gap" if not take.any() or common["n_joint_gap"] else "no_fire")
        for arm in ARMS:
            yield dict(**common, arm=arm, n_plus=0, n_plus_hit=0, n_free=0, reason=why,
                       hit_rate_plus=common["hit_rate"], desk_null_hit=common["hit_rate"],
                       placebo_hit=common["hit_rate"])
        return
    month = dates.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64) % 12
    strata = np.unique(sess.phase[take], return_inverse=True)[1] * 12 + month
    keys = (base.economy, base.family, base.instrument, base.event, base.proxy, base.period,
            base.desk, base.series, "joint", history.tenor)
    ref, ref_cov, _, _ = desk.placebo(dates, seen, strata, fired, desk.rng_for(*keys, "days"))
    s, e = split[accepted], end[accepted]
    flags = history.changes(s, e)
    for arm, value in ARMS.items():
        retain = flags == value
        size = int(retain.sum())
        hits = int(success[retain].sum())
        coverage = int(desk.covered(times[retain], seen).sum())
        null, null_cov, p, free, rank = matched(times, seen, strata[fired], retain,
                                               desk.rng_for(*keys, arm, "fires"))
        why = (f"no_{arm}_rise" if not size else "no_event" if not events
               else "fixed_strata" if not free else "")
        ix = np.flatnonzero(retain)[-1] if size else n - 1
        snapshot = history.snapshot(s[ix], e[ix])
        assert history.ready[e[ix] - 1] < times[ix]
        yield dict(**common, arm=arm, asof=str(np.datetime64(int(times[ix]), "D")), **snapshot,
                   n_plus=size, n_plus_hit=hits, hit_rate_plus=coverage/events if events else np.nan,
                   precision_plus=hits/size if size else np.nan, false_alarm_plus=(size-hits)/size if size else np.nan,
                   desk_null_precision=ref, desk_null_hit=ref_cov, placebo_precision=null,
                   placebo_hit=null_cov, placebo_false_alarm=1-null, n_free=free, p=p,
                   placebo_pctl=rank, reason=why)


def rows(panel, old):
    """Loop by proxy to bound storage. No cross-economy pooling."""
    tapes = desk.read_prices()
    calendars = {tuple(record[:-1]): record[-1] for record in panel.event_groups()}

    @lru_cache(None)
    def reports(economy, series):
        return desk.releases(panel.by_economy(economy)[series])

    for symbol, subset in old.groupby("proxy", sort=True):
        eligible_rows = subset.desk.isin(desk.MKT_NAMES) & subset.series.ne("*")
        for base in subset.loc[~eligible_rows].itertuples():
            ident = {key: getattr(base, key) for key in KEYS}
            for tenor in TENORS:
                for arm in ARMS:
                    yield dict(status=STUDY, rho_id=base.Index, **ident, tenor=tenor, arm=arm,
                               n=0, n_hit=0, n_plus=0, n_plus_hit=0, n_events=0, n_days=0, n_eligible=0,
                               n_free=0, n_target_gap=base.n_target_gap, reason=base.reason)
        if not eligible_rows.any():
            continue
        tape = tapes[symbol]
        actions = desk.price_turns(tape)
        market_windows = {tenor: market(tape, tenor, symbol.endswith("2Y")) for tenor in TENORS}
        bins, sessions, histories = {}, {}, {}
        for base in subset.loc[eligible_rows].itertuples():
            ident = {key: getattr(base, key) for key in KEYS}
            group = tuple(ident[k] for k in panel.KEY)
            lead_sign = panel.activity_sign(base.instrument, base.event)
            assert base.direction == lead_sign * desk.quote_sign(symbol)
            phases = (base.economy, base.desk)
            stream = actions[base.desk]
            if phases not in bins:
                bins[phases] = np.asarray(panel.phase(base.economy, stream.index), dtype=str)
            key = (group, base.period, base.desk)
            if key not in sessions:
                sessions[key] = session(panel, calendars[group], stream, bins[phases], group,
                                        base.period, base.direction)
            sess, censored = sessions[key]
            assert censored == base.n_target_gap
            release = reports(base.economy, base.series)
            for tenor in TENORS:
                hkey = (base.series, lead_sign, tenor)
                if hkey not in histories:
                    histories[hkey] = History(market_windows[tenor], release, tenor, base.direction, lead_sign)
                history = histories[hkey]
                for record in score(base, sess, release, lead_sign, history, check_v1=tenor == TENORS[0]):
                    yield dict(status=STUDY, rho_id=base.Index, **ident, tenor=tenor, **record)
        print(symbol, len(subset), "original identities", flush=True)


def verify_table(out, base):
    """Check twin keys, observed support, coverage and diagnostic signs."""
    assert len(out) == len(base)*len(TENORS)*len(ARMS)
    assert not out.duplicated(["rho_id", "tenor", "arm"]).any()
    assert out.rho_id.nunique() == len(base)
    assert out[KEYS].equals(base.loc[out.rho_id, KEYS].reset_index(drop=True))
    assert out.n_plus.le(out.n).all() and out.n_plus_hit.le(out.n_hit).all() and out.n_plus_hit.le(out.n_plus).all()
    assert (out.hit_rate_plus.fillna(0) <= out.hit_rate.fillna(0)).all()
    assert out.n_windows.notna().equals(out.n.gt(0))
    assert out.p.notna().equals(out.n_plus.gt(0))
    assert out.placebo_pctl.notna().equals(out.n_plus.gt(0))
    assert out.loc[out.desk.eq("TL1"), "n"].eq(0).all()
    pair = out.groupby(["rho_id", "tenor"], sort=False)
    for field in ("n", "n_hit", "n_events", "n_eligible", "n_days"):
        assert pair[field].nunique().eq(1).all()
    assert pair.n_plus.sum().le(pair.n.first()).all()
    z = out.loc[out.n.gt(0)]
    assert z.n_windows.ge(2*z.tenor).all() and (z.n_full-z.n_windows).ge(2*z.tenor).all()
    np.testing.assert_allclose(z.J_cond-z.J_full, z.dJ, atol=1e-13)
    np.testing.assert_allclose(z.dJ*100, z.legs_pp+z.correl_pp, atol=1e-12)
    assert ((z.legs_pp > z.correl_pp.abs()) == (z.arm.eq("legs") & z.n_plus.gt(0))).loc[z.arm.eq("legs")].all()
    assert ((z.correl_pp > z.legs_pp.abs()) == (z.arm.eq("excess") & z.n_plus.gt(0))).loc[z.arm.eq("excess")].all()


def main():
    from joint_freeze import verify_v2
    verify_v2()
    import panel
    baseline = CACHE/"confirmation.csv"
    fingerprint = json.loads((ROOT/"first_run.json").read_text())["runs"]["confirmation.csv"]["sha256"]
    if sha(baseline) != fingerprint:
        raise ValueError("Original confirmation identity file changed")
    old = pd.read_csv(baseline, low_memory=False).fillna({"proxy": "", "reason": ""})
    assert not old.duplicated(KEYS).any()
    result = pd.DataFrame(rows(panel, old))
    result = result.reindex(columns=["status", "rho_id", *KEYS, "tenor", "arm", *METRICS, *DIAGNOSTIC])
    result = result.sort_values(["rho_id", "tenor", "arm"], kind="stable").reset_index(drop=True)
    verify_table(result, old)
    for key in (*[x for x in METRICS if x.startswith("n_")], "n", "n_full", "n_windows",
                "a_full", "b_full", "j_full", "a_cond", "b_cond", "j_cond"):
        result[key] = result[key].astype("Int64")
    folder = CACHE/"joint"
    folder.mkdir(exist_ok=True)
    original = folder/"desk.csv"
    target = folder/"desk"/"desk.csv" if original.exists() else original
    target.parent.mkdir(exist_ok=True)
    result.to_csv(target, index=False, lineterminator="\n", float_format="%.15g")
    if target != original:
        assert sha(target) == sha(original), "Desk replay mismatch"
    print(STUDY, len(result), "desk comparisons", result.p.count(), "testable", sha(target))


if __name__ == "__main__":
    try:
        main()
    finally:
        if evolving._kernel.cache_info().currsize:
            evolving._kernel().tempdir.cleanup()
            evolving._kernel.cache_clear()
