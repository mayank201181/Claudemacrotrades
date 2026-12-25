"""Check the distributable C08 addendum from a clean checkout, without any raw panels."""
from __future__ import annotations

import base64
import gzip
import json
import re
import zipfile

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import false_discovery_control

from export_joint import ARCHIVE, PACKED, ROOT, SOURCES, TARGETS, TWINS, digest, restore
from joint_freeze import verify_v2, OPEN, V2
from snapshots import DRAWS, END, STUDY


def table(name):
    return pd.read_csv(ROOT/(name+".csv"),float_precision="round_trip",low_memory=False,
                       keep_default_na=False,na_values=[""])


def close(a,b,tol=1e-9):
    np.testing.assert_allclose(a,b,atol=tol,rtol=0,equal_nan=True)


def receipts():
    m=verify_v2(public=True)
    opened=json.loads(OPEN.read_text())
    rec=json.loads((ROOT/"first_run_v2.json").read_text())
    assert digest(V2)==opened["manifest_sha256"]==rec["manifest_sha256"]
    assert m["sealed_utc"]<opened["opened_utc"]==rec["opened_utc"]<rec["first_file_mtime_utc"]
    assert rec["desk_release_audit"]["cells"]==25 and rec["desk_release_audit"]["decisions"]>0
    check=table("joint_replays")
    assert set(check.grid)==set(rec["runs"]) and check.grid.is_unique and check.check.eq("PASS").all()
    for r in check.itertuples():
        assert rec["runs"][r.grid]["sha256"]==r.original_sha256==r.replay_sha256
        assert rec["runs"][r.grid]["mtime_utc"]>=rec["first_file_mtime_utc"]
    rep=table("joint_replication")
    red=table("joint_redteam")
    assert len(rep)==25 and rep.check.eq("PASS").all()
    assert red.result.eq("PASS").all() and red.check.is_unique
    spec=json.loads((ROOT/"joint_tables.json").read_text())
    assert spec["v1_screen"]==digest(ROOT/"joint_v1_screen.csv.xz")
    files={"__main__.py":"export_joint.py", **{p:p for p in
        ("manifest_v2.json","joint_tables.json","definitions_v2.md")}}
    with zipfile.ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        expected=set(files)|{"README.txt"}|{k+".csv" for k in PACKED}|set(SOURCES.values())
        assert len(z.namelist())==len(expected) and set(z.namelist())==expected
        for member,local in files.items():
            assert z.read(member)==(ROOT/local).read_bytes()
    assert set(spec["tables"])==set(TARGETS)
    restore()
    for name,info in spec["tables"].items():
        assert (ROOT/(name+".csv")).stat().st_size==info["bytes"]
        assert sum(spec["facts"][s]["rows"] for s in TARGETS[name])==info["rows"]
    print(f"PASS · archive, frozen protocol, {len(rep)} replicated rows and {len(red)} challenges")
    return spec


def count_rates(d, n, a, b, j, suffix):
    assert n.dropna().ge(0).all()
    valid=n.gt(0)
    assert not (valid & ((j>a)|(j>b)|(a+b-j>n)|(j<0))).any()
    size=n.where(valid)
    close(d["J_"+suffix],j/size)
    close(d["I_"+suffix],(a/size)*(b/size))
    close(d["X_"+suffix],(j/size)-(a/size)*(b/size))


