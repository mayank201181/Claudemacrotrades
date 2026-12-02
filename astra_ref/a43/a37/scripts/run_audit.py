"""Run both scanner audits on the frozen public price panel."""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hps.basis import fx_forward_factor, is_asia_equity, is_fx_pair, shift_asian_closes
from hps.fixed import (Blocks, FixedOptions, bh, block_inference, centered_p, divergence_inference,
                       legacy_calibration, placebo_pass, ratio, rng_for, shift_statistics,
                       terminal_moves, walk_forward)
from hps.data import legacy_panel
from hps.legacy import best_direction, calibrate_move, hit_rate

SEED = 20261202
DRAWS = 500
TENORS = [21, 42, 63, 84, 105, 126, 252, 504, 756]
ANCHORS = {
    "EURUSD": (-1, 2., 63), "USDJPY": (-1, 3., 63), "AUDUSD": (-1, 3., 21),
    "USDCNH": (1, 1.5, 63), "USDKRW": (1, 3., 63), "SPX": (-1, 5., 21),
    "GOLD": (1, 5., 63), "BRENT": (-1, 10., 63), "US10Y": (1, 40., 63),
    "US2Y10Y": (1, 30., 126), "NIKKEI": (-1, 6., 21), "USDINR": (1, 2., 126),
}
RATES = set("US2Y US5Y US10Y US30Y EU2Y EU10Y JP10Y UK10Y AU10Y US2Y10Y US5Y30Y US2Y30Y".split())
COMMODITIES = set("GOLD SILVER COPPER BRENT WTI NATGAS".split())
# Co-timed clock buckets identify the actual proxy, e.g. US-listed regional ETFs.
H10 = set("USD EUR GBP AUD NZD CAD JPY CHF SEK NOK MXN BRL ZAR SGD THB INR KRW TWD".split())
NAN = float("nan")


def asset_class(key: str) -> str:
    if key in RATES:
        return "rates"
    if is_fx_pair(key):
        return "fx"
    return "commodities" if key in COMMODITIES else "equities"


def moves(x: np.ndarray, tenor: int, key: str, snapshot: bool = False) -> np.ndarray:
    r = terminal_moves(x, tenor, key in RATES)
    if snapshot:
        r[x[:-tenor] == 0] = np.nan
    return r


def legacy_hit(v: np.ndarray, t: int, key: str, sign: int, strike: float) -> np.ndarray:
    d = v[t:] - v[:-t]
    if key in RATES:
        return sign*d >= strike/100
    with np.errstate(divide="ignore", invalid="ignore"):
        return sign*(d/np.abs(v[:-t])*100) >= strike


def paired(px: pd.DataFrame, a: str, c: str) -> pd.DataFrame:
    return px[[a, c]].dropna()


def state_panel(px: pd.DataFrame) -> pd.DataFrame:
    """Build exact-date factors and 50 native-observation moving averages."""
    def state(key: str, calc) -> pd.Series:
        if key not in px:
            return pd.Series(dtype=float)
        v = px[key].dropna()
        return calc(v)
    def trend(v: pd.Series) -> pd.Series:
        avg = v.rolling(50).mean()
        return (v > avg).astype(float).where(avg.notna())
    dxy = state("DXY", trend)
    spx = state("SPX", trend)
    vix = state("VIX", lambda v: pd.Series(np.where(v < 15, 0, np.where(v <= 20, 1, 2)), index=v.index))
    curve = state("US2Y10Y", lambda v: pd.Series(np.where(v < 0, 0, np.where(v <= .5, 1, 2)), index=v.index))
    return pd.concat([dxy, vix, curve, spx], axis=1).sort_index()


def clock(key: str, clock_map: dict[str, str]) -> str | None:
    return clock_map.get(key)


def clock_choice(a: str, c: str, aligned: pd.DataFrame, clocks: dict[str, str]) -> str:
    if is_fx_pair(a) and is_fx_pair(c) and a in aligned and c in aligned:
        return "ECB same reference fixing"
    if is_fx_pair(a) and is_fx_pair(c) and {a[:3], a[3:], c[:3], c[3:]} <= H10:
        return "H10 same noon fixing"
    if clock(a, clocks) and clock(a, clocks) == clock(c, clocks):
        return str(clock(a, clocks))
    return "different or unverified clocks"


