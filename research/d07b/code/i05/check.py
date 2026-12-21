"""Offline consistency checks for WTI. Reads only the published tables."""
from hashlib import sha256
from itertools import product
from math import ceil
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "i05"
KEY = "wti_1824"
VARIANTS = {KEY, "wti_other", "wti_excess", "wti_liquidity", "wti_wide",
            "wti_fixed", "wti_next"}


def load(table, **kwargs):
    return pd.read_csv(OUT / (table + ".csv"), **kwargs)


def check_summary(events, summary):
    remove = load("robustness", parse_dates=["dropped"]).query("split == 'drop_best'")
    assert len(remove) == len(summary) == 4 * len(VARIANTS)
    for r in summary.itertuples():
        block = events[events.variant == r.variant]
        e = block[block.era == "main"] if r.sample == "main" else block[block["sample"] == r.sample]
        assert len(e) == r.n and r.hits == sum(e.net > 0)
        # Independent calculation of Bartlett HAC by integer day lag.
        z = (e.net - e.net.mean()).to_numpy()
        indexed = pd.Series(z, index=e.entry, dtype=float)
        assert indexed.index.is_unique and r.lag_days == 7
        total = np.dot(z, z)
        for lag in range(1, 8):
            prev = indexed.reindex(e.entry - pd.Timedelta(days=lag), fill_value=0)
            total += 2 * (1 - lag / 8) * np.dot(z, prev)
        se = np.sqrt(total / (r.n * (r.n - 1)))
        np.testing.assert_allclose([r.hit_pct, r.mean, r.median, r.se, r.t],
                                   [100 * r.hits / r.n, e.net.mean(), e.net.median(), se,
                                    e.net.mean() / se], atol=1e-8)
        stat, = remove[(remove.variant == r.variant) & (remove["sample"] == r.sample)].itertuples()
        assert stat.dropped == e.loc[e.net.idxmax(), "date"]
        assert np.isclose(stat.mean, e.net.drop(e.net.idxmax()).mean())
        for prefix in ("shuffle", "matched"):
            count, rank, prob, n, tied = (getattr(r, f"{prefix}_{key}")
                                         for key in ("draws", "rank", "p", "below", "tied"))
            if prefix == "matched" and r.variant == "wti_other":
                assert count == 0 and np.isnan(rank) and np.isnan(prob)
            else:
                assert count == 1000 and np.isclose(rank, (n + .5 * tied) / 10)
                assert np.isclose(prob, (1001 - n) / 1001)