def arithmetic(name,d):
    assert d.status.eq(STUDY).all() and set(d.tenor)=={21,63}
    for k in ("dir_a","dir_b"):
        assert d[k].dropna().isin([-1,1]).all()
    for k in ("placebo_pctl","placebo_x_pctl"):
        if k in d:
            assert d[k].dropna().between(0,100).all()
    for s in ("full","ref","cond"):
        assert d["J_"+s].dropna().between(0,1).all() and d["I_"+s].dropna().between(0,1).all()
        close(d["J_"+s]-d["I_"+s],d["X_"+s])
    close(d.J_cond-d.J_ref,d.dJ)
    close(d.I_cond-d.I_ref,d.legs_pp/100)
    close(d.X_cond-d.X_ref,d.correl_pp/100)
    close(100*d.dJ,d.legs_pp+d.correl_pp,2e-8)
    if name!="paths":
        for k,n in (("full",d.n_full),("cond",d.n_windows)):
            count_rates(d,n,d["a_"+k],d["b_"+k],d["j_"+k],k)
        assert not (d.neff.notna() & (d.j_cond.eq(0)|d.j_cond.eq(d.n_windows))).any()
    if name=="tail":
        close(d.n_ref,d.n_full-d.n_windows)
        count_rates(d,d.n_ref,d.a_full-d.a_cond,d.b_full-d.b_cond,d.j_full-d.j_cond,"ref")
        assert d.n_eligible_cond.le(d.n_windows).all() and d.n_eligible_ref.le(d.n_ref).all()
    elif name!="recovery":
        for k in ("J","I","X","n","neff"):
            close(d[k+"_ref"],d[k+"_full"])
    for name_of_rate in ("joint","correl"):
        a,b=d[name_of_rate+"_lo"],d[name_of_rate+"_hi"]
        assert (a.isna()==b.isna()).all() and not (a>b).any()
    for k in ("neff","neff_full","neff_ref"):
        assert d[k].dropna().gt(0).all()


def original(name,d):
    parent=table(TWINS[name])
    ids=d.rho_id.to_numpy(int)
    assert set(ids)==set(parent.index)
    for k in parent.columns:
        col="rho_"+k if "rho_"+k in d else k
        expected=parent[k].to_numpy()[ids]
        if pd.api.types.is_numeric_dtype(parent[k]):
            close(d[col].to_numpy(float),expected,0)
        else:
            assert (d[col].fillna("").to_numpy()==parent[k].fillna("").to_numpy()[ids]).all(),(name,k)
    unique=["rho_id","tenor"]
    if name=="desk":
        assert set(d.arm)=={"excess","legs"} and len(d)==4*len(parent)
        assert not d.duplicated(unique+["arm"]).any()
        assert d.n_plus.le(d.n).all() and d.n_plus_hit.le(d.n_hit).all()
        close(d.precision_plus,d.n_plus_hit/d.n_plus.replace(0,np.nan))
        assert d.loc[d.n_plus.gt(0),"asof"].notna().all()
        for arm,metric,other in (("excess","correl_pp","legs_pp"),("legs","legs_pp","correl_pp")):
            y=d[d.arm.eq(arm)&d.n_plus.gt(0)]
            assert (y[metric]>y[other].abs()-1e-12).all() and y.dJ.gt(0).all()
        return
    key=unique+["dir_a","dir_b"]
    assert d.dir_a.notna().all() and d.dir_b.notna().all()
    if name=="regime":
        assert not d.duplicated(key).any() and len(d)==8*len(parent)
        assert d.loc[d.n_windows.gt(0),"n_null"].eq(DRAWS).all()
        assert d.groupby(unique+["dir_a"]).strike_b.nunique(dropna=False).eq(1).all()
        fixed=d.n_windows.eq(d.n_full)&d.n_full.gt(0)
        assert (d.loc[fixed,["p","p_j"]]==1).all().all()
    else:
        assert not d.duplicated(key+["event_window"]).any()
        tail=parent.window.isin(["lo10","lo20","hi80","hi90"])
        np.testing.assert_array_equal(np.bincount(ids),np.where(tail,20,8))
        cases=tail.to_numpy()[ids]
        assert (d.dir_a[cases]==d.dir_b[cases]).all()
        assert d.event_window[~cases].eq(d.window[~cases]).all()


