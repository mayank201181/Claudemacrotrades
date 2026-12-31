"""Trend-standardised comparison and clustered inference, in basis points."""
import numpy as np
import pandas as pd

from t02_hour import EQUITY

TREND = ("AA", "AB", "BA", "BB")
BUCKETS = {"trend": (*TREND, "unknown"), "w5": ("up", "down", "unknown"),
           "w21": ("up", "down", "unknown"), "vix": ("high", "low", "unknown"),
           "fed": ("raising", "other", "unknown"), "era": ("pre2010", "post2009")}
BLOCK0 = 1900
NBLOCK = (2027 - BLOCK0) * 2
DRAWS = 65535
FINE_DRAWS = 4194303
SEED = 17123102


def paths(x, clock, horizons):
    """Returns from executable entry to t+h. Never bridge a blank close."""
    idx = x.index
    t = pd.Series(idx, index=idx)
    start = x.close if clock in ("close", "cash_close") else x.open
    lead = int(clock == "next_open")
    start = start.shift(-lead)
    entry = t.shift(-lead)
    out = {"entry": entry, "start": start}
    # Within-year final close is used ONLY for return attribution.
    turn = t.groupby(idx.year).transform("last").shift(-lead)
    mark = x.close.reindex(turn).set_axis(idx)
    out["turn"] = turn
    blanks = x.close.isna().astype(int).cumsum()
    for h in horizons:
        stop = t.shift(-h)
        valid = blanks.shift(-h).eq(blanks.shift(1, fill_value=0)) & start.notna()
        end = x.close.shift(-h)
        gross = (end / start - 1).where(valid) * 1e4
        crossing = (entry.dt.year < stop.dt.year) & valid
        out[f"exit{h}"] = stop
        out[f"ret{h}"] = gross
        out[f"dec{h}"] = ((mark / start - 1) * 1e4).where(crossing)
        out[f"jan{h}"] = ((end / mark - 1) * 1e4).where(crossing)
    return pd.DataFrame(out, index=idx)


class Match:
    """Reweight ordinary dates to the distribution of signal trend states.

    Each split re-estimates the weights within its own bucket. Unknown trend
    dates are kept in the ledger but can never be treated as matched.
    """
    def __init__(self, states):
        self.trend = pd.Categorical(states.trend, categories=TREND).codes
        self.ok = self.trend >= 0
        self.date = states.index.strftime("%Y-%m-%d").to_numpy()
        self.block = ((states.index.year - BLOCK0) * 2 + (states.index.month > 6)).to_numpy()
        self.splits = []
        for field in BUCKETS:
            values = states[field].fillna("unknown").to_numpy()
            assert set(values) <= set(BUCKETS[field])
            for v in BUCKETS[field]:
                self.splits.append((field, v, values == v))

    def estimate(self, y, E, C, infer=False):
        """E and C must both be finite, disjoint and eligible for trend matching."""
        z = self.trend
        ie, ic = np.flatnonzero(E), np.flatnonzero(C)
        ne = np.bincount(z[ie], minlength=4)
        nc = np.bincount(z[ic], minlength=4)
        paired = (nc > 0) & (ne > 0)
        ie, ic = ie[paired[z[ie]]], ic[paired[z[ic]]]
        n, m = len(ie), len(ic)
        if not n:
            return dict(n=0, base_n=0, unmatched=int(ne.sum())), np.zeros(NBLOCK)
        ye, yc = y[ie], y[ic]
        ratio = np.divide(ne, nc, where=paired, out=np.zeros(4))[z[ic]]
        mu = ye.mean()
        base = np.dot(yc, ratio) / n
        row = dict(n=n, base_n=m, unmatched=int(ne.sum() - n),
                   net_bp=mu, base_net_bp=base, added_bp=mu - base,
                   win_pct=100 * np.mean(ye > 0),
                   base_win_pct=100 * np.dot(yc > 0, ratio) / n)
        if not infer:
            return row, None
        row.update(first=self.date[ie[0]], last=self.date[ie[-1]],
                   event_blocks=len(np.unique(self.block[ie])))
        # Under H0, a common mean within each trend state. A cluster score is
        # its contribution to excess performance after removing those means.
        numer = (np.bincount(z[ie], weights=ye, minlength=4)
                 + np.bincount(z[ic], weights=yc, minlength=4))
        center = np.divide(numer, ne + nc, where=paired, out=np.zeros(4))
        be = np.bincount(self.block[ie], weights=ye - center[z[ie]], minlength=NBLOCK)
        bc = np.bincount(self.block[ic], weights=ratio * (yc - center[z[ic]]), minlength=NBLOCK)
        influence = (be - bc) / n
        assert np.isclose(influence.sum(), mu - base, atol=1e-7)
        return row, influence

    def evaluate(self, y, event, control, h):
        finite = np.isfinite(y)
        e = self.ok & event & finite
        c = self.ok & control & finite
        row, influence = self.estimate(y, e, c, infer=True)
        row.update(triggers=int(event.sum()), unpriced=int((event & ~finite).sum()),
                   no_trend=int((event & finite & ~self.ok).sum()))
        assert sum(row[k] for k in ["n", "unmatched", "no_trend", "unpriced"]) == row["triggers"]
        # Show effective separation as a diagnostic only. The inference uses
        # all rows with common half-year cluster signs across markets.
        have = np.bincount(self.trend[c], minlength=4) > 0
        next_i = count = 0
        for i in np.flatnonzero(e & have[self.trend]):
            if i >= next_i:
                count += 1
                next_i = i + max(1, h)
        row["disjoint"] = count
        row["thin"] = int(min(count, row.get("event_blocks", 0)) < 10)
        splits = []
        for field, value, mask in self.splits:
            test = event & mask
            sub, _ = self.estimate(y, e & mask, c & mask)
            sub.update(split=field, bucket=value, triggers=int(test.sum()),
                       no_trend=int((test & finite & ~self.ok).sum()),
                       unpriced=int((test & ~finite).sum()))
            splits.append(sub)
        return row, splits, influence


