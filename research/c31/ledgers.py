"""Reconcilable date, case and maturity ledgers. Levels stay outside git."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from asiaflows import build

from .inference import NA, mean, median, up
from .match import absorption, KOREA
from .currency import reference_label
from .observations import KR, TW, JP
from .prices import GRID, YEAR, LABEL, HORIZONS, date_label


def labels(x):
    return np.where(x < 0, "", LABEL[np.maximum(0,x)])


def cash_leg(state, fx, source, key, dates, w):
    spec = next(s.copy() for s in build.SERIES if s["src"] == source)
    spec["key"] = key
    amounts = dict(build.to_usd(spec, state["raw"], fx))
    a = pd.Series([amounts.get(str(k.date()), np.nan) for k in dates], index=dates)
    return a.rolling(w).sum().round(2).to_numpy()


def history_panel(designs, panel, state, fx, out):
    """Once per date and window. Controls, tails, joint components and all local price legs."""
    states, counter, mix, joint = [], [], [], []
    for d in designs.values():
        line, w = d.line, d.w
        first, last = d.f.index[0], d.f.index[-1]
        states.append(dict(line=d.key, window=w, frequency=line.freq, first=str(first.date()),
                           last=str(last.date()), dates=len(d.date),
                           gaps=int(d.f.flow.isna().sum()), sums=int(np.isfinite(d.amount).sum()),
                           ranked=int(np.isfinite(d.rank).sum()),
                           matched=int((d.matches >= 0).sum()), reference=line.reference if not d.members else "mean_index_z"))
        if d.members:
            extra = d.extra["raw_ranks"].add_prefix("pct_").reindex(d.f.index)
            extra["region"], extra["window"] = d.key, d.w
            extra["aggregate_pct"] = d.rank
            extra["usd_mn"], extra["gate"], extra["reference_z"] = d.amount, labels(d.gate), d.reference
            extra["ordinary_date"] = np.where(d.matches < 0, "", labels(d.date[d.matches]))
            joint.append(extra.rename_axis("date").reset_index())
            continue
        base = pd.DataFrame(dict(line=d.key, window=w, frequency=line.freq, date=labels(d.date),
                                 known=labels(d.gate), start=labels(d.begin), usd_mn=d.amount, past=d.f.past.to_numpy(),
                                 percentile=d.f.pct.to_numpy(), usable_rank=d.rank, run=d.f.run.to_numpy(),
                                 ref_z=d.reference, match=np.where(d.matches<0,"",labels(d.date[d.matches])),
                                 matched_z=np.where(d.matches<0,NA,d.reference[d.matches])))
        if line.freq != "monthly":
            for k in ["dividend","msci","holiday","msci_proxy"]:
                base[k] = line.special[k].to_numpy(dtype=int)
            if "fx" in d.extra:
                dual = d.extra["fx"][1]
                base["divergence_match"] = np.where(dual < 0, "", labels(d.date[dual]))
        for leg, name in zip(("fx","eq","y","extra","extra2"), line.targets):
            t = panel[name]
            past = d.backward(t)
            base[leg] = name
            base[leg+"_cost"] = t.cost
            base[leg+"_prior"] = past.previous
            base[leg+"_during"] = past.value
            base[leg+"_z"] = past.day_z
            base[leg+"_window_z"] = past.score
            base[leg+"_mark"] = labels(past.end)
            base[leg+"_entry"] = labels(t.future(1).entry[d.gate])
            for h in HORIZONS:
                path = t.future(h)
                base[leg+f"_{h}"] = path.obs[d.gate]
                base[leg+f"_exit_{h}"] = labels(path.exit[d.gate])
        mix.append(base)
        if d.key in (KR, "kr_foreign_kosdaq", TW):
            if d.key == KR:
                amounts = absorption(d, designs)
            elif d.key == TW:
                trusts = cash_leg(state, fx, "twse", "trusts", d.f.index, w)
                amounts = dict(institution=trusts, retail=NA, other=-trusts-d.amount,
                               who=np.where(np.isfinite(trusts), "trusts_and_unclassified", "unobserved"))
            else:
                person = cash_leg(state, fx, "kosdaq", "personal", d.f.index, w)
                inst = cash_leg(state, fx, "kosdaq", "institutional", d.f.index, w)
                amounts = dict(retail=person, institution=inst, other=-person-inst-d.amount,
                               who=np.where(np.isfinite(person+inst), "reported_buckets", "unobserved"))
            cut = base[["line","window","date","known","usd_mn","usable_rank","ref_z","fx_during",
                        "fx_z","fx_entry","fx_5","fx_20","fx_cost","eq_during","eq_5","eq_20","eq_cost"]].copy()
            for k,v in amounts.items():
                cut[k] = v
            cut = cut[(cut.usable_rank <= 10) | (cut.usable_rank >= 90)]
            counter.append(cut)
    put(pd.concat(mix, ignore_index=True), out/"history.csv.gz")
    put(pd.concat(joint, ignore_index=True), out/"joint_dates.csv")
    put(pd.concat(counter, ignore_index=True), out/"other_side.csv")
    put(pd.DataFrame(states), out/"coverage.csv")


def put(df, path):
    """Byte-stable CSVs, including compressed ledgers."""
    gzip = {"method":"gzip","mtime":0,"compresslevel":6} if path.suffix == ".gz" else None
    df.to_csv(path, index=False, float_format="%.9g", lineterminator="\n", compression=gzip)


def context_panels(frame):
    """Show all-vs-excluded and on-calendar results, including the size of the change."""
    join = ["line", "window", "side", "market", "h"]
    base = frame[(frame.family=="tail") & (frame.threshold==10)].set_index(join)
    subs = frame[frame.family=="calendar"].copy()
    subs["tag"] = subs.screen.str[3:]
    cols = ["test_id", "n", "mean", "normal", "excess", "q"]
    keep = ["test_id", "n", "mean", "normal", "excess", "pre_excess", "late_excess", "q"]
    parts = []
    for k in ("dividend", "msci", "holiday", "any"):
        ex = subs[subs.screen=="ex_"+k].set_index(join)
        only = subs[subs.screen=="on_"+k].set_index(join)
        result = ex[keep].add_prefix("without_").join(only[cols].add_prefix("only_"))
        result = result.join(base[[*cols,"unit","cost"]].rename(columns={c:"all_"+c for c in cols}))
        result["filter"] = k
        result["added_to_gap"] = result.all_excess - result.without_excess
        parts.append(result.reset_index())
    return pd.concat(parts, ignore_index=True)


def snapshot(state, tab, lines, panel, out):
    """Current observations, clock and amount. Never issue advice or show stale levels."""
    rows = []
    for key,line in lines.items():
        x = tab["lines"][key]
        daily = line.freq == "daily"
        w = 20 if daily else 4
        wd = x["windows"][str(w)]
        f = line.window(w, raw_tab=True)
        date, begin, prev = (np.asarray(k,dtype="datetime64[D]") for k in (
            f.index, f.begin, f.begin.shift(w)))
        from .prices import days
        dated = {}
        for name in line.home:
            tape = panel[name]
            k = tape.backward(days(date), days(begin), days(prev), line.freq)
            dated[name] = {"last_available":tape.last, "end":date_label(k.end[-1]) or None,
                           "unit":tape.unit,"during":round(float(k.value[-1]),5) if np.isfinite(k.value[-1]) else None,
                           "z":round(float(k.score[-1]),4) if np.isfinite(k.score[-1]) else None}
        rows.append(dict(id=key, as_of=x["as_of"], known=x["known"], behind=x["behind"],
                         windows={k:[a["sum"],a["pct"],a["n"]] for k,a in x["windows"].items()},
                         run=int(f.run.iat[-1]), frequency=line.freq, during_window=w,
                         markets=dated, sentence=x["sentence"]))
    def value(key):
        return tab["lines"][key]["windows"]["1"]["sum"]
    buckets = {k:value(k) for k in (KR, *KOREA)}
    if None not in buckets.values() and len({tab["lines"][k]["as_of"] for k in buckets}) == 1:
        buckets["unclassified"] = round(-sum(buckets.values()), 2)
    doc = dict(as_of=state["built_at"], windows="USD mn, own-past percentile, earlier observations at least as large in that direction",
               currency="Positive is stronger local. During measures the reporting window, not post-publication.",
               counts="Windows in published days or reporting weeks. Post-release comparisons in flows_stats.json.",
               kospi_latest_usd_mn=buckets, lines=rows)
    (out/"today.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def fingerprints(work, out):
    file_rows = []
    for path in sorted((work/"panel").glob("*.csv")):
        file_rows.append({"market":path.stem, "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                          "rows":sum(1 for line in path.open())-1})
    put(pd.DataFrame(file_rows), out/"price_hashes.csv")


def quiet_days(designs, panel, state, fx, out):
    """All top/bottom decile windows with |window z| <= 0.25, including unexpired events."""
    tables = []
    for d in designs.values():
        if d.members or d.line.freq == "monthly":
            continue
        is_tail = (d.rank <= 10) | (d.rank >= 90)
        dates, w = d.f.index, d.w
        if d.key == KR:
            other = absorption(d, designs)
        elif d.key == TW:
            trusts = cash_leg(state, fx, "twse", "trusts", dates, w)
            other = dict(retail=NA, institution=trusts, other=-trusts-d.amount,
                         who=np.where(np.isfinite(trusts),"trusts_plus_residual","unobserved"))
        elif d.key == "kr_foreign_kosdaq":
            a = cash_leg(state, fx, "kosdaq", "personal", dates, w)
            b = cash_leg(state, fx, "kosdaq", "institutional", dates, w)
            other = dict(retail=a, institution=b, other=-a-b-d.amount,
                         who=np.where(np.isfinite(a+b),"reported_buckets","unobserved"))
        else:
            other = dict(retail=NA, institution=NA, other=NA, who="unobserved")
        for name in d.line.targets:
            tape = panel[name]
            q = d.backward(tape)
            mask = is_tail & (np.abs(q.score) <= .25)
            if not mask.any():
                continue
            x = pd.DataFrame(dict(line=d.key, window=w, date=labels(d.date), gate=labels(d.gate),
                                  market=name, unit=tape.unit, usd_mn=d.amount, percentile=d.rank,
                                  prior=q.previous, during=q.value, z=q.score, cost=tape.cost, **other))
            for h in HORIZONS:
                forward = tape.future(h)
                x[f"after_{h}"] = forward.obs[d.gate]
                x[f"end_{h}"] = labels(forward.exit[d.gate])
            tables.append(x[mask])
    put(pd.concat(tables, ignore_index=True), out/"quiet.csv")


def double_check(designs, panel, null, reference, thin=None):
    """Second-clock diagnostic. No return at a noon fixing is called a New York close."""
    from .study import exposures, audit_rows
    from .match import screens, SCREENS, DIRECTIONS, Screen, Design
    from .inference import cluster
    rows = []
    for d in designs.values():
        k = d.line.home[0]
        if d.members or k not in reference:
            continue
        t = reference[k]
        compare = [s for s in screens(d, panel, designs) if s.family in ("tail","monthly")]
        dated = d
        if k != "USDVND" and d.line.fx_sign and d.w in SCREENS.get(d.line.freq, ()):
            # The currency check is contemporaneous at a distinct fixing.
            # Do not use a Fed mark as a feature until the publication buffer passes.
            mark = d.backward(t)
            base = d.f.copy()
            available = t.available[(t.d.searchsorted(d.date,side="right")-1).clip(min=0)]
            eligible = np.isfinite(mark.score)
            gate = np.maximum.accumulate(np.maximum(d.gate,np.where(eligible,available,-1)))
            base["known"] = pd.to_datetime(gate, unit="D", origin="2000-01-01")
            dated = Design(d.line,d.w,base,d.reference,d.ordinary)
            ctrl = dated.match((d.rank <= 10) | (d.rank >= 90), second=mark.score)
            for side in DIRECTIONS:
                direction = 1 if side=="buy" else -1
                tail = d.tail(side,10) & (direction*d.amount>0)
                mask = tail & (mark.value*direction*d.line.fx_sign <= 0) & (dated.gate < len(GRID))
                compare.append(Screen("divergence","holds_or_opposes",side,mask,ctrl,10))
        for s in compare:
            for h in HORIZONS:
                path = t.future(h)
                design = dated if s.family=="divergence" else d
                _, _, i, j = exposures(design,s,t,h)
                a, b = design.gate[i], design.gate[j]
                when, x, y = cluster(a, path.obs[a], path.obs[b])
                diff = x-y
                early = YEAR[when] <= 2018
                p, valid = null.paired(path.obs, a, b, mean(diff))
                code = f"F{len(rows)+1:05d}"
                if thin is not None and 3 <= len(when) <= 9:
                    thin.extend(audit_rows(design, s, t, h, code, i, j, p, "fixing", d.backward(t)))
                rows.append(dict(test_id=code, line=d.key, window=d.w, family=s.family, side=s.direction, tail=s.threshold,
                                 market=k, h=h, unit="%", cost=t.cost,
                                 benchmark=reference_label(k),
                                 n=len(when), median=median(x), normal_median=median(y), up=up(x),
                                 normal_up=up(y), mean=mean(x), usual=mean(y), excess=mean(diff),
                                 pre_n=int(early.sum()), pre_excess=mean(diff[early]),
                                 late_n=int((~early).sum()), late_excess=mean(diff[~early]),
                                 p=p, valid_draws=valid))
    return rows
