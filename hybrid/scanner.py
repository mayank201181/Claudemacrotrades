"""Publish precomputed Hybrid scanner counts, thresholds and sampling uncertainty.

The May app calibrates twice, on the whole sample and on trailing-year completed
starts. For each anchor the only shared input between candidates is the native
anchor's target hit rate. Calendars, exclusions and counts are pair-specific.
"""
from __future__ import annotations

import base64
import csv
import ctypes
import gzip
import hashlib
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import pandas as pd

from .audit_output import public_error
from .fx_sources import FX_HISTORY
from .a42.series import read_series
from .market_sources import ENERGY_FUTURES

TENORS = (21, 42, 63, 126, 252)
TARGETS = ("match", .25)
START = "2005-01-01"
SEED = 20261202
DRAWS = 199
COLS = ("ci ti ki hi side move target n a c j n1 a1 c1 j1 nr jr "
        "neffJ neffC jlo jhi clo chi q25 q50 q75 last side1 move1 target1 cF1 jF1 cR1 jR1").split()
U8_PTR = np.ctypeslib.ndpointer(dtype=np.uint8, flags="C_CONTIGUOUS")
I32_PTR = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
F64_PTR = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
_REGISTRY = {}


def _kernel():
    if "_kernel" in _REGISTRY:
        return _REGISTRY["_kernel"]
    source = Path(__file__).with_name("scan_kernel.cpp")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
    # Compile in a private process-owned directory, never under the publish target.
    work = tempfile.TemporaryDirectory(prefix="hybrid-kernel-")
    so = Path(work.name)/f"scan-{digest}.so"
    subprocess.run([os.environ.get("CXX", "c++"), "-O3", "-std=c++17", "-shared", "-fPIC",
                    str(source), "-o", str(so)], check=True)
    fn = ctypes.CDLL(str(so)).pair_kernel
    fn.argtypes = [ctypes.c_int]*5 + [F64_PTR,F64_PTR,U8_PTR,U8_PTR,U8_PTR,I32_PTR,
                                      F64_PTR,F64_PTR,F64_PTR,ctypes.c_int,F64_PTR]
    fn.restype = None
    _REGISTRY["_kernel"] = fn
    _REGISTRY["_kernel_dir"] = work
    return fn


def _iso(day):
    return str(np.datetime64(int(day), "D"))


def failed_input(row):
    """A failed fetch is different from a partial success with new usable history."""
    return row.get("input_invalid") or row.get("status") in {
        "carried","missing","previous_stats","invalid_input","failed","error"
    } or (row.get("error") and row.get("status") not in {"ok","stale"})


def _coverage_breaks(prices,row):
    """Observation dates after a declared archive hole, in Unix days."""
    days = prices.index.to_numpy("datetime64[D]").astype(np.int32)
    boundaries = set()
    if row.get("symbol") in ENERGY_FUTURES:
        # A percentage change starting from or passing through nonpositive oil
        # is undefined for the scanner. Keep both adjacent observations in cache.
        invalid = np.flatnonzero(prices.to_numpy() <= 0)
        boundaries.update(int(days[i]) for i in invalid)
        boundaries.update(int(days[i+1]) for i in invalid if i+1 < len(days))
    gap = row.get("backfill_gap")
    if isinstance(gap,(list,tuple)) and len(gap)==2:
        end = int(np.datetime64(gap[1],"D").astype(int))
        i = int(days.searchsorted(end,side="right"))
        if 0<i<len(days):
            boundaries.add(int(days[i]))
    incomplete = (row.get("incomplete_history") or row.get("missing_source_blocks")
                  or row.get("unfetched_months") or
                  (row.get("upstream_stale") and "incomplete" in str(row.get("error","")).lower()))
    if incomplete:
        # For a source that has reported missing archives, a gap of this size
        # can hide a full monthly block. Ordinary observed holidays are retained.
        boundaries.update(int(d) for d in days[1:][np.diff(days)>25])
    return sorted(boundaries)


