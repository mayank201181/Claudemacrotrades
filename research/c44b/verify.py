"""Reconcile independent raw-data replication and audit the persisted outputs."""
from __future__ import annotations

import argparse
from io import BytesIO
import json

import numpy as np
import pandas as pd
from PIL import Image

from book import FAMILY
from comparisons import DRAWS, OFFSETS, bh
from run import lock
from sources import C44, HERE, LOCAL, git_file

BLIND = LOCAL/"blind"
SAMPLE = {"1990-1999": "all", "2000-2018": "through_2018", "2019-2026": "since_2019",
          "pooled": "all"}


def study(curve, period, side):
    if curve == "M1-M6":
        return "T2_"+side
    if side == "rise":
        return None
    return "T1_90_F4" if period == "1990-1999" else "T1_C44_F4"


def reconciliation(tests, splits, cases, risk, donors):
    blind = json.loads((BLIND/"result.json").read_bytes())
    ledger = pd.read_csv(BLIND/"verified.csv")
    rows = []

    def check(label, sample, field, measured, independent, tol=1e-9):
        a = float(measured) if pd.notna(measured) else np.nan
        b = float(independent) if pd.notna(independent) else np.nan
        rows.append(dict(id=label, sample=sample, field=field, measured=a, independent=b,
                         delta=a-b, same=np.isclose(a, b, atol=tol, rtol=0, equal_nan=True)))
    known = pd.concat([tests, splits], ignore_index=True).set_index(["id", "sample"])
    for instrument in ("M1-M4", "M1-M6"):
        for period, groups in blind[instrument].items():
            for side, values in groups.items():
                label = study(instrument, period, side)
                if not label:
                    continue
                sample = SAMPLE[period]
                a = known.loc[(label, sample)]
                for col, key in [
                    ("n", "n"), ("normal_n", "ordinary_n"), ("normal", "ordinary_median"),
                    ("gross", "gross_median"), ("mean", "gross_mean"), ("worst", "gross_worst"),
                    ("net", "net_median"), ("mean_net", "net_mean"), ("worst_net", "net_worst"),
                    ("wins", "beats_cost"), ("matched_n", "matched_n"),
                    ("difference", "matched_difference"), ("after", "matched_difference_after_event_fee")
                ]:
                    check(label, sample, col, a[col], values[key])
                if label == "T2_fall" and sample == "all":
                    check(label, sample, "episodes", risk.episode.nunique(), values["groups"])
                    check(label, sample, "worst_widening", risk.mae.max()/100, values["worst_widening_1_19"])
                    for t in (20, 50, 100):
                        check(label, sample, "touch_"+str(t), risk["touch_"+str(t)].sum(),
                              values["widening_counts_1_19"][str(t)])
    summary = pd.DataFrame(rows)
    summary.to_csv(HERE/"reconciliation.csv", index=False, float_format="%.12g")
    keys = [study(r.curve, r.period, r.direction) for r in ledger.itertuples()]
    x = ledger.assign(id=keys).dropna(subset=["id"])
    parent = cases[cases.id.isin(x.id.unique())].dropna(subset=["gross"])
    q = donors[donors.match.eq("quiet") & donors.id.isin(x.id.unique())]
    strings = q.groupby(["id", "date"]).donor.agg("|".join).rename("dates")
    merged = x.merge(parent, how="outer", on=["id", "date"], suffixes=("_i", "_main"),
                     indicator=True, validate="1:1").join(strings, on=["id", "date"])
    merged["same_dates"] = (merged._merge.eq("both") & merged.entry_i.eq(merged.entry_main)
                            & merged.exit_i.eq(merged.exit_main))
    merged["same_donors"] = merged.control_dates.fillna("").eq(merged.dates.fillna(""))
    merged["same_values"] = True
    for a, b in [("z_i", "z_main"), ("fee", "cost"), ("gross_i", "gross_main"),
                 ("net_i", "net_main"), ("control_median", "control"),
                 ("difference_i", "difference_main"), ("difference_after_fee", "after")]:
        merged["same_values"] &= np.isclose(merged[a], merged[b], atol=1e-9, rtol=0, equal_nan=True)
    merged[["id", "date", "z_i", "entry_i", "exit_i", "gross_i", "fee", "net_i",
            "control_median", "difference_after_fee", "same_dates", "same_donors",
            "same_values"]].to_csv(HERE/"independent_dates.csv", index=False, float_format="%.12g")
    print(f"Blind calculation: {summary.same.sum()}/{len(summary)} aggregate quantities agree")
    if not summary.same.all():
        print(summary[~summary.same].to_string(index=False))
    for field in ("same_dates", "same_donors", "same_values"):
        print(field, int(merged[field].sum()), "of", len(merged))