def carry_moves(key: str, r: np.ndarray, start: pd.DatetimeIndex, end: pd.DatetimeIndex,
                rates: pd.DataFrame, spot: bool) -> np.ndarray:
    if spot or not is_fx_pair(key):
        return r
    factor = fx_forward_factor(key, start, end, rates)
    return 100 * ((1 + r / 100) / factor - 1)


def date_ratio(a: np.ndarray, c: np.ndarray) -> float:
    return float((a * c).sum() / a.sum()) if a.sum() else NAN


def finite_quantile(arr: np.ndarray, q: float) -> float:
    x = arr[np.isfinite(arr)]
    return float(np.quantile(x, q)) if len(x) else NAN


def run_cell(a: str, c: str, years: int, asof: pd.Timestamp, px: pd.DataFrame, oldpx: pd.DataFrame,
             fx: pd.DataFrame, rates: pd.DataFrame, states: pd.DataFrame, clocks: dict,
             uniforms: np.ndarray, options: FixedOptions, old_states: pd.DataFrame) -> tuple[dict, dict] | None:
    asign, strike, t = ANCHORS[a]
    start = asof - pd.DateOffset(years=years)
    recent_start = asof - pd.DateOffset(years=1)
    df_all = paired(oldpx, a, c)
    df = df_all.loc[start:asof]
    if len(df) < t + 50:
        return None
    native = oldpx.loc[start:asof, a].dropna()
    def native_target(v: pd.Series) -> float:
        return hit_rate(v, t, "above" if asign > 0 else "below", strike, a in RATES) if len(v)>t else NAN
    target, target1 = native_target(native), native_target(native.loc[recent_start:])
    aa, cc = df[a].to_numpy(), df[c].to_numpy()
    am, cm = moves(aa, t, a, True), moves(cc, t, c, True)
    ds = best_direction(cc, t, c in RATES)
    sign, move = (1 if ds=="above" else -1), calibrate_move(cc,t,ds,target,c in RATES).move
    valid = (aa[:-t] != 0) & (aa[t:] != 0) & (cc[:-t] != 0) & (cc[t:] != 0)
    dt = df.index[:-t][valid]
    ah, ch = legacy_hit(aa,t,a,asign,strike)[valid].astype(float), legacy_hit(cc,t,c,sign,move)[valid].astype(float)
    if len(dt) < 50:
        return None
    r = (dt >= recent_start)
    blocks = Blocks.draw(len(ah), t, options.draws, rng_for(SEED, a, c, years, "legacy"))
    stats = block_inference(ah, ch, t, blocks)
    cond = stats["hr"]
    recent_hr = date_ratio(ah[r], ch[r])
    # Preserve TS displayed zero for absent recent hits, separately identify undefined inference.
    den_ok = np.isfinite(recent_hr) and stats["anchor_hits"] >= 10
    delta_obs = (recent_hr - cond) if den_ok else NAN
    div_display = ((recent_hr if np.isfinite(recent_hr) else 0.) - cond) * 100
    _, pdiv = divergence_inference(ah, ch, r, t, options.draws, rng_for(SEED, a, c, years, "div"))
    pl_cond, pl_div, _, distinct = shift_statistics(ah, ch, r, t, uniforms)
    p95, phit = placebo_pass(cond - stats["ind_hr"], pl_cond)
    div95, dhit = placebo_pass(delta_obs, pl_div)
    result = dict(anchor=a, candidate=c, years=years, tenor=t, asset_class=asset_class(c),
                  old_target=target, old_direction=sign, old_move=move, n_windows=stats["n_windows"],
                  anchor_hits=stats["anchor_hits"], both_hits=stats["both_hits"], old_hr=cond,
                  old_ind_hr=stats["ind_hr"], old_joint_hr=stats["joint_hr"], old_block_p=stats["block_p"],
                  old_placebo95=p95, old_placebo=phit, recent_n=int(r.sum()),
                  recent_anchor_hits=int(ah[r].sum()), recent_hr=recent_hr,
                  divergence_pp=div_display, div_p=pdiv, div_placebo95_pp=div95 * 100, div_placebo=dhit,
                  unique_block_offsets=distinct, old_last_close=df.index[-1].date(),
                  legacy_missing_recent_hit=int(not np.isfinite(recent_hr)))
    for col in ("wilson_lo", "wilson_hi", "hac_lo", "hac_hi", "block_lo", "block_hi", "n_eff", "hac_difference_significant"):
        result[col] = stats[col]
    # Table 2 has a different calibration target and direction.
    recent_cm = cm[df.index[:-t] >= recent_start]
    if len(recent_cm) >= 20 and ah[r].sum() >= 5:
        rc = df.loc[recent_start:,c].to_numpy()
        ds2 = best_direction(rc,t,c in RATES)
        s2, m2 = (1 if ds2=="above" else -1), calibrate_move(rc,t,ds2,target1,c in RATES).move
        ch2 = legacy_hit(cc,t,c,s2,m2)[valid].astype(float)
        hr2 = date_ratio(ah[r], ch2[r])
        full2 = date_ratio(ah, ch2)
        _, divp2 = divergence_inference(ah, ch2, r, t, options.draws, rng_for(SEED, a, c, years, "div2"))
        _, divpl2, _, _ = shift_statistics(ah, ch2, r, t, uniforms)
        rr = int(r.sum())
        t2stats = block_inference(ah[r],ch2[r],t,Blocks.draw(rr,t,options.draws,rng_for(SEED,a,c,years,"t2rank")))
        t2pl,_,_,_ = shift_statistics(ah[r],ch2[r],np.ones(rr,dtype=bool),t,uniforms)
        result.update(t2_p=t2stats["block_p"],t2_placebo=placebo_pass(hr2-ch2[r].mean(),t2pl)[1])
        result.update(t2_direction=s2, t2_move=m2, t2_recent_hr=hr2, t2_full_hr=full2,
                      t2_divergence_pp=100 * (hr2-full2), t2_div_p=divp2,
                      t2_div_placebo=placebo_pass(hr2-full2, divpl2)[1])
    cur = states.dropna(thresh=3)
    if len(cur):
        current = cur.iloc[-1].fillna(-1).to_numpy()
        state_dates = old_states.reindex(dt).fillna(-1).to_numpy()
        matched = ((state_dates == current) & (current >= 0)).sum(axis=1) >= 3
        n_match = int(matched.sum())
        j = ah * ch
        j0 = j.mean()
        j1 = j[matched].mean() if n_match > 10 else j0
        jb = blocks.sums(j) / len(j)
        rjb = ratio(blocks.sums(j * matched), blocks.sums(matched))
        regp = centered_p(rjb - jb, j1 - j0) if n_match > 10 and 0 < j[matched].sum() < n_match else NAN
        _, _, placebo_rg, _ = shift_statistics(ah, ch, r, t, uniforms,
                                                matched / matched.mean() - 1 if n_match else None)
        result.update(old_regime_n=n_match, old_regime_joint_hr=j1, old_regime_lift=j1/j0 if j0 else 1.,
                      old_regime_p=regp, old_regime_placebo=placebo_pass(j1-j0, placebo_rg)[1],
                      regime_asof=cur.index[-1].date())
    # Isolate training effect using original quote orientation, spot and identical legacy move search.
    ix = df_all.index[:-t]
    native_all = oldpx[a].dropna()
    native_hits = legacy_hit(native_all.to_numpy(),t,a,asign,strike) & (native_all.to_numpy()[:-t] != 0)
    wf = walk_forward(moves(df_all[a].to_numpy(), t, a), moves(df_all[c].to_numpy(), t, c),
                      ix.to_numpy(), df_all.index[t:].to_numpy(), start.to_datetime64(), t, years,
                      asign, strike, c in RATES, legacy_move=True,
                      native_target=(native_all.index[:-t].to_numpy(),native_all.index[t:].to_numpy(),native_hits))
    ok = np.isfinite(wf["anchor"])
    wa, wc = wf["anchor"][ok], wf["candidate"][ok]
    sub = pd.Index(dt).isin(ix[ok])
    result.update(walk_spot_hr=date_ratio(wa,wc), walk_spot_n=len(wa),
                  old_on_walk_dates_hr=date_ratio(ah[sub], ch[sub]),
                  walk_direction_diff=(wf["sign"][ok] != sign).mean() if ok.any() else NAN)
    # Same contractual threshold and exact intersection on both sides of the one-session sensitivity.
    if is_asia_equity(a) != is_asia_equity(c):
        lag_key = a if is_asia_equity(a) else c
        lagged = shift_asian_closes(oldpx[lag_key]).reindex(df.index).to_numpy()
        la, lc = (lagged, cc) if lag_key == a else (aa, lagged)
        lam, lcm = moves(la,t,a), moves(lc,t,c)
        ok_lag = valid & np.isfinite(lam) & np.isfinite(lcm)
        if ok_lag.any():
            h0 = (asign*am[ok_lag] >= strike) & (sign*cm[ok_lag] >= move)
            h1 = (asign*lam[ok_lag] >= strike) & (sign*lcm[ok_lag] >= move)
            result.update(async_joint_hr=h1.mean(), async_baseline_joint_hr=h0.mean(),
                          async_delta_pp=100*(h1.mean()-h0.mean()), async_windows=int(ok_lag.sum()))
    # Common-fixing and carry-aware out-of-sample panel, including conditional/marginal paired inference.
    alignment = clock_choice(a,c,fx,clocks)
    use_ecb = alignment.startswith("ECB") and options.alignment != "daily"
    fdf = (fx if use_ecb else px)[[a,c]].dropna().loc[:asof]
    result["alignment"] = alignment
    result["matched_clock"] = int(not alignment.startswith("different") and options.alignment != "daily")
    result["fixed_status"] = "insufficient common history"
    if len(fdf) < t + 126:
        return result, dict(div=pl_div)
    fdt, exp = fdf.index[:-t], fdf.index[t:]
    fam = carry_moves(a, moves(fdf[a].to_numpy(),t,a), fdt, exp, rates, options.strike == "spot")
    fcm = carry_moves(c, moves(fdf[c].to_numpy(),t,c), fdt, exp, rates, options.strike == "spot")
    # Use prior market date for the regime forecast: US close cannot be used earlier that date.
    hist_regimes = states.shift(1).reindex(fdt).fillna(-1).to_numpy(dtype=int)
    out = walk_forward(fam, fcm, fdt.to_numpy(), exp.to_numpy(), start.to_datetime64(),t,years,
                       asign,strike,c in RATES,regimes=hist_regimes,options=options)
    fok = np.isfinite(out["anchor"])
    if fok.sum() < max(10, 2 if options.inference == "nonoverlap" else t):
        result["fixed_status"] = "missing funding or insufficient matured training"
        return result, dict(div=pl_div)
    fa, fc = out["anchor"][fok], out["candidate"][fok]
    ft = 1 if options.inference == "nonoverlap" else t
    fb = Blocks.draw(len(fa),ft,options.draws,rng_for(SEED,a,c,years,"fixed"))
    fs = block_inference(fa,fc,ft,fb)
    frecent = fdt[fok] >= recent_start
    new_recent = date_ratio(fa[frecent],fc[frecent])
    newdelta, newdp = divergence_inference(fa,fc,frecent,ft,options.draws,rng_for(SEED,a,c,years,"newdiv"))
    delta = fs["hr"]-fs["ind_hr"]
    base, reg = out["joint_base"][fok], out["joint_regime"][fok]
    residual = (fa*fc - base)**2 - (fa*fc-reg)**2
    skill = residual.mean()
    plfix, plfdiv, plbr, _ = shift_statistics(fa,fc,frecent,ft,uniforms,2*(reg-base))
    placebo_br = plbr + (base**2-reg**2).mean()
    cl, flag = placebo_pass(delta,plfix)
    result.update(fixed_status="verified common clock" if result["matched_clock"] else "date alignment sensitivity",
                  wf_hr=fs["hr"],wf_ind_hr=fs["ind_hr"],wf_joint_hr=fs["joint_hr"],wf_p=fs["block_p"],
                  wf_n=fs["n_windows"],wf_anchor_hits=fs["anchor_hits"],wf_both_hits=fs["both_hits"],
                  wf_ci_lo=fs["block_lo"],wf_ci_hi=fs["block_hi"],wf_n_eff=fs["n_eff"],
                  wf_placebo95=cl,wf_placebo=flag,wf_recent_hr=new_recent,wf_div_p=newdp,
                  wf_div_placebo=placebo_pass(newdelta,plfdiv)[1],
                  wf_brier_base=np.mean((fa*fc-base)**2),wf_brier_regime=np.mean((fa*fc-reg)**2),
                  wf_brier_gain=skill,wf_regime_p=centered_p(fb.sums(residual)/len(fa),skill),
                  wf_regime_placebo=placebo_pass(skill,placebo_br,absolute=False)[1],
                  wf_min_train=int(out["train_n"][fok].min()),wf_start=fdt[fok][0].date(),
                  wf_last_expiry=exp[fok][-1].date(),wf_direction_above=(out["sign"][fok]>0).mean())
    if len(cur):
        state_at_entry = hist_regimes[fok]
        matched = ((state_at_entry == current) & (current>=0)).sum(axis=1)>=3
        nm = int(matched.sum())
        fj = fa*fc
        if nm>10 and fj.mean()>0:
            rj = float(fj[matched].mean())
            rdelta = rj-fj.mean()
            bootstrap = ratio(fb.sums(fj*matched),fb.sums(matched)) - fb.sums(fj)/len(fa)
            rp = centered_p(bootstrap,rdelta) if 0<fj[matched].sum()<nm else NAN
            _,_,rpl,_ = shift_statistics(fa,fc,frecent,ft,uniforms,matched/matched.mean()-1)
            result.update(wf_regime_n=nm,wf_regime_joint_hr=rj,wf_regime_lift=rj/fj.mean(),
                          wf_regimelift_p=rp,wf_regimelift_placebo=placebo_pass(rdelta,rpl)[1])
    # Table 2 analogue: each cutoff can use only the prior calendar year's matured outcomes.
    short = walk_forward(fam,fcm,fdt.to_numpy(),exp.to_numpy(),recent_start.to_datetime64(),t,1,
                         asign,strike,c in RATES,options=options)
    short_ok = np.isfinite(short["anchor"])
    if short_ok.sum() >= max(20,2*ft):
        sa, sc = short["anchor"][short_ok],short["candidate"][short_ok]
        short_stats = block_inference(sa,sc,ft,Blocks.draw(len(sa),ft,options.draws,rng_for(SEED,a,c,years,"fixedt2")))
        short_pl,_,_,_ = shift_statistics(sa,sc,np.ones(len(sa),bool),ft,uniforms)
        result.update(wf_t2_n=len(sa),wf_t2_hr=short_stats["hr"],wf_t2_p=short_stats["block_p"],
                      wf_t2_placebo=placebo_pass(short_stats["hr"]-short_stats["ind_hr"],short_pl)[1])
    return result, dict(div=pl_div)