def _load_input(raw_dir, metadata, as_of, previous_meta=None):
    base = Path(raw_dir)
    if (base/"series").is_dir():
        base = base/"series"
    if isinstance(metadata, (str,Path)):
        with Path(metadata).open() as stream:
            metadata = list(csv.DictReader(stream))
    by_id = {r["symbol"]:r for r in metadata}
    prices = {}
    previous_meta = previous_meta or {}
    for sym, row in sorted(by_id.items()):
        if row.get("input_invalid") or (row.get("fx_history") == FX_HISTORY and not row.get("rows")):
            continue
        path = base/(sym+".csv")
        if not path.is_file() and not row.get("rows"):
            continue
        try:
            s = read_series(base, sym).loc[START:as_of]
        except (ValueError, OSError, KeyError, UnicodeError):
            # Downstream consumers receive the same flag and must avoid reopening
            # the bad file. Only a previous successful publication can attest its dates.
            prior = previous_meta.get(sym,{})
            # A retained statistic inherits the last audited fixing provenance.
            if row.get("fx_history") == FX_HISTORY:
                from .ny_fx import coverage
                fx_coverage = prior.get("fx_coverage") or coverage({})
                row.update(fx_coverage=fx_coverage, source=fx_coverage["latest_source"])
            groups = prior.get("bridge_sources") or {}
            yahoo = groups.get("bridge-yahoo", [])
            row["bridge_yahoo_dates"] = list(yahoo)
            row["bridge_dates"] = sorted(set(prior.get("bridge_dates", []))
                                         | set(groups.get("bridge-dukascopy", [])) | set(yahoo))
            row.update(input_invalid=True, status="invalid_input", stale=True,
                       rows=0, history_sufficient=False, error="invalid provider response",
                       first_date=prior.get("first_date"),last_date=prior.get("last_date"),
                       data_through=prior.get("last_date"))
            continue
        if not s.empty:
            row["coverage_breaks"] = _coverage_breaks(s,row)
            prices[sym] = s
    return by_id,prices

def _rate_move(start, end):
    """Preserve inclusive bp strikes on a 0.01 bp quote grid.

    US curves may already contain the roundoff from subtracting two yields.
    Allow that noise at each endpoint only. Use the kernel's bp / 100
    convention so 10.1 bp in the score and in the strike compare identically.
    """
    a, b = np.rint(start*10000), np.rint(end*10000)
    tol = 8*np.finfo(float).eps  # absolute percentage points, well below a quoted tick
    grid = (np.abs(start-a/10000) <= tol) & (np.abs(end-b/10000) <= tol)
    return np.where(grid, ((b-a)/100)/100, end-start)


def _regimes(series,meta):
    """At least three available matching start-date factors for current desk/A37."""
    s = lambda symbol: series.get(symbol, pd.Series(dtype=float))
    def trend(symbol):
        x = s(symbol)
        breaks = meta.get(symbol,{}).get("coverage_breaks",[])
        if breaks:
            groups = np.searchsorted(breaks,x.index.to_numpy("datetime64[D]").astype(int),side="right")
            mean = x.groupby(groups).transform(lambda z:z.rolling(50,min_periods=50).mean())
        else:
            mean = x.rolling(50,min_periods=50).mean()
        return (x>mean).astype(float).where(mean.notna())
    vix = s("VIX")
    short, long = s("US2Y").align(s("US10Y"))
    slope = pd.Series(_rate_move(short.to_numpy(), long.to_numpy())*100, index=short.index)
    vclass = pd.Series(np.where(vix<15,0,np.where(vix<=20,1,2)),index=vix.index)
    yclass = pd.Series(np.where(slope<0,0,np.where(slope<=50,1,2)),index=slope.index)
    table = pd.concat([trend("DXY"),vclass.where(vix.notna()),yclass.where(slope.notna()),trend("SPX")],
                      axis=1).sort_index()
    available = table.dropna(thresh=3)
    if available.empty:
        return pd.Series(dtype=bool), None
    latest = available.iloc[-1]
    return table.eq(latest,axis=1).sum(axis=1)>=3, latest.name.date().isoformat()


def _changes(levels, tenor, is_rate):
    start, end = levels[:-tenor], levels[tenor:]
    if is_rate:
        return np.ascontiguousarray(_rate_move(start, end))
    return np.ascontiguousarray(np.divide(end-start,np.abs(start),out=np.full(len(start),np.nan),
                                          where=start!=0)*100)


def _sizes(rate):
    return np.array([25.,50.] if rate else [2.,5.])


def _valid_levels(x, rate):
    """A finite zero yield is a valid bp endpoint. Preserve percentage exclusions."""
    return np.isfinite(x) if rate else np.isfinite(x) & (x != 0)


def _targets(x,t,rate,groups):
    ok = groups[:-t]==groups[t:]
    delta = _changes(x,t,rate)[ok]
    valid_entry = _valid_levels(x[:-t][ok], rate)
    cut = _sizes(rate) / (100 if rate else 1)
    return np.array([np.mean((direction*delta>=k)&valid_entry) if len(delta) else np.nan
                     for direction in (1,-1) for k in cut])


