"""Paired monitoring checks and dates. No level series are exported."""
import numpy as np
import pandas as pd

from book import avg
from grid import common, vol_names
from inputs import (BASE, CL, DAYS, FX, FUTURES, MANAGED, RATES, SPLIT, WORK, disjoint,
                    effective_cost, floor_spec, forward)
from law import HORIZONS, STRIKES, SIDES, WIDTHS, corridor, density, grid, touch


def source_summary(s, x):
    days = x.z.dropna()
    rv = x.rv21_raw.dropna()
    floor, unit = floor_spec(s)
    return dict(market=s, asset_class=CL[s], first=str(x.index[0].date()),
                last=str(x.index[-1].date()), sessions=len(x),
                segments=x.seq.nunique(), true_range=int((x.high.notna() & x.low.notna()).sum()),
                open_n=int(x.open.notna().sum()), strict_final_hour=int(x.ny.sum()),
                complete_hours=int(x.hour_hi.notna().sum()), z_n=len(days),
                big_days=int(days.abs().ge(2).sum()), denominator_floor=floor, floor_unit=unit,
                normal_floor_n=int((x.raw_day < x.floor).sum()), rv21_floor_n=int((rv < x.floor.loc[rv.index]).sum()),
                base=BASE[s], iv_n=int(x.iv.notna().sum()),
                move_iv_n=int(x.move_iv.notna().sum()) if "move_iv" in x else 0,
                carry_n=int(x.carry.notna().sum()), lagged_model_n=int(x.mu_const.notna().sum()),
                low_vol_known=int(x.lowvol.notna().sum()),
                normal_cost_bp=float(x.rt_bp.iloc[-1]), prior_cost_bp=float(x.rt_bp.max()),
                cost_reference="AQR B1 / BIS ACC 2.1.1 / BIS 93 Table 12 / stress override")


def dates(s, x):
    a = pd.DataFrame(dict(market=s, date=x.index.strftime("%Y-%m-%d"),
                          segment=x.segment, clock=x.clock, z=x.z,
                          day_floored=(x.raw_day.shift() < x.floor.shift()).astype(int),
                          big=x.z.abs().ge(2).astype(float).where(x.z.notna()),
                          low_vol=x.lowvol, trend_up=x.trend, carry_positive=x.positive,
                          high_carry=x.carry.abs().ge(.03).astype(float).where(x.carry.notna()),
                          edge=x.edge, meeting21=x.meeting21, yearend21=x.yearend21,
                          calm_streak=x.calm if s in MANAGED else np.nan))
    return a


def paths(s, x, h, modes):
    """Keep only dimensionless path summaries in the published denominator file."""
    daily, hl = modes["close"], modes["hl"]
    scale, valid = common(x, daily, h, BASE[s])
    both = valid & hl.valid.to_numpy()
    item = dict(market=s, date=x.index.strftime("%Y-%m-%d"), h=h,
                end=daily.end.dt.strftime("%Y-%m-%d"), z=x.z, nonoverlap=disjoint(x,h).astype(int),
                strict_ny=hl.strict.astype(int), has_hl=both.astype(int),
                up_em=np.where(both, hl.up/scale, np.nan),
                down_em=np.where(both, hl.down/scale, np.nan),
                close_up_em=daily.up/scale, close_down_em=daily.down/scale,
                finish_em=daily.terminal/scale)
    return pd.DataFrame(item).loc[valid]


def paired(s, x, h, modes, rows):
    """Compare H/L and discrete fixes on the same dates and scales for every cell."""
    years = x.yr.to_numpy()
    a = modes["hl"]
    for vol in vol_names(s, x):
        scale, valid = common(x, modes["close"], h, vol)
        cost = effective_cost(s, x, scale)
        if s in RATES:
            dist = scale
        elif s in FUTURES:
            dist = scale
        else:
            dist = scale * 100
        for mode, fw in modes.items():
            if mode == "hl":
                continue
            fixes = h if mode == "close" else h*(23 if s in ("XAUUSD", "XAGUSD") else 24)
            ok = valid & fw.valid.to_numpy()
            if not ok.any():
                continue
            masks = [("paired", ok & a.valid.to_numpy())]
            if mode == "close":
                masks += [("all_fixes", ok)]
                if s in FX:
                    masks.append(("ny17", ok & a.strict.to_numpy()))
            for k in STRIKES:
                model = grid(k, fixes)
                for side, sign in SIDES:
                    hit = fw[side].to_numpy() >= k * scale
                    visible = a[side].to_numpy() >= k * scale
                    finish = sign * fw.terminal.to_numpy() > k * scale
                    for group, mask in masks:
                        for sample, sub in (("overlap", mask), ("nonoverlap", mask & disjoint(x, h))):
                            if not sub.any():
                                continue
                            for period, z in (("all", sub), ("through_2018", sub & (years < SPLIT)),
                                              ("2019_26", sub & (years >= SPLIT))):
                                i = np.flatnonzero(z)
                                if not len(i):
                                    continue
                                real = avg(hit[i])
                                yes = i[hit[i]]
                                num = int(finish[i].sum())
                                intraday = group != "all_fixes"
                                row = dict(market=s, asset_class=CL[s], h=h, vol=vol, k=k,
                                    side=side, mode=mode, sample=sample, observations=fixes,
                                    group=group, period=period, n=len(i),
                                    first=x.index[i[0]].date(), last=x.index[i[-1]].date(),
                                    median_distance=float(np.median(dist[i])*k),
                                    unit="bp" if s in RATES else "native change" if s in FUTURES else "log %",
                                    model=model, events=len(yes), rate=real, gap=real-model,
                                    finishes=num, given_touch=avg(finish[yes]),
                                    model_given_touch=touch(k)/2/model,
                                    ratio=len(yes)/num if num else np.nan,
                                    hl_hits=int(visible[i].sum()) if intraday else np.nan,
                                    hl_rate=avg(visible[i]) if intraday else np.nan, hl_model=touch(k),
                                    missed=int((visible[i] & ~hit[i]).sum()) if intraday else np.nan,
                                    rt_bp=avg(x.rt_bp.to_numpy()[i]),
                                    rt_stress_points=200*density(k)*avg(cost[i]))
                                if intraday and (hit[i] & ~visible[i]).any():
                                    raise ValueError(f"{s} {mode} endpoint outside observed H/L")
                                if k in WIDTHS and side == "up":
                                    stay = (fw.up.to_numpy() < k*scale) & (fw.down.to_numpy() < k*scale)
                                    both = (a.up.to_numpy() < k*scale) & (a.down.to_numpy() < k*scale)
                                    row.update(grid_dnt=avg(stay[i]), grid_dnt_model=grid(k,fixes,True),
                                               hl_dnt=avg(both[i]) if intraday else np.nan,
                                               hl_dnt_model=corridor(k))
                                rows.append(row)


def diagnostic_one(s, x, *, hourly=False):
    result, window_rows = [], []
    for h in HORIZONS:
        modes = {k: forward(x, h, k) for k in ("hl", "close")}
        if hourly and x.hour_hi.notna().any():
            modes["hour"] = forward(x, h, "hour")
        paired(s, x, h, modes, result)
        window_rows.append(paths(s, x, h, modes))
    root = WORK / "diag"
    root.mkdir(exist_ok=True)
    pd.DataFrame(result).to_pickle(root / f"{s}_monitoring.pkl")
    pd.concat(window_rows, ignore_index=True).to_pickle(root / f"{s}_paths.pkl")
    dates(s, x).to_pickle(root / f"{s}_dates.pkl")
    return source_summary(s, x)
