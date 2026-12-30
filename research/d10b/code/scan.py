"""Build the turn paths and D10 comparators. No inference or discretionary filters here."""
import argparse
from collections import defaultdict
import numpy as np
import pandas as pd

from inputs import ALL, ASIA, CODE, END, INVERSE, OLD, PROXY, REUSE, WORK, history
from panel import (D10_COVER, D10_EVENTS, STATE, bars_for, common, controls, features, fx,
                   t06)
from early import early, closes

WINDOWS = {"W1": "23 Dec close to 08 Jan close", "W2": "24 Dec close to 08 Jan close",
           "Dec23": "23 Dec close to 31 Dec close", "Dec24": "24 Dec close to 31 Dec close",
           "Jan": "31 Dec close through first Jan session to 08 Jan close"}
CALC = "window span asset sample start_year entry end sessions".split()
SPLIT = ["usd21", "ma200", "rv", "net"]
EPS = 1e-10


def dates(y, w):
    a = {"W1": 23, "W2": 24, "Dec23": 23, "Dec24": 24, "Jan": 31}[w]
    b = pd.Timestamp(y, 12, 31) if w.startswith("Dec") else pd.Timestamp(y + 1, 1, 8)
    return t06.clock(pd.Timestamp(y, 12, a)), t06.clock(b)


def short_sign(p):
    # Multiplier to map quoted rises into USD/base appreciation.
    return -1 if p in INVERSE else 1


def paths(p, x, z, h):
    s = short_sign(p)
    out = t06.paths(x, h).rename(columns={"pre": "entry", "event": "first_date"})
    out["level"] = x.close
    out["exit"] = x.close.shift(-h)
    out["ret"] = s * 100 * (out.exit / out.level - 1)
    out["rv20"] = z.rv20
    out["em"] = (out.rv20 * np.sqrt(h / 252)).where(out.rv20 > 0)
    out["L"] = out.high_pct if s == -1 else -out.low_pct
    out["H"] = -out.low_pct if s == -1 else out.high_pct
    out["adverse"] = out.H.clip(lower=0)
    out["score"] = score(out.L, out.H, out.em)
    for field in SPLIT:
        if field in z:
            out[field] = z[field]
    return out


def score(lower, higher, em):
    return ((lower >= em - EPS).astype(int) - (higher >= em - EPS).astype(int)).where(em.notna())


def first_side(p, x, a, b, em):
    if not np.isfinite(em):
        return "unscaled"
    f = x.loc[a:b].iloc[1:]
    upper = 100 * (f.high / x.at[a, "close"] - 1)
    lower = 100 * (1 - f.low / x.at[a, "close"])
    l, h = (upper, lower) if short_sign(p) == -1 else (lower, upper)
    lows = np.flatnonzero(l >= em - EPS)
    highs = np.flatnonzero(h >= em - EPS)
    i, j = next(iter(lows), np.inf), next(iter(highs), np.inf)
    if i == j:
        return "neither" if i == np.inf else "tie"
    return "L" if i < j else "H"


def hedge_parameters(p, x, index):
    """Same-date common closes. The hedge estimate is fully known at entry.

    Remove beta times the DXY log return, not the fitted constant. No backfill
    across holidays. The two closing paths use identical observations.
    """
    m = pd.concat({"f": x.close, "d": index.close}, axis=1).dropna()
    m = np.log(m).diff() * 100
    f, d = short_sign(p) * m.f, m.d
    b = f.rolling(250).cov(d) / d.rolling(250).var()
    v = f.rolling(20).var() + b**2 * d.rolling(20).var() - 2*b*f.rolling(20).cov(d)
    coef = pd.DataFrame({"beta": b, "res_sig": np.sqrt(v.clip(lower=0)),
                         "raw_sig": f.rolling(20).std(), "beta_asof": m.index})
    bound = x.index - pd.Timedelta(days=int(p in PROXY))
    q = common._asof(coef, x.index, bound, maxlag=7)
    assert (q.beta_asof.isna() | q.beta_asof.le(bound)).all()
    return q


