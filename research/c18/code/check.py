"""Independent, offline checks on the released files. No live feeds or model imports."""
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT/"tables"
CUT = "2026-12-24"
W = ("W1", "W1b", "W2")
SHOW = ("D", "USDNOK", "USDSGD", "USDSEK")
FLAGS = ["SPXabove", "DXYabove", "flat", "US10above", "lowVIX"]
STAGES = ["any", "calendar", "linked", "regime", "interaction", "selected", "online"]


def read(name):
    file = TAB/(name+".csv")
    return pd.read_csv(file if file.exists() else TAB/(name+".csv.gz"))


def same(a,b,tol=2e-7):
    np.testing.assert_allclose(a,b,rtol=tol,atol=tol,equal_nan=True)


def identity():
    assert sha256((ROOT/"frozen.md").read_bytes()).hexdigest()=="990f2d7c337b83f0e7b0aca9921e4ae52a91e3ee194609fcfd7c149d0138ec2f"
    brief = ROOT.parents[1]/"astra_tasks/C18_layered_dollar_year_turn_2026-12-26.md"
    if brief.is_file():
        assert sha256(brief.read_bytes()).hexdigest()=="e2e274e6b6fb4238eb86d6d6e2a76fbfe5c3eb556046709566fad757983376c3"
    s = read("sources").set_index("file")
    dt = read("state_inputs")
    assert dt.used_date.le(CUT).all() and dt.as_of.eq(CUT).all()
    assert (pd.to_datetime(dt.as_of)-pd.to_datetime(dt.used_date)).dt.days.eq(dt.age_days).all()
    for key in dt.receipts:
        for item in key.split(" + "):
            assert s.loc[item,"status"]==200 and len(s.loc[item,"sha256"])==64
    prior = read("reconciliation")
    # Subwindows are in percentage points. The earlier quoted levels were rounded.
    assert prior[prior.test.str.startswith("D10b ")].max_error_pct.max()<1e-8
    assert prior[prior.test.str.startswith("d10")].max_error_pct.max()<2e-6
    a = read("turn_audit")
    assert len(a)==63 and a.max_abs_error.max()<1e-6
    d = read("basket")
    same(d.weight.sum(),1.)
    same(d.weight*d.daily_vol_pct,np.repeat((d.weight*d.daily_vol_pct).mean(),9))
    t = read("state")
    assert len(t)==8 and ((t.continuous>0).astype(int)==t.flag).all()
    print("OK  Freeze, dated inputs, weights, D10b and direct 63-turn audit")


def grids():
    frames = {}
    cal = read("calendar").set_index(["window","asset","sample","family"])
    turns = read("turns")
    d = read("drivers").set_index("date")
    assert d.index.is_unique and d.index.max()==CUT
    for w in W:
        a = read("grid_"+w)
        assert not a.duplicated(["entry","asset"]).any()
        assert a.asset.nunique()==19 and len(a)==19*a.entry.nunique()
        c = a[a.asset=="D"].sort_values("entry")
        assert (c.end.values[:-1]<=c.entry.values[1:]).all() and (c.entry<c.end).all()
        same(d.index.get_indexer(c.end)-d.index.get_indexer(c.entry),c.h)
        assert ((c.Y<=c.Q)&(c.Q<=c.M)).all()
        assert (c[c.Y==1].entry.str[:4].astype(int).values==np.arange(1990,2026)).all()
        seen = a.dropna(subset=["em"])
        same(seen.em*seen.scale,seen.pct)
        assert (seen.lo+seen.hi+seen.tie<=1).all()
        assert ((seen.hit_lo>=seen.lo)&(seen.hit_hi>=seen.hi)).all()
        assert (seen.against_long+1e-6>=-seen.pct).all()
        assert (seen.against_short+1e-6>=seen.pct).all()
        assert (seen[seen.asset=="D"]["range"]==0).all()
        turn = turns[turns.window==w].sort_values(["entry","asset"])
        check = a[a.Y==1].sort_values(["entry","asset"])
        assert np.array_equal(turn[["entry","end","asset"]],check[["entry","end","asset"]])
        same(turn.pct,check.pct)
        main = a[a.entry>="2005"].copy()
        dates = main[main.asset=="D"]
        assert list(dates[["M","Q","Y"]].sum())==[252,84,21]
        for p,g in main.groupby("asset"):
            f = g.dropna(subset=["em"])
            for name in ["all","M","Q","Y"]:
                z = f if name=="all" else f[f[name]==1]
                row = cal.loc[w,p,"main",name]
                assert row.n==len(z) and row.down==(z.pct<0).sum()
                same([row.mean_em,row.median_em,row.mean_pct,row.median_pct,row.lo_first,row.hi_first,
                      row.against_short,row.against_long],
                     [z.em.mean(),z.em.median(),z.pct.mean(),z.pct.median(),z.lo.mean(),z.hi.mean(),
                      z.against_short.median(),z.against_long.median()])
        frames[w] = main[main.M==1].copy()
    for key in ("W1","W1b"):
        assert np.array_equal(frames[key].end,frames["W2"].entry)
    print("OK  Clock, non-overlap, nests, paths, and 19 calendars across three rules")
    return d,frames


