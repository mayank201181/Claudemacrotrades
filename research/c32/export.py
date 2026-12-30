"""Reproducible public outputs. Dated observations and changes only, never raw OHLC."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from . import auctions, fx, sources
from .attrib import contributions
from .design import auction_tests
from .inference import research, bh
from .instruments import (Book, CLASSES, REQUESTED, spec, normal, released,
                          SPLIT, CUTOFF, BARS, stamp)

AS_OF = "2026-12-27T00:25:31+08:00"
SUPP = {k: k + ("_CBOE" if k in ("US5", "US10", "US30") else "_RANGE") for k in
        "US2 US5 US10 US30 DE2 DE10 UK10 JP10 AU10".split()}


def frame_save(frame, path):
    opts = dict(index=False, float_format="%.9g", date_format="%Y-%m-%d")
    if str(path).endswith(".gz"):
        opts["compression"] = dict(method="gzip", compresslevel=6, mtime=0)
    frame.to_csv(path, **opts)


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (tuple, list, np.ndarray)):
        return [clean(i) for i in x]
    if isinstance(x, (pd.Timestamp, np.datetime64)):
        return stamp(x) if not pd.isna(x) else None
    if pd.isna(x):
        return None
    if isinstance(x, (float, np.floating)):
        return round(float(x), 8) if np.isfinite(x) else None
    if isinstance(x, np.generic):
        return x.item()
    return x


def write_json(obj, path):
    path.write_text(json.dumps(clean(obj), ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def expected(name):
    """Last completed local market close at this Christmas weekend snapshot."""
    if name in ("NKY", "TOPIX", "CSI300"):
        return pd.Timestamp("2026-12-25")
    if name.startswith("DE") or name in {"DAX", "EXV1", "MIB", "BOVESPA", "JCI"}:
        return pd.Timestamp("2026-12-23")
    return pd.Timestamp("2026-12-24")


def delay(date, key):
    return max(0, (expected(key) - pd.Timestamp(date)).days)


def ledger(book, out):
    status, roll_list, zs = [], [], []
    for key, frame in sorted(book.marks.items()):
        m = spec(key)
        if frame.empty:
            status.append(dict(market=key, requested=key in REQUESTED, asset=m.group,
                               unit=m.unit, n=0, ohlc=0, separate_ranges="", floor=m.floor,
                               round_trip=m.cost, clock=m.clock, source="no confirmed sessions"))
            continue
        g = book.grid(key)
        x = g.delta[key]
        den = normal(x, m.floor)
        z = (x / den).where(g.history(22))
        y = pd.DataFrame({"date": g.days, "known": g.ready, "market": key, "z": z.to_numpy()})
        y = y.loc[y.known <= CUTOFF]
        if key in REQUESTED:
            zs.append(y.dropna().assign(big=lambda a: a.z.abs() >= 2))
        bounds = frame.reindex(columns=BARS).dropna()
        good = (bounds.high >= bounds[["open", "close"]].max(axis=1)) & (
            bounds.low <= bounds[["open", "close"]].min(axis=1))
        if not good.all():
            raise ValueError(f"Invalid native high or low on {key}")
        rolls = frame.get("roll", pd.Series(False, index=frame.index)).fillna(False)
        for d, r in frame[rolls].iterrows():
            rule = r.get("roll_rule")
            rule = rule if pd.notna(rule) else "long cash line"
            roll_list.append(dict(market=key, date=d, rule=rule,
                                  treatment=r.get("roll_method", "omitted"),
                                  removed=bool(pd.isna(r.get("delta")))))
        eligible = released(key, frame.index, frame) <= CUTOFF
        final = frame.index[eligible][-1] if eligible.any() else None
        read = y.loc[y.date == final, "z"]
        stale = delay(final, key) if final is not None else None
        status.append(dict(market=key, requested=key in REQUESTED, asset=m.group, unit=m.unit,
                           first=stamp(frame.index[0]), last=stamp(frame.index[-1]), n=len(frame),
                           public_through=stamp(final) if final is not None else None, stale_days=stale,
                           current_z=float(read.iloc[-1]) if len(read) and not stale else None,
                           ohlc=len(bounds), first_bar=stamp(bounds.index[0]) if len(bounds) else "",
                           last_bar=stamp(bounds.index[-1]) if len(bounds) else "",
                           separate_ranges=SUPP.get(key, ""), floor=m.floor,
                           floor_used=int((normal(x) < m.floor).sum()), round_trip=m.cost,
                           rolls=int(rolls.sum()), clock=m.clock, source=m.source))
    df = pd.DataFrame(status)
    counts = df.set_index("market").ohlc
    df["supplemental_ohlc"] = df.separate_ranges.map(counts).fillna(0).astype(int)
    if set(REQUESTED) - set(df.market):
        raise ValueError("Missing requested instruments")
    frame_save(df, out / "markets.csv")
    rolls = pd.DataFrame(roll_list, columns=["market", "date", "rule", "treatment", "removed"])
    frame_save(rolls.sort_values(["market", "date"]), out / "roll_dates.csv")
    frame_save(pd.concat(zs, ignore_index=True), out / "market_z.csv.gz")
    return df


def thin_rows(rows, cases):
    sample = rows[rows.scope == "single"].set_index("test")
    parts = []
    for tag, prefix in [("all", ""), ("through_2018", "pre_"), ("2019_2026", "post_")]:
        subset = sample.loc[sample[prefix+"n"].between(3, 9)].copy()
        if subset.empty:
            continue
        subset["n_cases"] = subset[prefix+"n"]
        subset["normal_hit"] = subset[prefix+"base_rate"]
        subset["chance_binomial"] = [
            binomtest(int(k), int(n), p=float(p)).pvalue for k, n, p in
            zip(subset[prefix+"positive_n"], subset.n_cases, subset.normal_hit)]
        take = cases.test.isin(subset.index)
        if prefix:
            take &= (cases.date >= SPLIT) == (tag == "2019_2026")
        selected = cases[take].join(subset[["unit", "sign", "n_cases", "normal_hit",
                                             "chance_binomial", "p"]], on="test")
        selected["sample"] = tag
        parts.append(selected)
    if not parts:
        return pd.DataFrame(columns=["sample", "test", "date"])
    return pd.concat(parts, ignore_index=True).rename(columns={"p": "full_sample_shift_p"}).sort_values(
        ["test", "sample", "date"])


def stress_classes(rows, cases):
    """Date-balanced checks, removing each class on either side of the link."""
    meta = rows.loc[rows.scope.eq("single") & rows.metric.eq("move")].set_index("test")
    tape = cases[cases.test.isin(meta.index)].join(
        meta[["classes", "family", "horizon", "pre_base_rate", "post_base_rate"]], on="test")
    tape["hit"] = (tape.net > 0).astype(float)
    tape["base"] = np.where(tape.date < SPLIT, tape.pre_base_rate, tape.post_base_rate)
    result = []
    for h in (5, 20):
        sample = tape.loc[tape.horizon == h]
        for family in ["all"] + sorted(sample.family.unique()):
            t = sample if family == "all" else sample[sample.family.eq(family)]
            for omit in ["none", *CLASSES]:
                keep = t if omit == "none" else t.loc[~t.classes.str.contains(omit, regex=False)]
                by = keep.groupby("date")[["hit", "base", "rank"]].mean()
                for era, dates in [("all", by), ("pre", by[by.index < SPLIT]),
                                   ("post", by[by.index >= SPLIT])]:
                    result.append(dict(family=family, horizon=h, era=era, omit=omit, n=len(dates),
                                       hit=dates.hit.mean(), base=dates.base.mean(),
                                       edge_pp=100*(dates.hit - dates.base).mean(), rank=dates["rank"].mean()))
    return pd.DataFrame(result)


def stress_cut(rows):
    """Re-cut the identical rotated tests after removing each class."""
    result = []
    for group in ("none", *CLASSES):
        kept = rows if group == "none" else rows[~rows.classes.str.contains(group, regex=False)]
        q = bh(kept.p)
        count = (q <= .10) & (kept.edge > 0)
        result.append(dict(omit=group, tests=len(kept), min_q=np.min(q),
                           below_cut=int((q <= .10).sum()), net_pass=int(count.sum()),
                           all_three=int((count & kept.holds & kept.beats_match).sum())))
    return pd.DataFrame(result)


def auction_paths(book, raw):
    """Elapsed auction-day path, kept apart from the tradable next-close comparison."""
    rows = []
    for t in auction_tests(book, raw):
        if t.family != "auction":
            continue
        grid = t.targets[0].grid
        good, flag, chosen = t.select()
        amount = grid.level.iloc[:, 0]
        for h in (0, 1, 2, 5, 10, 20):
            # Response from pre-sale close to sale-day or later local close.
            diff = (amount.shift(-h) - amount.shift(1)).where(
                grid.segment.shift(-h).eq(grid.segment.shift()))
            end = amount.index.to_series().shift(-h)
            public = pd.Series(grid.ready, index=amount.index).shift(-h)
            diff = diff.where(((end < SPLIT) == (amount.index < SPLIT)) & (public <= CUTOFF))
            y = diff.reindex(t.date).to_numpy()
            for era, ok in [("all", good), ("pre", good & (t.date < SPLIT)),
                            ("post", good & (t.date >= SPLIT))]:
                dates = ok & flag & np.isfinite(y)
                z = y[dates]
                base = y[ok & np.isfinite(y)]
                rows.append(dict(signal=t.key, period=era, sessions_after=h, n=len(z), normal_n=len(base),
                                 bp=np.median(z) if len(z) else np.nan,
                                 ordinary_bp=np.median(base) if len(base) else np.nan,
                                 cost_bp=spec(t.market).cost))
    return pd.DataFrame(rows)


def caption(a, result):
    """One sentence per condition. Repeated hits are marked separately in JSON."""
    label = a["market"]
    rule = a["signal"].split(".")[-1]
    subject = a["target"].replace("_", " ")
    condition = a["condition"]
    if a["family"] == "curve":
        region, shape = label.split("_")
        if shape == "10y":
            name = region.replace("-", " minus ") + " at 10 years"
        else:
            cc = {"DE": "German", "US": "US", "UK": "UK", "JP": "Japanese",
                  "AU": "Australian"}[region]
            name = cc + " " + shape + (" fly" if shape == "2s5s10s" else "")
        if "5% of" in condition:
            span, which = rule.split("_")
            period = "year" if span == "1y" else span[:-1] + " years"
            band = "top" if which == "high" else "bottom"
            condition = f"with {name} in the {band} 5% of the prior {period}"
        else:
            condition = f"after a {condition} in {name}"
        subject = "spread" if shape == "10y" else "fly" if "fly" in name else "slope"
    elif a["family"] == "energy":
        name = {"321": "3-2-1 refining margin", "gasoline": "gasoline crack",
                "distillate": "distillate crack", "TTF-Henry": "TTF minus Henry Hub spread",
                "Brent-WTI": "Brent minus WTI spread"}.get(label, label)
        if "_1v" in label:
            root, rank = label.split("_1v")
            name = {"BRN":"Brent", "NG":"Henry Hub"}.get(root, root) + " month 1 minus month " + rank
        action = {"collapse":"a sharp drop", "jump":"a sharp rise",
                  "into_backwardation":"a jump into backwardation",
                  "out_of_backwardation":"a fall out of backwardation"}[rule]
        condition = f"after {action} in the {name}"
    elif label == "GOLD-real" and rule.startswith("broken_"):
        condition = ("with gold " + rule.split("_")[-1] +
                     " after 20 sessions of positive correlation with real yields")
    elif subject == "future rho":
        subject = "stock-bond correlation"
        condition = "after the " + condition
    elif a["family"] in ("equity", "metal", "auction"):
        condition = "with " + label + " showing " + condition
    else:
        condition = "when " + condition
    n = result["n"]
    if not n:
        return f"There is no completed 20-session case {condition}."
    days = "case" if n == 1 else "cases"
    quantity = "" if a["target"] == "future_rho" else " change"
    def number(x):
        unit = result["unit"]
        suffix = {"rho":"", "%":"%"}.get(unit, " "+unit)
        value = f"{x:+.2f}" if abs(x) >= .005 else "0.00"
        return value.replace("-", "−") + suffix
    return (f"In {n} {days} {condition}, the median 20-session {subject}{quantity} was "
            f"{number(result['median'])} versus {number(result['normal'])} normally.")


def screen(tests, cases, live, market, out):
    meta = tests.set_index("test")
    today, cards = [], []
    for a in live.to_dict("records"):
        names = a["assets"]
        cutoff = min(expected(k) for k in names)
        a["stale_days"] = max(0, (cutoff - pd.Timestamp(a["obs"])).days)
        a["fresh"] = not a["stale_days"] and a["valid"]
        today.append(a)
        if not (a["active"] and a["fresh"]):
            continue
        obj = {k: a[k] for k in ("signal", "family", "market", "condition", "assets", "obs",
                                 "date", "z", "new_case", "target")}
        for h in (5, 20):
            key = f"{a['signal']}.{a['target']}.{h}"
            r = meta.loc[key]
            hist = cases.loc[cases.test.eq(key)].sort_values("date")
            if len(hist) != r.n or not hist.exit.le(CUTOFF).all():
                raise ValueError("Incomplete screen history")
            obj[f"d{h}"] = dict(n=r.n, unit=r.unit, median=r["median"], normal=r.normal,
                                normal_n=r.normal_n, matched=r.matched, cost=r.cost, grade=r.grade,
                                q=r.q, pre_n=r.pre_n, post_n=r.post_n, dates=list(hist.date))
        result = obj["d20"]
        obj.update(grade=result["grade"], as_of=AS_OF)
        obj["sentence"] = caption(a, result)
        cards.append(obj)
    cards.sort(key=lambda r: r["signal"])
    unique = set(d for a in cards for d in a["d20"]["dates"])
    write_json(cards, out / "watch_candidates.json")
    write_json(dict(as_of=AS_OF, market_cutoff=sources.END, current=len(cards),
                    prior_unique_dates=len(unique), markets=market.to_dict("records"), signals=today,
                    stale_active=[a["signal"] for a in today if a["active"] and not a["fresh"]]),
               out / "today.json")


def execute(work, out, offline=True):
    work = sources.external(work)
    out.mkdir(exist_ok=True, parents=True)
    raw = auctions.load(work)
    print("Loading input books", flush=True)
    marks = sources.load(work, out, offline)
    book = Book(marks)
    frame_save(fx.diagnostic(work), out / "fx_shift.csv")
    print("Building daily time series and tests", flush=True)
    tests, cases, live, placebos = research(book, raw)
    # Save large tables before preparing small reports for convenient replay.
    frame_save(tests, out / "tests.csv")
    frame_save(cases, out / "dates.csv.gz")
    frame_save(placebos, out / "placebo.csv")
    cov = ledger(book, out)
    frame_save(thin_rows(tests, cases), out / "thin.csv")
    frame_save(stress_classes(tests, cases), out / "class_stress.csv")
    frame_save(stress_cut(tests), out / "class_cut.csv")
    frame_save(auction_paths(book, raw), out / "auction_path.csv")
    frame_save(contributions(book, tests, cases), out / "contributions.csv")
    screen(tests, cases, live, cov, out)
    for folder, fname, dest in [
            ("fx", "receipts.csv", "fx_receipts.csv"), ("fx", "coverage.csv", "fx_coverage.csv"),
            ("energy", "receipts.csv", "energy_receipts.csv"),
            ("auctions", "auction_receipts.csv", "auction_receipts.csv"),
            ("auctions", "auction_crosscheck.csv", "auction_crosscheck.csv"),
            ("auctions", "auction_coverage.csv", "auction_coverage.csv")]:
        copyfile(work / folder / fname, out / dest)
    print(tests.groupby(["family", "grade"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fx.fetch(args.work)
        auctions.fetch(args.work)
    execute(args.work, args.out, not args.fetch)
