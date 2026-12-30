"""Verify the saved study offline. --bars also rechecks it against the local source cache."""
import argparse
from hashlib import sha256
import json
import re
import shutil
import subprocess

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import false_discovery_control, norm

from inputs import ALL, ASIA, CACHE, CODE, CROSS, END, G10, INVERSE, OANDA, PROXY, ROOT, WORK

EPS = 1e-10


def read(key):
    return pd.read_csv(CODE / (key + ".csv"))


def same(x, y, tol=1e-7):
    np.testing.assert_allclose(x, y, atol=tol, rtol=tol, equal_nan=True)


def check_turns(events, rank):
    audit = read("coverage")
    assert len(audit) == (23*21 + 15*15)*5
    assert not audit.duplicated(["window", "asset", "start_year"]).any()
    assert audit.exclusion.isna().sum() == len(events)
    assert events.entry.le(events.first_date).all() and events["end"].lt("2026-12-23").all()
    for w, f in audit.groupby("window"):
        y = f.start_year
        dt = pd.to_datetime(dict(year=y, month=12, day={"W1":23,"W2":24,"Dec23":23,"Dec24":24,"Jan":31}[w]))
        end = pd.to_datetime(dict(year=y, month=12, day=31) if w.startswith("Dec")
                             else dict(year=y+1, month=1, day=8))
        for d, label in [(dt,"entry"), (end,"end")]:
            rolled = d - pd.to_timedelta((d.dt.weekday-4).clip(lower=0), unit="D")
            assert rolled.dt.strftime("%Y-%m-%d").equals(f[label])
    up = np.where(events.asset.isin(INVERSE), -1, 1)
    same(events.ret, 100*up*(events.exit/events.level-1))
    same(events.L, np.where(up < 0, events.high_pct, -events.low_pct))
    same(events.H, np.where(up > 0, events.high_pct, -events.low_pct))
    same(events.adverse, events.H.clip(lower=0))
    same(events.em, events.rv20 * np.sqrt(events.sessions/252))
    l, h = events.L >= events.em-EPS, events.H >= events.em-EPS
    same(events.score, (l.astype(int)-h.astype(int)).where(events.em.notna()))
    first = events["first"]
    assert ((first == "tie") <= (l & h)).all()
    assert ((first == "L") <= l).all() and ((first == "H") <= h).all()
    assert ((first == "neither") == (events.em.notna() & ~l & ~h)).all()
    assert ((first == "unscaled") == events.em.isna()).all()
    touch = read("touches")
    win = read("windows")
    for key, f in events.groupby(["asset", "window", "sample"]):
        a,w,s = key
        block = touch[touch.asset.eq(a)&touch.window.eq(w)&touch["sample"].eq(s)]
        assert len(block) == 7
        b, = win[win.asset.eq(a)&win.window.eq(w)&win["sample"].eq(s)].to_dict("records")
        assert len(f) == b["n"] and f.ret.lt(0).sum() == b["L_end"]
        same([f.ret.median(), f.ret.mean(), f.adverse.median()],
             [b["median_pct"], b["mean_pct"], b["adverse_pct"]])
        for row in block.itertuples():
            scaled = row.unit == "EM"
            d = f.dropna(subset="em") if scaled else f
            cut = (d.em if scaled else 1)*row.barrier
            assert row.turn_n == len(d) and row.other_n == d["scaled_n" if scaled else "base_n"].sum()
            assert row.turn_L == (d.L >= cut-EPS).sum() and row.turn_H == (d.H >= cut-EPS).sum()
            assert row.other_L + row.other_H - row.other_both + row.other_neither == row.other_n
            if row.turn_n and row.other_n:
                same(row.excess_pp, 100*((row.turn_L-row.turn_H)/row.turn_n-(row.other_L-row.other_H)/row.other_n))
            if scaled and row.barrier == 1:
                same(row.excess_pp, b["excess_pp"])
    assert set(rank.index) == set(ALL) and len(rank) == len(ALL)
    assert rank.n.sum() == 460
    same(rank.floor_pp, rank[["excess_pp","early","late","resid_pp"]].min(axis=1,skipna=False))
    assert rank.floor_pp.dropna().is_monotonic_decreasing and rank.index[-1] == "DXY"
    print(f"All {len(events):,} paths, {len(touch):,} probability rows and {len(audit):,} calendar decisions reconcile.")


