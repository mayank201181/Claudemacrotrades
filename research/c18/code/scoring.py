"""Walk-forward losses, yearly uncertainty and full-search placebo engine."""
import argparse
from hashlib import sha256
from dataclasses import replace
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from acquire import END, TABLES, ROOT
from design import ASSETS, SHOW, FLAGS, RULES, NDRAW, NBOOT, SEED, writezip
from feeds import table
from panel import make, boundaries, ladder, year_weights
import engine as model

WORK = ROOT / ".work"
STAGES = model.NAMES+["selected","online"]
METRICS = ["brier","logloss","payoff","ridge_mse","ridge_payoff"]
ORIENT = np.array([-1.,-1.,1.,-1.,1.])


def causal_gate(p,pred):
    """Re-screen on realised, previously scored folds only. No January labels in a January fit."""
    output = np.full(pred.shape[:2]+(2,),np.nan)
    masks = []
    for j, (start,nfit,a,b) in enumerate(p.folds):
        mask = 1
        if j:
            prior = p.folds[:j].copy()
            prior[:,3] = np.minimum(prior[:,3],nfit)
            prev = pred.copy()
            prev[nfit:] = np.nan
            history = model.stats(p.x,p.y,prev)
            if np.isfinite(history[0,0,0]):
                mask,_ = model.select(p.x,p.own,p.group,p.y,model.aggregate(p.y,p.group),prior,history)
        masks.append(dict(window=p.rule,year=p.a.iat[a].year,mask=mask,
                          last_training_exit=p.clock.end.iat[nfit-1],first_test=p.a.iat[a]))
        q = replace(p,folds=p.folds[j:j+1])
        output[a:b] = q.walk(mask)[a:b,:,-1]
    return output,masks


def resample(v,years):
    w = year_weights(years,NBOOT)
    w /= w.sum(axis=1)[:,None]
    avg = (w@v.reshape(len(v),-1)).reshape(NBOOT,*v.shape[1:])
    return np.quantile(avg,[.025,.975],axis=0)


def walk_rows(p,pred,mask):
    selected = p.walk(mask)[:,:,-1]
    online,masks = causal_gate(p,pred)
    all_pred = np.concatenate([pred,selected[:,:,None,:],online[:,:,None,:]],axis=2)
    prob,move = all_pred[...,0],all_pred[...,1]
    binary,ret = p.y[:,:,0,None],p.y[:,:,1,None]
    loss = np.stack([(prob-binary)**2, -np.log(np.where(binary==1,prob,1-prob)),
                     (1-2*prob)*ret,(move-ret)**2,np.clip(move,-1,1)*ret],axis=-1)
    loss[~np.isfinite(p.y[:,:,0])] = np.nan
    counts = np.sum(np.isfinite(loss[:,:,0,0]),axis=1)
    pooled = np.nansum(loss,axis=1)/np.where(counts>0,counts,np.nan)[:,None,None]
    scores,forecasts = [],[]
    for j,name in enumerate(p.names+["pool"]):
        v = pooled if name=="pool" else loss[:,j]
        ok = np.isfinite(v[:,0,0])
        if name!="pool":
            z = p.clock.loc[ok,["entry","end","M","Q","Y"]].copy()
            z["window"],z["asset"] = p.rule,name
            z["em"] = p.y[ok,j,1]
            for k,stage in enumerate(STAGES):
                z["p_"+stage] = prob[ok,j,k]
                z["em_"+stage] = move[ok,j,k]
            forecasts.append(z)
        for fam in ["all","M","Q","Y"]:
            take = ok if fam=="all" else ok&(p.clock[fam].values==1)
            if not take.any():
                continue
            yrs = p.a.dt.year.values[take]
            v0 = v[take]
            gain = ORIENT*(v0-v0[:,[0,0,1,2,3,0,0]])
            lvl = v0.mean(axis=0)
            inc = gain.mean(axis=0)
            ci = resample(gain,yrs)
            raw_ci = resample(v0,yrs)
            for k,stage in enumerate(STAGES):
                row = dict(window=p.rule,asset=name,family=fam,stage=stage,n=int(take.sum()),
                           years=len(np.unique(yrs)),predecessor=STAGES[k-1] if 1<=k<=4 else "any",
                           retained=bool(mask&(1<<k)) if k<5 else True)
                for l,m in enumerate(METRICS):
                    row[m],row[m+"_gain"] = lvl[k,l],inc[k,l]
                    row[m+"_gain_l"],row[m+"_gain_u"] = ci[:,k,l]
                    row[m+"_l"],row[m+"_u"] = raw_ci[:,k,l]
                for label,sub in [("early",yrs<=2014),("late",yrs>=2015)]:
                    row[label+"_n"] = int(sub.sum())
                    if sub.any():
                        for metric,mean in zip(METRICS,gain[sub,k].mean(axis=0)):
                            row[label+"_"+metric] = mean
                scores.append(row)
    return pd.DataFrame(scores),pd.concat(forecasts,ignore_index=True),masks


def walk_all():
    scores,inputs,masks = [],[],[]
    for w in RULES:
        p = make(w)
        pred,stats,mask,kept = p.search()
        print(w,"kept",mask,flush=True)
        s,f,m = walk_rows(p,pred,mask)
        for j,name in enumerate(p.names+["pool"]):
            g = s[(s.asset==name)&(s.family=="Y")]
            assert np.allclose(g.brier.values[:5],stats[j,:,0],equal_nan=True)
            assert np.isclose(g.brier.values[5],kept[j,0],equal_nan=True)
        scores.append(s)
        inputs.append(f)
        masks.extend(m)
    table("walk",pd.concat(scores))
    writezip(pd.concat(inputs),"forecast_history")
    table("rolling_gates",masks)