def hedged_paths(p, x, index, par, h):
    """Retain the nominal path's h, inspect only joint closing observations."""
    s = short_sign(p)
    fxlog = np.log(x.close) * 100
    dlog = np.log(index.close.reindex(x.index)) * 100
    f = pd.concat([fxlog.shift(-k) - fxlog for k in range(1, h+1)], axis=1)
    d = pd.concat([dlog.shift(-k) - dlog for k in range(1, h+1)], axis=1)
    joint = f.where(d.notna())
    r = joint - d.mul(par.beta * s, axis=0)
    q = par.copy()
    q["matched_closes"] = joint.count(axis=1)
    q["dxy_log_pct"] = d.iloc[:, -1]
    q["resid_log_pct"] = s * r.iloc[:, -1]
    q["resid_ret"] = 100 * s * np.expm1(s * q.resid_log_pct / 100)
    for prefix, path, sig in [("close", joint, par.raw_sig), ("resid", r, par.res_sig)]:
        pct = s * 100 * np.expm1(path / 100)
        em = sig * np.sqrt(h)
        ok = (em > 0) & q.resid_ret.notna()
        q[prefix + "_em"] = em.where(ok)
        q[prefix + "_L"] = -pct.min(axis=1).where(ok)
        q[prefix + "_H"] = pct.max(axis=1).where(ok)
        q[prefix + "_score"] = score(q[prefix + "_L"], q[prefix + "_H"], em.where(ok))
    return q


def add_saved(p, a, row, base_n):
    """Saved W1 events are authoritative. Validate all unsaved calculations against D10."""
    orig = D10_EVENTS.loc[(p, a)]
    assert pd.Timestamp(orig.end) == row.end and orig.sessions == row.sessions
    assert D10_COVER.at[(p, a.year), "base_n"] == base_n
    for k in ["level", "high_pct", "low_pct", "rv20"]:
        assert np.isclose(orig[k], row[k], rtol=2e-8, atol=1e-8, equal_nan=True), (p, a, k, orig[k], row[k])
        row[k] = orig[k]
    s = short_sign(p)
    row["L"], row["H"] = ((row.high_pct, -row.low_pct) if s == -1 else (-row.low_pct, row.high_pct))
    row["adverse"] = max(row.H, 0)
    row["em"] = row.rv20 * np.sqrt(row.sessions / 252)
    row["score"] = int(row.L >= row.em - EPS) - int(row.H >= row.em - EPS)
    return row


def reject(x, a, b):
    if a not in x.index or pd.isna(x.at[a, "close"]):
        return "entry unavailable"
    if b not in x.index or pd.isna(x.at[b, "close"]):
        return "exit unavailable"
    bad = x.loc[a:b, "reason"].iloc[1:]
    return " / ".join(f"{d:%Y-%m-%d} {v}" for d, v in bad.items() if v)


class Universe:
    def __init__(self, p, x, z, index=None):
        self.p, self.x, self.z, self.by_h, self.index = p, x, z, {}, index
        if index is not None and p != "DXY":
            self.par = hedge_parameters(p, x, index)

    def frame(self, h, hedge):
        if h not in self.by_h:
            self.by_h[h] = paths(self.p, self.x, self.z, h)
        f = self.by_h[h]
        if hedge and self.p != "DXY" and "beta" not in f:
            self.by_h[h] = f = f.join(hedged_paths(self.p, self.x, self.index, self.par, h))
        return f

    def event(self, y, w, sample):
        p, x, z = self.p, self.x, self.z
        a, b = dates(y, w)
        h = len(x.loc[a:b]) - 1
        full = sample == "2005-25"
        check = full and w == "W1" and p in REUSE
        why = reject(x, a, b)
        if check:
            old = D10_COVER.loc[(p, y)]
            assert old.eligible == (not why), (p, y, why, old.exclusion)
            assert h == old.sessions
            why = "" if old.eligible else old.exclusion
        info = dict(window=w, span=WINDOWS[w], asset=p, sample=sample,
                    start_year=y, entry=a, end=b, sessions=max(0, h), exclusion=why)
        if why:
            return None, None, info
        assert h > 0
        f = self.frame(h, full and w == "W1")
        row = f.loc[a].copy()
        assert row.end == b and pd.notna(row.ret) and row[["L", "H"]].notna().all()
        base = f.loc[(f.index.year == y) & (f.index != a)].dropna(subset=["L", "H", "ret"]).copy()
        if not len(base):
            info["exclusion"] = "no complete controls"
            return None, None, info
        if check:
            row = add_saved(p, a, row, len(base))
        if full:
            for k in STATE:
                row[k] = z.at[a, k]
        row["first"] = first_side(p, x, a, b, row.em)
        if row["first"] in ["L", "H"]:
            assert row[row["first"]] >= row.em - EPS
        if row["first"] == "tie":
            assert min(row.L, row.H) >= row.em - EPS
        if "feed" in x:
            row["clock"] = ", ".join(x.loc[a:b, "feed"].dropna().unique())
        else:
            row["clock"] = ("ECB fix + Yahoo range" if p in ASIA[:4] else
                            "H.10 noon + Yahoo range" if p == "USDTWD" else
                            "Yahoo index daily" if p == "DXY" else "17:00 NY")
        if w != "W1":
            for k in list(row.index):
                if k.startswith(("resid", "beta", "close_", "dxy_log", "matched_", "raw_sig", "res_sig")):
                    del row[k]
        info.update(base_n=len(base), scaled_n=base.score.count(), clock=row.clock)
        row = {**info, **row.to_dict()}
        base = base[["entry", "end", "L", "H", "ret", "em", "score"] +
                    [k for k in SPLIT if k in base] +
                    ([k for k in ("resid_score", "close_score") if k in base] if w == "W1" else [])]
        base["start_year"] = y
        if not np.isfinite(row["score"]):
            base["score"] = base["em"] = np.nan
        if not np.isfinite(row.get("resid_score", np.nan)) and "resid_score" in base:
            base["resid_score"] = base["close_score"] = np.nan
        return row, base, info


