"""Offline checks of the JGB publication. No raw downloads or cache required."""
from collections import Counter
from math import comb, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def read(name, **kw):
    return pd.read_csv(ROOT / f"jgb_{name}.csv", **kw)


def exact_tail(hit, needed, observed):
    """Count every placement of disjoint monthly pairs, independent of simulation."""
    prev = Counter({(0, 0): 1})
    curr = prev.copy()
    for left, right in zip(hit[:-1], hit[1:]):
        nxt = curr.copy()
        for (n, h), count in prev.items():
            if n < needed:
                nxt[n+1, h+int(left)+int(right)] += count
        prev, curr = curr, nxt
    total = sum(f for (n, _), f in curr.items() if n == needed)
    assert total == comb(len(hit)-needed, needed)
    return sum(f for (n, h), f in curr.items() if n == needed and h >= observed) / total


def main():
    ledger = read("sales", parse_dates=["date", "prior", "hike"])
    assert (ledger.prior < ledger.date).all()
    assert not ledger.duplicated(["sample", "date", "hike"]).any()
    assert np.allclose(ledger.bp, (ledger.close_pct-ledger.prior_pct)*100, atol=1e-5)
    assert ledger.hit.eq(ledger.bp.gt(0)).all()
    inside = ledger[ledger.hike.notna()]
    assert (inside.hike < inside.date).all()
    assert (inside.hike >= inside.date-pd.DateOffset(months=2)).all()
    stats = read("fresh").set_index("sample")
    assert set(stats.index) == {"JP5","JP10","JP20","JP30","JP10 history","US10","GB10","DE10"}
    for k, f in ledger.groupby("sample"):
        r = stats.loc[k]
        all_sales = f.drop_duplicates("date")
        g = f.dropna(subset=["hike"])
        group = g.groupby("hike").hit.mean()
        assert group.size == r.hikes
        assert (len(all_sales), all_sales.hit.sum()) == (r.all_n, r.all_up)
        unique = g.drop_duplicates("date")
        assert (len(unique), unique.hit.sum()) == (r.n, r.up)
        assert np.isclose(r.equal_hike, group.mean())
        assert np.isclose(r.lift, group.mean() - all_sales.hit.mean())
    base = ledger[ledger["sample"].eq("JP10")].sort_values("date")
    cases = base[base.hike.notna()]
    assert (len(base), base.hit.sum(), len(cases), cases.hit.sum()) == (264,149,16,14)
    assert cases.groupby("hike").size().tolist() == [2]*8
    assert base.date.dt.to_period("M").nunique() == 264
    comp = read("sessions", parse_dates=["date","hike","prior"])
    assert comp.loc[comp.ten, "date"].tolist() == cases.date.tolist()
    assert (comp.prior < comp.date).all()
    assert not comp.duplicated(["date","hike"]).any()
    assert comp.hit.eq(comp.bp.gt(0)).all() and (comp.ten <= comp.regular).all()
    for h, g in comp.groupby("hike"):
        assert (g.date > h).all() and (g.date - pd.DateOffset(months=2) <= h).all()
        assert g.date.iloc[:-1].tolist() == g.prior.iloc[1:].tolist()
    year = read("year_turn", parse_dates=["hike","after","through"])
    assert year.groupby(["sample", "hike", "months"]).size().eq(2).all()
    assert (year.loc[year.leg.eq("Dec"), "through"].dt.strftime("%m%d") == "1231").all()
    assert (year.loc[year.leg.eq("Jan+"), "after"].dt.strftime("%m%d") == "1231").all()
    assert year.loc[year.coverage.eq("not observed yet"), "observed"].eq(0).all()
    for _, r in year[year.months.eq(2)].iterrows():
        d = inside[(inside["sample"] == r["sample"]) & (inside.hike == r.hike)]
        leg = d[(d.date > r.after) & (d.date <= r.through)]
        assert (len(leg), leg.hit.sum()) == (r.observed, r.higher)
    pairs = read("matches", parse_dates=["date","control"])
    assert pairs.date.tolist() == cases.date.tolist()
    assert set(pairs.control).issubset(set(base.loc[base.hike.isna(),"date"]))
    assert pairs.high.eq(pairs.control_high).all()
    for col in ("case", "control"):
        bp = pairs[col+"_20_bp"]
        legs = pairs[col+"_dec_bp"] + pairs[col+"_jan_bp"]
        assert (bp.notna() ^ legs.notna()).all()
        pairs[col+"_runup"] = bp.fillna(legs)
    assert np.allclose((pairs.case_runup-pairs.control_runup).abs(), pairs.gap_bp)
    assert pairs.control_hit.tolist() == base.set_index("date").hit.loc[pairs.control].tolist()
    assert pairs.hit.sum() == 14 and pairs.control_hit.sum() == 12
    frag = read("fragility").set_index("subset")
    for months in [1, 2, 3, 4]:
        grouped = []
        for h in cases.hike.unique():
            sel = base[(base.date > h) & (base.date-pd.DateOffset(months=months) <= h)]
            grouped.append(sel.hit.mean())
        assert np.isclose(np.mean(grouped), frag.at[f"{months} months", "equal_hike"])
    for h in cases.hike.unique():
        keep = cases[cases.hike.ne(h)]
        assert keep.hit.sum() == frag.at["omit "+str(h.date()),"up"]
    path = read("path", parse_dates=["date","d1","d2"])
    assert path.date.tolist() == cases.date.tolist() and path.through_d2_bp.gt(0).sum()==9
    assert (path.date < path.d1).all() and (path.d1 < path.d2).all()
    assert (path.date.dt.year == path.d2.dt.year).all()
    assert np.allclose(path.net_bp, path.yield_bp-path.cost_bp)
    assert path.net_bp.between(path.worst_bound_bp, path.best_bound_bp).all()
    f = path.dropna(subset=["net_pts"])
    assert np.allclose(f.raw_pts, f.change_pts + f.roll_pts)
    assert np.allclose(f.net_pts, -f.change_pts - f.cost_pts)
    assert f.net_pts.between(f.worst_bound_pts, f.best_bound_pts).all()
    assert f.roll_pts.ne(0).equals(f.contract.ne(f.prior_contract))
    p = f.dropna(subset=["pre_pts","straddle_pts","after_pts"])
    assert np.allclose(p.change_pts, p.pre_pts+p.straddle_pts+p.after_pts)
    chance = read("chance").iloc[0]
    assert chance.draws >= 10_000
    assert np.isclose(chance.p_raw,(chance.raw_exceed+1)/(chance.draws+1))
    assert np.isclose(chance.p_search,(chance.search_exceed+1)/(chance.draws+1))
    law = exact_tail(base.hit.to_numpy(), 8, 14)
    assert abs(law - chance.p_raw) < 5*sqrt(law*(1-law)/chance.draws)
    print("JGB ledgers, year turns, eight blocks, exact-null cross-check, matched controls and paths passed.")


if __name__ == "__main__":
    main()
