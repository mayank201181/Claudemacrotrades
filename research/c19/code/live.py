"""Build offline state and solve exact one-variable boundaries for the update CSV."""
import json

import numpy as np
import pandas as pd

from engine import KEY, PARTS, REGIONS, PRIOR_MASS, SIMPLE, BASELINES, FIRST_YEAR, bin_id, design, predict, standardise
from inputs import ASOF, NOW, TABLES, ROOT, write, public, MFB


def calibration(history):
    levels = []
    hist = history[~history.model.isin(BASELINES) & history.surprise.notna()]
    for (t,v,s,m),g in hist.groupby(["target","vintage","stage","model"]):
        for band in [-2,-1,0,1,2]:
            h = g[g.band == band]
            o = h[h.year>=FIRST_YEAR]
            row = dict(target=t,vintage=v,stage=s,model=m,band=band,n_prior=len(h),oos_n=len(o))
            for suffix,side in (("up",1),("flat",0),("down",-1)):
                prior = np.sign(g.surprise).eq(side).mean()
                count = np.sign(h.surprise).eq(side).sum()
                row["p_"+suffix] = (count+PRIOR_MASS*prior)/(len(h)+PRIOR_MASS)
                row["oos_"+suffix] = np.sign(o.surprise).eq(side).sum()
            levels.append(row)
    return pd.DataFrame(levels)


def state(base,data,history):
    targets = base.reset_index().query("month == @NOW").copy()
    frames = []
    for v,norm in data.items():
        h = norm.reset_index()
        h = h[(h.month==NOW) & h.utc.notna()].copy()
        h = h[(h.key.isin([*REGIONS,"chicago","flash","mfg_now"])) |
              ((h.actual_n > 0) | h.actual.notna())]
        # New Dallas M report may include all five components on the same date.
        h = h[~((h.key == "mfg_now") & (h.target == "M"))]
        frames.append(h.assign(vintage=v))
    frame = pd.concat(frames,ignore_index=True)
    # The revenue or activity headline is also the activity component.
    duplicate = (frame.target=="S") & frame.key.isin(["NY.production","RIC.production","DAL.production"])
    table = frame[(frame.key!="mfg_now")&~duplicate].drop_duplicates(["target","key"]).copy()
    # Common fields must use the first-print input, even in a vintage comparison.
    table = table[["target","key","utc","actual","consensus","source","vintage"]]
    for t in targets.itertuples():
        table.loc[len(table)+10000] = [t.target,"ISM",t.release_utc,np.nan,t.consensus,t.source,"target"]
    table.loc[table.key=="chicago","target"] = "both"
    table = table.drop_duplicates(["target","key"]).sort_values(["utc","target","key"])
    table = table.rename(columns={"utc":"release_utc"}).reset_index(drop=True)
    assert not table.duplicated(["target","key"]).any()
    vendor = {r["id"]:r["forecast"] for r in json.loads(public("mfb_dec.json"))["events"]}
    table["vendor_reference"] = np.nan
    for j, r in table.iterrows():
        code = ("S" if r.target=="S" else "") + r.key
        if code in MFB and code!="RIC":
            table.at[j,"vendor_reference"] = float(vendor[MFB[code]])
    table.to_csv(ROOT/"inputs.csv",index=False,float_format="%.10g")
    for name, f in [("live_targets",targets),("live_state",frame),("live_bands",calibration(history))]:
        write(f,name)
    return table


def load_state():
    return tuple(pd.read_csv(TABLES / (k+".csv")) for k in
                 ["live_targets","live_state","live_bands","annual_fits"])