def validate(replay=False):
    seal = lock()
    tests = pd.read_csv(HERE/"tests.csv")
    splits = pd.read_csv(HERE/"by_period.csv")
    cases = pd.read_csv(HERE/"cases.csv")
    risk = pd.read_csv(HERE/"risk.csv")
    donors = pd.read_csv(HERE/"donors.csv.gz")
    shifts = pd.read_csv(HERE/"shifts.csv.gz")
    paths = pd.read_csv(HERE/"paths.csv")
    first = json.loads((HERE/"first.json").read_bytes())
    assert first["freeze_manifest_sha256"] == seal
    assert first["dates"] == cases.loc[cases.id.eq("T1_90_F4") & cases.gross.notna(), "date"].tolist()
    assert list(tests.id) == list(FAMILY) and len(shifts) == DRAWS
    assert not cases.duplicated(["id", "date"]).any()
    assert not paths.duplicated(["date", "session"]).any()
    assert not cases.filter(regex="(?i)^(open|low|close|high|price|settle|prior)$").shape[1]
    for k in OFFSETS:
        assert np.array_equal(shifts[f"shift_{k}"], OFFSETS[k])
    p = tests[["p", "match_p"]].to_numpy().ravel()
    assert np.allclose(bh(p), tests[["q", "match_q"]].to_numpy().ravel(), atol=1e-9)
    cd = tests.grade.isin(["C", "D"])
    assert tests.loc[cd, ["appeal", "break_point", "survives"]].notna().all().all()
    for t in tests.itertuples():
        if t.id == "T7_pool":
            continue
        f = cases[cases.id.eq(t.id)]
        sub = f[f.gross.notna()]
        assert t.anchors == len(f) and t.n == len(sub) and t.wins == sub.net.gt(0).sum()
        assert (sub.date < sub.entry).all() and (sub.known < sub.entry).all()
        assert (sub.entry < sub.exit).all()
        assert ((sub.date < "2019-01-01") == (sub.exit < "2019-01-01")).all()
        assert np.allclose(sub.gross-sub.cost, sub.net, atol=1e-9)
        if t.id.startswith("T3_"):
            assert (sub.exit < sub.expiry).all() and sub.planned.between(1, 20).all()
        if t.n:
            assert np.isclose(sub.gross.median(), t.gross)
            assert np.isclose(sub.net.mean(), t.mean_net)
            assert np.isclose(sub.net.min(), t.worst_net)
        if t.id.startswith("T2_") or t.id.startswith("T1_"):
            assert (f.z <= -2+1e-9).all() if t.trigger == "fall" else (f.z >= 2-1e-9).all()
    assert (donors.groupby(["id", "match", "date"]).size() == 5).all()
    assert donors.date.str[:4].ne(donors.donor.str[:4]).all()
    assert (donors.contract.str[5:7] == donors.donor_contract.str[5:7]).all()
    assert (donors.loc[donors.match.eq("quiet"), "donor_z"].abs() < 2).all()
    assert (donors[donors.match.eq("past")].donor < donors[donors.match.eq("past")].date).all()
    full = paths[paths.date.isin(risk.date)]
    assert full.groupby("date").size().eq(21).all()
    assert np.allclose(full.query("session == 20").narrowing_cents, risk.gross)
    for t in (20, 50, 100):
        count = full.query("session < 20").groupby("date").narrowing_cents.min().le(-t).sum()
        assert count == risk[f"touch_{t}"].sum()
    for pic in HERE.glob("*.png"):
        with Image.open(pic) as img:
            img.verify()
    assert len(list(HERE.glob("*.png"))) == 3
    now = json.loads((HERE/"today.json").read_bytes())
    assert now["trigger"]["as_of"] == "2026-12-17" and now["latest"]["as_of"] == "2026-12-24"
    c = pd.read_csv(HERE/"december_context.csv")
    for k in ("mm_public_ny", "legacy_public_ny"):
        assert (c[c[k].notna()][k].str[:10] < c[c[k].notna()].as_of).all()
    assert (c[c.storage_public.notna()].storage_public <= c[c.storage_public.notna()].as_of).all()
    thin = pd.read_csv(HERE/"thin.csv")
    assert thin.n.between(3, 9).all() and thin.exact_p.between(0, 1).all()
    assert thin.circular_p.between(0, 1).all()
    for (id_, period, sample), grp in thin.groupby(["id", "period", "sample"]):
        assert len(grp) == grp.n.iloc[0], (id_, period, sample)
    ref = pd.read_csv(BytesIO(git_file(C44, "research/c44/tests.csv"))).set_index("id")
    for index, label in [(3104, "T2_fall5"), (3105, "T2_fall")]:
        old = ref.loc[index]
        a = tests.set_index("id").loc[label]
        print("C44", index, "differences in n, median, ordinary n, ordinary median",
              a.n-old.n, a.gross+old["median"], a.normal_n-old.normal_n, a.normal+old.normal)
    reconciliation(tests, splits, cases, risk, donors)
    if replay:
        files = [p for p in (LOCAL/"replay").iterdir() if p.is_file()]
        assert len(files) >= 20
        for f in files:
            assert (HERE/f.name).read_bytes() == f.read_bytes(), f.name
        print(f"Byte-identical replay of {len(files)} generated files")
    print("Persisted ledgers, controls, clocks, complete paths, family and charts verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    validate(parser.parse_args().replay)
