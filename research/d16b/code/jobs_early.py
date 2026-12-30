"""Earlier jobs check. Distinct input columns are independently indexed by release date."""
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import subprocess
from urllib.request import urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / ".cache"
D16 = "173b257d30600dd44e8abeda7598ecd012220f6b"
RAW = "https://raw.githubusercontent.com/"
FILES = {
    "survey.csv": (
        RAW+"raj-rao-rr/BBG-ECO-EXCEL/e7da7237a2a5b96e46aa8d963883172a68f91d87/Output/bloomberg_economic_releases.csv",
        "942264a071297c20224e659543198365f7b483196ef6b4fdf9ae835454bd3255"),
    "macro_surprises_final_fedincl.csv": (
        RAW+"vojtechbrezna/FML-project-repository_GROUP5_MacroeconomicSurprises/b4b83a1914d5aedfc53c1c71e4fe7f5c05794478/"
        "FINAL%20-%20Datasets%20used%20for%20final%20analysis/macro_surprises_final_fedincl.csv",
        "4c949088283590b1854f9247a5756835f4e548519a28292be396e24c0255e5f1"),
    "early_vintages.csv": (
        RAW+"mayank201181/Claudemacrotrades/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/payroll_vintages.csv",
        "76dc8556784691cc48f5a3d288b0cf9dbd896cf5ad4b88ead4fd5e3baf3ba875"),
}


def read(name, **opts):
    path = C / name
    url, digest = FILES[name]
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urlopen(url, timeout=120) as f:
            path.write_bytes(f.read())
    assert sha256(path.read_bytes()).hexdigest() == digest
    return pd.read_csv(path, low_memory=False, **opts)


def calendar():
    # Monthly earnings do not exist in the earlier median archive. Use FML's
    # dated MoM field, rounded to one decimal as published, never its YoY proxy.
    med = read("survey.csv")
    med["date"] = pd.to_datetime(med.RELEASE_DATE).dt.normalize()
    med = med[med.date.between("1997-01-01", "2006-12-31")]
    n = med[med.TICKER.eq("NFP TCH Index")].set_index("date")
    u = med[med.TICKER.eq("USURTOT Index")].set_index("date")
    assert n.index.is_unique and u.index.is_unique
    v = read("early_vintages.csv", index_col="philly_month").philly_first
    first = pd.to_numeric(v.reindex(n.index.strftime("%Y-%m")), errors="coerce")
    first.index = n.index
    x = pd.DataFrame(index=n.index.sort_values())
    x["payroll_k"] = first - pd.to_numeric(n.BN_SURVEY_MEDIAN, errors="coerce")
    x["nfp_first_check"] = first == pd.to_numeric(n.ACTUAL_RELEASE, errors="coerce")
    x["u_pp"] = (pd.to_numeric(u.ACTUAL_RELEASE, errors="coerce") -
                 pd.to_numeric(u.BN_SURVEY_MEDIAN, errors="coerce")).round(4)
    study = read("macro_surprises_final_fedincl.csv")
    key = "avghourlyearnmings"  # spelling in source
    study["date"] = pd.to_datetime(study["releasedate_"+key], format="%d.%m.%Y", errors="coerce")
    a = study[study.date.between("1997-01-01", "2006-12-31")].set_index("date")
    assert a.index.is_unique
    x["ahe_pp"] = (a["actual_"+key].round(1) - a["forecast_"+key]).round(4)
    published_gap = pd.to_numeric(a["surp_"+key], errors="raise").reindex(x.index)
    x["ahe_sign_check"] = np.sign(x.ahe_pp).eq(np.sign(published_gap)).where(x.ahe_pp.notna())
    x["complete"] = x[["payroll_k", "u_pp", "ahe_pp"]].notna().all(axis=1)
    x["eligible"] = x.complete & (x.payroll_k.abs() < 50) & x.payroll_k.ne(0)
    x["case"] = x.eligible & (x.payroll_k * x.u_pp > 0) & (x.payroll_k * x.ahe_pp < 0)
    return x


def main():
    x = calendar()
    ref = f"{D16}:research/d16/details/t02_sources.csv"
    scan = subprocess.check_output(["git", "show", ref], cwd=ROOT).decode()
    row, = (r for r in csv.DictReader(StringIO(scan)) if r["file"] == "TU.csv")
    FILES["jobs/TU.csv"] = row["url"], row["sha256"]
    tape = read("jobs/TU.csv")
    tape = tape[tape.Date.str[-4:].between("1997", "2006")].copy()
    tape.index = pd.to_datetime(tape.Date+" "+tape.Time, format="%m/%d/%Y %H:%M") + pd.Timedelta(hours=1)
    tape = tape[(tape.Volume.gt(0) | tape.High.gt(tape.Low)) & tape.Close.between(tape.Low, tape.High)]
    tape = tape[~tape.index.duplicated(keep=False)].sort_index()
    # D16 end-stamped Chicago bars. The 08:30 close precedes release.
    for d, event in x[x.eligible].iterrows():
        bars = tape.reindex(pd.date_range(d+pd.Timedelta("8h30min"), periods=13, freq="5min"))
        x.loc[d, "marks_of_13"] = bars.Close.count()
        if bars[["High","Low","Close"]].isna().any().any():
            continue
        s = np.sign(event.payroll_k)
        prior = tape.loc[d-pd.Timedelta("31d"):d-pd.Timedelta("1ns"), "Close"]
        cost = .25 if ((prior.diff().abs()*256).round() % 2 == 1).sum() >= 20 else .5
        x.loc[d, "gross_128"] = s * 128 * (bars.Close.iloc[-1] - bars.Close.iloc[0])
        x.loc[d, "cost_128"] = cost
        x.loc[d, "roll_assumed_128"] = 0.
        for idx, tag in [(0, "full"), (1, "delayed")]:
            base = bars.Close.iloc[idx]
            path = bars.iloc[idx+1:]
            levels = np.array([base, path.High.max(), path.Low.min(), path.Close.iloc[-1]])
            pnl = s * 128 * (levels - base) - cost
            x.loc[d, [tag+"_worst", tag+"_best", tag+"_net"]] = pnl.min(), pnl.max(), pnl[-1]
    x.to_csv(ROOT/"jobs_early.csv", float_format="%.6f")
    print(x[x.case].to_string())
    print("exact triplets", x.complete.sum(), "months", len(x), "fails", x.ahe_sign_check.eq(False).sum())
    for mask in (x.eligible, x.case):
        z = x.loc[mask, "gross_128"]
        print("eligible, priced, hits", len(z), z.count(), (z>0).sum())


if __name__ == "__main__":
    main()