def load_inputs() -> tuple:
    def read(name: str) -> pd.DataFrame:
        return pd.read_csv(ROOT / "data" / name, index_col=0, parse_dates=True)
    prices = read("prices.csv").sort_index().loc[:"2026-12-01"]
    if "USDCNH" not in prices:
        ANCHORS["USDMXN"] = (1,3.,63)
    present = [k for k in ANCHORS if k in prices]
    asof = min(prices[k].last_valid_index() for k in present)
    px = prices.loc[:asof]
    states = state_panel(px)
    clocks = {}
    # Instrument proxies determine clock: e.g. BNO trades on NYSE Arca, unlike Brent futures.
    for label, keys in {
            "US listed regular-session close": "SPX NASDAQ RTY STI EWZ TLT GLD USO BRENT WTI COPPER NATGAS",
            "Treasury constant-maturity curve": "US2Y US5Y US10Y US30Y US2Y10Y US5Y30Y US2Y30Y",
            "HK index close": "HSI HSCEI HSTECH", "ECB AAA fitted curve": "EU2Y EU10Y",
            }.items():
        clocks.update(dict.fromkeys(keys.split(),label))
    return px, legacy_panel(px), read("ecb_aligned.csv").loc[:asof], read("rates.csv"), states, clocks, asof


def run_group(job: tuple) -> tuple[list, list, list]:
    a, years, options = job
    px, oldpx, fx, rates, states, clocks, asof = INPUTS
    uniforms = rng_for(options.seed, a, years, "offsets").random(options.draws)
    old_states=state_panel(px.loc[asof-pd.DateOffset(years=years):])
    rows, candidates, nulls = [], [], []
    for c in px:
        if c in (a,"DXY","VIX"):
            continue
        row = run_cell(a,c,years,asof,px,oldpx,fx,rates,states,clocks,uniforms,options,old_states)
        if row is not None:
            stats, null = row
            rows.append(stats)
            if stats['anchor_hits'] >= 10 and stats['recent_anchor_hits'] >= 1:
                candidates.append(c)
                nulls.append(np.abs(null['div']))
    sub = pd.DataFrame(rows)
    cards = []
    if len(nulls):
        pool = sub[sub.candidate.isin(candidates)].assign(absdiv=lambda f:f.divergence_pp.abs())
        pool = pool.sort_values(["absdiv","candidate"],ascending=[False,True]).head(10)
        samples = np.array(nulls)
        finite = np.sum(np.isfinite(samples),axis=0)
        ranked = np.sort(np.where(np.isfinite(samples),samples,-np.inf),axis=0)[::-1]
        for rank, item in enumerate(pool.itertuples(), start=1):
            draws = ranked[rank-1][finite>=rank]
            cut,passed = placebo_pass(item.absdiv/100,draws,absolute=False)
            cards.append(dict(anchor=a,years=years,candidate=item.candidate,placebo_card_rank=rank,
                              card_rankwise_p95_pp=100*cut,card_rankwise_pass=passed))
    print(f"{a} {years}Y: {len(rows)} cells", flush=True)
    return rows, cards, candidates


