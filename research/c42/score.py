"""Date-clustered summaries, paths, small cells, and locked sensitivity checks."""
import numpy as np
import pandas as pd

from capture import OUT
from inference import DRAWS, PERIODS, adjudicate, rotation, tail
from panel import MARKETS


def save(frame, filename):
    opts = dict(index=False, float_format="%.9g", date_format="%Y-%m-%d")
    if filename.endswith(".gz"):
        opts["compression"] = {"method":"gzip", "mtime":0, "compresslevel":5}
    frame.to_csv(OUT/filename, **opts)


def average(x):
    use = np.isfinite(x)
    return x[use].mean() if use.any() else np.nan


def collapse(days, x):
    """Rows with the same session together. Equal weight within date, then across dates."""
    good = np.isfinite(x)
    i, x = days[good], x[good]
    if len(i) == 0:
        return i, x
    starts = np.r_[0, np.flatnonzero(np.diff(i))+1]
    return i[starts], np.add.reduceat(x, starts)/np.diff(np.r_[starts, len(i)])


def date_mean(days, x):
    return average(collapse(days,x)[1])


def periods(days, split):
    return dict(early=days<split, late=days>=split, all=np.ones(len(days), dtype=bool))


def robustness(test_id, y, cases, panel, end_year, ctrl_year, gross, fees):
    """Retain existing pairs only. If either path spans an omitted year, remove it."""
    i,j,k = cases.T
    edge = y[k,i]-y[k,j]
    ids, by_date = collapse(i, edge)
    totals = {}
    for yr in np.unique(panel.year[ids]):
        totals[yr] = by_date[panel.year[ids]==yr].sum()
    best = sorted(totals, key=lambda t: (-totals[t], t))[:2]
    results = []
    for label, omit in (("best_two", best), ("crises", [2008, 2020]), ("2008", [2008]), ("2020", [2020])):
        ok = np.ones(len(i), bool)
        for yr in omit:
            ok &= ~(((panel.year[i] <= yr) & (end_year >= yr)) |
                    ((panel.year[j] <= yr) & (ctrl_year >= yr)))
        row = dict(test=test_id, omit=label, years="|".join(map(str, omit)))
        for period, use in periods(i, panel.split).items():
            keep = ok & use
            d, v = collapse(i[keep], edge[keep])
            row[period+"_n"] = len(d)
            row[period+"_edge"] = average(v)
            row[period+"_value"] = date_mean(i[keep], y[k[keep],i[keep]])
            row[period+"_match"] = date_mean(i[keep], y[k[keep],j[keep]])
            if np.isfinite(gross[k[keep],i[keep]]).any():
                for prefix, ix in (("",i), ("ctrl_",j)):
                    g, f = gross[k[keep],ix[keep]], fees[k[keep],ix[keep]]
                    for field, leg in (("gross",g), ("cost",f), ("net",g-f)):
                        row[period+"_"+prefix+field] = date_mean(i[keep],leg)
        results.append(row)
    return results


