"""Independent Newton refit of the primary logistic models.

Only daily.csv is used for fitting. today.json supplies the requested marks,
the published scan bounds and checks against the primary implementation.
No new predictors, no tuning. Delta columns decompose *log odds* changes
from the five-session peak to each scenario.
"""
from pathlib import Path
from hashlib import sha256
import json

import numpy as np
import pandas as pd
from scipy.special import expit

ROOT = Path(__file__).resolve().parent
VARS = ['gap_pct', 'gap_sd', 'move5_sd', 'move20_sd', 'rv20', 'boj', 'us', 'log_days']


def estimate(raw, y):
    """C=1 minimizes summed negative log likelihood plus half squared slopes."""
    mu = raw.mean()
    scales = raw.std(ddof=0)
    assert (scales > 0).all()
    z = ((raw-mu)/scales).fillna(0).to_numpy(float)
    w = np.column_stack([np.ones(len(y)),z])
    penalty = np.eye(w.shape[1])
    penalty[0,0] = 0
    b = np.zeros(w.shape[1])
    b[0] = np.log(y.mean()/(1-y.mean()))

    def objective(v):
        eta = w@v
        return np.logaddexp(0,eta).sum() - y@eta + 0.5*(v@penalty@v)

    for step_no in range(100):
        p = expit(w@b)
        gradient = w.T@(p-y)+penalty@b
        hess = w.T@((p*(1-p))[:,None]*w) + penalty
        update = np.linalg.solve(hess,gradient)
        if np.max(np.abs(update)) < 1e-10:
            break
        while objective(b-update) > objective(b)+1e-10:
            update *= 0.5
        b -= update
    else:
        raise ArithmeticError('Newton fit did not converge')
    assert np.linalg.norm(gradient,np.inf) < 1e-6
    slopes = pd.Series(b[1:],index=VARS)/scales
    return b, slopes, mu, scales


def fit_table(d,h):
    """Direct consecutive windows from the next close through h."""
    op = np.lib.stride_tricks.sliding_window_view(d.buy.to_numpy()[1:],h)
    certified = np.lib.stride_tricks.sliding_window_view(d.certified.to_numpy()[1:],h)
    mask = (certified==1).all(axis=1) & d.regime.to_numpy()[:-h].astype(bool)
    origin = d.iloc[:-h].assign(us=d[f'us{h}'],log_days=np.log1p(d.days_since))
    return origin.loc[mask],op[mask].max(axis=1).astype(float)


def scenarios(d,levels,h):
    """Recompute from direct 21-close paths, including the changed endpoint."""
    paths = np.tile(d.close.to_numpy()[-21:],(len(levels),1))
    paths[:,-1] = levels
    sd = np.std(np.diff(paths,axis=1)/paths[:,:-1]*100,axis=1,ddof=1)
    now = d.iloc[-1]
    gap = 100*(levels/now.line-1)
    scenario = pd.DataFrame(dict(
        gap_pct=gap, gap_sd=gap/sd,
        move5_sd=(levels/paths[:,-6]-1)*100/sd,
        move20_sd=(levels/paths[:,-21]-1)*100/sd,
        rv20=sd*np.sqrt(252), boj=np.ones(len(levels)),
        us=now[f'us{h}'], log_days=np.log1p(now.days_since)))
    scenario.at[0,'boj'] = now.boj
    return scenario[VARS],sd