def build_tables(rows: list[dict], cards: list[dict], options: FixedOptions, output: Path) -> None:
    x = pd.DataFrame(rows).sort_values(["anchor","years","candidate"]).reset_index(drop=True)
    index = ["anchor","years"]
    # Missing eligibility withholds the result. BH is run on all available tested hypotheses before selecting any ten.
    x['eligible_old'] = (x.n_windows>=50)&(x.anchor_hits>=10)
    tests = [
        ("old_block_p","old_q"),("div_p","div_q"),("old_regime_p","old_regime_q"),
        ("t2_div_p","t2_div_q"),("t2_p","t2_q"),("wf_p","wf_q_daily"),("wf_div_p","wf_div_q"),
        ("wf_regime_p","wf_regime_q")]
    for p,q in tests:
        if p in x:
            x[q] = x.groupby(index)[p].transform(bh)
            x[q+"_all"] = bh(x[p].to_numpy())
    duplicate = x.candidate.eq("WTI") | (x.anchor.eq("WTI") & x.candidate.eq("USO"))
    x.loc[duplicate, "fixed_status"] = "duplicate source series: USO retained"
    x["new_hr"] = x.wf_hr.where(((x.matched_clock==1) | (options.alignment=="daily")) & ~duplicate)
    x["new_p"] = x.wf_p.where(x.new_hr.notna())
    x["q"] = x.groupby(index)["new_p"].transform(bh)
    x["q_all"] = bh(x.new_p.to_numpy())
    x["new_t2_hr"] = x.wf_t2_hr.where(x.new_hr.notna())
    x["new_t2_rank"] = x.groupby(index)["new_t2_hr"].rank(ascending=False,method="first")
    x["new_t2_p"] = x.wf_t2_p.where(x.new_t2_hr.notna())
    x["new_t2_q"] = x.groupby(index)["new_t2_p"].transform(bh)
    x["new_regime_p"] = x.wf_regime_p.where(x.new_hr.notna())
    x["new_regime_q"] = x.groupby(index)["new_regime_p"].transform(bh)
    x["new_regimelift_p"] = x.wf_regimelift_p.where(x.new_hr.notna())
    x["new_regimelift_q"] = x.groupby(index)["new_regimelift_p"].transform(bh)
    x["new_div_p"] = x.wf_div_p.where(x.new_hr.notna())
    x["new_div_q"] = x.groupby(index)["new_div_p"].transform(bh)
    x["old_valid_hr"]=x.old_hr.where(x.eligible_old)
    x["old_common_hr"]=x.old_valid_hr.where(x.new_hr.notna())
    x["new_common_hr"]=x.new_hr.where(x.old_valid_hr.notna())
    for src,dest in [("old_valid_hr","old_rank"),("old_common_hr","old_rank_common"),("new_common_hr","new_rank_common"),
                     ("new_hr","new_rank"),("wf_hr","daily_sensitivity_rank"),("old_regime_lift","old_regime_rank"),
                     ("t2_recent_hr","t2_rank")]:
        x[dest] = x.groupby(index)[src].rank(ascending=False,method="first")
    x["new_regime_rank"] = x.wf_regime_lift.where(x.new_hr.notna()).groupby([x.anchor,x.years]).rank(ascending=False,method="first")
    x["old_rank_class"] = x.groupby(index+["asset_class"]).old_valid_hr.rank(ascending=False,method="first")
    x["new_rank_class"] = x.groupby(index+["asset_class"]).new_hr.rank(ascending=False,method="first")
    x["ci_lo"] = x.wf_ci_lo.where(x.new_hr.notna())
    x["ci_hi"] = x.wf_ci_hi.where(x.new_hr.notna())
    x["placebo"] = x.wf_placebo.where(x.new_hr.notna())
    x["div_rank"] = x.divergence_pp.abs().where(x.eligible_old).groupby([x.anchor,x.years]).rank(ascending=False,method="first")
    x["display_card"] = ((x.div_rank<=10)&(x.divergence_pp.abs()>=15)).astype(int)
    x=x.merge(pd.DataFrame(cards), how="left", on=["anchor","years","candidate"])
    output.mkdir(parents=True,exist_ok=True)
    def save(table,name):
        table.to_csv(output / name,index=False,float_format="%.10g",lineterminator="\n")
    save(x.drop(columns=['old_valid_hr','old_common_hr','new_common_hr']),"audit_cells.csv")
    cols = ["anchor","candidate","years","tenor","asset_class","old_rank","new_rank","old_rank_class","new_rank_class",
            "old_rank_common","new_rank_common","old_hr","new_hr","ci_lo","ci_hi","q","q_all","placebo","wf_n","wf_anchor_hits","wf_n_eff",
            "alignment","fixed_status","daily_sensitivity_rank","wf_hr","wf_q_daily","wf_placebo","old_regime_rank","new_regime_rank",
            "wf_regime_lift","new_regimelift_q","wf_regimelift_placebo","wf_brier_gain","new_regime_q","wf_regime_placebo"]
    save(x[cols],"old_vs_new.csv")
    divcols = ["anchor","candidate","years","div_rank","display_card","recent_n","recent_anchor_hits","divergence_pp",
               "div_p","div_q","div_q_all","div_placebo95_pp","div_placebo","unique_block_offsets","placebo_card_rank",
               "card_rankwise_p95_pp","card_rankwise_pass","legacy_missing_recent_hit"]
    save(x.loc[x.div_rank<=10,divcols],"divergence_card.csv")
    summary=[]
    for (a,y),d in x.groupby(index):
        g=d[d.anchor_hits>=30]
        wilson=(g.wilson_lo>g.old_ind_hr)|(g.wilson_hi<g.old_ind_hr)
        green_sig=g.loc[wilson]
        top=d[d.old_rank<=10]
        common=d.dropna(subset=["old_rank_common","new_rank_common"])
        overlap=common[(common.old_rank_common<=10)&(common.new_rank_common<=10)]
        recent=d[d.div_rank<=10]
        summary.append(dict(anchor=a,years=y,legacy_candidates=d.old_rank.count(),fixed_candidates=d.new_rank.count(),
                strict_comparable=len(common),legacy_top10_n=len(top),legacy_top10_fixed_eligible=top.new_rank.count(),
                legacy_top10_still_top10=(top.new_rank<=10).sum(),overlap_common_top10=len(overlap),common_top_n=min(10,len(common)),
                green_n=len(g),green_wilson_significant=wilson.sum(),green_block_significant=(g.old_block_p<.05).sum(),
                green_wilson_then_block=(green_sig.old_block_p<.05).sum(),green_wilson_then_hac=(green_sig.hac_difference_significant==1).sum(),
                green_wilson_then_block_unavailable=green_sig.old_block_p.isna().sum(),
                median_n_eff=g.n_eff.median(),median_anchor_n=g.anchor_hits.median(),
                card_count=len(recent),ui_card_count=recent.display_card.sum(),card_div_tested=recent.div_q.count(),
                card_bh_pass=(recent.div_q<=.05).sum(),card_placebo_pass=(recent.div_placebo==1).sum(),
                card_rankwise_pass=(recent.card_rankwise_pass==1).sum(),card_rankwise_tested=recent.card_rankwise_pass.count(),
                median_oos_cond_shift_pp=np.nanmedian(abs(d.walk_spot_hr-d.old_on_walk_dates_hr))*100,
                strict_cells_q05=(d.q<=.05).sum(),strict_cells_pass_both=((d.q<=.05)&(d.placebo==1)).sum()))
    save(pd.DataFrame(summary),"ranking_survival.csv")


