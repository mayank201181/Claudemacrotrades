"""Compare the primary case ledger with the standalone agent's raw replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .independent import compute

TESTS = {
    "move_vix_spx_size_5": "credit.MOVE-VIX.high_low.stock_risk.5",
    "fly_spx_20": "curve.US_2s5s10s.1y_low.SPX.20",
    "sox_spx_gap_20": "equity.SOX-SPX.ahead.gap.20",
    "positive_stock_bond_correlation_20": "joint.stock-bond.positive.future_rho.20",
    "hy_wider_vix_lower_oas_5": "credit.HY-VIX.HY_wider.HY.5",
}


def compare(work, out):
    meta = pd.read_csv(out / "tests.csv").set_index("test")
    tape = pd.read_csv(out / "dates.csv.gz", usecols=["test","obs","date","entry","exit","y"])
    tape = tape[tape.test.isin(TESTS.values())]
    records = []
    for stage in ("initial", "clarified"):
        results = compute(work / "macro", first_reading=stage=="initial")
        for name, item in results.items():
            key = TESTS[name]
            obs = pd.DataFrame(item["events"])
            for col in ["obs", "entry", "exit", "date"]:
                obs[col] = obs[col].astype(str)
            obs = obs.set_index("date")
            case = tape.loc[tape.test == key].set_index("date")
            for period, prefix in [("full",""), ("through_2018","pre_"), ("from_2019","post_")]:
                def choose(df):
                    return df if not prefix else df[(df.index >= "2019-01-01") == (prefix=="post_")]
                old, ref = choose(obs), choose(case)
                overlap = old.index.intersection(ref.index)
                datehash = sha256("\n".join(ref.index).encode()).hexdigest()
                clock = ["obs","entry","exit"]
                mismatch = (ref.loc[overlap, clock] != old.loc[overlap, clock]).any(axis=1).sum()
                diff = (ref.y.loc[overlap] - old.value.loc[overlap]).abs().max()
                r, v = meta.loc[key], item[period]
                if stage == "clarified":
                    assert datehash == v["dates_sha256"] and not mismatch and diff < 1e-7
                    assert len(ref) == v["n"] == r[prefix+"n"]
                    assert r[prefix+"normal_n"] == v["ordinary_n"]
                    assert abs(r[prefix+"median"] - v["median"]) < 1e-7
                    assert abs(r[prefix+"normal"] - v["ordinary_median"]) < 1e-7
                records.append(dict(test=key, reading=stage, period=period,
                                    study_n=len(ref), independent_n=v["n"],
                                    study_median=r[prefix+"median"], independent_median=v["median"],
                                    study_base_n=r[prefix+"normal_n"], independent_base_n=v["ordinary_n"],
                                    study_normal=r[prefix+"normal"], independent_normal=v["ordinary_median"],
                                    common_dates=len(overlap), different_windows=mismatch,
                                    max_abs_difference_on_common_dates=diff,
                                    study_date_hash=datehash, independent_date_hash=v["dates_sha256"]))
    pd.DataFrame(records).to_csv(out / "independent_audit.csv", index=False, float_format="%.12g")


def precision_audit(original, out):
    """Check that fixing numerical ties left the event register intact."""
    a, b = [pd.read_csv(d / "tests.csv").set_index("test") for d in [original,out]]
    locked = ["signal","rule","condition","target","horizon","sign","unit","anchors","eligible",
              "n","pre_n","post_n","normal_n","case_sha256"]
    assert a[locked].equals(b[locked])
    equal_bytes = []
    for file in ["market_z.csv.gz", "roll_dates.csv", "markets.csv", "fx_shift.csv",
                 "market_receipts.csv", "fx_receipts.csv", "auction_receipts.csv","energy_receipts.csv"]:
        assert (original/file).read_bytes() == (out/file).read_bytes()
        equal_bytes.append(file)
    altered = a.grade.ne(b.grade)
    audit = dict(
        original_commit="e49a1b8", precision_commit="3e4f97d",
        tests=len(a), unchanged_date_sets=int(a.case_sha256.eq(b.case_sha256).sum()),
        unchanged_files=equal_bytes, p_changed=int(a.p.ne(b.p).sum()),
        before_min_q=a.q.min(), after_min_q=b.q.min(),
        before_grade_counts=a.grade.value_counts().to_dict(),
        after_grade_counts=b.grade.value_counts().to_dict(),
        grade_changes=[dict(test=k, before=a.grade[k], after=b.grade[k],
                            old_late_gross_edge=a.post_gross_edge[k], new_late_gross_edge=b.post_gross_edge[k])
                       for k in a.index[altered]])
    (out/"precision_audit.json").write_text(json.dumps(audit, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--out", default=Path(__file__).resolve().parent, type=Path)
    parser.add_argument("--original", type=Path)
    args = parser.parse_args()
    compare(args.work, args.out)
    if args.original is not None:
        precision_audit(args.original, args.out)