def _setup(raw_dir,metadata,as_of,previous_meta=None):
    meta, series = _load_input(raw_dir,metadata,as_of,previous_meta)
    regime, regdate = _regimes(series,meta)
    pack = {}
    recent = int((pd.Timestamp(as_of)-pd.DateOffset(years=1)).to_datetime64().astype("datetime64[D]").astype(int))
    for sym,x in series.items():
        days = x.index.to_numpy("datetime64[D]").astype(np.int32)
        rate = meta[sym]["unit"] in ("bp","bps") or meta[sym].get("asset_class")=="rates"
        values = x.to_numpy(dtype=np.float64)
        groups = np.searchsorted(meta[sym]["coverage_breaks"],days,side="right")
        rec = days>=recent
        pack[sym] = (days,values,rate,
                     {t:(_targets(values,t,rate,groups),_targets(values[rec],t,rate,groups[rec])) for t in TENORS},
                     regime.reindex(x.index,fill_value=False).to_numpy(dtype=np.uint8),groups)
    return meta, pack, regdate, recent


def _pair_rows(left, right, recent, ci, kernel):
    x, y, i = np.intersect1d(left[0],right[0],assume_unique=True,return_indices=True)
    pa,pc = left[1][y],right[1][i]
    sizes = _sizes(left[2])
    va, vc = _valid_levels(pa,left[2]), _valid_levels(pc,right[2])
    by_side = [[],[]]
    for ti,t in enumerate(TENORS):
        if len(x)<t+50:
            continue
        covered = (left[5][y[:-t]]==left[5][y[t:]]) & (right[5][i[:-t]]==right[5][i[t:]])
        starts, expiry = x[:-t][covered], x[t:][covered]
        if len(starts)<50:
            continue
        at = int(starts.searchsorted(recent))
        ok_c = vc[:-t].astype("u1")
        ok = (va[:-t] & va[t:] & vc[:-t] & vc[t:]).astype("u1")
        arguments = np.full((2,2,2,len(COLS)-4), np.nan)
        kernel(len(starts),t,at,int(left[2]),int(right[2]),_changes(pa,t,left[2])[covered],_changes(pc,t,right[2])[covered],
               ok[covered],ok_c[covered],left[4][y[:-t]][covered],expiry,sizes,
               *left[3][t],SEED,arguments)
        for side in (0,1):
            for ki in (0,1):
                for hi in (0,1):
                    row = arguments[side,ki,hi]
                    if np.isfinite(row[3]):
                        by_side[side].append([ci,ti,ki,hi,*row.tolist()])
    return by_side


def _native_number(value):
    if not math.isfinite(value):
        return None
    if int(value)==value:
        return int(value)
    return round(value,6)


def _encode(rows):
    # Arrays carry derived aggregate cells ONLY. gzip + base64 has portable browser decoders.
    text = json.dumps(rows,allow_nan=False,separators=(",",":")).encode()
    return base64.b64encode(gzip.compress(text,compresslevel=2,mtime=0)).decode("ascii")


def load_shard(path):
    header = json.loads(Path(path).read_text())
    rows = json.loads(gzip.decompress(base64.b64decode(header["data"])))
    return header, [dict(zip(header["columns"],row)) for row in rows]


def _previous(path):
    if not path or not path.is_file():
        return {},{}
    header, rows = load_shard(path)
    grouped = {}
    for row in rows:
        sym = header["candidates"][row["ci"]]
        grouped.setdefault(sym,[]).append([row[k] for k in COLS])
    return header, grouped


def _mark(meta, sym):
    row = meta[sym]
    return {"status":row.get("status") or "unavailable",
            "last_date":row.get("last_date") or None,
            "stale":row.get("stale") in (True,"True","true",1),
            "error":public_error(row.get("error")) or None}