def describe(g, b, label):
    """Independent barrier hits. Keep integer counts, both, neither, denominators."""
    table = []
    for unit, levels in [("pct", t06.LEVELS), ("EM", [.5, 1., 1.5])]:
        for level in levels:
            row = dict(**label, unit=unit, barrier=level)
            for kind, sample in [("turn", g), ("other", b)]:
                f = sample.dropna(subset=["em"]) if unit == "EM" else sample
                cutoff = (f.em * level if unit == "EM" else level) - EPS
                l, r = f.L >= cutoff, f.H >= cutoff
                row.update({kind + "_n": len(f), kind + "_L": l.sum(), kind + "_H": r.sum(),
                            kind + "_L_pct": 100*l.mean(), kind + "_H_pct": 100*r.mean(),
                            kind + "_both": (l & r).sum(), kind + "_neither": (~l & ~r).sum(),
                            kind + "_gap": 100*(l.mean()-r.mean())})
            row["excess_pp"] = row["turn_gap"] - row["other_gap"]
            table.append(row)
    return table


def metrics(q, b):
    g = q.dropna(subset=["score"])
    f = b.dropna(subset=["score"])
    return dict(n=len(q), scaled_n=len(g), other_n=len(b), scaled_other_n=len(f),
                L_end=(q.ret < 0).sum(), L_end_pct=100*(q.ret < 0).mean(),
                median_pct=q.ret.median(), mean_pct=q.ret.mean(), adverse_pct=q.adverse.median(),
                L_n=(g.L >= g.em - EPS).sum(), H_n=(g.H >= g.em - EPS).sum(),
                first_L=g["first"].eq("L").sum(), first_H=g["first"].eq("H").sum(),
                tie=g["first"].eq("tie").sum(), neither=g["first"].eq("neither").sum(),
                gap_pp=100*g.score.mean(), other_gap_pp=100*f.score.mean(),
                excess_pp=100*(g.score.mean()-f.score.mean()))


def write_csv(df, name):
    df.to_csv(CODE / (name + ".csv"), index=False, date_format="%Y-%m-%d", float_format="%.10g")


def groups(q, b, label):
    for key, threshold, high, low in [("start_year", 2014, "2015-25", "2005-14"),
                                     ("usd21", 0, "up", "down/flat"),
                                     ("ma200", 0, "above", "below/equal"),
                                     ("rv", 1, "above", "below/equal"),
                                     ("net", 0, "long", "short/flat")]:
        for bucket in (high, low):
            filt = lambda t: t[key].gt(threshold) if bucket == high else t[key].le(threshold)
            yield dict(**label, feature=key, bucket=bucket, **metrics(q.loc[filt(q)], b.loc[filt(b)]))