class Scores:
    def __init__(self, design, draws, full=True):
        self.design, self.draws, self.full = design, draws, full
        self.p, self.y = design.p, design.values
        self.stacks = {"value":self.y}
        self.cases, self.thin, self.robust = [], [], []
        self.dates = self.p.days.strftime("%Y-%m-%d").to_numpy()
        self.markets = np.array([b.market for b in design.bank])
        self.side = np.array([b.direction for b in design.bank])

    def stack(self, field):
        if field not in self.stacks:
            self.stacks[field] = np.asarray([getattr(c, field) for c in self.design.bank])
        return self.stacks[field]

    def data(self, test, entries):
        i, j, k, leader = entries[:,:4].astype(int).T
        matched = j>=0
        col = np.array([MARKETS[v] if v>=0 else "peak" for v in leader])
        table = dict(test=test.test, date=self.dates[i], control=np.where(matched, self.dates[j],""),
                     anchor=col, z=entries[:,4], control_z=entries[:,5],
                     market=self.markets[k], direction=self.side[k])
        for field in ("value", "gross", "cost", "delayed", "opened", "hurdle"):
            a = self.stack(field)
            table[field] = a[k,i]
            if field != "hurdle":
                table["control_"+field] = np.where(matched, a[k,j], np.nan)
        target_col = np.array([MARKETS.index(t) if t else 0 for t in table["market"]], dtype=int)
        table["target_z"] = np.where(table["market"]!="", self.p.latest[i,target_col], np.nan)
        table["control_target_z"] = np.where((table["market"]!="") & matched,
                                              self.p.latest[j,target_col], np.nan)
        table["observed_by"] = self.dates[self.stack("known")[k,i].astype(int)]
        table["control_observed_by"] = ""
        if matched.any():
            published = self.stack("known")[k[matched], j[matched]].astype(int)
            table["control_observed_by"] = np.full(len(i), "", dtype="U10")
            table["control_observed_by"][matched] = self.dates[published]
        for prefix in ("", "control_"):
            for column in ("gross", "delayed", "opened"):
                field = "net" if column == "gross" else column + "_net"
                table[prefix+field] = table[prefix+column] - table[prefix+"cost"]
        return pd.DataFrame(table)

    def summarize(self, test):
        e = test.entries()
        raw = np.ascontiguousarray(e[:,:3], dtype=np.int32)
        paired = raw[:,1]>=0
        cases = raw[paired]
        i, j, k = cases.T
        assert (j < i).all() and (self.stack("known")[k,j] < i).all()
        null, sizes = rotation(self.y, cases, self.p.split, self.draws)
        raw_i, _, raw_k = raw.T
        gross, fee = self.stack("gross"), self.stack("cost")
        y0 = self.y[raw_k,raw_i]
        assert np.isfinite(y0).all()
        row = dict(test=test.test, family=test.family, kind=test.kind, target=test.target,
                   h=test.h, unit=test.unit, claim=test.claim)
        iraw = periods(raw_i, self.p.split)
        imatched = periods(i, self.p.split)
        if self.full:
            table = self.data(test, e)
            if len(e):
                self.cases.append(table)
            year = self.stack("year")
            self.robust.extend(robustness(test.test, self.y, cases, self.p, year[k,i], year[k,j], gross, fee))
        unpaired_null = None
        for t, p in enumerate(PERIODS):
            mask = imatched[p]
            u, v, m = i[mask], j[mask], k[mask]
            x, c = self.y[m,u], self.y[m,v]
            _, edge = collapse(u, x-c)
            event, base, gap = date_mean(u,x), date_mean(u,c), average(edge)
            r = iraw[p]
            _, raw_x = collapse(raw_i[r], y0[r])
            pvalue = tail(gap, null[:,t])
            result = dict(n=len(edge), raw_n=len(raw_x), raw_value=average(raw_x), legs=len(x),
                          value=event, match=base, edge=gap, p=pvalue,
                          hurdle=date_mean(u,self.stack("hurdle")[m,u]))
            if not self.full and np.isfinite(gross[raw_k[r],raw_i[r]]).any():
                for prefix, origins, ix, series in (("raw_", raw_i[r], raw_i[r], raw_k[r]),
                                                    ("",u,u,m), ("ctrl_",u,v,m)):
                    g, f = gross[series,ix], fee[series,ix]
                    for field, leg in (("gross",g), ("cost",f), ("net",g-f)):
                        result[prefix+field] = date_mean(origins,leg)
            if self.full:
                valid = sizes[:,t]>0
                if valid.any():
                    low, high = np.quantile(null[valid,t], [.05,.95])
                else:
                    low, high = np.nan, np.nan
                result.update(n_controls=len(np.unique(v)), placebo_n=int(valid.sum()),
                              placebo_05=low, placebo_95=high,
                              mean_abs_z=date_mean(u,abs(e[paired][mask,4])),
                              ctrl_abs_z=date_mean(u,abs(e[paired][mask,5])),
                              mean_mismatch=date_mean(u,abs(e[paired][mask,4]-e[paired][mask,5])),
                              raw_hurdle=date_mean(raw_i[r], self.stack("hurdle")[raw_k[r],raw_i[r]]))
                if np.isfinite(gross[m,u]).any() or np.isfinite(gross[raw_k[r],raw_i[r]]).any():
                    raw_g,raw_c = gross[raw_k[r],raw_i[r]],fee[raw_k[r],raw_i[r]]
                    result.update(raw_gross=date_mean(raw_i[r],raw_g),raw_cost=date_mean(raw_i[r],raw_c),
                                  raw_net=date_mean(raw_i[r],raw_g-raw_c),
                                  raw_hit=date_mean(raw_i[r],(raw_g>0).astype(float)))
                    for prefix, date in (("",u), ("ctrl_",v)):
                        g, f = gross[m,date], fee[m,date]
                        result[prefix+"gross"] = date_mean(u,g)
                        result[prefix+"hit"] = date_mean(u,(g>0).astype(float))
                        result[prefix+"cost"] = date_mean(u,f)
                        result[prefix+"net"] = date_mean(u,g-f)
                        result[prefix+"twice"] = date_mean(u,g-2*f)
                    for leg in ("delayed", "opened"):
                        arr = self.stack(leg)
                        a, b = arr[m,u], arr[m,v]
                        both = np.isfinite(a+b)
                        d = u[both]
                        result[leg+"_n"] = len(np.unique(d))
                        for key, q, ix in (("",a,u), ("ctrl_",b,v)):
                            g, f = q[both], fee[m[both],ix[both]]
                            for title,val in (("gross",g), ("cost",f), ("net",g-f),
                                              ("mark_same_dates",gross[m[both],ix[both]]-f)):
                                result[leg+"_"+key+title] = date_mean(d,val)
                # Include all calendar observations when raw is thin. When only
                # the matched subset is thin report exactly those matched dates.
                if 3<=len(raw_x)<=9 or 3<=len(edge)<=9:
                    use_raw = 3<=len(raw_x)<=9
                    show = r if use_raw else (r & paired)
                    out = table[show].copy()
                    out.insert(1, "period", p)
                    out["population"] = "measured" if use_raw else "paired"
                    out["n"] = len(raw_x) if use_raw else len(edge)
                    out["paired_n"] = len(edge)
                    out["paired_p"] = pvalue if len(edge) else np.nan
                    if use_raw:
                        if unpaired_null is None:
                            unpaired_null = rotation(self.y,raw,self.p.split,self.draws,paired=False)[0]
                        s = unpaired_null[:,t]
                        out["chance_p"] = tail(average(raw_x),s,average(s))
                    else:
                        out["chance_p"] = pvalue
                    out["interpretation"] = "thin, descriptive only"
                    self.thin.append(out)
            row.update({p+"_"+field: val for field,val in result.items()})
        return row

    def evaluate(self):
        rows = [self.summarize(test) for test in self.design.tests.values()]
        result = adjudicate(rows)
        if self.full:
            save(result, "tests.csv")
            save(pd.concat(self.thin,ignore_index=True), "thin.csv")
            save(pd.DataFrame(self.robust), "year_drops.csv.gz")
            save(pd.concat(self.cases,ignore_index=True), "cases.csv.gz")
        return result
