"""One-change-at-a-time comparisons, conditional on matched dates and fixed legacy strikes."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from hps.basis import fx_forward_factor, is_asia_equity, is_fx_pair, shift_asian_closes
from hps.fixed import terminal_moves

BASE = Path(__file__).resolve().parents[1]
ANCHORS = {
    "EURUSD":(-1,2,63), "USDJPY":(-1,3,63), "AUDUSD":(-1,3,21),
    "USDCNH":(1,1.5,63), "USDKRW":(1,3,63), "SPX":(-1,5,21),
    "USDMXN":(1,3,63), "GOLD":(1,5,63), "BRENT":(-1,10,63), "US10Y":(1,40,63),
    "US2Y10Y":(1,30,126), "NIKKEI":(-1,6,21), "USDINR":(1,2,126)}
ECB_CROSSES = {"EURJPY","EURGBP","EURCHF","EURCAD","EURAUD"}
LEGACY_INVERTED = {"CADJPY","CADCHF","CHFJPY","NOKJPY","SEKJPY","NOKSEK","SGDJPY","SGDCNH"}
RATES = {"US2Y","US5Y","US10Y","US30Y","EU2Y","EU10Y","UK10Y","JP10Y","AU10Y","US2Y10Y","US5Y30Y","US2Y30Y"}
BOE_TESTS = {"london_fix","london_triangle","direct_london_vs_h10_triangle"}

def load_panel(name: str, folder: Path=BASE/"data") -> pd.DataFrame:
    path = folder / (name+".csv")
    if not path.exists():
        path = folder / (name+".csv.gz")
    return pd.read_csv(path,index_col=0,parse_dates=True).sort_index()

def aggregate(a0,c0,a1,c1,meta,threshold):
    ad, am, cd, cm = threshold
    valid = np.isfinite(a0) & np.isfinite(c0) & np.isfinite(a1) & np.isfinite(c1)
    a0h, c0h = ad * a0[valid] >= am, cd * c0[valid] >= cm
    a1h, c1h = ad * a1[valid] >= am, cd * c1[valid] >= cm
    return dict(**meta,n_windows=int(valid.sum()),
                anchor_hits_old=int(a0h.sum()),anchor_hits_new=int(a1h.sum()),
                cand_hits_old=int(c0h.sum()),cand_hits_new=int(c1h.sum()),
                both_hits_old=int((a0h & c0h).sum()),both_hits_new=int((a1h & c1h).sum()),
                cand_hit_disagreements=int((c0h != c1h).sum()),anchor_hit_disagreements=int((a0h != a1h).sum()))

def panel_take(a,c,alt_a,alt_c,lo,hi,T):
    # Apply the alternate level to exactly the same endpoints on exactly the same
    # intersection calendar. Both arms therefore have the same holding period.
    panel = pd.concat([a,c,alt_a,alt_c],axis=1).loc[lo:hi].dropna()
    if len(panel)<=T:
        return None
    v=panel.to_numpy(dtype=float)
    valid = np.all((v[:-T]!=0) & (v[T:]!=0),axis=1)
    return panel.index[:-T][valid],panel.index[T:][valid],[
        terminal_moves(v[:,i],T, asset in RATES)[valid] for i,asset in enumerate((a.name,c.name,a.name,c.name))]

def enrich(df: pd.DataFrame):
    for which in ("old","new"):
        n = df["n_windows"].replace(0,np.nan)
        den = df["anchor_hits_"+which].replace(0,np.nan)
        df["cond_hr_"+which] = df["both_hits_"+which]/den
        df["joint_hr_"+which] = df["both_hits_"+which]/n
    for kind in ("cond","joint"):
        df[kind+"_delta_pp"] = 100*(df[kind+"_hr_new"] - df[kind+"_hr_old"])
    return df.sort_values(["test","anchor","candidate","years"]).reset_index(drop=True)

def write(df,path):
    df.to_csv(path,index=False,float_format="%.12g",lineterminator="\n")

def main(refresh_boe: bool=False):
    prices = load_panel("prices")
    ecb = load_panel("ecb_aligned")
    rates = load_panel("rates")
    if refresh_boe:
        boe = load_panel("boe_london")
        crosses = load_panel("boe_direct")
        triangles = load_panel("boe_triangle")
    asof = pd.Timestamp(json.loads((BASE/"audit_config.json").read_text())["asof"])
    cells = pd.read_csv(BASE/"audit_cells.csv")
    factual = []
    boe_rows = []
    carry = []
    lagged = {name:shift_asian_closes(prices[name]) for name in prices if is_asia_equity(name)}
    for row in cells.itertuples(index=False):
        A,C,Y = row.anchor,row.candidate,int(row.years)
        if A not in ANCHORS or A not in prices.columns or C not in prices.columns:
            continue
        ad, am, T = ANCHORS[A]
        sign = {"above":1,"below":-1,"1":1,"-1":-1}.get(str(row.old_direction))
        if sign is None or not np.isfinite(row.old_move):
            continue
        threshold = ad,am,sign,float(row.old_move)
        meta = dict(anchor=A,candidate=C,years=Y,tenor=T,anchor_direction=ad,anchor_move=am,candidate_direction=sign,candidate_move=float(row.old_move))
        lo = asof - pd.DateOffset(years=Y)
        pa = prices[A]
        pc = 1/prices[C] if C in LEGACY_INVERTED else prices[C]
        def level_test(label,base_a,base_c,alt_a,alt_c):
            pair = panel_take(base_a,base_c,alt_a,alt_c,lo,asof,T)
            if pair is None:
                return
            record = aggregate(*pair[2],dict(**meta,test=label),threshold)
            (boe_rows if label in BOE_TESTS else factual).append(record)
        if (A in lagged) or (C in lagged):
            level_test("lag_asian_local_session",pa,pc,lagged.get(A,pa),lagged.get(C,pc))
        if C in ECB_CROSSES and C in ecb:
            level_test("ecb_direct_vs_h10_triangle",pa,pc,pa,ecb[C])
        if C in LEGACY_INVERTED:
            level_test("correct_cross_orientation",pa,pc,pa,prices[C])
        if refresh_boe and C in boe:
            level_test("london_fix",pa,pc,pa,boe[C])
        if refresh_boe and C in crosses:
            level_test("london_triangle",pa,triangles[C],pa,crosses[C])
            level_test("direct_london_vs_h10_triangle",pa,pc,pa,crosses[C])
        if not (is_fx_pair(A) or is_fx_pair(C)):
            continue
        pair = panel_take(pa,pc,pa,pc,lo,asof,T)
        if pair is None:
            continue
        starts,ends,(a0,c0,a1,c1) = pair
        factors = []
        for leg,asset,strike,spot in [("anchor",A,am,a0),("candidate",C,row.old_move,c0)]:
            f = fx_forward_factor(asset,starts,ends,rates)
            if asset in LEGACY_INVERTED:
                f = 1/f
            factors.append(f)
            if is_fx_pair(asset):
                idx = np.isfinite(f)
                f_pct = np.abs(f[idx]-1)*100
                exceeded = f_pct>0.25*strike
                carry.append(dict(**meta,leg=leg,fx_pair=asset,strike=strike,matched_funding_windows=int(idx.sum()),
                                  valid_spot_windows=len(idx),carry_abs_median_pct=float(np.median(f_pct)) if len(f_pct) else np.nan,
                                  carry_abs_p95_pct=float(np.quantile(f_pct,.95)) if len(f_pct) else np.nan,
                                  n_over_25pct=int(exceeded.sum()),share_over_25pct=float(exceeded.mean()) if len(f_pct) else np.nan,
                                  median_over_quarter=bool(np.median(f_pct)>0.25*strike) if len(f_pct) else None))
        for i,(asset,spot) in enumerate(((A,a0),(C,c0))):
            if not is_fx_pair(asset):
                continue
            adjusted = ((1+spot/100)/factors[i]-1)*100
            if i==0:
                a1=adjusted
            else:
                c1=adjusted
        factual.append(aggregate(a0,c0,a1,c1,dict(**meta,test="model_forward"),threshold))
    sufficient = BASE/"data"/"boe_comparison_counts.csv"
    if refresh_boe:
        if not boe_rows:
            raise ValueError("No BoE comparisons; refusing to replace frozen counts")
        saved = pd.DataFrame(boe_rows).sort_values(["test","anchor","candidate","years"])
        write(saved,sufficient)
    boe_counts = pd.read_csv(sufficient)
    result = enrich(pd.concat([pd.DataFrame(factual),boe_counts],ignore_index=True))
    write(result,BASE/"basis_detail.csv")
    carry_table = pd.DataFrame(carry).sort_values(["anchor","candidate","years","leg"])
    write(carry_table,BASE/"carry_detail.csv")
    # A pair appears once in this roll-up; anchor/candidate-specific strike
    # and date selection is retained in the detailed file.
    roll_up = carry_table.groupby("fx_pair",sort=True).agg(
        cells=("fx_pair","size"),measured_cells=("share_over_25pct","count"),
        median_carry_exceeds_quarter_cells=("median_over_quarter","sum"),
        any_entry_exceeds_quarter_cells=("n_over_25pct",lambda s:(s>0).sum()),
        max_share_exceeding=("share_over_25pct","max"),
        median_cell_share_exceeding=("share_over_25pct","median")).reset_index()
    write(roll_up,BASE/"carry_by_pair.csv")
    summary = []
    for label,grp in result.groupby("test"):
        for kind in ("cond","joint"):
            s=grp[kind+"_delta_pp"].dropna()
            summary.append(dict(test=label,metric=kind+"_hr_delta_pp",cells_requested=len(grp),cells_estimable=len(s),
                median_signed_pp=s.median(),median_abs_pp=s.abs().median(),p95_abs_pp=s.abs().quantile(.95),max_abs_pp=s.abs().max()))
    write(pd.DataFrame(summary),BASE/"basis_summary.csv")
    print(pd.DataFrame(summary).to_string(index=False))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--refresh-boe-counts",action="store_true",help="read source BoE levels and renew non-reversible aggregate count inputs")
    main(p.parse_args().refresh_boe_counts)