def randomise(scores):
    """Two-sided Rademacher wild cluster bootstrap under zero matched excess.

    Half-year signs are shared across same-date markets. Enumerate small support
    exactly. Degenerate zero or empty comparisons cannot reject.
    """
    scores = np.asarray(scores, dtype=float)
    usable = np.count_nonzero(scores, axis=1)
    observed = np.abs(scores.sum(axis=1))
    prob = np.ones(len(scores))
    rng = np.random.default_rng(SEED)
    for k in range(1, 17):
        ix = np.flatnonzero(usable == k)
        if ix.size == 0:
            continue
        # Two-sided test is symmetric under global sign reversal.
        signs = ((np.arange(2**(k-1))[:, None] >> np.arange(k)) & 1) * 2 - 1
        comp = np.stack([s[s != 0] for s in scores[ix]])
        prob[ix] = (np.abs(signs @ comp.T) >= observed[ix] - 1e-9).mean(axis=0)
    ix = np.flatnonzero(usable > 16)
    if ix.size:
        sub = scores[ix]
        sub = sub[:, np.any(sub != 0, axis=0)]
        count = np.zeros(len(ix))
        for start in range(0, DRAWS, 1024):
            size = (min(1024, DRAWS - start), sub.shape[1])
            signs = rng.integers(0, 2, size=size, dtype=np.int8).astype(float) * 2 - 1
            count += (np.abs(signs @ sub.T) >= observed[ix] - 1e-9).sum(axis=0)
        prob[ix] = (count + 1) / (DRAWS + 1)
    # The initial grid is too coarse for Bonferroni cutoffs. Re-estimate
    # numerically relevant cells from independent block signs. The test and
    # outcome are unchanged. Show simulation interval, not effect uncertainty.
    from scipy.stats import beta
    draws = np.where(usable > 16, DRAWS, 0)
    ix = np.flatnonzero((prob <= .001) & (usable > 16))
    if ix.size:
        sub = scores[ix]
        sub = sub[:, np.any(sub != 0, axis=0)]
        count = np.zeros(len(ix))
        finer = np.random.default_rng(SEED + 1)
        for start in range(0, FINE_DRAWS, 8192):
            size = (min(8192, FINE_DRAWS - start), sub.shape[1])
            signs = finer.integers(0, 2, size=size, dtype=np.int8).astype(float) * 2 - 1
            count += (np.abs(signs @ sub.T) >= observed[ix] - 1e-9).sum(axis=0)
        prob[ix] = (count + 1) / (FINE_DRAWS + 1)
        draws[ix] = FINE_DRAWS
    lo, hi = prob.copy(), prob.copy()
    sim = draws > 0
    k = np.rint(prob[sim] * (draws[sim] + 1) - 1)
    lo[sim] = np.where(k > 0, beta.ppf(.025, k, draws[sim] - k + 1), 0)
    hi[sim] = np.where(k < draws[sim], beta.ppf(.975, k + 1, draws[sim] - k), 1)
    return prob, draws, lo, hi


GROUP = ["rule", "side", "question", "h"]
FIELDS = ["net_bp", "base_net_bp", "added_bp", "win_pct", "base_win_pct"]


def pools(frame, influence):
    """A market gets one vote. No single long history can dominate the pool."""
    p, scores = [], []
    frame = frame.copy()
    frame["universe"] = np.where(frame.market.isin(EQUITY), "index", "transfer")
    # NKY execution diagnostics are single-market checks, not a pooled test.
    frame = frame[~frame.rule.str.contains("_")]
    for keys, f in frame.groupby(["universe"] + GROUP):
        g = f[f.n > 0]
        row = dict(zip(["universe"] + GROUP, keys))
        row.update({k: g[k].mean() for k in FIELDS})
        row.update(n=g.n.sum(), base_n=g.base_n.sum(), markets=len(g),
                   ahead=int((g.added_bp > 0).sum()), in_profit=int((g.net_bp > 0).sum()),
                   thin_markets=int(g.thin.sum()))
        p.append(row)
        scores.append(influence[g.index].mean(axis=0) if len(g) else np.zeros(NBLOCK))
    return pd.DataFrame(p), np.asarray(scores)


def adjust(frame, influence):
    scores = np.asarray(influence)
    pool, pooled = pools(frame, scores)
    both = np.concatenate([scores, pooled])
    p, draws, lo, hi = randomise(both)
    attempts = len(p)
    for table, idx in [(frame, slice(0, len(frame))), (pool, slice(len(frame), None))]:
        table["p"] = np.where(table.n > 0, p[idx], np.nan)
        table["draws"] = draws[idx]
        table["p_mc_lo"] = np.where(table.n > 0, lo[idx], np.nan)
        table["p_mc_hi"] = np.where(table.n > 0, hi[idx], np.nan)
        table["tests"] = attempts
        table["p_adj"] = (table.p * attempts).clip(upper=1)
    return frame, pool