def check_null(w1, rank):
    # Independent construction. Each year contributes a single row of scores to every draw.
    a = read("w1_scores").set_index("entry")[rank.index]
    c = read("w1_controls").set_index(["asset","start_year"])
    years = w1.pivot(index="start_year", columns="asset", values="score").reindex(columns=rank.index)
    rng = np.random.default_rng(20261224)
    total = np.zeros((2000,len(rank)))
    for y, e in years.iterrows():
        active = e.dropna()
        block = a[a.index.str.startswith(str(y))].loc[:,active.index]
        assert block.index.is_unique
        for p in active.index:
            r = c.loc[(p,y)]
            assert block.at[r.entry,p] == r.score == e[p]
            ordinary = block[p].drop(r.entry).dropna()
            assert len(ordinary) == r.other_score_n and ordinary.sum() == r.other_score_sum
        complete = block.dropna()
        drawn = rng.choice(complete.to_numpy(), size=2000, axis=0, replace=True)
        total[:,e.notna().values] += drawn
    n = years.count().to_numpy()
    m = (a.count()-years.count()).to_numpy()
    def gap(v):
        return (v*(m+n) - n*a.sum().to_numpy())*100/(m*n)
    test = gap(years.sum().to_numpy())
    sim = gap(total)
    same(test, rank.excess_pp)
    p = (np.count_nonzero(sim >= test - 1e-11,axis=0)+1)/2001
    same(p,rank.p)
    same(false_discovery_control(p),rank.q)
    best = json.loads((CODE/"diagnostics.json").read_text())["null"]
    assert rank.index[test.argmax()] == best["best"]
    same((1 + (sim.max(axis=1)>=test.max()-1e-11).sum())/2001,best["selection_p"])
    for a, r in rank.iterrows():
        table = c.loc[a].copy()
        table["benefit"] = table.score - table.other_score_sum / table.other_score_n
        top = table.benefit.nlargest(2).index
        assert ",".join(map(str,top)) == r.removed
        retained = table.drop(top)
        same(100*(retained.score.mean()-retained.other_score_sum.sum()/retained.other_score_n.sum()),r.drop_pp)
        passed = int(r.p<=.1)+int(r.q<=.1)+int(r.early>0 and r.late>0)
        assert r.grade == ("A" if passed==3 else "B" if passed==2 else "C" if r.excess_pp>0 else "D")
    print("All 2,000 common-date draws, p, BH, max statistic, grades and two-year deletions verified.")


def factor_and_state(w1, rank):
    m = w1.pivot(index="start_year",columns="asset",values="ret")[G10+ASIA].dropna()
    s = np.linalg.svd((m-m.mean())/m.std(), compute_uv=False)**2
    f = json.loads((CODE/"diagnostics.json").read_text())["factor"]
    same([len(m), 100*s[0]/s.sum(), s.sum()**2/(s@s)], [f["n_years"], f["pc1_pct"], f["effective"]])
    assert len(read("correlations")) == len(ALL)**2
    assert (rank.pre == "2026-12-23").all()
    assert (rank.level.gt(rank.mean200) == rank.ma200).all()
    assert (rank.released.dropna() <= str(END.date())).all()
    assert (w1.released.isna() | (w1.released <= w1.entry)).all()
    assert ((w1.beta_asof <= w1.entry) | w1.beta_asof.isna()).all()
    assert (w1[w1.asset.isin(PROXY)].beta_asof < w1[w1.asset.isin(PROXY)].entry).all()
    for p, f in read("nearest").groupby("asset"):
        assert len(f) == f.start_year.nunique() == 5
        assert f.distance.is_monotonic_increasing and f.blocks.ge(3).all()
        assert f.entry.lt("2026-12-23").all()
        assert (f.L >= f.em - EPS).sum() == rank.at[p, "nearest_L"]
        assert (f.H >= f.em - EPS).sum() == rank.at[p, "nearest_H"]
    hours = read("walk")
    assert hours.asset.unique().tolist() == list(rank.index[:3]) and len(hours) == 9
    same(hours.walk_per_side_pct, 200*norm.sf(hours.barrier_pct/(hours.annual_rv_pct*np.sqrt(9/252))))
    cash = read("rates").set_index("currency")
    for p, r in rank.drop("DXY").iterrows():
        pay, earn = (p[:3], p[3:]) if p in CROSS else ("USD",p.replace("USD",""))
        same(r.cost_pct, (cash.at[pay,"annual_pct"]-cash.at[earn,"annual_pct"])*15/365)
    print("Complete-case SVD, matched dates, nearest setups, carry and continuous W2 first passage verified.")