def main() -> None:
    global INPUTS
    ap=argparse.ArgumentParser()
    ap.add_argument("--workers",type=int,default=4)
    ap.add_argument("--output",type=Path,default=ROOT)
    ap.add_argument("--strike",choices=["forward","spot"],default="forward")
    ap.add_argument("--alignment",choices=["matched","daily"],default="matched")
    ap.add_argument("--inference",choices=["block","nonoverlap"],default="block")
    ap.add_argument("--calibration",choices=["walk_forward","in_sample"],default="walk_forward")
    args=ap.parse_args()
    opts=FixedOptions(calibration=args.calibration,strike=args.strike,alignment=args.alignment,inference=args.inference)
    INPUTS=load_inputs()
    px,*_,asof=INPUTS
    config=dict(seed=SEED,asof=str(asof.date()),source_cutoff="2026-12-01",
                tenors=TENORS,draws=DRAWS,lookbacks=[5,10],
                anchors=[dict(asset=k,sign=v[0],move=v[1],tenor=v[2],status="scored" if k in px else "unavailable") for k,v in ANCHORS.items()],
                missing_anchor_replacement="USDMXN +3% at 63 sessions replaces unavailable USDCNH" if "USDMXN" in ANCHORS else "",
                fixed_options=opts.__dict__,level=.95,bh_alpha=.05,calibration_min_history="max(126,2T) matured paired observations",
                card_amber_pp=15,card_red_pp=25,block="circular moving blocks of T, exact sample length",
                effective_n="min(anchor hits, conditional HR times (1-HR) / bootstrap variance)",
                data_vintage="common endpoint = earliest final available observation across scored anchors; holiday data are never filled",
                nulls="conditional-minus-marginal HR; recent-minus-full HR; old regime joint-minus-unconditional; OOS regime-minus-unconditional Brier skill",
                family="per anchor x tenor x lookback all admissible candidates; secondary pooled BH for every family",
                daily_clock_sensitivity="separate same-date result on unmatched clocks; Asian lag is one native trading session",
                risks="point-in-time funding availability approximated; bootstrap conditions on fitted decision stream; only as-of daily regime states",
                methods="500 paired circular-block draws for conditional lift; stationarity-null pooled circular blocks evaluated on nested recent/full pseudo-samples for divergence; 500 synchronized percentile-of-sample block-offset shifts per group",
                regime_method="old: >=3 factors match latest state with >=3 factors. fixed: apply strictly prior session state and historical forecast at every fold; fallback training unconditional when <=10 matches")
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"audit_config.json").write_text(json.dumps(config,indent=2)+"\n")
    jobs=[(a,y,opts) for a in ANCHORS if a in px for y in (5,10)]
    if args.workers==1:
        outs=list(map(run_group,jobs))
    else:
        from multiprocessing import get_context
        with get_context("fork").Pool(args.workers) as pool:
            outs=pool.map(run_group,jobs)
    build_tables([r for out in outs for r in out[0]], [r for out in outs for r in out[1]],opts,args.output)

if __name__=="__main__":
    warnings.filterwarnings("ignore",message="Mean of empty slice")
    main()