def current():
    saved,tests = [],[]
    for w in RULES:
        p = make(w)
        _,_,mask,_ = p.search()
        print(w,"full ladder",flush=True)
        s = ladder(p,mask)
        saved.append(s)
        for v in ["ma40","ma100","q40","q60"]:
            q = replace(p,x=make(w,variant=v).x)
            result = q.walk()
            loss = model.stats(q.x,q.y,result)
            t = ladder(q,mask,0,variant=v,focus=SHOW)
            for row in t.itertuples():
                j = q.names.index(row.asset)
                tests.append(dict(window=w,asset=row.asset,change=v,stage=row.stage,p=row.p,
                                  median_pct=row.median_pct,
                                  brier=loss[j,model.NAMES.index(row.stage),0] if row.stage in model.NAMES else np.nan))
        # Best D years according to the calendar direction, applied jointly.
        actual = p.frame[(p.frame.asset=="D")&(p.frame.Y==1)&(p.frame.entry.dt.year>=2005)]
        drop = actual.sort_values("em",ascending=w!="W2").entry.dt.year.head(2).tolist()
        t = ladder(p,mask,0,remove=drop,focus=SHOW)
        for row in t.itertuples():
            tests.append(dict(window=w,asset=row.asset,change="remove "+" ".join(map(str,drop)),
                              stage=row.stage,p=row.p,median_pct=row.median_pct))
    table("ladder",pd.concat(saved))
    table("sensitivity",tests)


def nulls(w,n=NDRAW,chunk=50):
    p = make(w)
    starts,ends = boundaries(p.a)
    t0 = time.monotonic()
    # A warm cache is valid only for these exact inputs, folds and engine.
    key = sha256(Path(model.__file__).read_bytes())
    for obj in (p.x,p.own,p.group,p.y,p.folds,starts,ends):
        key.update(obj.tobytes())
    key.update(str(SEED).encode())
    cache = WORK / ("replications_"+key.hexdigest()[:18])
    cache.mkdir(exist_ok=True,parents=True)
    output = []
    for i in range(0,n,chunk):
        file = cache / f"rep_{w}_{i}_{min(i+chunk,n)}.npz"
        if not file.exists():
            seeds = SEED+np.arange(i,min(i+chunk,n),dtype=np.int64)
            v,masks = model.placebos(p.x,p.own,p.group,p.y,p.folds,starts,ends,seeds)
            tmp = file.with_suffix(".building.npz")
            np.savez(tmp,v=v,masks=masks)
            tmp.replace(file)
        stored = np.load(file)
        output.append((stored["v"],stored["masks"]))
        print(w,i+len(stored["masks"]),"of",n,"at",round(time.monotonic()-t0,1),"seconds",flush=True)
    return np.concatenate([q[0] for q in output]),np.concatenate([q[1] for q in output])


def inference():
    tests,distributions,search = [],[],[]
    for w in RULES:
        p = make(w)
        _,s,mask,kept = p.search()
        v,m = nulls(w)
        assert len(v)==NDRAW
        for tag in np.unique(m):
            search.append(dict(window=w,selected_mask=tag,count=int((m==tag).sum()),observed=mask))
        gains = np.column_stack([s[:,:4,0]-s[:,1:,0],s[:,0,0]-kept[:,0]])
        for j,name in enumerate(p.names+["pool"]):
            for k,stage in enumerate(model.NAMES[1:]+["selected"]):
                tests.append(dict(window=w,asset=name,stage=stage,gain=gains[j,k]))
                distributions.append(v[:,j,k])
    a = pd.DataFrame(tests)
    null = np.column_stack(distributions)
    good = np.isfinite(null)
    count = good.sum(axis=0)
    a["draws"] = count
    a["exceed"] = (null>=a.gain.values[None]-1e-13).sum(axis=0)
    a["p"] = (a.exceed+1)/(count+1)
    a.loc[(count<NDRAW)|a.gain.isna(),"p"] = 1.
    a["null_mean"] = np.nanmean(null,axis=0)
    a["null_sd"] = np.nanstd(null,axis=0)
    maximum = np.nanmax(null,axis=1)
    a["search_p"] = ((maximum[:,None]>=a.gain.values[None]-1e-13).sum(axis=0)+1)/(NDRAW+1)
    a["q_blocks"] = false_discovery_control(a.p.values)
    a["q"] = a.q_blocks
    scan_file = TABLES/"marginal_null.csv"
    if scan_file.exists():
        scan = pd.read_csv(scan_file)
        adj = false_discovery_control(np.r_[a.p,scan.p])
        a["q"] = adj[:len(a)]
        scan["q"] = adj[len(a):]
        table("marginal_null",scan)
    table("placebo",a)
    table("null_gates",search)
    # Compact, exact distribution of every scored forecast gain.
    frame = pd.DataFrame(null,columns=a.window+"_"+a.asset+"_"+a.stage)
    frame.insert(0,"seed",SEED+np.arange(len(frame)))
    writezip(frame,"null_draws")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step",choices=["walk","current","nulls","inference"])
    parser.add_argument("--window",choices=RULES)
    parser.add_argument("--n",type=int,default=NDRAW)
    parser.add_argument("--chunk",type=int,default=50)
    args = parser.parse_args()
    if args.step=="walk":
        walk_all()
    elif args.step=="current":
        current()
    elif args.step=="inference":
        inference()
    else:
        for w in ([args.window] if args.window else RULES):
            nulls(w,args.n,args.chunk)