def thin(d,frames):
    # Rebuild membership from the dated driver file and check the wide case book.
    book = read("thin_cases")
    # Auxiliary noon fields must stay separate and cover every NY hole.
    dated = book[book.period.notna()]
    assert set(dated.loc[dated.clock_note.notna(),"period"])=={"2005-01","2008-07"}
    for leg in ["W1b","W2"]:
        for target in SHOW:
            key = leg+"_"+target
            holes = dated[key+"_pct"].isna()
            assert dated.loc[holes,key+"_noon_pct"].notna().all()
            assert dated.loc[holes,key+"_direction"].eq("missing").all()
    keys = ["anchor","flags","mode","family"]
    cells = book.groupby(keys)
    assert len(cells)==2*3*(2*(10+10)+1)
    rng = np.random.default_rng(261226)
    perm = np.stack([rng.permutation(21) for _ in range(2000)])
    cash = {w:a.pivot(index="period",columns="asset",values="pct")[list(SHOW)]
            for w,a in frames.items() if w!="W1"}
    clocks = {w:a[a.asset=="D"].set_index("period").sort_index() for w,a in frames.items()}
    dates = pd.DataFrame(dict(W1b_entry=clocks["W1b"].entry,boundary=clocks["W2"].entry,W2_exit=clocks["W2"].end))
    for anchor,other in [("W1b","W2"),("W2","W1b")]:
        b = clocks[anchor]
        state = d.loc[b.entry,FLAGS].set_axis(b.index)
        for fam in ["Y","Q","M"]:
            periods = b.index[b[fam]==1]
            marks = state.loc[periods]
            values = np.column_stack([cash[anchor].loc[periods],cash[other].loc[periods]])
            sampled = values.reshape(21,-1,8)[perm].reshape(2000,len(periods),8)
            for k in [2,3,5]:
                for combo in combinations(FLAGS,k):
                    for mode in (["required","only"] if k<5 else ["required"]):
                        g = cells.get_group((anchor," + ".join(combo),mode,fam))
                        match = marks[list(combo)].gt(0).all(axis=1)
                        if mode=="only":
                            match &= marks.drop(columns=list(combo)).le(0).all(axis=1)
                        ix = periods[match]
                        assert (g.n==len(ix)).all() and g.takeaway.notna().all()
                        assert g.period.dropna().tolist()==ix.tolist()
                        if not len(ix):
                            assert len(g)==1 and g.D_n.iat[0]==0 and pd.isna(g.D_coin.iat[0])
                            continue
                        assert g.case_takeaway.notna().all()
                        assert np.array_equal(g[dates.columns],dates.loc[ix]) and np.array_equal(g.entry,b.loc[ix].entry)
                        a = sampled[:,match.values]
                        for col,target in enumerate(list(SHOW)+["other_"+p for p in SHOW]):
                            leg,asset = (other,target[6:]) if col>=4 else (anchor,target)
                            observed = cash[leg].loc[ix,asset]
                            same(g[leg+"_"+asset+"_pct"],observed)
                            n = int(observed.count())
                            kdown = int((observed<0).sum())
                            assert (g[target+"_n"]==n).all() and (g[target+"_down"]==kdown).all()
                            if n:
                                prob = sum(comb(n,i) for i in range(n+1) if abs(n-2*i)>=abs(n-2*kdown))/2**n
                                same(g[target+"_coin"].values,np.repeat(prob,len(g)))
                                x = a[:,:,col]
                                complete = np.isfinite(x).sum(axis=1)==n
                                sign = (x<0).sum(axis=1)[complete]
                                pv = (1+np.sum(abs(sign-n/2)>=abs(kdown-n/2)))/(len(sign)+1)
                                same(g[target+"_year_shuffle"].iat[0],pv)
                                assert g[target+"_draws"].iat[0]==len(sign)
    print("OK  All 246 owner groups,",book.period.count(),"dated rows, eight returns and both chance diagnostics")


