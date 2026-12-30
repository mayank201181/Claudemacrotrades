"""D14b. Recover the pinned D14 inputs and auction registers, never an inferred sale day.

Run from research/d14b. --inputs only downloads and verifies bytes. Read-only git
access to the named revisions is sufficient. HTTP inputs are pinned public mirrors.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
from hashlib import sha256
from pathlib import Path
import subprocess
import urllib.request

import pandas as pd

D14 = "22ca15b480eb0335e13619b2680cf48082cf42a1"
INPUTS = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
CACHE = Path(".cache/archive")
SCAN = Path(".cache/d14")
RAW = "https://raw.githubusercontent.com/"
BONDS = "hstre/TrueDepts/6785fb10e00fe74a4367604d1acba2a3ed299584/data/processed/"
PINS = {
    "gb_gilts.csv": (BONDS+"gb_gilts.csv", "0f1e21c20a8528be06813e6d1a176aa44ffc484196e8af6f542b1d36b8ea2bd1"),
    "de_emissionen.csv": (BONDS+"de_emissionen.csv", "dab879e37a344cca9bacbff807dda95b471ad5a239ff8d2561c1e2cb019ea2ed"),
    "AUC_BOND_RESULTS.csv": (
        "rishabchakraborty/RRB-Cancellation-Analysis/88a71db808f124e915cd9e785476aee2364f2b9f/"
        "ECON490_RRB_replication/data/raw/AUC_BOND_RESULTS.csv",
        "a740633e082010e65fcd671dea9dee375ab257b1d9617faa099a730e77f8a1c4"),
    "uk.csv": (
        "nithinpremkumar1999/gilt-auction-concession/855cbdf8e0d7d9f0cc1f7e4d8eedc773e3b9a613/"
        "data/processed_data/auctions/auction_panel.csv",
        "f356e5e9141463f14424b80046e3eca301bfd23f29298fe6198ac04c9de88a92"),
    "DGS2.csv": (
        "cassem96-arch/yield-curve-recession-monitor/b45a796ab426a65702fa249d35fe26a08e8b53c7/data/raw/DGS2.csv",
        "2ad7efb5f66c73e3a99ccd5824856667b488202d4546c16e04e6bdf63ad29ecb"),
    "refunding.csv": (
        "ReinCheng/ust-alpha/cf22e493ded51c9f315c4082270bfbe776bbbcfb/configs/calendars/treasury_refunding.csv",
        "8b1d1484a5d2e5d7ffbbac0becba5d0cfa988a23417bfce442f4f7bbfc137cb6"),
}


def prepare():
    CACHE.mkdir(parents=True, exist_ok=True)
    SCAN.mkdir(parents=True, exist_ok=True)
    Path("tables").mkdir(exist_ok=True)
    Path("charts").mkdir(exist_ok=True)
    with subprocess.Popen(["git", "archive", D14+":research/d14", "code", "tables"],
                          stdout=subprocess.PIPE, cwd="../..") as src:
        subprocess.run(["tar", "-xf", "-", "-C", str(SCAN)], stdin=src.stdout, check=True)
        if src.wait():
            raise RuntimeError("Fetch the D14 commit first")
    pins = {k:(RAW+path,h) for k,(path,h) in PINS.items()}
    for row in pd.read_csv(SCAN/"tables/09_sources.csv").itertuples():
        if row.source in ("fiscal.csv", "crosscheck.csv"):
            pins[row.source] = (row.url, row.sha256)

    def fetch(name):
        url, digest = pins[name]
        p = CACHE/name
        if not p.exists():
            req = urllib.request.Request(url, headers={"User-Agent":"D14b-public-research/1"})
            data = urllib.request.urlopen(req, timeout=50).read()
            assert sha256(data).hexdigest() == digest, name
            p.write_bytes(data)
        assert sha256(p.read_bytes()).hexdigest() == digest, name
        stamp = dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).isoformat()
        return dict(file=name, url=url, sha256=digest, accessed_utc=stamp)

    with ThreadPoolExecutor(4) as pool:
        return pd.DataFrame(pool.map(fetch, pins))


def us():
    # D14 t09_list labels by offered term. Preserve original maturity separately.
    # Keep TIPS and FRNs among other coupons to exclude them from no-supply days.
    a = pd.read_csv(CACHE/"crosscheck.csv", dtype=str)
    a = a.loc[a.type.isin(["Note", "Bond", "TIPS", "Floating rate note"]) &
              a.test_auction.eq("no") & a.auction_date.between("1980-01-01", "2026-12-25")].copy()
    a = a.rename(columns={"auction_date":"date"})
    labels = {"2-Year":"2y", "3-Year":"3y", "5-Year":"5y", "4-Year 11-Month":"5y",
              "4-Year 9-Month":"5y", "7-Year":"7y", "10-Year":"10y"}
    a["asset"] = a.term.map(labels).where(a.type.eq("Note"))
    a.loc[a.term.str.startswith("9-Year") & a.original_term.eq("10-Year") &
          a.type.eq("Note"), "asset"] = "10y"
    a["asset"] = a.asset.fillna("other")
    a["country"], a["source"] = "US", "crosscheck.csv"
    f = pd.read_csv(CACHE/"fiscal.csv", dtype=str)[["Auction Date", "CUSIP",
                       "Closing Time (ET) - Competitive", "Announcement Date"]]
    f.columns = ["date", "cusip", "cut", "announcement"]
    f = f.drop_duplicates(["date", "cusip"])
    a = a.merge(f, on=["date","cusip"], how="left", validate="1:1")
    a["cut_et"] = pd.to_datetime(a.cut, format="%I:%M %p").dt.strftime("%H:%M")
    # Keep D14 deadline provenance. A blank in the source cannot verify its 13:00 convention.
    base = pd.read_csv(SCAN/"tables/09_calendar.csv")
    m = a.merge(base[["date","asset","cusip","published_time","cut_et"]],
                on=["date","asset","cusip"], how="left", suffixes=("", "_d14"), validate="1:1")
    assert m.cut_et_d14.notna().sum() == len(base)
    m["cut_et"] = m.cut_et.fillna(m.cut_et_d14.where(m.published_time.eq(True)))
    m["also_fiscal"] = m.announcement.notna()
    m["maturity"] = m.maturity_date
    return m


def foreign():
    ca = pd.read_csv(CACHE/"AUC_BOND_RESULTS.csv", dtype=str)
    ca.columns = ca.columns.str.removeprefix("AUC_BOND_").str.lower()
    ca = ca.rename(columns={"auction_date":"date", "isin":"cusip", "maturity_date":"maturity"})
    ca["asset"] = pd.to_numeric(ca.term_years, errors="coerce").map({2:"2y", 3:"3y"})
    years = (pd.to_datetime(ca.maturity)-pd.to_datetime(ca.date)).dt.days/365.25
    ca.loc[ca.term_years.isna(), "asset"] = years.round().map({2:"2y", 3:"3y"})
    ca["country"], ca["source"] = "CA", "AUC_BOND_RESULTS.csv"
    de = pd.read_csv(CACHE/"de_emissionen.csv")
    de = de.loc[de.method.isin(["Auk","M-A"]) & de.instrument.isin(["Schatz","Bund","Bobl","Green"])].copy()
    de["country"], de["source"] = "DE", "de_emissionen.csv"
    uk = pd.read_csv(CACHE/"gb_gilts.csv")
    uk = uk.loc[uk.method.eq("AUK") & uk.instrument.isin(["Gilt","Green Gilt"])].copy()
    uk["country"], uk["source"] = "UK", "gb_gilts.csv"
    # Short residual maturities, nearest whole year. German Schatz is a 2y line.
    for market in (de, uk):
        years = (pd.to_datetime(market.maturity)-pd.to_datetime(market.date)).dt.days/365.25
        market["asset"] = years.round().map({2:"2y", 3:"3y"})
        market["cusip"] = market["isin"]
    de.loc[de.instrument.eq("Schatz"), "asset"] = "2y"
    extra = pd.read_csv(CACHE/"uk.csv")
    extra = extra[extra.years_to_maturity.round().isin([2,3])]
    extra = extra.loc[~extra.auction_date.isin(uk.loc[uk.asset.notna(), "date"])].copy()
    extra["asset"] = extra.years_to_maturity.round().map({2:"2y", 3:"3y"})
    extra["country"], extra["source"] = "UK", "uk.csv"
    extra = extra.rename(columns={"auction_date":"date", "isin":"cusip"})
    out = pd.concat([ca,de,uk,extra], ignore_index=True)
    out = out[out.date.le("2026-12-25") & out.asset.notna()].copy()
    out["term"] = out.asset
    return out


def screen():
    fields = ["date","asset","country","source","cusip","cut_et","term","original_term",
              "type","maturity","also_fiscal"]
    usdata = us()
    other = foreign()
    combined = pd.concat([usdata,other], ignore_index=True)[fields].sort_values(["country","date","asset"])
    combined.to_csv("tables/1_coupon.csv", index=False)
    short = combined[combined.asset.isin(["2y","3y"]) & combined.country.ne("US")].copy()
    short["year"] = short.date.str[:4]
    short["in_week"] = short.date.str[5:].between("12-26","12-31")
    overview = short.groupby(["country","year","asset"]).agg(
        first=("date","min"), last=("date","max"), sales=("date","size"), holiday=("in_week","sum"))
    overview.to_csv("tables/1_foreign_years.csv")
    print(overview.groupby("country").agg({"first":"min","last":"max","sales":"sum","holiday":"sum"}))
    print(short[short.in_week][["country","date","asset","cusip"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", action="store_true")
    args = parser.parse_args()
    receipt = prepare()
    if not args.inputs:
        receipt.to_csv("tables/1_sources.csv", index=False)
        screen()