def verify_files(rank):
    listing = json.loads((ROOT/"codex_research.json").read_text())
    assert [q["assets"][0] for q in listing] == list(rank.index)
    for q in listing:
        assert set(q) == set("topic headline n base_rate caveat assets as_of grade why_rejected".split())
        r = rank.loc[q["assets"][0]]
        assert q["grade"] == r.grade and q["n"] == r.n and q["as_of"] == r.pre
    notes = ROOT / "verdict.md"
    lines = notes.read_text().splitlines()
    assert len(lines) <= 150 and all(l.startswith("- ") for l in lines[1:6])
    for file in (notes,CODE/"context.md",CODE/"README.md",ROOT/"rules.md"):
        for link in re.findall(r"\]\(([^)]+)\)",file.read_text()):
            if not link.startswith("https://"):
                assert (file.parent/link.split("#")[0]).is_file(), (file, link)
    for f in (ROOT/"charts").glob("*.png"):
        with Image.open(f) as im:
            assert im.width>1600 and im.height>1200
            im.verify()
    assert len(list((ROOT/"charts").iterdir())) == 2
    res = pd.read_csv(ROOT/"prior_research.csv")
    assert 0<len(res)<=6 and res.url.isin(read("sources").url).all()
    if shutil.which("pandoc"):
        doc = subprocess.check_output(["pandoc","-f","gfm","-t","html",str(notes)]).decode()
        tables = re.findall("<table.*?</table>",doc,re.S)
        assert [t.count("<tr") for t in tables] == [24,24,24,4,24]
        assert doc.count("<img ") == 2 and all("<img " not in t for t in tables)
    print(f"{len(lines)} verdict lines. All relative links, two charts, source citations and JSON records checked.")


def check_bars(events):
    # Work directly with forward array slices, independent of t06's backward rolling windows.
    from panel import bars_for
    from early import early, closes
    src = read("sources")
    for f in src.itertuples():
        assert sha256((CACHE/f.file).read_bytes()).hexdigest()==f.sha256, f.file
    index = pd.read_parquet(WORK/"index.parquet")
    fullscore = read("w1_scores").set_index("entry")
    ctl = read("w1_controls").set_index(["asset","start_year"])
    checked, hedges = 0,0
    for p in ALL:
        main, px, _ = bars_for(p, index)
        sg = -1 if p in INVERSE else 1
        for sample, group in events[events.asset==p].groupby("sample"):
            if sample == "2005-25":
                x, rvpx = main, main.close if p in OANDA else px
            elif sample == "1990-04 range":
                x = index if p=="DXY" else early(p)
                rvpx = x.close
            else:
                x = closes(p) if p!="DXY" else index.assign(high=index.close,low=index.close,reason="")
                rvpx = x.close
            vol = np.log(rvpx).diff().rolling(20).std().reindex(x.index).values*100
            for h, frame in group.groupby("sessions"):
                price = x.close.to_numpy()
                view = np.lib.stride_tricks.sliding_window_view
                allowed = view(x.reason.eq("").values[1:],h).all(axis=1)
                hi = view(x.high.values[1:],h).max(axis=1)
                lo = view(x.low.values[1:],h).min(axis=1)
                good = allowed & np.isfinite(price[:-h]) & np.isfinite(price[h:])
                L,H = ((hi/price[:-h]-1)*100,(1-lo/price[:-h])*100)
                if sg>0:
                    L,H = H,L
                em = vol[:-h]*np.sqrt(h)
                dates = x.index[:-h]
                scores = (L >= em-EPS).astype(int) - (H >= em-EPS).astype(int)
                for e in frame.itertuples():
                    idx = dates.get_loc(e.entry)
                    assert good[idx] and x.index[idx+h] == pd.Timestamp(e.end)
                    same([price[idx],price[idx+h],L[idx],H[idx],em[idx]], [e.level,e.exit,e.L,e.H,e.em])
                    days = x.iloc[idx+1:idx+h+1]
                    if np.isfinite(em[idx]):
                        first = "neither"
                        for bar in days.itertuples():
                            u = (bar.high/price[idx]-1)*100 >= em[idx]-EPS
                            d = (1-bar.low/price[idx])*100 >= em[idx]-EPS
                            if u or d:
                                first = "tie" if u and d else "H" if (u == (sg>0)) else "L"
                                break
                        assert first == e.first, (e.asset, e.entry)
                    valid = good & (dates.year==e.start_year)
                    assert valid.sum()-1 == e.base_n
                    valid &= np.isfinite(em) & (em>0)
                    assert valid.sum()-int(valid[idx]) == e.scaled_n
                    checked += 1
                    if sample=="2005-25" and e.window=="W1":
                        obs = fullscore.loc[fullscore.index.str.startswith(str(e.start_year)),p].dropna()
                        assert list(dates[valid].strftime("%Y-%m-%d")) == list(obs.index)
                        same(scores[valid],obs)
            if sample=="2005-25" and p!="DXY":
                hedges += check_hedge(p,x,index,group[group.window=="W1"],ctl,sg)
    print(f"Verified {len(src)} receipt hashes, {checked} paths and all W1 daily scores. Checked {hedges:,} matched hedge paths.")