def _write_anchor(symbol):
    reg = _REGISTRY
    meta,series,regdate,recent = reg["state"]
    cutoff, out, previous = reg["cutoff"],reg["out"],reg["previous"]
    kernel = reg["_kernel"]
    symbols = sorted(set(meta)-{symbol})
    paths = [out/"anchors"/(symbol+"_"+d+".json") for d in ("up","down")]
    olds = [_previous((previous/"anchors"/p.name) if previous else None) for p in paths]
    left = series.get(symbol)
    flag = _mark(meta,symbol)
    data, status = [[],[]],[[],[]]
    for ci,sym in enumerate(symbols):
        cand = _mark(meta,sym)
        right = series.get(sym)
        error = flag["error"] or cand["error"]
        keep_prior = left is None or right is None or any(failed_input(meta[k]) for k in (symbol,sym))
        could_compute = left is not None and right is not None
        if could_compute and (not keep_prior or not all(sym in old[1] for old in olds)):
            pair = _pair_rows(left,right,recent,ci,kernel)
            # Convert to fixed precision after estimating the statistics. Keeps all counts integral.
            pair = [[[*r[:4],*[_native_number(z) for z in r[4:]]] for r in side] for side in pair]
        else:
            pair = ([],[])
        for direction in (0,1):
            old, stored = olds[direction]
            previous_rows = stored.get(sym,[])
            fresh_rows = pair[direction]
            # A partial cold backfill may have enough windows to score 1M while
            # losing years of known history or dropping the old 1Y tenor entirely.
            # Keep the previous complete pair table and its actual date until the
            # source reports a complete history or catches up.
            history_incomplete = any(meta[k].get("history_sufficient") is False for k in (symbol,sym))
            # Compare all tenor coverages; observations and expiry are shared
            # across strike/target settings within a tenor.
            fresh_span = {r[1]:(r[7],r[26]) for r in fresh_rows}
            old_span = {r[1]:(r[7],r[26]) for r in previous_rows}
            regressed = any(t not in fresh_span or fresh_span[t][0]<n or fresh_span[t][1]<end
                            for t,(n,end) in old_span.items())
            improved = any(t not in old_span or n>old_span[t][0] or end>old_span[t][1]
                           for t,(n,end) in fresh_span.items())
            use_previous = bool(previous_rows) and (keep_prior or not fresh_rows or
                                                    ((history_incomplete or error) and regressed) or
                                                    (error and not improved))
            if use_previous:
                rows = [[ci,*r[1:]] for r in previous_rows]
                previous_ci = old["candidates"].index(sym)
                prior_state = old.get("candidate_status",[])[previous_ci] if old.get("candidate_status") else {}
                stat_asof = prior_state.get("statistics_as_of") or old["as_of"]
                # Older schema versions only tagged the global regime. Its date is
                # reliable for that row only when it was actually calculated then.
                held_regime = prior_state.get("regime_date",old.get("regime_date")
                                               if stat_asof==old["as_of"] else None)
                why = "carried_prior"
            else:
                rows = pair[direction]
                stat_asof = cutoff if rows else None
                held_regime = regdate if rows else None
                why = ("calculated" if not error else "calculated_cached" if keep_prior else
                       "calculated_partial") if rows else "unavailable"
            data[direction].extend(rows)
            status[direction].append({"status":why,"statistics_as_of":stat_asof,"regime_date":held_regime,
                    "last_expiry":_iso(max(r[26] for r in rows)) if rows else None,
                    "stale":bool(flag["stale"] or cand["stale"] or use_previous),
                    "reason":error or ("incomplete history" if use_previous and regressed else
                                       "insufficient common observations" if not rows else None)})
    for di,d in enumerate(("up","down")):
        rate = (meta[symbol]["unit"] in ("bp","bps") or meta[symbol].get("asset_class")=="rates")
        header = dict(v=1,as_of=cutoff,anchor=symbol,direction=d,history_start=START,
                      lookback_years=int(pd.Timestamp(cutoff).year)-2005+1,
                      unit="bp" if rate else "%",tenors=list(TENORS),thresholds=_sizes(rate).astype(int).tolist(),
                      targets=list(TARGETS),candidates=symbols,columns=COLS,regime_date=regdate,
                      observation_date=flag["last_date"],anchor_status=flag,candidate_status=status[di],
                      bootstrap_draws=DRAWS,codec="gzip+base64+json",data=_encode(data[di]))
        encoded = json.dumps(header,allow_nan=False,separators=(",",":"))
        if len(encoded.encode("utf8"))>=400_000:
            raise ValueError(f"Anchor shard over 400kB: {paths[di].name}")
        paths[di].write_text(encoded+"\n",encoding="utf8")
    return sum(len(side) for side in data)


def scan_all(raw_dir,metadata,as_of,out_dir,previous_dir=None,workers=2,anchors=None):
    """Compute all ordered candidate sides; optional anchor subset for QA and sample export."""
    root=Path(out_dir)
    (root/"anchors").mkdir(exist_ok=True,parents=True)
    as_of=str(as_of)[:10]
    previous_index = Path(previous_dir)/"hybrid.json" if previous_dir else None
    published = (json.loads(previous_index.read_bytes()).get("universe",[])
                 if previous_index and previous_index.is_file() else [])
    previous_meta = published if isinstance(published,dict) else {r["symbol"]:r for r in published}
    state=_setup(raw_dir,metadata,as_of,previous_meta)
    chosen=sorted(state[0] if anchors is None else set(anchors))
    _kernel()  # Build once; Linux forked workers inherit the read-only inputs and kernel.
    _REGISTRY.update(state=state,cutoff=as_of,out=root,previous=Path(previous_dir) if previous_dir else None)
    if workers>1 and len(chosen)>1:
        with mp.get_context("fork").Pool(min(workers,len(chosen))) as pool:
            counts=list(pool.imap_unordered(_write_anchor,chosen,chunksize=1))
    else:
        counts=[_write_anchor(sym) for sym in chosen]
    return {"anchors":len(chosen),"shards":len(chosen)*2,"rows":sum(counts),"regime_date":state[2]}
