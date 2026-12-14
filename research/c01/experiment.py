"""One-pass outcome engine. All public entry points go through run.py and its locks."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from copy import copy
import multiprocessing as mp

import numpy as np
import pandas as pd

from design import (ASSETS, DRAWS, FAMILY, HORIZONS, KEY, MEASURES, SPLITS, csv,
                    digest, load_json, read, utc, validate, variants)
from features import History
from inference import (LAYOUT, N_BUCKETS, deflation, distribution, influence, joint,
                       placebo_a, placebo_b, stationary)

MOMENTS = ["sr", "skew", "kurtosis_values", "n_eff"]
OUT = [*MEASURES, *MOMENTS]
SHIFTS = ("null", "A", "B")


def paths(frame, meta, h, split):
    """Panel passed here has already been right-truncated at split end."""
    length = len(frame)
    if length <= h:
        return None
    first, last = SPLITS[split]
    assert frame.date.max() <= pd.Timestamp(last)
    group = frame.segment.to_numpy()
    open_ = frame.open.to_numpy(float)
    close = frame.close.to_numpy(float)
    a = frame.atr.to_numpy()
    vol = frame.tercile.to_numpy()
    valid = ((frame.date.to_numpy()[:-h] >= np.datetime64(first)) & (group[:-h] == group[h:])
             & (vol[:-h] > 0) & (a[:-h] > 0) & np.isfinite(a[:-h])
             & np.isfinite(open_[1:length-h+1]) & (open_[1:length-h+1] != 0))
    t = np.flatnonzero(valid)
    if not len(t):
        return None
    O, A = open_[t+1], a[t]
    cost = np.full(len(t), meta.cost_quote) if pd.notna(meta.cost_quote) else meta.fallback_atr*A
    gross = close[t+h] - O
    sign = np.array([1., -1.])
    signed = gross[:,None]*sign
    net = signed - cost[:,None]
    unit = net if meta.asset_class == "Rates" else 100.*net / abs(O[:,None])
    exit_move = signed.copy()
    open_sides = np.ones_like(signed, dtype=bool)
    for d in range(1, h):
        day = (close[t+d] - O)[:,None]*sign
        hit = open_sides & (day <= -1.5*A[:,None])
        exit_move[hit] = day[hit]
        open_sides[hit] = False
    risk = 1.5*A[:,None]
    response = np.stack([net/A[:,None], unit, exit_move/risk,
                         (exit_move - cost[:,None])/risk], axis=2)
    assert np.isfinite(response).all()
    return t, gross/A, response


def quantiles(x, weights):
    if weights is None:
        return np.quantile(x, [.05,.50,.95], method="linear")
    order = np.argsort(x, kind="stable")
    w = weights[order]
    middle = np.cumsum(w) - w*.5
    scale = (middle - middle[0])/(middle[-1]-middle[0])
    return np.interp([.05,.50,.95], scale, x[order])


def estimate(samples, controls):
    """Each input array has columns x, y, gross R and net R."""
    k = len(samples)
    if not k:
        return np.r_[0., 0., np.full(len(OUT)-2, np.nan)]
    count = sum(map(len,samples))
    data = samples[0] if k == 1 else np.concatenate(samples)
    w = None if k == 1 else np.concatenate([np.full(len(s), 1./(k*len(s))) for s in samples])
    means = np.mean(data, axis=0) if k == 1 else np.mean([s.mean(axis=0) for s in samples], axis=0)
    diffs = means - np.mean(controls, axis=0)
    result = [count,k]
    for idx in (0,1):
        x = data[:,idx]
        q5, med, q95 = quantiles(x,w)
        result += [means[idx], med, np.average(x>0,weights=w),q5,q95]
    result += [means[2],means[3],diffs[0],diffs[1],diffs[3]]
    centered = data[:,3]-means[3]
    sd = np.sqrt(np.average(centered**2,weights=w))
    n_eff = float(count) if k == 1 else float(1./(w@w))
    if sd > 0 and np.ptp(data[:,3]) > 0 and n_eff >= 2:
        z = centered/sd
        result += [means[3]/sd, np.average(z**3,weights=w), np.average(z**4,weights=w), n_eff]
    else:
        result += [np.nan,np.nan,np.nan,n_eff]
    return np.array(result)


def orientations(fr, names, t, gross, split, locked, asset, h):
    """Constrained sign learning, only when the mandate leaves it open."""
    raw = np.nan_to_num(fr[names].to_numpy(float)[t], nan=0).astype(np.int8)
    fitted = []
    for col, name in enumerate(names):
        mask = raw[:,col] != 0
        if split == "is":
            side = 1
            if FAMILY[name] == "Trend":
                side = (0 if not mask.any() else
                        (-1 if np.mean(gross[mask]*raw[mask,col]) < 0 else 1))
            fitted.append(dict(asset=asset, variant=name, h=h, orientation=side, is_n=int(mask.sum())))
        else:
            side = locked[asset, name, h]
        raw[:,col] *= int(side)
    return raw, fitted


def empty_data(names):
    return dict(y=np.zeros((0,len(names),4)), active=np.zeros((0,len(names)),bool),
                membership=np.zeros((0,N_BUCKETS),bool))


def aggregate(asset, env, panel, plans):
    """The read-only price paths have already been evaluated once."""
    meta = env.history.inv.loc[asset]
    names = variants(meta.asset_class, meta.has_cot)
    results, fitted = [], []
    for h in HORIZONS:
        indices = env.index[asset,h]
        measurements = np.tile(estimate([],[]), (len(indices),1))
        plan = plans[h]
        store = env.parts / f"{asset}_{h}.npz"
        if plan is None:
            if env.split == "is":
                for v in names:
                    fitted.append(dict(asset=asset,variant=v,h=h,
                                       orientation=0 if FAMILY[v]=="Trend" else 1,is_n=0))
            np.savez(store, **empty_data(names))
        else:
            t, gross, response = plan
            sample = panel.iloc[t]
            sides, orientation = orientations(panel, names, t, gross, env.split, env.fixed, asset, h)
            fitted += orientation
            active = sides != 0
            membership = np.column_stack([(sample[g].to_numpy()==b) for g,b in LAYOUT])
            # Inactive outcomes vanish in matrix products. They never count as trades.
            y = response[np.arange(len(t))[:,None], (sides < 0).astype(int), :] * active[:,:,None]
            np.savez(store, y=y, active=active, membership=membership)
            for c in range(len(names)):
                if not active[:,c].any():
                    continue
                control = y[active[:,c], c, :].mean(axis=0)
                for b in range(N_BUCKETS):
                    selected = active[:,c] & membership[:,b]
                    if selected.any():
                        measurements[c*N_BUCKETS+b] = estimate([y[selected,c,:]], [control])
            dates = env.days.get_indexer(sample.date)
            assert (dates >= 0).all() and (np.diff(dates)>0).all()
            aux = influence(active, y[:,:,0], y[:,:,3], membership)
            assert np.allclose(aux.sum(axis=0),0,atol=1.e-10)
            env.draws["null"][indices] = (env.weights[:,dates].astype(float) @ aux).T
            a = placebo_a(env.split, asset, h, active, y[:,:,0], membership)
            b = placebo_b(env.split, asset, h, sides, sample.tercile.to_numpy(),
                          response[:,:,3], membership)
            env.draws["A"][indices] = a.reshape(-1,DRAWS)
            env.draws["B"][indices] = b.reshape(-1,DRAWS)
        results.append((indices,measurements))
    return asset, results, fitted


def pooled(env, stats):
    """Build pool distributions from exact observations and paired constituent controls."""
    for group, assets in ASSETS.items():
        pool = "@" + group
        pools = variants(group, env.history.inv.loc[assets,"has_cot"].any())
        members = {a:variants(group,env.history.inv.at[a,"has_cot"]) for a in sorted(assets)}
        for h in HORIZONS:
            samples = {}
            for a in members:
                with np.load(env.parts / f"{a}_{h}.npz") as stored:
                    samples[a] = dict(stored)
            for i, v in enumerate(pools):
                matches = []
                for a, names in members.items():
                    if v not in names:
                        continue
                    c = names.index(v)
                    item = samples[a]
                    fire, y = item["active"][:,c], item["y"][:,c,:]
                    if fire.any():
                        matches.append((env.index[a,h][c*N_BUCKETS], y, fire,
                                        item["membership"], y[fire].mean(axis=0)))
                for j in range(N_BUCKETS):
                    idx = env.index[pool,h][i*N_BUCKETS+j]
                    trades, controls, indices = [], [], []
                    for start, y, fire, membership, ref in matches:
                        mask = fire & membership[:,j]
                        if mask.any():
                            trades.append(y[mask])
                            controls.append(ref)
                            indices.append(start+j)
                    stats[idx] = estimate(trades,controls)
                    if indices:
                        for value in env.draws.values():
                            value[idx] = value[indices].mean(axis=0)
    return stats


class Run:
    def __init__(self, root, outdir, split, registered):
        self.split, self.output = split, outdir
        receipt = load_json(registered / "manifest.json")
        self.permit = split != "holdout"
        validate(receipt, registered, require_candidates=not self.permit)
        if not self.permit:
            runs = receipt["holdout_runs"]
            permit = root / "holdout.open"
            if len(runs)!=1 or not permit.exists() or permit.read_text() != runs[0]["started_utc"]:
                raise RuntimeError("Holdout has no unique active receipt")
            with (root / "holdout.consumed").open("x") as f:
                f.write(utc())
            self.permit = True
        self.history = History(root / "inputs")
        self.grid = read(registered / "grid.csv")
        assert self.grid.cell.is_unique and len(self.grid)==receipt["total_cells"]
        self.index = {}
        for (a,h), block in self.grid.groupby(["asset","h"],sort=False):
            idx = block.index.to_numpy()
            group = block.asset_class.iloc[0]
            cot = (self.history.inv.at[a,"has_cot"] if not a.startswith("@")
                   else self.history.inv.loc[ASSETS[group],"has_cot"].any())
            labels = [(v,g,b) for v in variants(group,cot) for g,b in LAYOUT]
            assert block[["variant","regime","bucket"]].to_numpy().tolist()==[list(z) for z in labels]
            self.index[a,h] = idx
        self.fixed = ({} if split=="is" else read(outdir / "directions.csv").set_index(
            ["asset","variant","h"]).orientation.to_dict())
        self.reductions = []
        self.allocate(outdir)

    def allocate(self, outdir):
        split = self.split
        self.output = outdir
        self.parts = outdir / (split + "_parts")
        self.parts.mkdir(parents=True, exist_ok=False)
        self.days, self.weights = stationary(split)
        np.save(outdir / (split + "_weights.npy"), self.weights)
        self.draws = {name:np.lib.format.open_memmap(outdir / f"{split}_{name}.npy",
            shape=(len(self.grid),DRAWS), mode="w+",dtype=np.float64) for name in SHIFTS}


# Fork after building the read-only calendar and opening disjoint slices of the output maps.
# Linux workers do not share mutable Python state or global random generators.
_CONTEXT = None


def calculate(asset):
    env = _CONTEXT
    views = [env] + env.reductions
    panels = [v.history.panel(asset, through=SPLITS[env.split][1]) for v in views]
    for other in panels[1:]:
        if not other.equals(panels[0]):
            raise RuntimeError(f"Twin input discrepancy: {asset}")
    # One date × side × horizon payoff tape. The twin uses only its own
    # signals and these immutable paths. The two replicas are separate audits.
    assert env.permit
    plans = {h: paths(panels[0], env.history.inv.loc[asset], h, env.split) for h in HORIZONS}
    for plan in plans.values():
        if plan is not None:
            for arr in plan:
                arr.setflags(write=False)
    return [aggregate(asset, v, panel, plans) for v, panel in zip(views,panels)]


def evaluate(root, outdir, split, registered, workers, twin=None):
    global _CONTEXT
    assert _CONTEXT is None
    env = _CONTEXT = Run(root, outdir, split, registered)
    if twin is not None:
        second = copy(env)
        second.history = History(twin / "inputs")
        second.fixed = read(twin / "summary" / "directions.csv").set_index(
            ["asset","variant","h"]).orientation.to_dict()
        second.allocate(twin / "summary")
        second.reductions = []
        env.reductions.append(second)
    views = [env] + env.reductions
    matrices = [np.zeros((len(v.grid),len(OUT))) for v in views]
    orientations_by_view = [[] for _ in views]
    with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as pool:
        for k,records in enumerate(pool.map(calculate, env.history.inv.index),1):
            for j,(asset, rows, orientation) in enumerate(records):
                for index, values in rows:
                    matrices[j][index] = values
                orientations_by_view[j].extend(orientation)
            if k % 5 == 0:
                print(utc(), split, k, "assets processed",flush=True)
    tables = [reduce_tables(*args) for args in zip(views, matrices, orientations_by_view)]
    _CONTEXT = None
    return tables[0]


def reduce_tables(env, stats, fitted):
    df = env.grid.copy()
    outdir, split = env.output, env.split
    if split == "is":
        fit = pd.DataFrame(fitted).sort_values(["asset","variant","h"])
        assert len(fit)==len(df[df.bucket.eq("all") & ~df.asset.str.startswith("@")])
        csv(fit, outdir / "directions.csv")
    print(utc(), split, "pools",flush=True)
    pooled(env, stats)
    df[OUT] = stats
    df[["n","members"]] = df[["n","members"]].astype(int)
    assert (df.n.gt(0)==df.ev_net.notna()).all()
    for x in env.draws.values():
        x.flush()
    distribution(df, env.draws["A"], "a", "delta_atr")
    distribution(df, env.draws["B"], "b", "ev_net")
    spa = joint(df, env.draws["null"], len(env.days))
    deflation(df)
    csv(spa, outdir / f"spa_{split}.csv")
    csv(df, outdir / f"cells_{split}.csv.gz")
    print(utc(), split, "done",len(df),"rows",int(df.n.gt(0).sum()),"observed",flush=True)
    return df
