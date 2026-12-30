"""Complete entry information and conditional probabilities at the last close."""
from __future__ import annotations
import numpy as np
import pandas as pd

from grid import common, vol_names
from inputs import (BASE, FX, FUTURES, LABELS, PROXY_FX, RATES, SPLIT,
                    state_axes, study_window, forward)
from law import SIDES, grid, touch


def one_rate(x, mask, y, model, cost=None):
    i = np.flatnonzero(mask)
    n = len(i)
    rate = np.mean(y[i]) if n else None
    return dict(n=n, events=int(y[i].sum()), real=rate, model=float(model),
                gap_points=float(100*(rate-model)) if n else None,
                first=x.index[i[0]].date().isoformat() if n else None,
                last_start=x.index[i[-1]].date().isoformat() if n else None,
                mean_rt_bp=float(x.rt_bp.iloc[i].mean()) if n else None)


def snapshot(s, x):
    last = x.iloc[-1]
    end = x.index[-1]
    ref = pd.Timestamp("2026-12-25" if s == "N225" else "2026-12-24")
    mode = "close" if s in RATES and not x.high.notna().any() else "hl"
    base = BASE[s]
    out = dict(as_of=str(end.date()), last_close=float(last.front), clock=last.clock,
               source_segment=last.segment, history_clock=(
                   "proxy mix, see strict_ny17 sensitivity" if s in PROXY_FX else
                   "NY17 entry and forward closes" if s in FX else "local"),
               stale_by_calendar_days=max(0, (ref-end).days),
               earlier_than_ny17=bool(s in FX and not last.ny), monitoring=mode,
               units="yield bp" if s in RATES else "quote units",
               reference=base, annualized_estimate=last[base]*np.sqrt(252),
               annualized_units="bp" if s in RATES else "native change" if s in FUTURES
               else "decimal log volatility", one_day_z=last.z, cost_rt_bp=last.rt_bp,
               current_state_definition="Vol relative to its prior 252-session median. Other axes shown individually.",
               windows={})
    for h in (10, 21):
        fw = study_window(s, forward(x, h, mode))
        axes = state_axes(x, h)
        state = {name: LABELS[name].get(v[-1]) for name, v in axes.items()}
        window = dict(state=state, expected_moves={}, touch={})
        for vol in vol_names(s, x):
            m = last[vol]*np.sqrt(h)
            if not np.isfinite(m):
                window["expected_moves"][vol] = None
                continue
            move = dict(sd=m)
            if s not in RATES and s not in FUTURES:
                move["log_pct"] = 100*m
            for side, sign in SIDES:
                shift = sign*m if s in RATES or s in FUTURES else last.front*np.expm1(sign*m)
                move[side+"_distance"] = abs(shift)
            window["expected_moves"][vol] = move
        scale, valid = common(x, fw, h, base)
        for side, sign in SIDES:
            for k in (1, 2):
                y = fw[side].to_numpy() >= scale*k
                model = touch(k) if mode == "hl" else grid(k, h)
                cond = {name: one_rate(x, valid & (v == v[-1]), y, model)
                        if state[name] is not None else None for name, v in axes.items()}
                current = valid & (axes["vol"] == axes["vol"][-1])
                move = scale[-1]*k
                barrier = last.front + sign*move if s in RATES or s in FUTURES else last.front*np.exp(sign*move)
                detail = dict(barrier=barrier, k=k, side=side, current=cond["vol"],
                              by_single_state=cond, all_starts=one_rate(x, valid, y, model),
                              current_source=one_rate(x, current & x.segment.eq(last.segment).to_numpy(), y, model),
                              through_2018=one_rate(x, current & (x.yr.to_numpy() < SPLIT), y, model),
                              since_2019=one_rate(x, current & (x.yr.to_numpy() >= SPLIT), y, model))
                if s in FX:
                    detail["strict_ny17"] = one_rate(x, current & fw.strict.to_numpy(), y, model)
                window["touch"][f"{side}_{k}"] = detail
        out["windows"][str(h)] = window
    return out