def gaps_and_neighbours(d):
    g = read("gap_events")
    assert (g.z.abs()>=1.5-1e-10).all()
    for horizon in [1,2,3,4,5,6,21]:
        k = str(horizon)
        same(g["target_"+k+"_em"]+g["hedge_"+k+"_em"],g["catch_"+k])
    good = g.dropna(subset=["end21"])
    assert good.full_days.isna().eq(good.never21==1).all()
    for part,fraction in [("half",.5),("full",1.)]:
        hit = good.dropna(subset=[part+"_days"])
        assert hit[part+"_days"].between(1,21).all()
        assert (hit[part+"_target"]+hit[part+"_hedge"]>=fraction*hit.gap-1e-8).all()
        same(hit[part+"_target_share"]+hit[part+"_hedge_share"],np.ones(len(hit)))
        same(hit[part+"_weak_share"]+hit[part+"_strong_share"],np.ones(len(hit)))
    assert read("current_gaps").asset.nunique()==19
    near = read("nearest_cases")
    stats = read("neighbours").set_index(["window","asset","requested"])
    for w,z in near[near.asset=="D"].groupby("window"):
        assert z.end.max()<CUT and len(z)==200
        assert np.diff(np.sort(d.index.get_indexer(z.entry))).min()>=10
        assert z.sort_values("rank").distance.is_monotonic_increasing
        same(z.weight,np.exp(-.5*z.distance**2))
        for n in [50,100,200]:
            x = z[z["rank"]<=n].dropna(subset=["em"])
            same(stats.at[(w,"D",n),"p"],np.average(x.em<0,weights=x.weight))
    print("OK  Gap contributions, crossings, censoring and separated neighbours")


def scoring():
    l = read("ladder")
    assert len(l)==3*19*6 and (l.draws==2000).all() and (l.as_of==CUT).all()
    assert (l.lo_first+l.hi_first<=1+1e-8).all()
    for metric in ["p","mean_em","lo_first","hi_first","median_pct","delta"]:
        assert (l[metric+"_l"]<=l[metric+"_u"]).all()
    for (w,p),g in l.groupby(["window","asset"]):
        assert list(g.stage)==STAGES[:-1]
        assert g["mask"].nunique()==1
        retained = int(g["mask"].iat[0])
        assert retained in [1,3,7,15,31]
        same(g.p.iat[-1],g.p.iat[retained.bit_length()-1])
        same(g.delta,list(np.r_[0,np.diff(g.p.iloc[:-1]),g.p.iat[-1]-g.p.iat[0]]))
    audit = read("model_audit")
    assert audit.p_error.abs().max()<2e-6 and audit.em_error.abs().max()<2e-8
    both = audit[audit.entry==CUT].merge(l,on=["window","asset","stage"],validate="1:1")
    assert len(both)==60
    same(both.p_x,both.p_y)
    same(both.mean_em_x,both.mean_em_y)
    b = read("contributions").groupby(["window","asset","stage"]).pp.sum().reset_index()
    c = b.merge(l,on=["window","asset","stage"],validate="1:1")
    same(c.pp/100,np.where(c.stage=="any",c.p-.5,c.delta))
    masks = read("rolling_gates")
    assert len(masks)==63 and (masks.last_training_exit<masks.year.astype(str)+"-01-01").all()
    assert (masks.first_test>=masks.year.astype(str)+"-01-01").all()
    forecasts = read("forecast_history")
    assert not forecasts.duplicated(["window","asset","entry"]).any()
    y = forecasts[forecasts.Y==1].copy()
    walk = read("walk")
    names = ["brier","logloss","payoff","ridge_mse","ridge_payoff"]
    for k in STAGES:
        p = y["p_"+k]
        move = y["em_"+k]
        hit = (y.em<0).astype(int)
        y["brier"] = (p-hit)**2
        y["logloss"] = -np.log(np.where(hit,p,1-p))
        y["payoff"] = (1-2*p)*y.em
        y["ridge_mse"] = (move-y.em)**2
        y["ridge_payoff"] = move.clip(-1,1)*y.em
        per = y.groupby(["window","asset"])[names].mean().reset_index()
        pooled = y.groupby(["window","entry"])[names].mean().groupby(level=0).mean().reset_index()
        pooled["asset"] = "pool"
        expected = pd.concat([per,pooled]).set_index(["window","asset"]).sort_index()
        actual = walk[(walk.family=="Y")&(walk.stage==k)].set_index(["window","asset"]).sort_index()
        assert expected.index.equals(actual.index)
        same(actual[names],expected[names])
    print("OK  Ladder, attribution, independent fits, fold cutoffs and all 420 year-end score rows")


