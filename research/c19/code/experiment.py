"""Predeclared release-year walk-forward. Run from any directory."""
from __future__ import annotations
import numpy as np
import pandas as pd

from engine import (KEY, REGIONS, PARTS, SIMPLE, BASELINES, FEATURES, STAGES, FIRST_YEAR,
                    design, calls, yearly, score, slices, predict)
from inputs import assemble, information, write, NOW

ID = ["target", "vintage", "stage", "model"]
OWN = ["threshold","side","adjustment","p_side","p_up","p_down","p_flat","band",
       "n_prior","prior_up","prior_down","prior_flat"]
DETAIL = ["release_utc", "anchor_utc", "year", "actual", "consensus", "previous", "surprise", "sd"]


def forecasts(base, data, extra=True):
    out, coef, states, terms = [], [], [], []
    for v, norms in data.items():
        fulldesign, _ = design(base, information(norms, "final"))
        for stage in STAGES:
            x, diag = design(base, information(norms, stage))
            est, fit = yearly(base, fulldesign, x)
            if stage == "final":
                coef.append(fit.assign(vintage=v))
            final = base.year == 2027
            terms.append(predict(x[final],fit[fit.year==2027],True).assign(vintage=v,stage=stage))
            states.append(pd.concat([x,diag],axis=1).assign(vintage=v,stage=stage))
            models = {m:x[m] for m in SIMPLE if m!="components" or v=="revised" or fulldesign[m].notna().any()}
            models["ridge"] = est
            if v == "first" and stage == "final":
                models.update(consensus=base.sd*0., repeat=base.lag,
                              above=base.avg_abs, below=-base.avg_abs)
            for t, b in base.groupby(level="target"):
                for model, series in models.items():
                    f = series.reindex(b.index)
                    a = calls(b, f, model)
                    if extra and model not in BASELINES:
                        own = calls(b, f, model, own=True)
                        a = a.join(own[OWN].add_prefix("own_"))
                    info = pd.concat([b[DETAIL],a,diag.reindex(b.index)],axis=1)
                    out.append(info.assign(model=model,vintage=v,stage=stage))
    p = pd.concat(out).reset_index()
    p = p.sort_values(ID + ["month"]).reset_index(drop=True)
    return (p, pd.concat(coef), pd.concat(states).reset_index(), pd.concat(terms).reset_index())


def own_scale(p):
    alt = p[~p.model.isin(BASELINES)].copy()
    for k in OWN:
        alt[k] = alt["own_"+k]
    return alt


def report(p, diagnostics=True):
    rows, reliability, breadth = [], [], []
    for keys,g in p.groupby(ID,sort=True):
        spec = dict(zip(ID,keys))
        for period, mask in slices(g.year).items():
            h = g[mask]
            rows.append(dict(**spec,period=period,**score(h)))
            if not diagnostics or period not in ("all","early","late","late_ex_20_21"):
                continue
            for band, z in h.groupby("band"):
                reliability.append(dict(**spec,period=period,band=band,n=len(z),
                                   predicted_above=z.p_up.mean(),actual_above=(z.surprise>0).mean(),
                                   predicted_below=z.p_down.mean(),actual_below=(z.surprise<0).mean(),
                                   predicted_equal=z.p_flat.mean(),actual_equal=(z.surprise==0).mean(),
                                   calls=z.side.abs().sum(),p_hit=z.p_side.mean(),
                                   hits=(z.side*z.surprise>0).sum()))
            if spec["model"] in BASELINES:
                continue
            for field in ("out","used","poll","move","equiv"):
                count = h["n_"+field] if field in ("out","used") else h[field+"_n"]
                masks = {"0-1":count<2, "2":count==2, "3":count==3, "4+":count>=4}
                if field in ("poll","move","equiv"):
                    up, down = h[field+"_up"],h[field+"_down"]
                    masks.update(split=(up>0)&(down>0),
                                 unanimous=((up==count)|(down==count))&(count>=2),
                                 with_tie=(count>=2)&(up+down<count)&((up==0)|(down==0)))
                for group, mask in masks.items():
                    if mask.any():
                        breadth.append(dict(**spec, period=period, definition=field,
                                            group=group, **score(h[mask])))
    return pd.DataFrame(rows),pd.DataFrame(reliability),pd.DataFrame(breadth)