def recovery(d):
    old=table("stabilisation")
    assert not d.duplicated(["pair","equity","tenor","comparison"]).any()
    close(d.n_windows,d.n_raw-d.n_no_phase-d.n_overlap-d.n_unmatched)
    assert d.loc[d.n_windows.lt(5),"p"].isna().all()
    assert d.loc[d.comparison.eq("joint"),"n_windows"].max()<=2
    assert d.loc[d.comparison.eq("joint_vs_unstretched"),"n_windows"].eq(0).all()
    assert d.dir_a.eq(1).all()
    np.testing.assert_array_equal(d.dir_b,np.where(d.pair.str.endswith("USD"),1,-1))
    for s in old.sessions.unique():
        x=old.iloc[d[f"v1_id_{s}"].astype(int)]
        assert x.sessions.eq(s).all()
        for k in ["pair","equity","comparison","economy","fx_economy","scope"]:
            np.testing.assert_array_equal(x[k],d[k])


def gallery(d):
    root=ROOT/"charts/joint"
    pics=list(root.glob("*.png"))
    assert len(pics)==4
    for p in pics:
        with Image.open(p) as im:
            assert im.format=="PNG" and min(im.size)>300
            im.verify()
    html=(root/"paths.html").read_text()
    assert "fetch(" not in html and "https:" not in html
    raw=gzip.decompress(base64.b64decode(re.search(r"atob\('([^']+)'\)",html)[1]))
    head,stream=raw.split(b"\n",1)
    header=json.loads(head)
    assert header["end"]==str(END.date())
    np.testing.assert_array_equal(d.path_id,np.arange(len(d)))
    assert len(header["labels"])*4==len(d)
    sel=d[d.J_cond.notna()]
    assert len(header["meta"])==len(sel)
    for r,group in zip(d.iloc[::4].itertuples(),header["labels"]):
        assert group[:3]==[r.pair,r.driver_instrument,r.tenor] and len(group[5])==r.n_events
    # Decode the two matched series and rederive J and X from the unduplicated
    # event counts. Calendar arithmetic is repeated independently of the viewer.
    length=len(sel)*13*2*2
    planes=np.frombuffer(stream[:length],dtype=np.uint8).reshape(2,-1)
    control=np.ascontiguousarray(planes.T).view("<i2").reshape(2,len(sel),13)
    points=np.frombuffer(stream[length:],dtype=np.uint8).reshape(11,header["points"])
    points=points.cumsum(axis=1,dtype=np.uint8).T.astype(int)
    origin=pd.Timestamp(header["origin"])
    dates=pd.date_range(origin,END)
    valid=pd.concat([table("events/"+name) for name in ("policy","equity","fx")],ignore_index=True)
    key=["economy","family","instrument","event","date"]
    registry=valid.set_index(key).known.to_dict()
    ledger=[]
    codes={}
    for r,g in zip(d.iloc[::4].itertuples(),header["labels"]):
        j=codes.setdefault((r.pair,r.driver,r.tenor),len(codes))
        assert len(g[5])==len(g[14])
        for when,known in zip(g[5],g[14]):
            tag=(r.economy,r.family,r.instrument,r.event,str(dates[when].date()))
            assert registry[tag]==str(dates[known].date())
            ledger.append((j,when))
    ids,days=np.array(ledger).T
    offset=np.column_stack([((dates[days]+pd.DateOffset(months=i))-origin).days for i in range(-6,7)])
    keys=ids[:,None]*len(dates)+offset
    unique,index=np.unique(keys.ravel(),return_inverse=True)
    assert len(unique)==len(points)
    data=points[index].reshape(*keys.shape,11)
    n=data[:,:,0]
    sizes=np.array([len(g[5]) for g in header["labels"] if g[5]])
    starts=np.r_[0,np.cumsum(sizes)[:-1]]
    assert np.all(n>0)
    close(np.add.reduceat(n[:,0],starts),sel.n_windows_full.iloc[::4],0)
    close(np.add.reduceat(n[:,6],starts),sel.n_windows.iloc[::4],0)
    values=np.zeros((4,len(sel),13))
    for side,(ka,kb,kj) in enumerate([(1,2,3),(1,4,5),(6,7,8),(6,9,10)]):
        a,b,j=(data[:,:,k] for k in (ka,kb,kj))
        assert ((j<=a)&(j<=b)&(a+b-j<=n)).all()
        for col,v in enumerate((j/n,(j*n-a*b)/n**2)):
            values[col,side::4,:]=np.add.reduceat(v,starts,axis=0)/sizes[:,None]
    values[2:]=control.cumsum(axis=2)/header["units"]
    tol=.5/header["units"]+1e-9
    for i,measure in enumerate(["J","X"]):
        close(values[i,:,0],sel[measure+"_full"])
        close(values[i,:,6],sel[measure+"_cond"])
        close(values[i+2,:,6]-values[i+2,:,0],sel["placebo_d"+measure],2*tol+5e-6)
    demo=table("joint_path_events")
    assert set(demo.path_id)=={i for title,i in header["examples"]}
    assert demo.known.ge(demo.date).all()
    assert demo.groupby(["path_id","date"]).offset_month.nunique().eq(13).all()
    for i,group in demo.groupby("path_id"):
        dated=group.groupby("offset_month")[["J","X","matched_mean_J","matched_mean_X"]].mean()
        close(dated.to_numpy().T,values[:,sel.path_id.to_numpy()==i,:].squeeze(axis=1),tol+1e-7)
    print(f"PASS · {len(ledger):,} event memberships, {len(points):,} unique cutoffs, {values.size:,} chart values")