def check_controls(target, other, summary):
    whole = pd.concat([target, other]).sort_values("date")
    assert whole.date.is_unique and len(whole) == 751 + 449
    missing = load("missing")
    assert len(missing[missing.variant.isin([KEY, "wti_other"])]) == 19
    assert missing[missing.variant == KEY].date.to_list() == ["2005-12-21"]
    assert target[target.era == "main"].date.dt.year.to_list() == list(range(2011, 2025))
    assert target[target.era == "pre"].date.dt.year.to_list() == [
        2002, 2003, 2004, 2006, 2007, 2008, 2009, 2010]
    assert target.date.dt.weekday.eq(2).all()
    assert target.prior_is_expiry[target["sample"] == "holdout"].sum() == 2
    assert set(whole.query("era == 'pre'").calendar) == {"EIA bulletin"}
    assert set(whole.query("era == 'main'").calendar) == {"WPSR"}

    support = load("matched_dates", parse_dates=["date"])
    assert not support.date.isin(whole.date).any()
    held = support[support["sample"] == "holdout"]
    assert held.date.is_unique and len(held) == 3 and held.net_pct.max() < 0
    # Exhaust the matched holdout support. The draws cannot contain five
    # distinct controls even once, so a 100% rank has little evidential weight.
    h = summary[(summary.variant == KEY) & (summary["sample"] == "holdout")].iloc[0]
    possible = np.array(list(product(held.net_pct, repeat=h.n))).mean(axis=1)
    assert len(possible) == 243 and np.unique(possible.round(8)).size == 21
    assert max(possible) < h["mean"] and h.matched_rank == 100 and h.matched_short_cells == 1
    assert h.shuffle_below == 942 and h.matched_min_pool == 3
    for r in summary[summary.variant == KEY].itertuples():
        values = support.loc[support["sample"] == r.sample, "net_pct"].to_numpy()
        seed = sha256(f"20261221|{KEY}|{r.sample}|matched".encode()).digest()
        rng = np.random.default_rng(int.from_bytes(seed[:8], "big"))
        sims = rng.choice(values, size=(1000, r.n), replace=True).mean(axis=1)
        assert sum(sims < r.mean) == r.matched_below
        np.testing.assert_allclose(np.quantile(sims, [.05, .95]), [r.matched_q05, r.matched_q95])
    for i, r in enumerate(load("within_eia").itertuples()):
        anchor = target[target.era == "main"] if r.sample == "main" else target[
            target["sample"] == r.sample]
        rng = np.random.default_rng([20261221, 5, i])
        candidates = whole[whole.date.dt.year.isin(anchor.date.dt.year)]
        assert len(candidates) == r.pool
        sims = np.mean([rng.choice(g.net, size=1000) for _, g in
                        candidates.groupby(candidates.date.dt.year)], axis=0)
        assert sum(sims < anchor.net.mean()) == r.below and r.ties == 0
        if r.sample == "holdout":
            # Count the identical within-year assignment space without Monte Carlo noise.
            # Split the five annual vectors as 2+3 to avoid a 373-million-element array.
            a,b,c,d,e = [g.net.to_numpy() for _,g in candidates.groupby(candidates.date.dt.year)]
            left = np.sort(np.add.outer(a,b).ravel())
            right = np.add.outer(np.add.outer(c,d),e).ravel()
            threshold = anchor.net.sum() - right
            total = len(left)*len(right)
            ge = total - np.searchsorted(left, threshold-1e-10).sum()
            gt = total - np.searchsorted(left, threshold+1e-10).sum()
            assert (total, ge, ge-gt) == (372754512, 30261686, 1)
            assert round(ge / total, 4) == 0.0812


def main():
    events = load("events", parse_dates=["date", "entry", "exit", "pre"])
    summary = load("summary")
    assert set(events.variant) == set(summary.variant) == VARIANTS
    assert (events.cost > 0).all() and events.direction.eq(1).all()
    assert events.entry.lt(events.exit).all()
    np.testing.assert_allclose(events.net, events.gross - events.cost, atol=1e-9)
    for name, block in events.groupby("variant"):
        dates = block.date
        band = (dates.dt.month == 12) & dates.dt.day.between(18, 24)
        assert dates.is_unique and band.eq(name != "wti_other").all()
        assert dates.equals(block.entry if name == "wti_next" else block.exit)
        main = block[block.era == "main"].sort_values("date")
        n = ceil(.3 * len(main))
        assert main.tail(n)["sample"].eq("holdout").all()
        assert main.iloc[:-n]["sample"].eq("is").all()
    target, other = [events[events.variant == key] for key in (KEY, "wti_other")]
    wide = events[events.variant == "wti_wide"]
    np.testing.assert_allclose(wide.cost, 2 * target.cost)
    np.testing.assert_allclose(wide.gross, target.gross)
    for r in events[events.variant.isin(["wti_excess", "wti_liquidity"])].itertuples():
        pool = other[other.date.dt.year == r.date.year]
        if r.variant == "wti_liquidity":
            pool = pool[pool.ratio.notna() & ((pool.ratio < 1) == (r.ratio < 1))]
        assert len(pool) == r.other_n and np.isclose(pool.gross.mean(), r.other_gross_pct)
        expected = target.loc[target.date == r.date, "net"].item() - pool.gross.mean()
        assert np.isclose(expected, r.net)
    check_summary(events, summary)
    check_controls(target, other, summary)
    bounds = load("presample_bounds")
    assert bounds.year.to_list() == list(range(1990, 2011))
    assert sum(bounds.candidates > 0) == 20
    assert bounds.min_hits.sum() == 7 and bounds.max_hits.sum() == 19
    assert (OUT.parent / "charts/i05.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    print("WTI offline checks passed. Seven variants, 751 dated releases, 449 priced "
          "bulletins, 21 possible matched holdout means.")


if __name__ == "__main__":
    main()