def block_labels(d,origins,y):
    """Nearest actual start for misses, next purchase's episode for hits."""
    pos=d.index.get_indexer(origins.index)
    start=np.flatnonzero(d.episode.values)
    buy=np.flatnonzero(d.buy.values)
    block=np.searchsorted((start[1:]+start[:-1])//2,pos,side='left')
    which=np.searchsorted(buy,pos[y==1],side='right')
    block[y==1]=np.searchsorted(start,buy[which],side='right')-1
    return d.index[start[block]]


def deletion_runs(d,origins,y,inputs,levels,request_count,h):
    """Leave out one block of fit origins. Retain subsequent trigger history."""
    block=block_labels(d,origins,y)
    for label in np.unique(block):
        keep=block!=label
        coef,_,mu,sd=estimate(origins.loc[keep,VARS],y[keep])
        probability=expit(coef[0]+((inputs-mu)/sd).to_numpy()@coef[1:])
        ids=np.r_[0,np.arange(request_count,len(levels))]
        top=ids[np.argmax(probability[ids])]
        above=ids[probability[ids]>.25]
        yield dict(horizon=h,dropped_episode=pd.Timestamp(label).date(),current_p=probability[0],
                   upper_tested=levels[-1],peak_close=levels[top],peak_p=probability[top],
                   peak_at_boundary=top in (0,len(levels)-1),
                   first_above_25=levels[above[0]] if len(above) else np.nan,
                   dropped_hits=int(y[~keep].sum()),hit_episodes_retained=len(np.unique(block[keep & (y==1)])),
                   inference='delete one episode block and refit, subsequent signals fixed. Range is not a confidence interval')


def run():
    digest = sha256((ROOT/'definitions.md').read_bytes()).hexdigest()
    assert digest == json.loads((ROOT/'manifest.json').read_text())['definitions_sha256']
    d = pd.read_csv(ROOT/'daily.csv',parse_dates=['date'],index_col='date',float_precision='round_trip')
    reference = json.loads((ROOT/'today.json').read_text())
    primary = reference['models']['A_full']
    requests = np.array([r['close'] for r in primary['scenarios']])
    grid = np.arange(int(np.ceil(requests[0]*100)),int(np.round(primary['upper_grid']*100))+1)/100
    levels = np.r_[requests,grid]
    peak = len(requests)+np.argmin(np.abs(grid-primary['peak_close']))
    assert abs(levels[peak]-primary['peak_close']) < 1e-10
    selected = np.r_[np.arange(len(requests)),peak]
    rows=[]
    deletions=[]
    for h in (1,5,10):
        x,y = fit_table(d,h)
        b,slopes,mu,scale = estimate(x[VARS],y)
        fit = primary['fit'][str(h)]
        assert (len(y),y.sum())==(fit['rows'],fit['hits'])
        check = np.r_[fit['intercept'],[fit['coefficients'][k] for k in VARS]]
        np.testing.assert_allclose(b,check,rtol=0,atol=1e-5)
        inputs,sd = scenarios(d,levels,h)
        deletions.extend(deletion_runs(d,x,y,inputs,levels,len(requests),h))
        scaled = (inputs-mu)/scale
        pred = expit(b[0]+scaled.to_numpy()@b[1:])
        supplied = np.array([r[f'p{h}'] for r in primary['scenarios']])
        np.testing.assert_allclose(pred[:len(requests)],supplied,rtol=0,atol=1e-6)
        if h==5:
            best = np.argmax(pred[len(requests):])+len(requests)
            assert best==peak and pred[0]<=pred[peak]
            for n in (25,50):
                idx = np.flatnonzero(pred[len(requests):]>n/100)
                crossing = float(grid[idx[0]]) if len(idx) else None
                assert crossing==primary[f'first_over_{n}']
        # Holding volatility and the two moves fixed, the partial log-odds
        # slope in one percentage point of gap equals b_pct + b_sd/sigma.
        partial = slopes.gap_pct + slopes.gap_sd/sd
        switch = -slopes.gap_sd/slopes.gap_pct*np.sqrt(252)
        pieces = (inputs-inputs.iloc[peak])*slopes
        np.testing.assert_allclose(pieces.sum(axis=1),np.log(pred/(1-pred))-np.log(pred[peak]/(1-pred[peak])),atol=1e-10)
        for i in selected:
            extrap = [v for v in VARS if not x[v].min()<=inputs.at[i,v]<=x[v].max()]
            rows.append(dict(horizon=h,close=levels[i],p=pred[i],rv20=inputs.at[i,'rv20'],
                             five_session_peak=i==peak,partial_logit_per_pct_gap=partial[i],
                             zero_slope_annual_RV_pct=switch if switch>0 else np.nan,
                             log_odds_from_peak=pieces.iloc[i].sum(),
                             **{f'delta_{v}':pieces.at[i,v] for v in VARS},
                             outside_training_margins=','.join(extrap),hit_episodes=fit['episodes'],
                             inference='deterministic refit. Support in episodes, no independent-day inference'))
    pd.DataFrame(deletions).to_csv(ROOT/'redteam_curve_loo.csv',index=False,float_format='%.10g')
    result = pd.DataFrame(rows)
    result.to_csv(ROOT/'redteam_curve.csv',index=False,float_format='%.10g')
    return result


if __name__=='__main__':
    print(run().query('horizon==5').drop(columns='inference').to_string(index=False))
