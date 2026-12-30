"""Machine-readable evidence, including losses, empty cells and rare dates."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from inference import (best_years, bh, binomial, explain, grade, score_test,
                       timing)
from inputs import CL, FX, PROXY_FX, OUT, WORK, SPLIT

THIN_COLUMNS = ["id", "market", "family", "feature", "state", "h", "k", "side", "vol",
                "sample", "period", "cases", "case_count", "denominator", "date",
                "end_date", "z", "z_next", "max_up_em", "max_down_em", "finish_em",
                "outcome", "reference", "iid_p", "shift_p", "caution"]


def array(v, n):
    return np.broadcast_to(v, (n,))


def avg(x):
    vals = np.asarray(x)
    ok = np.isfinite(vals)
    return float(np.mean(vals[ok])) if ok.any() else np.nan


def export(x, name, *, where=OUT):
    f = pd.DataFrame(x)
    if f.empty and not len(f.columns):
        raise ValueError("No schema for " + name)
    f.to_csv(where / name, index=False, float_format="%.9g",
             compression={"method": "gzip", "mtime": 0} if name.endswith(".gz") else None)


def json_dump(path, obj):
    def clean(z):
        if isinstance(z, dict):
            return {k: clean(v) for k, v in z.items()}
        if isinstance(z, (list, tuple)):
            return [clean(v) for v in z]
        if isinstance(z, np.generic):
            z = z.item()
        if isinstance(z, float) and not np.isfinite(z):
            return None
        return z
    Path(path).write_text(json.dumps(clean(obj), allow_nan=False, indent=2) + "\n")


class Book:
    def __init__(self, market, x):
        self.s = market
        self.x = x
        self.rows = []
        self.thin = []
        self.date = x.index.strftime("%Y-%m-%d").to_numpy()
        self.yr = x.yr.to_numpy()
        self.blocks = x.block.to_numpy()
        self.z = x.z.to_numpy()
        self.next_z = x.z.shift(-1).to_numpy()
        self.rt = x.rt_bp.to_numpy()
        self.ny = x.ny.to_numpy()
        self.paths = None

    def window(self, fw, scale):
        self.end = fw.end.dt.strftime("%Y-%m-%d").to_numpy()
        self.endyear = fw.end.dt.year.to_numpy()
        self.strict = fw.strict.to_numpy()
        self.paths = fw[["up", "down", "terminal"]].to_numpy() / scale[:, None]

    def record(self, *, family, h, k, side, i, outcome, model, shift,
               match, matched_n, feature="all", state="all", vol="rv21",
               sample="overlap", shift_observed=None, rt_pts=np.nan,
               extras=None, extra_thin=None):
        """i indexes the denominator. Some rates (finish | hit) condition on hit."""
        n = len(i)
        market = self.s
        spec = dict(market=market, family=family, h=h, k=k, side=side,
                    feature=feature, state=state, vol=vol, sample=sample)
        key = "/".join(str(z) for z in spec.values())
        row = dict(id=key, **spec, asset_class=CL[market],
                   clock=("proxy_mix" if market in PROXY_FX else "NY17" if market in FX
                          else "local"))
        yr = self.yr[i]
        y, ref = array(outcome, len(self.x))[i].astype(float), array(model, len(self.x))[i].astype(float)
        if not np.isfinite(y).all() or not np.isfinite(ref).all():
            raise ValueError(f"Bad denominator in {key}")
        delta = y - ref
        est = avg(delta)
        is_binary = family not in ("side", "residual_side", "carry_side")
        row.update(n=n, first=self.date[i[0]] if n else "", last=self.date[i[-1]] if n else "",
                   events=int(y.sum()) if is_binary else np.nan, real=avg(y),
                   model=avg(ref) if n else float(model) if np.isscalar(model) else np.nan,
                   effect=est, matched_n=int(matched_n), match=match,
                   ny17_n=int(self.strict[i].sum()) if n else 0,
                   ny17_effect=avg(delta[self.strict[i]]) if n else np.nan,
                   mean_rt_bp=avg(self.rt[i]), rt_stress_points=avg(array(rt_pts, len(self.x))[i]))
        if h == 21 and family in ("touch", "state"):
            row.update(premium_points=100*est, margin_kills_points=100*abs(est),
                       abs_less_stress=100*abs(est) - row["rt_stress_points"])
        if extras:
            row.update(extras)
        if n:
            p_cal, half, clusters = score_test(self.blocks[i], delta)
            p_sh, sh_center, draws = timing(shift, shift_observed)
            years, omit = best_years(yr, delta, np.ones(n), est, self.endyear[i])
            drop = ~(np.isin(yr, [2008, 2020]) | np.isin(self.endyear[i], [2008, 2020]))
            row.update(drop_two=years, ex_best=omit, ex_08_20=avg(delta[drop]),
                       ex_08_20_n=int(drop.sum()))
        else:
            p_cal, p_sh, half, clusters, sh_center, draws = 1., 1., np.nan, 0, np.nan, 0
        joint = max(p_sh, p_cal)
        # No spurious sign significance when a rare-event cell contains only
        # failures (or only successes). Never turn absent support into evidence.
        if n < 20 or clusters < 6 or (is_binary and min(y.sum(), n-y.sum()) < 5):
            joint = 1.
        row.update(blocks=clusters, half95=half, shift_draws=draws, shift_center=sh_center,
                   p_shift=p_sh, p_calibration=p_cal, p_joint=joint)
        for label, mask in (("early", yr < SPLIT), ("late", yr >= SPLIT),
                            ("all", np.ones(n, bool))):
            count = int(mask.sum())
            j = i[mask]
            if label != "all":
                row.update({label+"_n": count, label+"_real": avg(y[mask]),
                            label+"_model": avg(ref[mask]), label+"_effect": avg(delta[mask]),
                            label+"_events": int(y[mask].sum()) if is_binary else np.nan,
                            label+"_first": self.date[j[0]] if count else "",
                            label+"_last": self.date[j[-1]] if count else ""})
            # Include a small *denominator* and also rare successes in a larger one.
            if 3 <= count <= 9:
                case, which = "eligible", mask
            elif is_binary and 3 <= y[mask].sum() <= 9:
                case, which = "event", (y == 1) & mask
            else:
                continue
            null = avg(ref[mask])
            chance = binomial(int(y[mask].sum()), count, null) if is_binary else np.nan
            for r in np.flatnonzero(which):
                t = i[r]
                path = self.paths[t]
                z = dict(id=key, **spec, period=label, cases=case, case_count=int(which.sum()),
                         denominator=count, date=self.date[t], end_date=self.end[t],
                         z=self.z[t], z_next=self.next_z[t], max_up_em=path[0],
                         max_down_em=path[1], finish_em=path[2], outcome=y[r], reference=ref[r],
                         iid_p=chance, shift_p=p_sh, caution="Descriptive only. Overlap and search.")
                if extra_thin:
                    z.update({name: v[t] for name, v in extra_thin.items()})
                self.thin.append(z)
        self.rows.append(row)
        return row

    def save(self):
        d = WORK / "rows"
        d.mkdir(exist_ok=True)
        pd.DataFrame(self.rows).to_pickle(d / f"{self.s}.pkl")
        pd.DataFrame(self.thin).to_pickle(d / f"{self.s}_thin.pkl")


def finish(books, *, where=OUT):
    tests = pd.concat([pd.read_pickle(WORK / f"rows/{s}.pkl") for s in books],
                      ignore_index=True)
    if not tests.id.is_unique:
        raise ValueError("Duplicate case identifier")
    tests["q_shift"] = bh(tests.p_shift)
    tests["q"] = bh(tests.p_joint)
    letters = [grade(r.q, r.early_effect, r.late_effect, r.early_n, r.late_n, r.effect,
                     r.match, r.matched_n, r.n) for r in tests.itertuples()]
    tests[["grade", "cut", "holds", "beats"]] = pd.DataFrame(letters, index=tests.index)
    tests["why"] = [explain(d) for d in tests.to_dict("records")]
    export(tests, "tests.csv", where=where)
    rare = pd.concat([pd.read_pickle(WORK / f"rows/{s}_thin.pkl") for s in books],
                     ignore_index=True)
    export(rare.reindex(columns=THIN_COLUMNS + [x for x in rare if x not in THIN_COLUMNS]),
           "thin.csv", where=where)
    return tests
