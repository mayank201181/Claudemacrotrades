"""Fixed sign rules and one unsupervised early-sample comparator."""
import json
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from capture import OUT
from name_day import CLASS, NAMES, TERMS, factors, name_day
from panel import COL, MARKETS

KEYS = sorted({k for terms in TERMS.values() for k, _ in terms})
STATES = [(n, s) for n in NAMES for s in (1, -1)]
MIN_MARKETS = 12


def patterns():
    templates = []
    for n, side in STATES:
        v = np.zeros(len(KEYS))
        for j, (k, direction) in enumerate(TERMS[n]):
            v[KEYS.index(k)] = direction * side * (1.5 if j < 2 else .75)
        templates.append(v)
    return np.array(templates)


def distance(x, centers):
    d = cdist(x, centers, metric="sqeuclidean")
    first, second = np.partition(d, 1, axis=1)[:, :2].T
    return d.argmin(axis=1), (second-first)/np.maximum(second, 1.e-12)


def fit(x, named):
    """Deterministic Lloyd iterations. No 2019+ feature, label or event is passed."""
    p = patterns()
    means = p.copy()
    for n in range(100):
        idx, _ = distance(x, means)
        nxt = means.copy()
        for j in range(len(means)):
            if (idx == j).any():
                nxt[j] = x[idx == j].mean(axis=0)
        if np.max(np.abs(nxt - means)) < 1.e-8:
            break
        means = nxt
    norm = lambda a: a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1.e-12)
    r, c = linear_sum_assignment(-norm(p) @ norm(means).T)
    assert np.array_equal(r, np.arange(len(p)))
    means = means[c]
    _, margin = distance(x, means)
    threshold = np.quantile(margin, 1.-named.mean())
    return means, threshold, n+1


class Labels:
    def __init__(self, panel, drop=None, train_omit=()):
        self.z = panel.z.copy()
        self.z[:, COL["REAL10"]] = np.nan
        if drop:
            self.z[:, [COL[k] for k, group in CLASS.items() if group == drop]] = np.nan
        self.active = np.isfinite(self.z).sum(axis=1) >= MIN_MARKETS
        records = []
        features = []
        for row in self.z:
            z = dict(zip(MARKETS, row))
            records.append(name_day(z, standardized=True))
            f = factors(z)[0]
            features.append([f.get(k, 0.) for k in KEYS])
        self.rows = records
        self.name = np.array([r["name"] if ok else "warmup" for r, ok in zip(records, self.active)])
        self.named = self.active & (self.name != "unnamed")
        self.side = np.array([r["polarity"] for r in records])
        self.lead = np.array([COL.get(r["leader"], 0) for r in records])
        self.lead_z = self.z[np.arange(panel.n), self.lead]
        self.peak = np.max(np.abs(np.nan_to_num(self.z)), axis=1)
        x = np.clip(np.asarray(features), -3., 3.)
        train = self.active & panel.early & ~np.isin(panel.year, train_omit)
        centers, threshold, iterations = fit(x[train], self.named[train])
        self.cluster, self.margin = distance(x, centers)
        self.stat = np.array([STATES[i][0] if m >= threshold else "unnamed"
                              for i, m in zip(self.cluster, self.margin)])
        self.stat[~self.active] = "warmup"
        self.centers = dict(features=KEYS, states=STATES, centers=centers.tolist(),
                            margin_floor=threshold, training_n=int(train.sum()),
                            last_training_date=str(panel.days[train][-1].date()), iterations=iterations)
        self.age = np.zeros(panel.n, dtype=int)
        for i in np.flatnonzero(self.named):
            self.age[i] = 1 + (self.age[i-1] if i and self.name[i] == self.name[i-1] else 0)

    def export(self, panel, targets):
        (OUT/"centroids.json").write_text(json.dumps(self.centers, indent=2)+"\n")
        a = pd.DataFrame(self.z[:, :-1], index=panel.days, columns=MARKETS[:-1])
        a.insert(0, "real10_split_z", panel.z[:, COL["REAL10"]])
        a.to_csv(OUT/"z.csv.gz", index_label="date", float_format="%.8g",
                 compression={"method":"gzip", "mtime":0})
        frame = pd.DataFrame(dict(date=panel.days, name=self.name, polarity=self.side,
                                  runner_up=[r["runner_up"] for r in self.rows],
                                  confidence=[r["confidence"] for r in self.rows],
                                  rule_score=[r["score"] for r in self.rows],
                                  margin=[r["margin"] for r in self.rows], leader=np.array(MARKETS)[self.lead],
                                  leader_z=self.lead_z, run_age=self.age, statistical=self.stat,
                                  cluster=self.cluster, cluster_margin=self.margin,
                                  events=["|".join(sorted(s)) for s in targets["calendar"]]))
        frame.loc[~self.active, ["leader", "runner_up", "leader_z", "polarity"]] = None
        frame.to_csv(OUT/"days.csv", index=False, float_format="%.8g", date_format="%Y-%m-%d")