def attribution(base,data,ref,own=False):
    """Re-estimate annually, never zero a feature on the test set alone."""
    rows = []
    for v, norm in data.items():
        obs = information(norm,"final")
        x, _ = design(base,obs)
        tests = [("input",k,x.drop(columns=k)) for k in FEATURES if x[k].notna().any()]
        tests += [("block","all_regionals",x.drop(columns=list(SIMPLE))),
                  ("block","external_surveys",x[["lag","implied"]])]
        for k in REGIONS + (PARTS if x.components.notna().any() else ()):
            tests.append(("region" if k in REGIONS else "part",k,design(base,obs,drop=k)[0]))
        for family,k,xx in tests:
            alt, _ = yearly(base,xx,xx)
            models = {"ridge":alt}
            if family in ("region","part"):
                for m in SIMPLE:
                    if xx[m].notna().any() or x[m].notna().any():
                        if family == "region" or m == "components":
                            models[m] = xx[m]
            for t,b in base.groupby(level="target"):
                if t=="S" and k=="KC" or t=="M" and k=="mfg_now" and family!="input":
                    continue
                for model, f in models.items():
                    q = ref[(ref.target==t)&(ref.vintage==v)&(ref.model==model)&(ref.stage=="final")]
                    if q.forecast.notna().sum()==0:
                        continue
                    q = q.sort_values("month").set_index(KEY)
                    z = calls(b,f.reindex(b.index),model,own=own).join(b[["year","sd","surprise"]]).reindex(q.index)
                    for period, mask in slices(q.year).items():
                        h, a = q[mask], z[mask]
                        full = score(h)
                        drop = score(a)
                        rows.append(dict(target=t,vintage=v,model=model,group=family,removed=k,period=period,
                                         changes=int((h.side!=a.side).sum()),full_calls=full["calls"],
                                         full_right=full["right"],full_gain=full["gain"],
                                         cost_of_removal=full["gain"]-drop["gain"], **drop))
    return pd.DataFrame(rows)


def compare_vintages(p):
    rows = []
    for (t,stage),g in p.groupby(["target","stage"]):
        for rev, first in [("level","level"),("news","news"),("change","change"),
                           ("components","level"),("components","components"),("ridge","ridge")]:
            if not ((g.model==first)&(g.vintage=="first")).any():
                continue
            a = g[(g.model==rev)&(g.vintage=="revised")].set_index("month")
            b = g[(g.model==first)&(g.vintage=="first")].set_index("month").reindex(a.index)
            for period, mask in slices(a.year).items():
                for scope, ok in [("all",mask),("common",mask & a.forecast.notna() & b.forecast.notna())]:
                    u,w = a[ok],b[ok]
                    rows.append(dict(target=t,stage=stage,revised=rev,first=first,period=period,dates=scope,n=len(u),
                               revised_calls=int(u.side.abs().sum()),first_calls=int(w.side.abs().sum()),
                               same_side=int((u.side*w.side>0).sum()),opposite=int((u.side*w.side<0).sum()),
                               only_rev=int(((u.side!=0)&(w.side==0)).sum()),
                               rev_hits=int((u.side*u.surprise>0).sum()),first_hits=int((w.side*w.surprise>0).sum()),
                               rev_gain=(u.surprise.abs()-(u.surprise-u.adjustment).abs()).mean(),
                               first_gain=(w.surprise.abs()-(w.surprise-w.adjustment).abs()).mean()))
    return pd.DataFrame(rows)


def main():
    base, data, region = assemble()
    pred, coefs, states, terms = forecasts(base, data)
    history = pred.copy()
    pred = pred[pred.year>=FIRST_YEAR].copy()
    p = pred[pred.surprise.notna()].copy()
    assert p.groupby(ID).size().eq(204).all()
    write(pred,"predictions")
    write(history.loc[(history.year<FIRST_YEAR)&history.forecast.notna(), ID+["month","year","forecast"]],"warmup")
    write(coefs,"annual_fits")
    write(states,"features")
    write(base.reset_index(),"target_history")
    write(terms,"today_contributions")
    metrics, calibration, breadth = report(p)
    write(metrics,"scores")
    write(calibration,"calibration")
    write(breadth,"breadth")
    secondary = own_scale(p)
    for a,name in zip(report(secondary),("own_sd","own_calibration","own_breadth")):
        write(a,name)
    write(compare_vintages(p),"vintages")
    write(attribution(base,data,p),"ablation")
    write(attribution(base,data,secondary,own=True),"own_ablation")
    # Lock alternative 2014 vendor convention before looking at any results.
    other, books, _ = assemble(original=True, region=region, audit_files=False)
    raw, *_ = forecasts(other, books, extra=False)
    a = raw[(raw.stage=="final") & (raw.year>=FIRST_YEAR) & raw.surprise.notna()]
    write(report(a, False)[0],"as_archived")
    from chance import inference
    inference(p, states)
    from live import export_today, export_own
    export_today(base,data,history,coefs)
    alternate = own_scale(history)
    export_own(alternate)
    from early import dated, early_tables
    dated(base,data,coefs,history)
    early_tables(data,alternate,"own_early_history")
    from context import contextual
    contextual(base)


if __name__ == "__main__":
    main()
