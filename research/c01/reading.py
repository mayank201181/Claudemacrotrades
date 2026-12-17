"""Section 8 only. Join active signal states to historical summaries, never to raw outcomes."""
from __future__ import annotations

import numpy as np
import pandas as pd

from design import BUCKETS, FAMILY, HORIZONS, NOW, SPLITS, csv, read, variants
from features import History
from section8_desk import status_evidence


def as_of(history, directory):
    snap = history.snapshot()
    snap["latest_release"] = snap.release
    for idx,r in snap.iterrows():
        if r.pending_release:
            releases = r.release.split(" / ")
            releases[0] = r.pending_release
            snap.loc[idx,"latest_release"] = " / ".join(releases)
    csv(snap,directory / "current_regime.csv")
    return snap


def panel_rows(history, inventory, desk):
    """One lookup per asset × variant × h × regime type. No imputation of an inactive signal."""
    for asset, meta in inventory.iterrows():
        bars = history.panel(asset)
        final = bars.iloc[-1] if len(bars) else pd.Series(dtype=object)
        for v in variants(meta.asset_class,meta.has_cot):
            family = FAMILY[v]
            side = final.get(v,np.nan)
            active = pd.notna(side) and side!=0
            state = final.get("state","") if family=="Trend" else ""
            raw = (final.get("z",np.nan) if family=="Positioning" else
                   final.get("diff_pp",np.nan) if family=="Carry" else
                   final.get("trend",np.nan) if family=="Trend" else side)
            quality = ""
            note = desk.get(asset,"")
            if family=="Positioning":
                quality = final.get("cot_quality","")
            elif family=="Carry":
                quality = "/".join(str(final.get(leg + "_quality","")) for leg in ("base","quote"))
                if "NZD" in asset:
                    note = desk.get("NZD","")
            for h in HORIZONS:
                for regime in BUCKETS:
                    b = final.get(regime,"")
                    outcome = ("no_series" if not len(bars) else "input_missing" if pd.isna(side) else
                               "inactive" if not active else "regime_missing" if not b else "linked")
                    cell = "|".join((asset,v,str(h),regime,b)) if outcome=="linked" else ""
                    yield dict(asset=asset, asset_class=meta.asset_class, as_of=meta["last"],
                               information_cut_utc=final.get("cut_utc",""), series_status=meta.status,
                               stale_days=meta.stale_days, bar_type=meta.bar_type,
                               family=family,variant=v, h=h, value=raw,raw_side=side,
                               value_unit={"Positioning":"z","Carry":"pp","Trend":"trend_sign"}.get(family,"sign"),
                               state=state,report_date=final.get("cot_report_date","") if family=="Positioning" else "",
                               release_date=final.get("cot_release_date","") if family=="Positioning" else "",
                               source_quality=quality, desk_crosscheck=note, regime=regime,bucket=b,
                               lookup=outcome,cell=cell)


def current(inputs, directory, tables, labels, desk=None):
    history = History(inputs)
    snapshot = as_of(history,directory)
    info = status_evidence(desk,NOW,history.rates)
    inv = read(directory / "coverage.csv",keep_default_na=False).set_index("asset")
    states = pd.DataFrame(panel_rows(history,inv,info))
    orient = read(directory / "directions.csv")[["asset","variant","h","orientation"]]
    states = states.merge(orient,how="left",on=["asset","variant","h"],validate="many_to_one")
    states["frozen_side"] = (states.raw_side*states.orientation).where(
        states.raw_side.abs().eq(1) & states.orientation.ne(0))
    base = labels[["cell","candidate","measured_splits","label"]].set_index("cell")
    for name,t in tables.items():
        selected = t.set_index("cell")[["n","atr_mean","atr_hit","unit_mean","ev_gross",
                                     "ev_net","delta_atr","delta_ev","pct_a","pct_b","rw_p","q"]]
        base = base.join(selected.add_prefix(name+"_"),validate="one_to_one")
    states = states.join(base,on="cell",validate="many_to_one")
    assert states.label.notna().equals(states.lookup.eq("linked"))
    assert states.asset.nunique()==len(inv)
    assert len(states)==len(orient)*len(BUCKETS)
    for split in SPLITS:
        states[split + "_n"]=states[split + "_n"].astype("Int64")
    states["measured_splits"] = states.measured_splits.astype("Int64")
    csv(states,directory / "current_signals.csv")
    return states