def build(refresh=True):
    if refresh:
        index = controls()
        index.to_parquet(WORK / "index.parquet")
    else:
        index = pd.read_parquet(WORK / "index.parquet")
    events, touches, stats, splits, targets, near, audit, null, ctl = [], [], [], [], [], [], [], {}, []
    for p in ALL:
        print(p, flush=True)
        x, px, stamp = bars_for(p, index)
        z, target = features(p, x, px, stamp)
        targets.append(target.to_dict())
        full = Universe(p, x, z, index)
        old = []
        if p in OLD + ["DXY"]:
            ranges = early(p) if p != "DXY" else index
            fixes = closes(p) if p != "DXY" else index.assign(high=index.close, low=index.close, reason="")
            for lab, daily in [("1990-04 range", ranges), ("1990-04 close", fixes)]:
                rv = fx.state(daily.close).rv_20_pct
                old.append((lab, Universe(p, daily, rv.to_frame("rv20"))))
        for w in WINDOWS:
            comp = defaultdict(list)
            for y in range(1990 if old else 2005, 2026):
                candidates = [("2005-25", full)] if y >= 2005 else old
                attempts = []
                for lab, univ in candidates:
                    row, base, info = univ.event(y, w, lab)
                    attempts.append(info)
                    if row is not None:
                        break
                if len(attempts) == 2:
                    info["range_unavailable"] = attempts[0]["exclusion"]
                audit.append(info)
                if row is not None:
                    comp[lab].append((row, base))
            for lab, obs in comp.items():
                label = dict(window=w, span=WINDOWS[w], asset=p, sample=lab)
                q = pd.DataFrame([row for row, _ in obs])
                b = pd.concat([base for _, base in obs], ignore_index=True)
                assert not set(q.entry) & set(b.entry)
                assert q.entry.is_unique and b.entry.is_unique and q.end.max() < END
                events.append(q)
                stats.append(dict(**label, **metrics(q, b)))
                touches.extend(describe(q, b, label))
                if lab != "2005-25":
                    continue
                splits.extend(groups(q, b, label))
                if w != "W1":
                    continue
                valid = q.dropna(subset=["score"]).copy()
                valid["pre"] = valid.entry
                nearest = common.nearest(valid, target, ["L", "H"])
                if p in REUSE:
                    old_near = history("t06_nearest")
                    assert list(nearest.entry) == list(pd.to_datetime(old_near.loc[old_near.asset == p, "pre"])), p
                nearest = nearest.copy()
                nearest["rank"] = np.arange(1, len(nearest)+1)
                near.append(nearest)
                null[p] = pd.concat([q.set_index("entry").score, b.set_index("entry").score]).dropna().sort_index()
                for r, f in obs:
                    extra = {}
                    for col in ("close_score", "resid_score"):
                        if col in f:
                            extra[col + "_sum"] = f[col].sum()
                            extra[col + "_n"] = f[col].count()
                    ctl.append(dict(asset=p, start_year=r["start_year"], window=w, span=WINDOWS[w],
                                    entry=r["entry"], end=r["end"], score=r["score"],
                                    other_score_n=f.score.count(), other_score_sum=f.score.sum(), **extra))
    frames = dict(events=pd.concat(events, ignore_index=True), windows=pd.DataFrame(stats),
                  splits=pd.DataFrame(splits), targets=pd.DataFrame(targets), coverage=pd.DataFrame(audit),
                  touches=pd.DataFrame(touches), nearest=pd.concat(near, ignore_index=True),
                  w1_controls=pd.DataFrame(ctl), w1_scores=pd.DataFrame(null).sort_index().rename_axis("entry").reset_index())
    for name, df in frames.items():
        write_csv(df, name)
    validate(frames)
    print("W1 counts: all D10 checks passed", flush=True)


def validate(frames):
    t = frames["touches"]
    old = history("t06_touches")
    for r in old[old.asset.isin(REUSE)].itertuples():
        cell, = t[(t.window == "W1") & (t["sample"] == "2005-25") & (t.unit == "pct") &
                  (t.asset == r.asset) & (t.barrier == r.barrier_pct)].to_dict("records")
        side = "L" if (r.asset in INVERSE) == (r.direction == "up") else "H"
        assert (cell["turn_n"], cell["turn_"+side], cell["other_n"], cell["other_"+side]) == (
            r.turn_n, r.turn_hits, r.other_n, r.other_hits), (r, cell)
    w = frames["windows"]
    assert (w.scaled_n == w[["first_L", "first_H", "tie", "neither"]].sum(axis=1)).all()
    assert len(frames["targets"]) == len(ALL)
    for k in ("turn", "other"):
        assert (t[k+"_L"] + t[k+"_H"] - t[k+"_both"] + t[k+"_neither"] == t[k+"_n"]).all()
        assert t.groupby(["window", "asset", "sample", "unit"])[[k+"_L", k+"_H"]].diff().fillna(0).le(0).all().all()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-controls", action="store_true")
    build(not parser.parse_args().reuse_controls)