def inference():
    a = read("placebo")
    b = read("marginal_null")
    vals = read("null_draws")
    assert (len(a),len(b),len(vals))==(300,3249,2000)
    assert (vals.seed==np.arange(261226,263226)).all()
    assert (read("null_gates").groupby("window")["count"].sum()==2000).all()
    assert (b.draws==2000).all() and (a.draws==2000).all()
    same(a.p,(a.exceed+1)/2001)
    same(b.p,np.where(b.effect.notna(),(b.exceed+2001-b.valid)/2001,1))
    # Count ties conservatively within CSV rounding.
    for r in a.itertuples():
        z = vals["_".join([r.window,r.asset,r.stage])]
        assert (z>r.gain+1e-8).sum()<=r.exceed<=(z>=r.gain-1e-8).sum()
    p = np.r_[a.p,b.p]
    i = np.argsort(p)
    raw = p[i]*len(p)/np.arange(1,len(p)+1)
    q = np.minimum.accumulate(raw[::-1])[::-1].clip(0,1)
    same(np.r_[a.q,b.q][i],q)
    g = read("grades")
    assert len(g)==228
    count = g[["pass_walk","pass_null","pass_halves"]].sum(axis=1)
    mark = np.select([count==3,count==2,g.reverse],["A","B","D"],default="C")
    assert (mark==g.grade).all()
    print("OK  2,000 null draws per rule, all 3,549 adjusted tests and 228 grades")


def delivery():
    report = (ROOT/"verdict.md").read_text()
    assert "## Thin but interesting" in report and len(report.splitlines())<=200
    assert all(report.splitlines()[:5])
    for file in [ROOT/"verdict.md",ROOT/"completeness.md",ROOT/"code"/"README.md"]:
        for link in re.findall(r'\]\(([^)]+)\)',file.read_text()):
            if "://" not in link and not link.startswith("#"):
                assert (file.parent/link.split("#")[0]).is_file(),(file,link)
    charts = list((ROOT/"charts").glob("*.png"))
    assert len(charts)==3 and all(x.stat().st_size>40000 for x in charts)
    statements = read("statements")
    assert len(statements)==228
    payload = json.loads((ROOT/"codex_research.json").read_text())
    fields = set("topic headline n base_rate caveat assets as_of grade why_rejected".split())
    assert isinstance(payload,list) and len(payload)==72
    assert len({x["topic"] for x in payload})==len(payload)
    assert all(x["grade"]=="C" for x in payload[-6:])
    for x in payload:
        assert set(x)==fields and x["grade"] in list("ABCD") and x["as_of"]==CUT
        assert isinstance(x["n"],int) and x["n"]>0 and x["assets"] and x["why_rejected"]
        assert all(v for v in x.values())
    print("OK  Report length, links, charts, statements and JSON")


if __name__=="__main__":
    identity()
    daily,panels = grids()
    thin(daily,panels)
    gaps_and_neighbours(daily)
    scoring()
    if "--core" not in sys.argv:
        inference()
        delivery()