def calculate(entered, saved, cutoff=ASOF, scenario=False, details=False):
    targets, state_frame, bands, annual = saved
    table = entered.copy()
    template = state_frame[["target","key","utc"]].copy()
    template = template[~((template.target=="S") & template.key.isin(
        ["mfg_now","NY.production","RIC.production","DAL.production"]))]
    template.loc[template.key=="chicago","target"] = "both"
    template = pd.concat([template.rename(columns={"utc":"release_utc"}),
                          targets[["target","release_utc"]].assign(key="ISM")],
                         ignore_index=True).drop_duplicates().assign(actual=np.nan,consensus=np.nan)
    for frame in (template,table):
        if not {"target","key","release_utc","actual","consensus"}.issubset(frame.columns):
            raise ValueError("Missing CSV fields")
        frame["release_utc"] = pd.to_datetime(frame.release_utc,utc=True,format="mixed")
        frame.set_index(["target","key"],inplace=True,verify_integrity=True)
    if set(table.index)!=set(template.index):
        raise ValueError("Expected one row per template target/key")
    template = template.reindex(table.index)
    if not table.release_utc.equals(template.release_utc):
        raise ValueError("The pinned event clocks must match inputs.csv")
    for k in ["actual","consensus"]:
        table[k] = pd.to_numeric(table[k],errors="raise")
        if np.isinf(table[k]).any():
            raise ValueError("Non-finite input")
    if not scenario and cutoff < ASOF:
        raise ValueError("This snapshot starts at 2026-12-26 03:45 UTC")
    if not scenario and ((table.release_utc > cutoff)&table.actual.notna()).any():
        raise ValueError("A future actual was supplied. Use --scenario only for hypothetical prints.")
    targets = targets.copy().set_index(KEY)
    targets["release_utc"] = pd.to_datetime(targets.release_utc,utc=True)
    for t in ("M","S"):
        poll = table.at[(t,"ISM"),"consensus"]
        if not np.isfinite(poll):
            raise ValueError("Enter both ISM polls")
        targets.loc[(t,NOW),"consensus"] = poll
    annual = annual[annual.year==2027]
    rows, contributions, inputs = [], [], []
    for v,raw in state_frame.groupby("vintage"):
        x = raw.copy()
        link = [("M","ISM") if r.key=="mfg_now" else ("both","chicago")
                if r.key=="chicago" else ("S",r.key.split(".")[0])
                if r.target=="S" and r.key in ("NY.production","RIC.production","DAL.production")
                else (r.target,r.key) for r in x.itertuples()]
        mapped = table.reindex(pd.MultiIndex.from_tuples(link,names=["target","key"]))
        for k in ("actual","consensus"):
            x[k] = mapped[k].to_numpy()
        x.loc[x.key.str.contains(".",regex=False), "consensus"] = np.nan
        x["utc"] = mapped.release_utc.to_numpy()
        x["release_utc"] = pd.to_datetime(x.release_utc,utc=True)
        x.loc[~x.utc.lt(x.release_utc),"actual"] = np.nan
        x["news_actual"] = x.actual
        x = standardise(x).set_index(KEY+["key"])
        matrix, diag = design(targets,x)
        fit = annual[annual.vintage==v]
        matrix["ridge"] = predict(matrix,fit)
        if details:
            parts = predict(matrix,fit,True).reset_index()
            contributions.append(parts.assign(vintage=v))
            obs = x.join(targets[["level_mean","level_sd"]])
            obs["ism_equivalent"] = obs.level_mean + obs.level_sd*obs.actual_z
            obs["status"] = np.where(obs.actual.notna(),"out",np.where(obs.utc<=cutoff,"missing","due"))
            inputs.append(obs.reset_index())
        for (t,month),record in matrix.iterrows():
            updated = any(pd.notna(table.at[addr,"actual"]) for addr in
                          [(t,"DAL"),("both","chicago")]+([("M","ISM")] if t=="S" else []))
            stage = "final" if updated else "snapshot"
            # Once a target has printed, never let later data update its forecast.
            known = pd.notna(table.at[(t,"ISM"),"actual"])
            b = targets.loc[(t,month)]
            for name in ["ridge",*SIMPLE]:
                f = record[name]
                if name=="components" and v=="first" and not (bands.model.eq(name)&bands.vintage.eq(v)).any():
                    continue
                side = int(np.sign(f)) if abs(f)>.5*b.sd else 0
                band = bin_id(pd.Series([f]),b.sd)[0]
                choice = bands[(bands.target==t)&(bands.vintage==v)&(bands.stage==stage)&
                               (bands.model==name)&(bands.band==band)]
                extra = {} if choice.empty else choice.iloc[0][["p_up","p_down","p_flat","oos_n",
                                    "oos_up","oos_down","oos_flat","n_prior"]].to_dict()
                rows.append(dict(target=t,vintage=v,model=name,stage=stage,printed=known,
                                 consensus=b.consensus,forecast=f,threshold=.5*b.sd,side=side,
                                 adjusted=b.consensus+(f if side else 0.),band=band,**extra))
    result = pd.DataFrame(rows)
    return (result,pd.concat(inputs),pd.concat(contributions)) if details else result


