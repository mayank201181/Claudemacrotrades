"""Mechanical accounting for frozen results. No new hypothesis or selection."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd
import requests

from config import CACHE, CLASS, ERAS, FOCUS, HERE, HS, SOURCES, csv
from publish import ledger_table


def cnh_history(refresh=False):
    """Document the inability to use a third date-shift comparison for CNH."""
    records = []
    for ticker in ("USDCNH%3DX", "CNH%3DX"):
        for query in ("period1=915148800&period2=1798243200", "range=5y", "range=1y"):
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&{query}"
            file = SOURCES / f"cnh_{sha256(url.encode()).hexdigest()[:9]}.json"
            if refresh:
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=40)
                r.raise_for_status()
                file.write_bytes(r.content)
                meta = dict(url=url, sha256=sha256(r.content).hexdigest(), retrieved_utc=datetime.now(timezone.utc).isoformat())
                file.with_suffix(".meta").write_text(json.dumps(meta))
            if not file.exists():
                # This is never an input to a return. Allow a replay of the original diagnostic.
                return
            meta = json.loads(file.with_suffix(".meta").read_text())
            assert meta["url"] == url and meta["sha256"] == sha256(file.read_bytes()).hexdigest()
            r = json.loads(file.read_bytes())["chart"]["result"][0]
            assert r["meta"]["shortName"] == "USD/CNH"
            stamps = pd.to_datetime(r["timestamp"], unit="s", utc=True)
            records.append(dict(**meta, n=len(stamps), first=stamps.min(), last=stamps.max()))
    csv(pd.DataFrame(records), "audit/cnh_daily.csv")


def read_event_rows():
    primary = ["market", "h", "basis", "date", "control_n", "side", "first_z", "after_z", "gross_fade_z",
               "retained", "control_reversal", "cost_z", "net_fade_z", "control_dates", "fresh_leader"]
    def one(file, extra):
        data = pd.read_csv(HERE / file, usecols=primary + extra)
        return data.loc[data.fresh_leader].copy()
    m = one("moves.csv.gz", ["bell_utc", "available_utc", "same_date", "announced"])
    p = one("paths.csv.gz", ["touch", "base_touch", "walk", "hour", "half", "anchor", "minute_touch"])
    return m, p


def paired(x, market="USDJPY", h=5, basis="close"):
    return x[(x.market == market) & (x.h == h) & (x.basis == basis) & (x.control_n > 0)].set_index("date", verify_integrity=True)


def slice_era(df, era):
    return df if era == "all" else df[(df.index < "2019") == (era == "early")]


def joint_clock(moves, paths):
    """A reconciliation on exactly coincident dates, with no extra test or grade."""
    rows = []
    for h in HS:
        close = paired(moves, h=h)
        pre = paired(paths, h=h, basis="pre")
        touch = paired(paths, h=h, basis="touch")
        for era in ERAS:
            c, p, t = (slice_era(a, era) for a in (close, pre, touch))
            ix = c.index.intersection(p.index)
            a, b = c.loc[ix], p.loc[ix]
            assert np.isclose(a.after_z, b.after_z).all()
            opposite = (a.first_z * b.first_z) < 0
            rows.append(dict(h=h, era=era, common_n=len(a), first_sign_diff=int(opposite.sum()),
                             close_kept=1-a.gross_fade_z.sum()/a.first_z.abs().sum(),
                             pre_kept=1-b.gross_fade_z.sum()/b.first_z.abs().sum(),
                             close_abs_z=a.first_z.abs().mean(), pre_abs_z=b.first_z.abs().mean(),
                             touch_pairs=len(t), touches=t.touch.sum(),
                             touched_finished_original_side=((t.touch == 1) & (t.retained > 0)).sum(),
                             touched_finished_at_or_across=((t.touch == 1) & (t.retained <= 0)).sum(),
                             crossed_no_containing_range=((t.touch == 0) & (t.retained <= 0)).sum(),
                             median_start_distance_z=t.first_z.abs().median(),
                             usable_m1=t.minute_touch.count(),
                             m1_disagrees=(t.minute_touch.notna() & (t.minute_touch != t.touch)).sum()))
    csv(pd.DataFrame(rows), "audit/clock_comparison.csv")


def coverage(moves, paths, tests):
    releases = pd.read_csv(HERE / "releases.csv")
    leaders = releases[releases.fresh_leader].set_index("date", verify_integrity=True)
    rows = []
    for market in CLASS:
        d = moves[moves.market == market].set_index("date")
        b = paths[paths.market == market].set_index("date")
        for era in ERAS:
            sample = slice_era(leaders, era)
            y = slice_era(d, era)
            row = dict(market=market, era=era, candidates=len(sample), exact_clock=sample.precise.sum())
            for h in HS:
                v = y[y.h == h]
                row[f"observed_{h}"] = len(v)
                row[f"unmatched_{h}"] = (v.control_n == 0).sum()
                v = v[v.control_n > 0]
                row[f"n_{h}"] = len(v)
                ref = tests.loc[f"{market}/new/close/{h}/fade", ("" if era == "all" else era + "_") + "n"]
                assert len(v) == ref
                if h == 5:
                    row["known_by_ny17"] = v.announced.sum()
                    row["local_same_date"] = v.same_date.sum()
                    row["first_paired"] = v.index.min() if len(v) else None
                    row["last_paired"] = v.index.max() if len(v) else None
            if market in FOCUS and market != "US2Y":
                z = slice_era(b[b.control_n > 0], era)
                for basis, h in (("pre", 5), ("hour", 5), ("touch", 5), ("touch", 10)):
                    part = z[(z.basis == basis) & (z.h == h)]
                    row[f"{basis}_n_{h}"] = len(part)
                    if basis == "hour":
                        row["half_undone_n_5"] = (part.half == 1).sum()
            rows.append(row)
    csv(pd.DataFrame(rows), "audit/availability.csv")


def compare_blind(moves, paths, blind):
    """Use the second implementation's raw checks without sharing estimators."""
    independently = pd.read_csv(blind / "independent_dates.csv")
    summary = json.loads((blind / "independent_summary.json").read_text())
    assert summary == json.loads((HERE / "audit/independent_summary.json").read_text())
    checks = []
    for test, data in [("close", paired(moves)), ("touch", paired(paths, basis="touch"))]:
        other = independently[(independently.test == test) & independently.paired].set_index("date")
        assert sorted(other.index) == sorted(data.index)
        other = other.loc[data.index]
        assert data.control_dates.str.replace("|", ",", regex=False).eq(other.controls).all()
        observed = data.touch if test == "touch" else (data.gross_fade_z > 0).astype(float)
        benchmark = data.base_touch if test == "touch" else data.control_reversal
        for name, actual, expected in (("first_z", data.first_z, other.initial_z), ("after_z", data.after_z, other.post_z),
                                       ("outcome", observed, other.success), ("matched", benchmark, other.control_rate)):
            np.testing.assert_allclose(actual, expected, atol=5e-8, rtol=5e-9)
            checks.append(dict(test=test, quantity=name, dates=len(data), maximum_absolute_error=(actual-expected).abs().max(),
                               donor_sets_differ=0))
    csv(pd.DataFrame(checks), "audit/independent_comparison.csv")
    heads = independently[independently.test == "close"].set_index("date")
    touch = independently[independently.test == "touch"].set_index("date")
    eligibility = pd.DataFrame({"close": heads.reason.fillna("paired"), "touch": touch.reason.fillna("paired")})
    csv(eligibility.reset_index(), "audit/usdjpy_eligibility.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind", type=Path, default=CACHE / "blind")
    parser.add_argument("--refresh-cnh", action="store_true")
    args = parser.parse_args()
    cnh_history(args.refresh_cnh)
    daily, hourly = read_event_rows()
    joint_clock(daily, hourly)
    coverage(daily, hourly, ledger_table())
    compare_blind(daily, hourly, args.blind)
