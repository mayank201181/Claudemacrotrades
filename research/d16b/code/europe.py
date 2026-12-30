"""UK/DE inputs for the same auction rule. Reuse the D16 T09 series and T02 archive.

Run after the freeze, before jgb.py. Keep the entire curve panel in the cache.
"""
import csv
import subprocess
from hashlib import sha256
from io import StringIO
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd
import pandas_market_calendars as pmc

ROOT = Path(__file__).resolve().parents[1]
D16 = "173b257d30600dd44e8abeda7598ecd012220f6b"
CACHE = ROOT / ".cache"
END = "2026-12-29"


def receipt(topic, name):
    ref = f"{D16}:research/d16/details/t{topic}_sources.csv"
    data = subprocess.check_output(["git", "show", ref], cwd=ROOT).decode()
    item, = (r for r in csv.DictReader(StringIO(data)) if r["file"] == name)
    dest = CACHE / ("euroff.csv" if name == "ff.csv" else name)
    if not dest.exists():
        with urlopen(Request(item["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as f:
            dest.write_bytes(f.read())
    if sha256(dest.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError(f"{name} differs from the pinned scan")
    return dest


def curve(name, column):
    data = pd.read_csv(receipt("09", name), comment="#", index_col=0, parse_dates=True)
    assert data.index.is_unique
    return data[column].sort_index().loc["2006-11-01":END]


def main():
    CACHE.mkdir(exist_ok=True)
    ff = pd.read_csv(receipt("02", "ff.csv"), header=None, dtype=str,
                     names=["time", "ccy", "impact", "name", "actual", "poll", "prior"])
    # D16/code/t09_windows.py, prices(): sterling nominal spot / Bundesbank Svensson.
    gb = curve("uk_ak.csv", "10.00000")
    gb_check = curve("uk_full.csv", "y10")
    assert (gb - gb_check).abs().dropna().quantile(.99) < .001
    de = curve("fresh_de10.csv", "value")
    specs = [
        ("GB", "GBP", "Europe/London", "10-y Bond Auction", "Official Bank Rate", gb, "XLON"),
        ("DE", "EUR", "Europe/Berlin", "German 10-y Bond Auction", "Main Refinancing Rate", de, "XETR"),
    ]
    records, audit = [], []
    for country, ccy, zone, sale, decision, rates, market in specs:
        # Align to D16 domestic-session convention. Do not bridge missing expected dates.
        grid = pmc.get_calendar(market).valid_days(rates.index.min(), rates.index.max()).tz_localize(None)
        grid = grid.union(rates.dropna().index).sort_values()
        rates = rates.reindex(grid)
        local = ff[ff.ccy.eq(ccy) & ff.name.isin([sale, decision])].copy()
        local["date"] = pd.to_datetime(local.time, utc=True).dt.tz_convert(zone).dt.tz_localize(None).dt.normalize()
        local = local[local.date.le(END)].sort_values("date")
        sales = local[local.name.eq(sale) & local.actual.notna()].date
        policy = local[local.name.eq(decision)].set_index("date")
        change = policy.actual.str.rstrip("%").astype(float) - policy.prior.str.rstrip("%").astype(float)
        hikes = change[change > 0]
        assert sales.is_unique and hikes.index.is_unique
        records.extend((country, d, "yield", v) for d, v in rates.items())
        records.extend((country, d, "hike", v) for d, v in hikes.items())
        records.extend((country, d, "auction", None) for d in sales)
        for d in sales:
            i = grid.get_indexer([d])[0]
            prior = grid[i-1] if i > 0 else pd.NaT
            audit.append([country, d, prior, rates.get(prior), rates.get(d),
                          rates.first_valid_index(), rates.last_valid_index(), decision])
    pd.DataFrame(records, columns=["country", "date", "kind", "value"]).to_csv(
        CACHE / "europe.csv", index=False, float_format="%.8f")
    pd.DataFrame(audit, columns=["country", "sale", "prior_session", "prior_pct", "sale_pct",
                                "first_curve", "last_curve", "policy_field"]).to_csv(
        ROOT / "europe_auction_marks.csv", index=False, float_format="%.8f")


if __name__ == "__main__":
    main()