def boundaries(table,saved):
    """An observed value changes both coverage and the divisor. Condition on
    coverage first, then exploit linearity conditional on that basket.
    """
    i = table.set_index(["target","key"])
    result = []
    ref = i.consensus.fillna(i.vendor_reference)
    for t in ("M","S"):
        pending = [(t,"DAL"),("both","chicago")] + ([("M","ISM")] if t=="S" else [])
        for mode in ("only","others_at_reference"):
            for address in [*pending,(t,"ISM")]:
                case = i.copy()
                if mode=="others_at_reference":
                    for item in pending:
                        case.at[item,"actual"] = ref.at[item]
                field = "consensus" if address==(t,"ISM") else "actual"
                initial = ref.at[address]
                case.at[address,field] = initial
                a = calculate(case.reset_index(),saved,scenario=True)
                case.at[address,field] = initial+1
                b = calculate(case.reset_index(),saved,scenario=True)
                for j,h in a[a.target==t].iterrows():
                    slope = b.at[j,"forecast"] - h.forecast
                    if not np.isfinite(slope) or abs(slope)<1.e-10:
                        continue
                    result.append(dict(target=t,vintage=h.vintage,model=h.model,basket=mode,
                                input=address[0]+"."+address[1]+"."+field,reference=initial,at_reference=h.forecast,
                                reference_type="vendor" if pd.isna(i.at[address,"consensus"]) else "poll",
                                slope=slope,threshold=h.threshold,
                                below_boundary=initial+(-h.threshold-h.forecast)/slope,
                                above_boundary=initial+(h.threshold-h.forecast)/slope))
    return pd.DataFrame(result)


def export_today(base,data,history,coefs):
    table = state(base,data,history)
    saved = load_state()
    current,inputs,terms = calculate(table,saved,details=True)
    write(current,"today")
    inputs = inputs.merge(table[["target","key","vendor_reference"]],on=["target","key"],how="left")
    write(inputs[["target","vintage","key","status","utc","source","actual","consensus","vendor_reference","news",
                  "previous","delta","ism_equivalent","actual_n","news_n","delta_n"]],"today_inputs")
    write(boundaries(table,saved),"flip")
    expected = history[(history.month==NOW)&(history.stage=="snapshot")]
    match = current.merge(expected,on=["target","vintage","model"],suffixes=("","_walk"),validate="1:1")
    assert len(match)==len(expected)==len(current)
    for k in ("forecast","threshold","side","p_up","p_down","p_flat"):
        np.testing.assert_allclose(match[k],match[k+"_walk"],atol=1.e-8,equal_nan=True,err_msg=k)
    assert not inputs.loc[inputs.actual.notna(),"utc"].gt(ASOF).any()


def forecast_gate(primary, bands):
    """Prespecified alternate gate. Keep every raw forecast and fitted slope."""
    rows = []
    keys = ["target","vintage","stage","model"]
    thresholds = bands.drop_duplicates(keys).set_index(keys).threshold
    counts = bands.set_index(keys+["band"])
    for row in primary.to_dict(orient="records"):
        key = tuple(row[k] for k in keys)
        gate = thresholds.at[key]
        raw = row["forecast"]
        band = bin_id(pd.Series([raw]),2*gate)[0]
        side = int(np.sign(raw)) if abs(raw)>gate else 0
        row.update(threshold=gate,side=side,adjusted=row["consensus"]+(raw if side else 0.),band=band)
        cols = ["p_up","p_down","p_flat","oos_n","oos_up","oos_down","oos_flat","n_prior"]
        row.update({k:np.nan for k in cols} if pd.isna(band) else counts.loc[key+(band,),cols].to_dict())
        rows.append(row)
    return pd.DataFrame(rows)


def export_own(alt):
    keys = ["target","vintage","stage","model"]
    current = alt[alt.month==NOW]
    bands = calibration(alt).merge(current[keys+["threshold"]],on=keys,validate="m:1")
    write(bands,"own_live_bands")
    today = forecast_gate(pd.read_csv(TABLES/"today.csv"),bands)
    expected = current[current.stage=="snapshot"]
    match = today.merge(expected,on=keys,suffixes=("","_walk"),validate="1:1")
    assert len(match)==len(today)==len(expected)
    for k in ("forecast","threshold","side","p_up","p_down","p_flat"):
        np.testing.assert_allclose(match[k],match[k+"_walk"],atol=1.e-8,equal_nan=True,err_msg=k)
    write(today,"own_today")
    flip = pd.read_csv(TABLES/"flip.csv").drop(columns="threshold")
    flip["stage"] = np.where((flip.basket=="only")&flip.input.str.endswith(".consensus"),"snapshot","final")
    flip = flip.merge(current[keys+["threshold"]],on=keys,validate="m:1")
    for j,name in [(-1,"below_boundary"),(1,"above_boundary")]:
        flip[name] = flip.reference+(j*flip.threshold-flip.at_reference)/flip.slope
    write(flip,"own_flip")
