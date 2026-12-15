"""Differential checks of public TL1 fields. Prefix rebuilds do not require live requests."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import holidays
import numpy as np
import pandas as pd
from dateutil.easter import easter

from collect_tl1 import load_publisher

ASIA = set("USDCNH USDKRW USDINR USDSGD USDTWD USDIDR".split())
SPEC = "https://claude.ai/artifact/CLMHW2Z7NeV8gvwjax3wr3"
NY = "America/New_York"
SG = ZoneInfo("Asia/Singapore")
SIDE = {-1: "down", 0: "flat", 1: "up"}


def read_bars(path):
    x = pd.read_csv(path, index_col="date", float_precision="round_trip")
    if not x.index.is_monotonic_increasing or not x.index.is_unique or not np.isfinite(x.close).all():
        raise ValueError(f"Invalid source frame {path.name}")
    return x


def states(x, fx):
    """Vectorized window statistics, switch points carried forward, one recursion for momentum."""
    c = x.close
    h, l = x.high.fillna(c), x.low.fillna(c)
    tr = np.maximum(h, c.shift()) - np.minimum(l, c.shift())
    atr = tr.rolling(20).mean()
    b = (0.5 if fx else 0.25) * atr
    ma = {n: c.rolling(n).mean() for n in (5, 20, 35, 100)}
    spread = ma[5] - ma[35]
    switches = np.sign(spread).where(spread.abs() > b)
    switches.iloc[34] = np.sign(spread.iloc[34]) or 1
    s = switches.ffill()
    age = s.groupby(s.ne(s.shift()).cumsum()).cumcount() + 1
    d = c - ma[5]
    m = np.select([c < l.rolling(5).min().shift(), c > h.rolling(5).max().shift(),
                   c < ma[5] - b, c > ma[5] + b], [-2, 2, -1, 1], 0)
    m[:34] = 0
    for i in range(34, len(c)):
        if not m[i]:
            prev = m[i-1]
            m[i] = int(np.sign(prev)) if abs(prev) == 2 and prev*d.iat[i] < 0 else prev
    path = c.diff().abs().rolling(60).sum()
    er = c.diff(60).abs().div(path).mask(path.eq(0), 0.)
    er_win = er.rolling(756, min_periods=120)
    # TL1 publishes the upper middle value for an even count.
    benchmark = er_win.quantile(0.5, interpolation="higher")
    years = er.rolling(756, min_periods=1).count().div(252).map(lambda v: round(v, 1))
    return pd.DataFrame(dict(p=np.sign(ma[20]-ma[100]), s=s, m=m, age=age,
                             spread_atr=spread.div(atr.where(atr.gt(0))), er=er,
                             benchmark=benchmark, median=er_win.median(), years=years,
                             band=np.where(fx, 0.5, 0.25), raw=np.sign(spread)))


def description(asset, row):
    s, p, m = row.s, row.p, row.m
    names = {-2: "turned", -1: "softening", 0: "flat", 1: SIDE[s], 2: SIDE[s]}
    label = "Momentum " + names[s*m]
    if p and p != s:
        extra = {-2: "fading: risk of resuming primary trend", -1: "running (momentum softening)"}
        text = "Counter-trend move " + extra.get(s*m, "running")
    elif m*s >= 0:
        text = "Trend intact"
    else:
        text = "Pullback in trend"
        if pd.notna(row.benchmark):
            text += " (dip, resumes in trending regimes)" if row.er > row.benchmark else " (ranging regime: watch)"
        if asset in ASIA:
            text += "; momentum turns are mostly noise"
    return label, text


def transitions(prev, row):
    changes = []
    if row.s != prev.s:
        pos = "with" if row.s == row.p else "against"
        changes.append(f"short trend flipped {SIDE[row.s]} ({pos} the {SIDE[row.p]} primary trend)")
    if row.m != prev.m and row.m*row.s == -2:
        line = "above the prior 5-day high" if row.m > 0 else "below the prior 5-day low"
        changes.append(f"momentum turned {SIDE[-row.s]} against the short trend ({line})")
    if row.p != prev.p:
        changes.append(f"primary trend (MA20 vs MA100) flipped {SIDE[row.p]}")
    return changes


@lru_cache
def us(y):
    return set(holidays.US(years=[y])) | {easter(y) - dt.timedelta(days=2)}


def expected(a, now, d):
    local = now.astimezone(ZoneInfo(a["tz"])) - dt.timedelta(minutes=15)
    cutoff = local.date() - dt.timedelta(days=int(local.strftime("%H:%M") < a["close"]))
    def session(date):
        return date.weekday() < 5 and (a["tz"] != NY or a["src"] == "yahoo_fx" or date not in us(date.year))
    while not session(cutoff):
        cutoff -= dt.timedelta(days=1)
    behind = sum(session(cutoff-dt.timedelta(days=i)) for i in range((cutoff-dt.date.fromisoformat(d)).days))
    return cutoff.isoformat(), behind


def independent(a, x, y, i, now, meta):
    r = y.iloc[i]
    asset, date = a["id"], y.index[i]
    label, text = description(asset, r)
    due, lag = expected(a, now, date)
    result = dict(asset=asset, cls=a["cls"], asia_fx=asset in ASIA, up_means=a["up"], dp=a["dp"],
                  source=meta["source"], close_only=bool(x.high.iloc[i-29:i+1].isna().all()),
                  last_date=date, expected=due, sessions_behind=lag, stale=lag > 0,
                  spread_atr=None if pd.isna(r.spread_atr) else r.spread_atr, band_atr=r.band,
                  primary=SIDE[r.p].title(), short="Trend " + SIDE[r.s], short_days=int(r.age),
                  momentum=label, mom_state=int(r.m), er60=r.er, er60_median=r.benchmark,
                  er_median_years=r.years, read=text, changes=transitions(y.iloc[i-1], r),
                  history=[dict(d=v.Index, p=int(v.p), s=int(v.s), m=int(v.m))
                           for v in y.iloc[i-29:i+1].itertuples()])
    if a["cls"] == "rates":
        result["note"] = "close only"
    return result


def reversals(rows):
    result = []
    for r in rows:
        if r["sessions_behind"] >= 2 or not r["changes"]:
            continue
        prefix = r["asset"] + (f" (as of {r['last_date']}, 1 session behind)" if r["stale"] else "")
        text = f"{prefix}: {'; '.join(r['changes'])}. {r['read']}. (Up = {r['up_means']}.)"
        result.append(dict(asset=r["asset"], fading="move fading" in r["read"], line=text))
    return sorted(result, key=lambda item: (not item["fading"], item["asset"]))


def report(doc):
    lines = [f"TREND LABELS TL1 run_date {doc['run_date']} generated {doc['generated_utc']}"]
    for r in doc["rows"]:
        when = r["last_date"] + ("*" if r["stale"] else " ")
        lines.append(f"{r['asset']:<10} {'-':>12} {when} primary {r['primary']:<4} | {r['short']:<10} "
                     f"{r['short_days']:>3}d | {r['momentum']:<18} | {r['read']}")
    lines += ["", f"REVERSALS TODAY (trend labels TL1, run {doc['generated_utc'][:16]}Z)"]
    lines += ["- " + x["line"] for x in doc["reversals"]] or ["No reversals today."]
    old = [f"{r['asset']} ({r['last_date']})" for r in doc["rows"] if r["stale"]]
    if old:
        lines.append("Behind the latest session: " + ", ".join(old))
    return "\n".join(lines) + "\n"


class Diffs:
    def __init__(self):
        self.details = []
        self.rows = defaultdict(lambda: {"n": 0, "different": 0, "max_abs_diff": None, "first_difference": ""})

    def check(self, scope, field, k, v, example):
        if isinstance(k, dict) and isinstance(v, dict) and k:
            self.check(scope, field+"keys", sorted(k), sorted(v), example)
            for name in sorted(set(k) & set(v)):
                self.check(scope, field+name, k[name], v[name], example)
            return
        if isinstance(k, list) and field.endswith(("history", "reversals", "rows")):
            self.check(scope, field+".n", len(k), len(v), example)
            for x, y in zip(k, v):
                self.check(scope, field+".", x, y, x.get("asset", example))
            return
        rec = self.rows[scope, field]
        rec["n"] += 1
        mismatch = k != v
        if isinstance(k, (float, int)) and not isinstance(k, bool) and isinstance(v, (float, int)):
            gap = abs(k - v)
            if not math.isfinite(gap):
                raise ValueError(f"Nonfinite value {field}")
            rec["max_abs_diff"] = max(gap, rec["max_abs_diff"] or 0.)
            mismatch = gap > 1e-10
        if mismatch:
            self.details.append(dict(scope=scope, key=example, field=field, abs_diff=(
                abs(k-v) if isinstance(k, (float,int)) and isinstance(v, (float,int)) else None)))
            rec["different"] += 1
            rec["first_difference"] = rec["first_difference"] or example

    def write(self, path):
        with path.open("w") as f:
            w = csv.DictWriter(f, lineterminator="\n", fieldnames=["scope", "field", *next(iter(self.rows.values())).keys()])
            w.writeheader()
            for (scope, name), values in sorted(self.rows.items()):
                w.writerow(dict(scope=scope, field=name, **values))
                if values["different"]:
                    print(scope, name, values)


def check(repo, cache, release, out):
    tl = load_publisher(repo)
    tl.time = SimpleNamespace(sleep=lambda _: None)
    doc = json.loads((release/"labels.json").read_text())
    now = dt.datetime.fromisoformat(doc["generated_utc"])
    meta = json.loads((cache/"manifest.json").read_text())
    diff, rebuilt, med = Diffs(), [], []
    for a in tl.ASSETS[:]:
        asset = a["id"]
        path = cache / (asset+".csv")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta[asset]["sha256"]
        x = read_bars(path)
        y = states(x, a["cls"] == "fx")
        bars = [(dt.date.fromisoformat(d), c, h if pd.notna(h) else None, l if pd.notna(l) else None)
                for d, c, h, l in zip(x.index, x.close, x.high, x.low, strict=True)]
        rebuilt.append(independent(a, x, y, len(y)-1, now, meta[asset]))
        tl.ASSETS = [a]
        for i in range(len(x) - 60, len(x)):
            # Earlier pseudo-cuts use exact prefixes of the recovered frame, with the original build function.
            tl.fetch = lambda *_: (bars[:i+1], meta[asset]["source"], meta[asset]["note"])
            cutoff = dt.datetime.combine(bars[i][0], dt.time(19, 30), ZoneInfo(a["tz"])).astimezone(dt.UTC)
            replay = tl.public_view(tl.build(cutoff))
            row = independent(a, x, y, i, cutoff, meta[asset])
            example = f"{asset}/{row['last_date']}"
            diff.check("prefix", "row.", replay["rows"][0], row, example)
            diff.check("prefix", "reversals", replay["reversals"], reversals([row]), example)
        end = y.tail(60)
        impact = [description(asset, r)[1] != description(asset, r._replace(benchmark=r.median))[1] for r in end.itertuples()]
        delta = (end.benchmark-end["median"]).abs()
        med.append(dict(asset=asset, observations=len(end), median_changes=int((delta>1e-10).sum()),
                        max_change=delta.max(), read_changes=sum(impact)))
        print(asset, len(x), len(end), flush=True)
    p = dict(spec=SPEC, version="TL1", public=True, generated_utc=now.isoformat(), run_date=now.astimezone(SG).date().isoformat(),
             n_assets=len(rebuilt), n_rows=len(rebuilt), n_stale=sum(r["stale"] for r in rebuilt), errors={},
             rows=rebuilt, reversals=reversals(rebuilt))
    diff.check("published", "", doc, p, "document")
    diff.check("published", "report.txt", (release / "report.txt").read_text(), report(p), "report")
    diff.write(out / "tl1_diffs.csv")
    pd.DataFrame(diff.details).to_csv(out/"tl1_exceptions.csv", index=False, float_format="%.12g")
    pd.DataFrame(med).to_csv(out / "er_median.csv", index=False, float_format="%.12g")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "cache", "release", "out"]:
        p.add_argument("--" + key, required=True, type=Path)
    check(**vars(p.parse_args()))
