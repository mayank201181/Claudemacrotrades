"""Input provenance, curve lookback legs and separate contract checks. No signal selection."""
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

import jgb
import jobs_early
import jobs_fx

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
SNAPSHOT = ("https://raw.githubusercontent.com/fdo2a/fdo2a.github.io/"
            "21d8870d56aaeabe61473785db4553205be96607/japan/data/daily/candidate/2026-12-30.json")
PIN = "43944be1acbfbc19ad067dceb388fe45c6f49b88f82be3238c46d30b4e9fbfcb"


def quote():
    p = CACHE / "jgb" / "2026-12-30.json"
    if not p.exists():
        with urlopen(SNAPSHOT, timeout=40) as r:
            p.write_bytes(r.read())
    assert sha256(p.read_bytes()).hexdigest() == PIN
    snap = json.loads(p.read_bytes())
    r, = (f for f in snap["facts"]["items"] if f["field_id"] == "jgb.10Y.yield")
    assert r["status"] == "current" and r["source_id"] == "naver:jgb"
    assert r["observation_date"] == snap["session"] == "2026-12-30"
    assert r["value"] == snap["jgb"]["10Y"]["value"] and r["unit"] == "%"
    assert pd.Timestamp(snap["ran_at"]) < pd.Timestamp("2026-12-30T15:28:19Z")
    # Never splice a vendor yield into the MOF constant-maturity series.
    pd.DataFrame([dict(**r, snapshot_utc=snap["ran_at"], url=SNAPSHOT, sha256=PIN)]).to_csv(
        ROOT/"jgb_market_quote.csv", index=False)


def lookbacks():
    """Split even the background one-year range and high-state lookbacks at New Year."""
    y = jgb.data()[0]["10Y"].dropna()
    today = pd.read_csv(ROOT/"jgb_today.csv").iloc[0]
    pairs = pd.read_csv(ROOT/"jgb_matches.csv")
    rows = []

    def add(kind, anchor, end, expected_high):
        end = pd.Timestamp(end)
        x = y[(y.index > end-pd.DateOffset(years=1)) & (y.index <= end)]
        assert x.index[-1] == end
        assert bool(x.max() == x.iloc[-1]) == expected_high
        for year, leg in x.groupby(x.index.year):
            rows.append([kind, anchor, year, leg.index.min(), leg.index.max(), len(leg),
                         leg.min(), leg.idxmin(), leg.max(), leg.idxmax(), leg.iloc[-1]])

    add("published range", today["last"], today["last"], today.level == today.high)
    for r in pairs.itertuples(index=False):
        add("case", r.date, r.case_end, r.high)
        add("control", r.control, r.control_end, r.control_high)
    cols = ["role","anchor","year","first","last","observations","low","low_date","high","high_date","last_pct"]
    pd.DataFrame(rows,columns=cols).to_csv(ROOT/"jgb_lookbacks.csv",index=False,date_format="%Y-%m-%d")


def dollar_contracts():
    """Check the independent archive on every ISM date where D16 supplies DX."""
    receipt = pd.read_csv(ROOT/"jobs_sources.csv").set_index("file").loc["DX_late.csv"]
    p = CACHE / "jobs" / "DX_late.csv"
    assert sha256(p.read_bytes()).hexdigest() == receipt.sha256
    ids = pd.read_csv(p, parse_dates=["DATETIME"]).dropna(subset=["PRICE","PRICE_CONTRACT"])
    dx = pd.read_csv(ROOT/"gold_cross.csv",parse_dates=["date"],index_col="date")
    day = ids.groupby(ids.DATETIME.dt.normalize()).PRICE_CONTRACT
    tab = dx[["dx_bp","dx_roll_bp_assumed"]].copy()
    tab["independent_ids"] = day.nunique().reindex(tab.index).astype("Int64")
    tab["independent_contract"] = day.last().reindex(tab.index).astype("Int64")
    observed = tab[tab.dx_bp.notna()]
    assert observed.independent_ids.fillna(0).eq(1).all()
    tab.to_csv(ROOT/"gold_dx_contracts.csv",date_format="%Y-%m-%d")


def receipts():
    x = []
    for f, (url, pin) in jobs_early.FILES.items():
        if not f.startswith("jobs/"):
            assert sha256((CACHE/f).read_bytes()).hexdigest() == pin
            x.append(["early jobs", f, url, pin])
    # Receipts for every month required by each reconstruction.
    for kind, name in [("jobs", "jobs_events"), ("gold", "gold_cross")]:
        for d in pd.read_csv(ROOT/(name+".csv"),parse_dates=["date"]).date:
            for pair in jobs_fx.WEIGHTS:
                f, url = jobs_fx.source(pair, d)
                x.append([kind, f, url, sha256((jobs_fx.CACHE/f).read_bytes()).hexdigest()])
    pd.DataFrame(x,columns=["panel","file","url","sha256"]).drop_duplicates().to_csv(
        ROOT/"additional_sources.csv",index=False)


if __name__ == "__main__":
    quote()
    lookbacks()
    dollar_contracts()
    receipts()
