"""Truncate observations and the event universe at 25 presampled cuts, then trace fills."""
from __future__ import annotations

from copy import copy
import numpy as np
import pandas as pd

from design import BUCKETS, HORIZONS, SPLITS, read, rng, variants
from features import History


def verified_dates(root, split):
    """Choose a date uniformly first, then one of its observed asset × horizon pairs."""
    gen = rng("clock",split)
    h = History(root / "inputs")
    summary = root / "summary"
    clocks = pd.bdate_range(*SPLITS[split])
    idx = gen.permutation(len(clocks))
    fitted = read(summary / "directions.csv").set_index(["asset","variant","h"]).orientation
    rows = []
    for j in idx:
        if len(rows)==(9 if split=="is" else 8):
            break
        day = clocks[j]
        order = gen.permutation(h.inv.index)
        for name in order:
            meta = h.inv.loc[name]
            panel = h.panel(name, through=SPLITS[split][1])
            if panel.empty or not panel.date.eq(day).any():
                continue
            t = int(panel.index[panel.date.eq(day)][0])
            accepted = False
            for horizon in gen.permutation(HORIZONS):
                end = t+horizon
                if end>=len(panel) or panel.segment[t]!=panel.segment[end] or not panel.tercile[t]:
                    continue
                # Rebuild the opportunity index without using the study's path builder.
                allowed = ((panel.date >= pd.Timestamp(SPLITS[split][0])) &
                           (panel.segment == panel.segment.shift(-horizon)) &
                           panel.tercile.gt(0) & panel.atr.gt(0) & panel.open.shift(-1).notna() &
                           panel.open.shift(-1).ne(0))
                if not allowed.iat[t]:
                    continue
                loc = int(allowed.iloc[:t].sum())
                using = variants(meta.asset_class,meta.has_cot)
                with np.load(summary / f"{split}_parts" / f"{name}_{horizon}.npz") as result:
                    fire = result["active"][loc]
                    applied = result["membership"][loc]
                    values = result["y"][loc]
                if not fire.any():
                    continue
                audit = panel.iloc[t]
                cut = audit.cut_utc
                # No later disclosure or market bar is available to the prefix.
                past = copy(h)
                for field in ("cot","rates","events"):
                    setattr(past,field,{k:x.loc[x.available_utc<=cut].copy()
                                        for k,x in getattr(h,field).items()})
                copy_at_t = past.panel(name, through=day).iloc[-1]
                cols = ["atr","tercile","state","trend",*using,*BUCKETS]
                pd.testing.assert_series_equal(audit[cols],copy_at_t[cols],rtol=0,atol=1.e-9,
                                               check_names=False,check_dtype=False)
                dates = {}
                for series, events in h.events.items():
                    key = series + "_available_utc"
                    eligible = events[events.available_utc<=cut]
                    last = eligible.iloc[-1] if not eligible.empty else None
                    if last is None:
                        assert not audit[series]
                        continue
                    assert audit[key]==last.available_utc and last.available_utc<=cut
                    if series.startswith("growth"):
                        assert last.available_utc.tz_localize(None)>=last.reference+pd.DateOffset(months=2)
                    if series=="inflation":
                        assert last.release.date()<=cut.date()
                    if series in ("vix","dollar"):
                        assert last.available_utc.tz_convert("America/New_York").hour==17
                    dates[key] = audit[key].isoformat()
                cot_checked = False
                if name in h.cot:
                    earlier = h.cot[name].loc[lambda x:(x.release_date<day) & (x.available_utc<=cut)]
                    if not earlier.empty:
                        latest = earlier.iloc[-1]
                        assert latest.release_date == audit.cot_release_date < day
                        assert latest.report_date == audit.cot_report_date
                        dates["cot_release_date"] = latest.release_date.date()
                        if pd.notna(audit.z):
                            rows156 = earlier.tail(156)
                            assert len(rows156)==156 and rows156.week_end.diff().dt.days.iloc[1:].eq(7).all()
                            z = rows156.orientation*rows156.net
                            assert abs((z.iloc[-1]-z.mean())/z.std(ddof=1)-audit.z)<1e-9
                            assert (day-latest.report_date).days<=14
                            cot_checked = True
                if meta.asset_class=="FX":
                    for leg,cur in (("base",name[:3]),("quote",name[3:])):
                        if cur in h.rates:
                            known = h.rates[cur].loc[lambda x:x.available_utc<=cut]
                            if len(known):
                                assert known.iloc[-1].available_utc==audit[leg+"_available_utc"]
                                dates[leg+"_available_utc"] = known.iloc[-1].available_utc.isoformat()
                match = [audit[g]==b for g,names in BUCKETS.items() for b in names]
                assert np.array_equal(match,applied)
                A = audit.atr
                O = panel.open.iat[t+1]
                assert panel.date.iat[t+1] > audit.date and panel.date.iat[end] <= pd.Timestamp(SPLITS[split][1])
                cost = meta.cost_quote if np.isfinite(meta.cost_quote) else meta.fallback_atr*A
                for i,variant in enumerate(using):
                    sign = audit[variant]*fitted[name,variant,horizon]
                    if not np.isfinite(sign) or sign==0:
                        assert not fire[i]
                        continue
                    assert fire[i] and sign in (-1,1)
                    # First close through the threshold, no stop-price interpolation.
                    for p in range(t+1,end+1):
                        move = (panel.close.iat[p]-O)*sign
                        if move<=-1.5*A:
                            break
                    forward = (panel.close.iat[end]-O)*sign-cost
                    native = forward if meta.asset_class=="Rates" else 100*forward/abs(O)
                    expected = [forward/A,native,move/(1.5*A),(move-cost)/(1.5*A)]
                    assert np.allclose(expected,values[i],atol=1e-9,rtol=0)
                rows.append(dict(split=split,asset=name,date=day.date(),h=horizon,cut_utc=cut.isoformat(),
                                 next_open_date=panel.date.iat[t+1].date(),
                                 expiry_date=panel.date.iat[end].date(),active=int(fire.sum()),
                                 cot_z_checked=cot_checked, **dates,status="PASS"))
                accepted = True
                break
            if accepted:
                break
    return pd.DataFrame(rows)