def screen(slots):
    summary=table("joint_screen")
    p,q,bh=[],[],[]
    for r in summary.itertuples():
        frame=slots.pop((r.grid,r.statistic))
        assert len(frame)==r.cells and frame.p.count()==r.tested and frame.bh10.sum()==r.bh10
        assert frame.p.lt(.05).sum()==r.p_below_05
        p.append(frame.p.fillna(1).to_numpy())
        q.append(frame.q.to_numpy())
        bh.append(frame.bh10.to_numpy())
    assert not slots
    chk=false_discovery_control(np.concatenate(p),method="bh")
    close(chk,np.concatenate(q),1e-8)
    np.testing.assert_array_equal(chk<=.10,np.concatenate(bh))
    print(f"PASS · independently adjusted {len(chk):,} slots from exported p values, {sum(chk<=.10):,} flags")


def main():
    if not __debug__:
        raise RuntimeError("Run without Python -O")
    info=receipts()
    v1=pd.read_csv(ROOT/"joint_v1_screen.csv.xz",float_precision="round_trip")
    slots={}
    for key,g in v1.groupby("grid"):
        np.testing.assert_array_equal(g.rho_id,np.arange(len(g)))
        close(g.p,table(key).p,6e-8)
        slots[key,"v1"]=g
    primary={"regime":"X","tail":"X","paths":"change_X","desk":"precision","recovery":"J"}
    for grid,sections in TARGETS.items():
        d=table(grid)
        assert set(d.group)==set(sections)
        for name in sections:
            part=d if len(sections)==1 else d[d.group==name]
            assert len(part)==info["facts"][name]["rows"]
            arithmetic(name,part)
            if name in TWINS:
                original(name,part)
            elif name=="recovery":
                recovery(part)
            else:
                gallery(part)
            slots[name,primary[name]]=part[["p","q","bh10"]].copy()
            if "p_j" in part:
                slots[name,"J"]=part[["p_j","q_j","bh10_j"]].rename(columns=lambda k:k[:-2])
            print(f"PASS · {name} · {len(part):,} rows, keys, counts and attribution")
        del part,d
    screen(slots)
    assert "## Joint hit rate vs rho: where they disagree" in (ROOT/"study.md").read_text()


if __name__=="__main__":
    main()