def check_hedge(p,x,index,g,ctl,sg):
    # Direct centered least squares on each 250-change matrix, then independently
    # rescan the common closes. For a local mark the fitting sample ends before it.
    joint = pd.concat([x.close,index.close],axis=1).dropna()
    changes = 100*np.diff(np.log(joint.values),axis=0)
    m = np.lib.stride_tricks.sliding_window_view(changes,250,axis=0)
    f,d = m[:,0,:]*sg,m[:,1,:]
    dc = d-d.mean(axis=1)[:,None]
    b = (dc*f).sum(axis=1)/(dc**2).sum(axis=1)
    sig = (f[:,-20:]-b[:,None]*d[:,-20:]).std(ddof=1,axis=1)
    pos = pd.DataFrame(dict(beta=b,sigma=sig),index=joint.index[250:])
    total = 0
    for e in g.itertuples():
        # The residual diagnostic can include a valid close beta even when the
        # unhedged full range has no valid RV. Build from the raw return screen.
        idx = x.index[x.index.year==e.start_year]
        i = x.index.get_indexer(idx)
        ok = x.reason.eq("").values
        h = e.sessions
        valid = np.lib.stride_tricks.sliding_window_view(ok[1:],h)[i].all(axis=1)
        ix = idx[valid]
        z = pd.DataFrame({"f":x.close,"d":index.close.reindex(x.index)})
        z = np.log(z)*100
        beta_day = ix-pd.Timedelta(days=int(p in PROXY))
        par = pos.reindex(beta_day,method="ffill",tolerance=pd.Timedelta(days=7))
        rows = x.index.get_indexer(ix)
        v = z.values[rows[:,None]+np.arange(1,h+1)] - z.values[rows,None,:]
        u = v[:,:,0]*sg - v[:,:,1]*par.beta.values[:,None]
        at = ix.get_loc(pd.Timestamp(e.entry))
        if pd.isna(e.resid_ret):
            assert not np.isfinite(u[at,-1])
            continue
        same(par.beta.iloc[at],e.beta)
        same(u[at,-1],e.resid_log_pct)
        adjusted = 100*sg*np.expm1(u*sg/100)
        em = par.sigma.values*np.sqrt(h)
        score = (adjusted<=-em[:,None]+EPS).any(axis=1).astype(int)-(adjusted>=em[:,None]-EPS).any(axis=1).astype(int)
        usable = np.isfinite(u[:,-1]) & (em>0)
        assert score[at]==e.resid_score and usable[at]
        base = ctl.loc[p,e.start_year]
        assert usable.sum()-1==base.resid_score_n and score[usable].sum()-score[at]==base.resid_score_sum
        total += usable.sum()
    return total


def run(bars):
    events = read("events")
    rank = read("ranking").set_index("asset")
    w1 = events[(events.window=="W1") & (events["sample"]=="2005-25")]
    check_turns(events,rank)
    check_null(w1,rank)
    factor_and_state(w1,rank)
    if bars:
        check_bars(events)
    verify_files(rank)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bars",action="store_true",help="Also verify the public input cache")
    run(parser.parse_args().bars)
