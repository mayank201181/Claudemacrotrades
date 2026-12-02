"""Isolate the strike search error and the one-year start-vs-expiry estimand.

Thresholds and fixing sources otherwise match the legacy calibration. Rate level
zeroes remain excluded here so the historical and alternative scores are paired.
"""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
import pandas as pd
from hps.fixed import calibrated
from hps.sources import asset_catalog
from hps.legacy import INVERTED_CROSSES, hit_rate

ROOT = Path(__file__).resolve().parents[1]
SPECS = {
    'EURUSD': ('below',2), 'USDJPY':('below',3), 'AUDUSD':('below',3),
    'USDCNH':('above',1.5), 'USDMXN':('above',3), 'USDKRW':('above',3),
    'SPX':('below',5),'GOLD':('above',5),'BRENT':('below',10),
    'US10Y':('above',40),'US2Y10Y':('above',30),'NIKKEI':('below',6),
    'USDINR':('above',2)
}

def signed_moves(x: np.ndarray, t: int, rates: bool) -> np.ndarray:
    x0, x1 = x[:-t], x[t:]
    if rates:
        return (x1-x0)*100
    return np.divide(x1-x0,np.abs(x0),out=np.full(len(x0),np.nan),where=x0!=0)*100


def run() -> None:
    a = pd.read_csv(ROOT/'audit_cells.csv')
    prices = pd.read_csv(ROOT/'data/prices.csv',index_col=0,parse_dates=True)
    for key in INVERTED_CROSSES.intersection(prices):
        prices[key] = 1/prices[key]
    cat = asset_catalog()
    rates = set(cat.loc[cat.asset_class=='rates','id'])
    cutoff = pd.Timestamp(json.loads((ROOT/'audit_config.json').read_text())['asof'])
    recent = cutoff - pd.DateOffset(years=1)
    result = []
    for (anchor, years), cells in a.groupby(['anchor','years'],sort=True):
        if anchor not in SPECS:
            continue
        direct, mag = SPECS[anchor]
        p = prices.loc[cutoff-pd.DateOffset(years=int(years)):cutoff]
        av = p[anchor].dropna()
        t = int(cells.iloc[0]['tenor'])
        target = hit_rate(av,t,direct,mag,anchor in rates)
        for row in cells.itertuples(index=False):
            cand = row.candidate
            pair = p[[anchor,cand]].dropna()
            if len(pair) <= t:
                continue
            lv,rv = pair[anchor].to_numpy(),pair[cand].to_numpy()
            moves = signed_moves(rv,t,cand in rates)
            anchors = signed_moves(lv,t,anchor in rates)
            valid = (lv[:-t]!=0)&(lv[t:]!=0)&(rv[:-t]!=0)&(rv[t:]!=0)
            start = pair.index[:-t] >= recent
            expiry = pair.index[t:] >= recent
            asign = 1 if direct=='above' else -1
            ah = ((lv[t:]-lv[:-t])*asign >= mag/100) if anchor in rates else anchors*asign >= mag
            sign = 1 if str(row.old_direction) in {'above','1','1.0'} else -1
            oh = ((rv[t:]-rv[:-t])*sign >= row.old_move/100) if cand in rates else moves*sign >= row.old_move
            better_sign, better_move = calibrated(moves,target)
            bh = moves*better_sign >= better_move
            uncond = oh[valid].mean()
            fixed_unc = bh[valid].mean()
            def cond(hit,mask):
                include = valid & ah & mask
                return hit[include].mean() if include.any() else np.nan
            full_old = cond(oh,True)
            full_new = cond(bh,True)
            start_hr, expiry_hr = cond(oh,start), cond(oh,expiry)
            result.append(dict(anchor=anchor,candidate=cand,years=years,tenor=t,target=target,
                old_individual_hr=uncond,reachable_individual_hr=fixed_unc,old_raw_strike=row.old_move,
                nearest_strike=better_move,old_target_miss_pp=100*abs(uncond-target),
                nearest_target_miss_pp=100*abs(fixed_unc-target),
                old_cond_hr=full_old,nearest_cond_hr=full_new,strike_change_pp=100*(full_new-full_old),
                start_cohort_n=int((valid&start).sum()),expiry_cohort_n=int((valid&expiry).sum()),
                start_anchor_hits=int((valid&start&ah).sum()),expiry_anchor_hits=int((valid&expiry&ah).sum()),
                start_cohort_cond_hr=start_hr,expiry_cohort_cond_hr=expiry_hr,
                expiry_minus_start_pp=100*(expiry_hr-start_hr)))
    pd.DataFrame(result).to_csv(ROOT/'cohort_calibration_audit.csv',index=False,float_format='%.11g')

if __name__ == '__main__':
    run()
